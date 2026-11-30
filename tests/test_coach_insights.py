"""Long-term coaching: recurring weaknesses, openings, progress, training and saved reports (all offline)."""

from __future__ import annotations

from pathlib import Path

import chess

from chessvision.analysis.move_classifier import Category
from chessvision.coach.insights import GameFacts, profile
from chessvision.coach.moments import Moment
from chessvision.library.store import StoredGame, open_library

START = chess.Board().fen()
OCT, NOV = 1790000000, 1792700000  # 2026-09-21, 2026-10-22 (UTC)


def _m(kind: str, phase: str, cp: int, ply: int = 30, fen: str = START, best: str = "e4") -> Moment:
    return Moment(ply, ply // 2 + 1, chess.WHITE, "a3", best, Category.BLUNDER, kind, phase, cp, fen_before=fen)


def _f(n: int, result: str, eco: str, acc: float, t: int, moments: list[Moment], colour: chess.Color = chess.WHITE
       ) -> GameFacts:
    return GameFacts(f"chesscom:{n}", t, colour, result, eco, "blitz", acc, moments)


def facts_set() -> list[GameFacts]:
    return [
        _f(1, "loss", "C50", 61.0, OCT, [_m("hung_piece", "middlegame", 400), _m("positional", "opening", 90, ply=8)]),
        _f(2, "loss", "C50", 64.0, OCT, [_m("hung_piece", "middlegame", 350)]),
        _f(3, "win", "B01", 80.0, NOV, [_m("hung_piece", "endgame", 300)]),
        _f(4, "loss", "C50", 70.0, NOV, [_m("missed_mate", "middlegame", 900)]),
        _f(5, "draw", "B01", 82.0, NOV, [], colour=chess.BLACK),
    ]


def test_profile_finds_recurring_weaknesses_first() -> None:
    p = profile(facts_set())
    assert p.games == 5
    assert p.weaknesses[0] == ("hung_piece", 3)
    assert p.by_phase["middlegame"] == 3


def test_opening_report_spots_the_losing_opening() -> None:
    p = profile(facts_set())
    worst = p.openings[0]
    assert (worst.eco, worst.colour, worst.games, worst.score) == ("C50", "White", 3, 0.0)
    b01 = next(o for o in p.openings if o.eco == "B01" and o.colour == "White")
    assert b01.score == 100.0


def test_accuracy_trend_by_month() -> None:
    assert profile(facts_set()).trend == [("2026-09", 62.5), ("2026-10", 77.3)]


def test_training_uses_the_players_own_positions() -> None:
    from chessvision.coach.training import plan

    b = chess.Board()
    b.push_san("e4"); b.push_san("e5")
    good = _m("missed_material", "opening", 300, fen=b.fen(), best="Nf3")
    broken = _m("hung_piece", "middlegame", 500, fen=b.fen(), best="Qxh7")  # not legal there: left out
    ex = plan([_f(9, "loss", "C20", 50.0, OCT, [good, broken])])
    assert [(e.fen, e.solution, e.game_id) for e in ex] == [(b.fen(), "Nf3", "chesscom:9")]
    assert "White to move" in ex[0].prompt


def test_report_is_saved_and_survives_reopen(tmp_path: Path) -> None:
    from chessvision.coach.personas import by_id
    from chessvision.coach.reports import build_report, load_reports, save_report

    text = build_report("ihc_alpha", profile(facts_set()), by_id("pip"), [])
    assert "pieces left hanging (3x)" in text.lower() and "C50 as White" in text and "Pip" in text
    lib = open_library(tmp_path / "l.db")
    save_report(lib, "ihc_alpha", "pip", text, created=123)
    lib.close()
    [(created, persona, saved)] = load_reports(open_library(tmp_path / "l.db"), "ihc_alpha")
    assert (created, persona, saved) == (123, "pip", text)


def test_analysed_game_facts_are_cached(tmp_path: Path) -> None:
    from chessvision.coach.reports import load_facts, save_facts

    lib = open_library(tmp_path / "l.db")
    f = facts_set()[0]
    save_facts(lib, f)
    assert load_facts(lib, [f.game_id, "chesscom:none"]) == {f.game_id: f}


def test_facts_from_a_stored_game_use_the_players_side() -> None:
    from chessvision.coach.batch import facts_for
    from tests_support import hung_bishop_review

    board, review = hung_bishop_review()
    g = StoredGame("chesscom:x", "chesscom", "ihc_beta", "", "ihc_alpha", "IHC_Beta", None, None, "0-1", "blitz", OCT,
                   "C20", "")
    f = facts_for(g, board, review)
    assert (f.colour, f.result, f.moments) == (chess.BLACK, "win", [])  # Black didn't blunder: White did


def test_old_library_is_upgraded(tmp_path: Path) -> None:
    import sqlite3

    path = tmp_path / "v1.db"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE games (id, source, username, url, white, black, white_elo, black_elo, result, "
                "time_class, end_time, eco, pgn, PRIMARY KEY (id))")
    con.execute("CREATE TABLE archives (source, username, archive, etag, fetched_at, complete, "
                "PRIMARY KEY (source, username, archive))")
    con.execute("PRAGMA user_version = 1")
    con.commit()
    con.close()
    from chessvision.coach.reports import load_reports

    assert load_reports(open_library(path), "x") == []


def test_real_engine_finds_the_hung_bishop(tmp_path: Path, stockfish_path: str) -> None:
    import pytest

    from chessvision.analysis.review import engine_analyser
    from chessvision.coach.batch import analyse_games

    pytest.importorskip("chess.engine")
    lib = open_library(tmp_path / "l.db")
    g = StoredGame("chesscom:hb", "chesscom", "ihc_alpha", "", "ihc_alpha", "ihc_beta", None, None, "0-1", "blitz", OCT,
                   "C20", "1. e4 e5 2. Ba6 bxa6 0-1")
    with engine_analyser(stockfish_path, depth=10) as analyse:
        [f] = analyse_games(lib, [g], analyse)
    assert any(m.san == "Ba6" and m.kind == "hung_piece" for m in f.moments)
    assert analyse_games(lib, [g], lambda b: []) == [f]  # cached: no engine needed the second time
