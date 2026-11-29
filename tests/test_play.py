"""Play vs bot, turn indicator and motion settings in the main window (fake engine, no Stockfish)."""

from __future__ import annotations

from pathlib import Path

import chess
import chess.engine
import pytest

pytest.importorskip("PyQt6")
pytestmark = pytest.mark.gui

from chessvision.engine.service import AnalysisUpdate, EngineStatus, PVLine  # noqa: E402


class FakeEngine:
    def __init__(self) -> None:
        self.submits: list[tuple[str, chess.engine.Limit, int]] = []
        self.options: dict[str, object] = {}
        self.status = EngineStatus.READY

    def submit(self, board: chess.Board, limit: chess.engine.Limit, multipv: int = 3) -> int:
        self.submits.append((board.fen(), limit, multipv))
        return len(self.submits)

    def cancel(self) -> None:
        pass

    def set_options(self, options: dict[str, object]) -> None:
        self.options.update(options)

    def stop(self) -> None:
        pass


@pytest.fixture
def win(qtbot, tmp_path: Path):
    from chessvision.config import AppConfig, save_config
    from chessvision.ui.app import MainWindow

    cfg = AppConfig()
    cfg.engine.path = str(tmp_path / "no-engine")  # no real Stockfish: the fake answers instead
    cfg.recognition.data_dir = str(tmp_path / "data")
    cfg.fair_play_acknowledged = True
    path = tmp_path / "config.json"
    save_config(cfg, path)
    w = MainWindow(cfg, path)
    qtbot.addWidget(w)
    w.engine = FakeEngine()
    w.show()
    return w


def _bot_submits(win) -> list[int]:
    return [i + 1 for i, (_f, lim, pv) in enumerate(win.engine.submits)
            if pv == 1 and lim.time == win.cfg.engine.bot_think_s and lim.depth is None]


def _final(win, req: int, *ucis: str, final: bool = True) -> None:
    board = win.game.board
    lines = [PVLine(i + 1, chess.Move.from_uci(u), board.san(chess.Move.from_uci(u)), chess.engine.Cp(0))
             for i, u in enumerate(ucis)]
    win._on_engine_update(AnalysisUpdate(req, board.fen(), 20, lines, final))


def test_engine_options_are_full_strength(win) -> None:
    win._apply_engine_options()
    assert win.engine.options["Skill Level"] == 20 and win.engine.options["UCI_LimitStrength"] is False


def test_bot_waits_for_animation_then_plays_the_top_line(qtbot, win) -> None:
    win.chk_bot.setChecked(True)  # the bot plays the side at the top: Black
    assert "your move" in win.turn_label.text().lower()
    win.on_board_move(chess.Move.from_uci("e2e4"))
    assert win.board_view.busy and _bot_submits(win) == []  # not while your move is still sliding
    assert not win.board_view.interactive
    qtbot.waitUntil(lambda: bool(_bot_submits(win)), timeout=2000)
    req = _bot_submits(win)[-1]
    assert "thinking" in win.turn_label.text().lower() and win._turn_pulse.state().name == "Running"
    _final(win, req, "c7c5", "e7e5", final=False)  # partial result: keep thinking
    assert len(win.game.moves) == 1
    _final(win, req, "e7e5", "c7c5")
    assert win.game.moves[-1] == chess.Move.from_uci("e7e5")  # exactly the engine's top line
    assert win.board_view.busy and win.board_view._sprites[0].ms == win.board_view.BOT_MS
    assert win.board_view.interactive and "your move" in win.turn_label.text().lower()
    assert win._turn_pulse.state().name == "Stopped"


def test_bot_off_never_moves(qtbot, win) -> None:
    win.on_board_move(chess.Move.from_uci("e2e4"))
    qtbot.waitUntil(lambda: not win.board_view.busy, timeout=2000)
    assert _bot_submits(win) == [] and win.turn_label.text() == "Black to move"


def test_flip_gives_the_bot_the_other_side(qtbot, win) -> None:
    win.chk_bot.setChecked(True)
    assert _bot_submits(win) == []  # White to move, the bot is Black
    win.flip_board()  # now White is at the top: the bot plays White and moves first
    qtbot.waitUntil(lambda: bool(_bot_submits(win)), timeout=2000)


def test_take_back_also_undoes_the_bot_reply(qtbot, win) -> None:
    win.chk_bot.setChecked(True)
    win.on_board_move(chess.Move.from_uci("e2e4"))
    qtbot.waitUntil(lambda: bool(_bot_submits(win)), timeout=2000)
    _final(win, _bot_submits(win)[-1], "e7e5")
    win.take_back()
    assert win.game.moves == [] and win.game.board.turn == chess.WHITE


def test_illegal_move_does_not_reach_the_engine(qtbot, win) -> None:
    from PyQt6.QtCore import Qt
    from PyQt6.QtTest import QTest

    qtbot.waitUntil(lambda: bool(win.engine.submits), timeout=2000)  # first analysis of the start position
    before = list(win.engine.submits)
    bv = win.board_view
    QTest.mousePress(bv, Qt.MouseButton.LeftButton, pos=bv.square_rect(chess.E2).center().toPoint())
    QTest.mouseMove(bv, bv.square_rect(chess.E5).center().toPoint())
    QTest.mouseRelease(bv, Qt.MouseButton.LeftButton, pos=bv.square_rect(chess.E5).center().toPoint())
    assert win.game.moves == [] and win.engine.submits == before


def test_page_switch_fades_in_unless_motion_is_reduced(qtbot, win) -> None:
    win.set_page(1)
    assert win.pages.currentWidget().graphicsEffect() is not None  # fading in
    qtbot.waitUntil(lambda: win.pages.currentWidget().graphicsEffect() is None, timeout=2000)
    win.cfg.ui.reduce_motion = True
    win.apply_appearance()
    assert win.board_view.reduce_motion
    win.set_page(0)
    assert win.pages.currentWidget().graphicsEffect() is None


def test_castling_box_greyed_out_when_impossible_and_clicks_keep_the_game(win) -> None:
    for u in ("e2e4", "e7e5", "e1e2", "e8e7"):
        win.on_board_move(chess.Move.from_uci(u))
    white_short = win.chk_castle[0]
    assert not white_short.isEnabled() and "starting squares" in white_short.toolTip()
    win.rb_white.click()  # already White to move: nothing changes
    assert len(win.game.moves) == 4


def test_bot_carries_on_after_edit_mode(qtbot, win) -> None:
    win.chk_bot.setChecked(True)
    win.on_board_move(chess.Move.from_uci("e2e4"))
    win.btn_edit.click()  # edit mode on while your move is still sliding
    qtbot.waitUntil(lambda: not win.board_view.busy, timeout=2000)
    assert _bot_submits(win) == [] and win.turn_label.text() == "Setting up the position"
    win.btn_edit.click()  # edit mode off: the bot is to move again
    qtbot.waitUntil(lambda: bool(_bot_submits(win)), timeout=2000)
    assert "thinking" in win.turn_label.text().lower()


def _bot_thinking(qtbot, win) -> int:
    win.chk_bot.setChecked(True)
    win.on_board_move(chess.Move.from_uci("e2e4"))
    qtbot.waitUntil(lambda: bool(_bot_submits(win)), timeout=2000)
    return _bot_submits(win)[-1]


def test_bot_answer_is_dropped_once_screen_sync_runs(qtbot, win) -> None:
    req = _bot_thinking(qtbot, win)
    win.loop = type("Loop", (), {"running": True})()  # screen sync started while the bot was thinking
    _final(win, req, "e7e5")
    win.loop = None
    assert len(win.game.moves) == 1


def test_you_cannot_move_for_the_bot(qtbot, win) -> None:
    _bot_thinking(qtbot, win)
    win.play_best()
    win.on_board_move(chess.Move.from_uci("e7e5"))  # e.g. a top-moves row clicked on the bot's turn
    assert len(win.game.moves) == 1 and "bot is to move" in win.statusBar().currentMessage().lower()


def test_bot_stops_waiting_when_the_engine_gives_up(qtbot, win) -> None:
    _bot_thinking(qtbot, win)
    win.engine.status = EngineStatus.CRASHED
    win._on_engine_status(EngineStatus.CRASHED, "engine keeps crashing")
    assert win._bot_request is None and "engine isn't running" in win.turn_label.text()


def test_opening_name_and_space_plays_best_move(qtbot, win) -> None:
    from PyQt6.QtCore import Qt

    for u in ("e2e4", "e7e5", "g1f3", "b8c6", "f1b5"):
        win.on_board_move(chess.Move.from_uci(u))
    assert win.opening_label.text() == "C60 · Ruy Lopez"
    req = len(win.engine.submits)
    _final(win, req, "a7a6", "g8f6")  # live analysis of the position: a6 is the top line
    win.setFocus()
    qtbot.keyClick(win, Qt.Key.Key_Space)
    assert win.game.moves[-1] == chess.Move.from_uci("a7a6")
    assert win.opening_label.text() == "C70 · Ruy Lopez: Morphy Defense"
