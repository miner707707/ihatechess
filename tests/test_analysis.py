from __future__ import annotations

import chess
import chess.engine
import pytest

from chessvision.analysis.accuracy import game_accuracy, move_accuracy
from chessvision.analysis.material import material_given_up, see
from chessvision.analysis.move_classifier import Category, MoveClassifier, MoveFacts
from chessvision.analysis.openings import OpeningBook
from chessvision.analysis.rating_estimate import estimate_rating
from chessvision.analysis.review import GameReviewer, engine_analyser
from chessvision.analysis.win_prob import get_model, lichess_win_pct, logistic_400
from chessvision.config import AnalysisConfig
from chessvision.engine.service import PVLine

Cp, Mate = chess.engine.Cp, chess.engine.Mate
W, B = chess.WHITE, chess.BLACK
E4, D4 = chess.Move.from_uci("e2e4"), chess.Move.from_uci("d2d4")


# --- win probability & accuracy -----------------------------------------------------

def test_lichess_win_pct() -> None:
    assert lichess_win_pct(0) == pytest.approx(50.0)
    assert lichess_win_pct(100) == pytest.approx(59.10, abs=0.01)
    assert lichess_win_pct(-100) == pytest.approx(40.90, abs=0.01)
    assert lichess_win_pct(5000) == lichess_win_pct(1000)  # clamped
    assert get_model("lichess") is lichess_win_pct
    assert logistic_400(400) == pytest.approx(100 * 10 / 11)
    with pytest.raises(ValueError):
        get_model("nope")


@pytest.mark.parametrize("before,after,expected", [
    (50, 50, 100.0),       # no loss (raw value 101 is clamped)
    (60, 70, 100.0),       # improving counts as no loss
    (60, 50, 64.58),       # 10-point drop
    (80, 50, 25.77),       # 30-point drop
    (100, 0, 0.0),         # clamp at 0
])
def test_move_accuracy(before: float, after: float, expected: float) -> None:
    assert move_accuracy(before, after) == pytest.approx(expected, abs=0.01)


def test_game_accuracy_is_mean() -> None:
    assert game_accuracy([100, 50]) == 75
    assert game_accuracy([]) is None


# --- rating estimate -------------------------------------------------------------------

@pytest.mark.parametrize("acpl,rating", [
    (5, 2700), (10, 2700), (35, 1900), (55, 1525), (180, 400), (300, 400), (None, None)])
def test_estimate_rating(acpl: float | None, rating: int | None) -> None:
    assert estimate_rating(acpl) == rating


# --- static exchange --------------------------------------------------------------------

def test_see() -> None:
    b = chess.Board("4k3/8/2p5/3p4/8/8/8/3QK3 w - - 0 1")
    assert see(b, chess.Move.from_uci("d1d5")) == -8  # queen for a pawn
    assert material_given_up(b, chess.Move.from_uci("d1d5")) == 8
    free = chess.Board("4k3/8/8/3p4/8/8/8/3QK3 w - - 0 1")
    assert see(free, chess.Move.from_uci("d1d5")) == 1
    trade = chess.Board("4k3/8/2p5/3n4/8/8/6B1/4K3 w - - 0 1")
    assert see(trade, chess.Move.from_uci("g2d5")) == 0
    quiet = chess.Board()
    assert see(quiet, E4) == 0


# --- classifier fixtures ----------------------------------------------------------------

def facts(before: chess.engine.Score, after: chess.engine.Score, mover: chess.Color = W,
          top: bool = False, **kw: object) -> MoveFacts:
    return MoveFacts(mover=mover, played=E4 if top else D4, best_move=E4,
                     best_before=before, after=after, **kw)  # type: ignore[arg-type]


@pytest.mark.parametrize("after_cp,cat", [
    (25, Category.BEST),        # cpl 5
    (1, Category.GOOD),         # cpl 29
    (-19, Category.GOOD),       # cpl 49
    (-20, Category.INACCURACY), # cpl 50
    (-69, Category.INACCURACY), # cpl 99
    (-70, Category.MISTAKE),    # cpl 100
    (-219, Category.MISTAKE),   # cpl 249
    (-220, Category.BLUNDER),   # cpl 250
])
def test_cpl_bands(after_cp: int, cat: Category) -> None:
    clf = MoveClassifier(AnalysisConfig(classify_by="cpl"))
    res = clf.classify(facts(Cp(30), Cp(after_cp)))
    assert res.category == cat and res.counted
    assert res.cpl == 30 - after_cp if after_cp < 30 else 0


def test_top_move_is_best_even_with_noise() -> None:
    assert MoveClassifier().classify(facts(Cp(30), Cp(-15), top=True)).category == Category.BEST


def test_black_mover_pov() -> None:
    res = MoveClassifier().classify(facts(Cp(-100), Cp(50), mover=B))
    assert res.cpl == 150 and res.category == Category.MISTAKE


def test_allowing_mate_is_blunder() -> None:
    res = MoveClassifier().classify(facts(Cp(0), Mate(-3)))
    assert res.category == Category.BLUNDER and "allows" in res.reason


def test_missing_mate_is_blunder() -> None:
    res = MoveClassifier().classify(facts(Mate(2), Cp(500)))
    assert res.category == Category.BLUNDER and "misses" in res.reason


def test_slower_mate_is_not_blunder() -> None:
    res = MoveClassifier().classify(facts(Mate(2), Mate(3)))
    assert res.category == Category.BEST


def test_decided_position_not_penalised_and_not_counted() -> None:
    res = MoveClassifier().classify(facts(Cp(900), Cp(700)))
    assert res.category == Category.GOOD and not res.counted and res.cpl == 200


def test_throwing_away_a_won_position_is_still_a_blunder() -> None:
    res = MoveClassifier().classify(facts(Cp(900), Cp(100)))
    assert res.category == Category.BLUNDER and res.counted


def test_great_move() -> None:
    res = MoveClassifier().classify(facts(Cp(50), Cp(45), top=True, second_before=Cp(-200)))
    assert res.category == Category.GREAT


def test_brilliant_requires_sacrifice_and_good_eval() -> None:
    clf = MoveClassifier()
    assert clf.classify(facts(Cp(250), Cp(250), top=True, material_given=3)).category == Category.BRILLIANT
    assert clf.classify(facts(Cp(60), Cp(60), top=True, material_given=3)).category != Category.BRILLIANT
    assert clf.classify(facts(Cp(250), Cp(250), top=True, material_given=1)).category != Category.BRILLIANT
    # "nearly best" counts (Chess.com), but giving away 0.055 expected points does not
    assert clf.classify(facts(Cp(250), Cp(180), top=False, material_given=3)).category != Category.BRILLIANT
    # pawn sacrifices of 2 are not "piece sacrifices"; already-won positions don't count
    assert clf.classify(facts(Cp(250), Cp(250), top=True, material_given=2)).category != Category.BRILLIANT
    assert clf.classify(facts(Cp(250), Cp(250), top=True, material_given=2,
                              moved_piece=chess.KNIGHT)).category == Category.BRILLIANT
    assert clf.classify(facts(Cp(900), Cp(900), top=True, material_given=5,
                              moved_piece=chess.QUEEN)).category != Category.BRILLIANT


def test_book_move() -> None:
    assert MoveClassifier().classify(facts(Cp(30), Cp(0), in_book=True)).category == Category.BOOK


def test_thresholds_come_from_config() -> None:
    cfg = AnalysisConfig(good_max_cpl=30, classify_by="cpl")
    assert MoveClassifier(cfg).classify(facts(Cp(30), Cp(-5))).category == Category.INACCURACY


def test_win_pct_mode() -> None:
    clf = MoveClassifier(AnalysisConfig(classify_by="win_pct"))
    # 0 -> -100 cp is a 9.1-point drop: inaccuracy (5..10)
    assert clf.classify(facts(Cp(0), Cp(-100))).category == Category.INACCURACY
    assert clf.classify(facts(Cp(0), Cp(-300))).category == Category.BLUNDER


# --- opening book ------------------------------------------------------------------------

def test_opening_book() -> None:
    book = OpeningBook()
    assert len(book) > 5000
    b = chess.Board()
    for san in ("e4", "e5", "Nf3", "Nc6", "Bb5"):
        b.push_san(san)
    assert book.contains(b)
    info = book.name_for_game(b)
    assert info is not None and "Ruy Lopez" in info.name and info.eco.startswith("C")
    b.push_san("h5")
    b.push_san("Qe2")
    b.push_san("Rh6")
    assert not book.contains(b)


# --- review with fixed fixtures ------------------------------------------------------------

def fixture_analyser(table: dict[str, list[tuple[str, chess.engine.Score]]]):
    def analyse(board: chess.Board) -> list[PVLine]:
        out = []
        for rank, (uci, score) in enumerate(table[board.epd()], start=1):
            mv = chess.Move.from_uci(uci)
            out.append(PVLine(rank, mv, board.san(mv), score, [mv], 10))
        return out
    return analyse


def fools_mate() -> tuple[chess.Board, dict[str, list[tuple[str, chess.engine.Score]]]]:
    b = chess.Board()
    table = {}
    plan = [("f2f3", [("e2e4", Cp(30)), ("d2d4", Cp(25))]),
            ("e7e5", [("e7e5", Cp(-20))]),
            ("g2g4", [("e2e4", Cp(-30))]),
            ("d8h4", [("d8h4", Mate(-1))])]
    for uci, lines in plan:
        table[b.epd()] = lines
        b.push_uci(uci)
    return b, table


def test_review_fixture_no_book() -> None:
    game, table = fools_mate()
    reviewer = GameReviewer(fixture_analyser(table), AnalysisConfig(use_opening_book=False, classify_by="cpl"))
    rev = reviewer.review(game)
    cats = [r.category for r in rev.rows]
    assert cats == [Category.INACCURACY, Category.BEST, Category.BLUNDER, Category.BEST]
    assert [r.cpl for r in rev.rows][:2] == [50, 0]
    assert rev.white.counts[Category.BLUNDER] == 1 and rev.black.counts[Category.BEST] == 2
    assert rev.black.accuracy is not None and rev.white.accuracy is not None
    assert rev.black.accuracy > rev.white.accuracy
    ann = rev.annotations()
    assert ann[2].nag == chess.pgn.NAG_BLUNDER and "Best was e4" in ann[2].comment
    assert rev.rows[3].as_cells() == ["2...", "Qh4#", "-M1", "0-1", "0", "Best"]


def test_review_fixture_with_book() -> None:
    game, table = fools_mate()
    rev = GameReviewer(fixture_analyser(table), AnalysisConfig()).review(game)
    assert rev.rows[0].category == Category.BOOK  # 1.f3 is the Barnes Opening
    assert rev.rows[2].category == Category.BLUNDER  # mate rule beats book


def test_review_cancel() -> None:
    import threading
    game, table = fools_mate()
    ev = threading.Event()
    ev.set()
    rev = GameReviewer(fixture_analyser(table)).review(game, cancel=ev)
    assert rev.cancelled and rev.rows == []


@pytest.mark.engine
def test_review_real_engine(stockfish_path: str) -> None:
    game, _ = fools_mate()
    with engine_analyser(stockfish_path, depth=10) as analyse:
        rev = GameReviewer(analyse, AnalysisConfig(use_opening_book=False)).review(game)
    assert len(rev.rows) == 4
    assert rev.rows[2].category == Category.BLUNDER  # 2.g4?? allows mate in one
    assert rev.rows[3].best_san == "Qh4#"


# --- extra categories ------------------------------------------------------------------

def test_forced_move() -> None:
    res = MoveClassifier().classify(facts(Cp(-50), Cp(-300), legal_moves=1))
    assert res.category == Category.FORCED


def test_excellent_band() -> None:
    clf = MoveClassifier(AnalysisConfig(classify_by="cpl"))
    assert clf.classify(facts(Cp(30), Cp(15))).category == Category.EXCELLENT  # cpl 15


def test_missed_win() -> None:
    res = MoveClassifier().classify(facts(Cp(450), Cp(20)))
    assert res.category == Category.MISSED_WIN


def test_miss_after_opponent_error() -> None:
    clf = MoveClassifier(AnalysisConfig(classify_by="cpl"))
    assert clf.classify(facts(Cp(200), Cp(120), opponent_erred=True)).category == Category.MISS
    assert clf.classify(facts(Cp(200), Cp(120))).category == Category.INACCURACY


def test_every_category_has_symbol() -> None:
    from chessvision.analysis.move_classifier import DISPLAY_ORDER

    assert set(DISPLAY_ORDER) == set(Category)
    assert all(c.symbol for c in Category)



# --- Chess.com-style expected points (default) --------------------------------------------

@pytest.mark.parametrize("after_cp,cat", [
    (30, Category.BEST),         # nothing lost
    (20, Category.EXCELLENT),    # 0.009
    (0, Category.GOOD),          # 0.028
    (-40, Category.INACCURACY),  # 0.064
    (-120, Category.MISTAKE),    # 0.145
    (-300, Category.BLUNDER),    # 0.29
])
def test_expected_points_bands(after_cp: int, cat: Category) -> None:
    res = MoveClassifier().classify(facts(Cp(30), Cp(after_cp)))
    assert res.category == cat, (res.category, (res.win_before - res.win_after) / 100)


def test_great_is_the_only_good_move() -> None:
    clf = MoveClassifier()
    # best keeps equality, the next move would give away ~0.17 expected points
    assert clf.classify(facts(Cp(0), Cp(0), top=True, second_before=Cp(-160))).category == Category.GREAT
    assert clf.classify(facts(Cp(0), Cp(0), top=True, second_before=Cp(-20))).category == Category.BEST


def test_sacrifice_found_along_engine_line() -> None:
    from chessvision.analysis.material import given_up, sacrifice_along_line

    # Greek gift: Bxh7+ Kxh7 — the bishop is lost for a pawn (SEE sees it on h7 too)
    b = chess.Board("r1bq1rk1/pppn1ppp/4p3/3pP3/1b1P4/2NB1N2/PPP2PPP/R1BQK2R w KQ - 0 8")
    mv = chess.Move.from_uci("d3h7")
    assert given_up(b, mv, [chess.Move.from_uci("g8h7")]) == 2
    # Ordinary trade along the line: Nxe5 Nxe5 dxe5 is not a sacrifice
    t = chess.Board("r1bqkb1r/pppp1ppp/2n2n2/4p3/3PP3/5N2/PPP2PPP/RNBQKB1R w KQkq - 1 4")
    assert sacrifice_along_line(t, chess.Move.from_uci("f3e5"),
                                [chess.Move.from_uci("c6e5"), chess.Move.from_uci("d4e5"),
                                 chess.Move.from_uci("f6e4")]) == 0


def test_review_fixture_expected_points() -> None:
    game, table = fools_mate()
    rev = GameReviewer(fixture_analyser(table), AnalysisConfig(use_opening_book=False)).review(game)
    assert [r.category for r in rev.rows] == [Category.GOOD, Category.BEST, Category.BLUNDER, Category.BEST]



def test_knight_for_two_pawns_is_a_piece_sacrifice() -> None:
    from chessvision.analysis.material import given_up, pieces_given_up

    # Morphy, Opera Game, 10.Nxb5!: cxb5 11.Bxb5+ Nbd7 — knight for two pawns
    b = chess.Board("rn2kb1r/p3qppp/2p2n2/1p2p1B1/2B1P3/1QN5/PPP2PPP/R3K2R w KQkq - 0 10")
    line = [chess.Move.from_uci(u) for u in ("c6b5", "c4b5", "b8d7", "e1c1")]
    mv = chess.Move.from_uci("c3b5")
    assert given_up(b, mv, line) == 1
    assert pieces_given_up(b, mv, line) == 3
    assert pieces_given_up(b, mv, [chess.Move.from_uci("b8d7")]) == 3  # declined: still offered
    assert pieces_given_up(chess.Board(), chess.Move.from_uci("g1f3"), []) == 0
    res = MoveClassifier().classify(facts(Cp(460), Cp(456), top=True, material_given=1, pieces_given=3,
                                          moved_piece=chess.KNIGHT))
    assert res.category == Category.BRILLIANT
