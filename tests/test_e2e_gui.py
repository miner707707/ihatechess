"""Full GUI scenario on a real (virtual) X display with a compositor.

Opt-in because it takes ~30 s and needs Xvfb + xcompmgr:

    RUN_E2E=1 QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1280x900x24 +extension Composite" \
        bash -c 'xcompmgr -n >/dev/null 2>&1 & pytest tests/test_e2e_gui.py; kill %1'
"""

from __future__ import annotations

import os
import time
from pathlib import Path

import chess
import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_E2E") != "1" or os.environ.get("QT_QPA_PLATFORM") != "xcb",
    reason="opt-in: RUN_E2E=1 under xvfb-run with QT_QPA_PLATFORM=xcb and a compositor")


def test_live_tracking_through_overlay(tmp_path: Path, stockfish_path: str) -> None:
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QPixmap
    from PyQt6.QtWidgets import QApplication, QLabel, QMessageBox

    from chessvision.config import AppConfig, Region, load_config, save_config
    from chessvision.ui.app import MainWindow
    from chessvision.ui.widgets import bgr_to_qimage
    from synth_board import RenderSpec, render

    app = QApplication.instance() or QApplication([])

    def pump(t: float) -> None:
        end = time.monotonic() + t
        while time.monotonic() < end:
            app.processEvents()
            time.sleep(0.02)

    board_win = QLabel()
    board_win.setWindowFlags(Qt.WindowType.FramelessWindowHint)
    board_win.move(770, 100)

    def show_board(b: chess.Board) -> None:
        img = render(b, RenderSpec(square=60, margin=(8, 8, 8, 8)))
        board_win.setPixmap(QPixmap.fromImage(bgr_to_qimage(img)))
        board_win.resize(img.shape[1], img.shape[0])
        board_win.show()

    show_board(chess.Board())
    pump(1.0)
    cfg = AppConfig()
    cfg.engine.path, cfg.engine.depth, cfg.engine.time_limit_s = stockfish_path, 12, 0.5
    cfg.recognition.data_dir = str(tmp_path / "data")
    cfg.fair_play_acknowledged = True
    cfg.capture.region = Region(770, 100, 496, 496)
    cfg.capture.interval_s = 0.25
    cfg_path = tmp_path / "config.json"
    save_config(cfg, cfg_path)
    win = MainWindow(load_config(cfg_path), cfg_path)
    win.move(0, 0)
    win.show()
    pump(0.3)
    # keep the panel beside the board, not over it: the first resize switches to the
    # drawer layout, which lets the window get narrower on the second one
    for _ in range(2):
        win.resize(300, 600)
        pump(0.3)
    assert win.frameGeometry().right() < 770, win.frameGeometry()
    orig = QMessageBox.question
    QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)  # type: ignore[assignment]
    try:
        win.capture_piece_set()
    finally:
        QMessageBox.question = orig  # type: ignore[assignment]
    assert win.recognizer.ready
    win.toggle_sync()
    pump(3.0)
    game = chess.Board()
    for san in ["e4", "e5", "Nf3", "Nc6", "Bb5", "a6", "Bxc6", "dxc6", "O-O"]:
        game.push_san(san)
        show_board(game)
        pump(2.0)
    assert win.tracker.board is not None
    assert win.tracker.board.move_stack == game.move_stack
    assert win.top_moves.count() == 3
    win.close()
    board_win.close()
