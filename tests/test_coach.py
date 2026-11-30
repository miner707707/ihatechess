"""The coach: finds the moments that matter in a reviewed game and says why, in a coach's own voice."""

from __future__ import annotations

import re

import chess
import chess.engine
from chess.engine import Cp, Mate

from chessvision.analysis.review import GameReview, GameReviewer
from chessvision.config import AnalysisConfig
from chessvision.engine.service import PVLine


def review_of(plan: list[tuple[str, list[tuple[str, chess.engine.Score]]]], final: list[tuple[str, chess.engine.Score]]
              ) -> tuple[chess.Board, GameReview]:
    """Play `plan` (move, engine lines before it; scores White POV) and review it with fixed engine answers."""
    b, table = chess.Board(), {}
    for uci, lines in plan:
        table[b.epd()] = lines
        b.push_uci(uci)
    table[b.epd()] = final

    def analyse(board: chess.Board) -> list[PVLine]:
        out = []
        for rank, (u, s) in enumerate(table[board.epd()], 1):
            mv = chess.Move.from_uci(u)
            out.append(PVLine(rank, mv, board.san(mv), s, [mv], 10))
        return out
    return b, GameReviewer(analyse, AnalysisConfig(use_opening_book=False, classify_by="cpl")).review(b)


def hung_bishop() -> tuple[chess.Board, GameReview]:  # 1.e4 e5 2.Ba6?? bxa6
    return review_of([("e2e4", [("e2e4", Cp(30))]), ("e7e5", [("e7e5", Cp(30))]),
                      ("f1a6", [("g1f3", Cp(30))]), ("b7a6", [("b7a6", Cp(-300))])], [("g1f3", Cp(-300))])


def fools_mate_missed() -> tuple[chess.Board, GameReview]:  # 1.f3 e5 2.g4?? a6?! (Qh4# was there)
    return review_of([("f2f3", [("e2e4", Cp(30))]), ("e7e5", [("e7e5", Cp(-20))]),
                      ("g2g4", [("e2e4", Cp(-30))]), ("a7a6", [("d8h4", Mate(-1))])], [("e2e4", Cp(-30))])


def test_hung_piece_is_named_with_its_square() -> None:
    from chessvision.coach.moments import find_moments

    board, review = hung_bishop()
    [m] = find_moments(board, review.rows)
    assert (m.san, m.best_san, m.kind, m.piece, m.square, m.mover) == ("Ba6", "Nf3", "hung_piece", "bishop", "a6", chess.WHITE)
    assert m.phase == "opening" and m.cp_loss >= 300


def test_allowed_and_missed_mate() -> None:
    from chessvision.coach.moments import find_moments

    board, review = fools_mate_missed()
    kinds = {(m.san, m.kind) for m in find_moments(board, review.rows)}
    assert ("g4", "allowed_mate") in kinds and ("a6", "missed_mate") in kinds


def test_good_moves_are_not_moments() -> None:
    from chessvision.coach.moments import find_moments

    board, review = hung_bishop()
    assert all(m.san == "Ba6" for m in find_moments(board, review.rows))
    assert find_moments(board, review.rows, only=chess.BLACK) == []


REAL_PLAYERS = ["levy", "rozman", "gotham", "magnus", "carlsen", "hikaru", "nakamura", "naroditsky", "danya",
                "cramling", "polgar", "polgár", "kasparov", "capablanca", "fischer", "ding", "liren", "firouzja",
                "alireza", "caruana", "fabiano"]


def test_twelve_original_coaches_six_polished() -> None:
    from chessvision.coach.personas import PERSONAS

    assert len(PERSONAS) == 12 and sum(p.polished for p in PERSONAS) == 6
    assert len({p.id for p in PERSONAS}) == len({p.name for p in PERSONAS}) == len({p.colour for p in PERSONAS}) == 12
    text = " ".join(f"{p.name} {p.focus_text} {' '.join(p.openers)} {' '.join(p.tips.values())}" for p in PERSONAS).lower()
    assert not [n for n in REAL_PLAYERS if re.search(rf"\b{n}\b", text)]


def test_explanation_names_the_move_the_better_move_and_the_reason() -> None:
    from chessvision.coach.moments import find_moments
    from chessvision.coach.narrator import explain
    from chessvision.coach.personas import PERSONAS

    board, review = hung_bishop()
    [m] = find_moments(board, review.rows)
    for p in PERSONAS:
        text = explain(m, p)
        assert "Ba6" in text and "Nf3" in text and "bishop" in text and "a6" in text, p.name


def test_coaches_sound_different_but_stay_consistent() -> None:
    from chessvision.coach.moments import find_moments
    from chessvision.coach.narrator import explain
    from chessvision.coach.personas import PERSONAS

    board, review = hung_bishop()
    [m] = find_moments(board, review.rows)
    polished = [p for p in PERSONAS if p.polished]
    assert len({explain(m, p) for p in polished}) == len(polished)
    assert all(explain(m, p) == explain(m, p) for p in polished)


def test_each_coach_puts_its_own_focus_first() -> None:
    from chessvision.coach.moments import find_moments
    from chessvision.coach.narrator import prioritise
    from chessvision.coach.personas import by_id

    board, review = fools_mate_missed()
    moments = find_moments(board, review.rows)
    assert prioritise(moments, by_id("ida-storm"))[0].kind == "missed_mate"  # the attacker: you had a mate
    assert prioritise(moments, by_id("pip"))[0].kind == "allowed_mate"  # the beginners' coach: safety first
