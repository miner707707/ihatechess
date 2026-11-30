"""The Coach screen: explains the game on the board, builds a report from your games, trains on your positions."""

from __future__ import annotations

import threading
from pathlib import Path

import chess
import pytest

from chessvision.coach.insights import GameFacts
from chessvision.coach.reports import load_reports
from chessvision.library.store import StoredGame, open_library
from test_coach_insights import facts_set
from tests_support import hung_bishop

pytestmark = pytest.mark.gui


def _games(n: int) -> list[StoredGame]:
    return [StoredGame(f"chesscom:{i}", "chesscom", "ihc_alpha", "", "ihc_alpha", "b", None, None, "1-0", "blitz",
                       1790000000 + i, "C50", "1. e4 1-0") for i in range(n)]


def _view(qtbot, tmp_path: Path, batch=None):  # type: ignore[no-untyped-def]
    from chessvision.ui.coach_view import CoachView

    lib = open_library(tmp_path / "l.db")
    lib.upsert(_games(5))
    calls: list[int] = []

    def fake_batch(games: list[StoredGame], progress, cancel: threading.Event) -> list[GameFacts]:  # type: ignore[no-untyped-def]
        calls.append(len(games))
        progress(len(games), len(games))
        return facts_set()

    v = CoachView(lib, lambda: "ihc_alpha", batch or fake_batch)
    qtbot.addWidget(v)
    return v, lib, calls


def test_explains_the_game_on_the_board(qtbot, tmp_path: Path) -> None:
    v, _, _ = _view(qtbot, tmp_path)
    v.set_game(*hung_bishop())
    assert "Ba6" in v.explanation.toPlainText() and "bishop on a6" in v.explanation.toPlainText()


def test_switching_coach_changes_the_voice(qtbot, tmp_path: Path) -> None:
    v, _, _ = _view(qtbot, tmp_path)
    v.set_game(*hung_bishop())
    first = v.explanation.toPlainText()
    v.coach.setCurrentIndex(2)
    assert v.explanation.toPlainText() != first and "Ba6" in v.explanation.toPlainText()


def test_report_from_my_games_is_saved_with_training(qtbot, tmp_path: Path) -> None:
    v, lib, calls = _view(qtbot, tmp_path)
    v.games_count.setValue(3)
    v.analyse_games()
    qtbot.waitUntil(lambda: "Pieces left hanging" in v.report.toPlainText(), timeout=5000)
    assert calls == [3]
    assert len(load_reports(lib, "ihc_alpha")) == 1
    assert v.chart.points == [("2026-09", 62.5), ("2026-10", 77.3)]


def test_practise_puts_the_position_on_the_board(qtbot, tmp_path: Path) -> None:
    b = chess.Board()
    b.push_san("e4")
    from chessvision.analysis.move_classifier import Category
    from chessvision.coach.moments import Moment

    m = Moment(1, 1, chess.BLACK, "a6", "e5", Category.MISTAKE, "positional", "opening", 120, fen_before=b.fen())
    facts = [GameFacts("chesscom:1", 1790000000, chess.BLACK, "loss", "B00", "blitz", 50.0, [m])]
    v, _, _ = _view(qtbot, tmp_path, batch=lambda games, progress, cancel: facts)
    v.analyse_games()
    qtbot.waitUntil(lambda: v.training.count() == 1, timeout=5000)
    v.training.setCurrentRow(0)
    with qtbot.waitSignal(v.practise, timeout=2000) as sig:
        v.practise_btn.click()
    assert sig.args[0] == b.fen()


def test_no_games_yet_says_what_to_do(qtbot, tmp_path: Path) -> None:
    from chessvision.ui.coach_view import CoachView

    v = CoachView(open_library(tmp_path / "empty.db"), lambda: "", lambda *a: [])
    qtbot.addWidget(v)
    v.analyse_games()
    assert "Games" in v.status.text()


def test_ai_coach_button_adds_an_answer(qtbot, tmp_path: Path) -> None:
    from chessvision.ui.coach_view import CoachView

    asked: list[tuple[str, list[str]]] = []

    def ai(persona: str, facts: list[str]) -> str:
        asked.append((persona, facts))
        return "Count the defenders before you move a piece forward."

    v = CoachView(open_library(tmp_path / "l.db"), lambda: "", lambda *a: [], ai=ai)
    qtbot.addWidget(v)
    v.set_game(*hung_bishop())
    v.ask_ai.click()
    qtbot.waitUntil(lambda: "Count the defenders" in v.explanation.toPlainText(), timeout=3000)
    assert asked[0][0] == "pip" and "Ba6" in asked[0][1][0]


def test_ai_coach_needs_pro_once_sales_open(qtbot, tmp_path: Path) -> None:
    from chessvision.pro.entitlement import Entitlements
    from chessvision.ui.coach_view import CoachView

    v = CoachView(open_library(tmp_path / "l.db"), lambda: "", lambda *a: [], ai=lambda p, f: "never",
                  ent=lambda: Entitlements(None, sales_open=True))
    qtbot.addWidget(v)
    v.set_game(*hung_bishop())
    v.ask_ai.click()
    assert "Pro" in v.status.text() and "never" not in v.explanation.toPlainText()


def test_saved_reports_can_be_reopened(qtbot, tmp_path: Path) -> None:
    from chessvision.coach.reports import save_report
    from chessvision.ui.coach_view import CoachView

    lib = open_library(tmp_path / "l.db")
    save_report(lib, "ihc_alpha", "pip", "Old report text", created=1790000000)
    save_report(lib, "ihc_alpha", "wren", "Newer report text", created=1790100000)
    v = CoachView(lib, lambda: "ihc_alpha", lambda *a: [])
    qtbot.addWidget(v)
    assert v.saved.count() == 2 and "Professor Wren" in v.saved.itemText(0)  # newest first
    v.saved.setCurrentIndex(1)
    assert v.report.toPlainText() == "Old report text"


def test_practice_checks_the_players_move(qtbot, tmp_path: Path) -> None:
    b = chess.Board()
    b.push_san("e4")
    from chessvision.analysis.move_classifier import Category
    from chessvision.coach.moments import Moment

    m = Moment(1, 1, chess.BLACK, "a6", "e5", Category.MISTAKE, "positional", "opening", 120, fen_before=b.fen())
    facts = [GameFacts("chesscom:1", 1790000000, chess.BLACK, "loss", "B00", "blitz", 50.0, [m])]
    v, _, _ = _view(qtbot, tmp_path, batch=lambda games, progress, cancel: facts)
    v.analyse_games()
    qtbot.waitUntil(lambda: v.training.count() == 1, timeout=5000)
    v.training.setCurrentRow(0)
    v.practise_btn.click()
    assert v.practising is not None
    assert v.check_move("a6") is False and "e5" in v.status.text() and v.practising is None
    v.practise_btn.click()
    assert v.check_move("e5") is True and "Correct" in v.status.text()


def test_ai_button_hidden_until_an_ai_server_is_set_up(qtbot, tmp_path: Path) -> None:
    from chessvision.ui.coach_view import CoachView

    v = CoachView(open_library(tmp_path / "l.db"), lambda: "", lambda *a: [], ai=None)
    qtbot.addWidget(v)
    v.set_game(*hung_bishop())
    assert v.ask_ai.isHidden()
