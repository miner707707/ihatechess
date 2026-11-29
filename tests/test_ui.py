from __future__ import annotations

import os
from pathlib import Path

import chess
import chess.engine
import numpy as np
import pytest

from chessvision.engine.service import PVLine
from chessvision.ui.geometry import arrow_shape, eval_fraction, square_center

Cp, Mate = chess.engine.Cp, chess.engine.Mate


# --- pure geometry ---------------------------------------------------------------------

def test_square_center_respects_orientation() -> None:
    board = (0.0, 0.0, 800.0, 800.0)
    assert square_center(chess.A1, board, True) == (50.0, 750.0)
    assert square_center(chess.A1, board, False) == (750.0, 50.0)
    assert square_center(chess.H8, board, True) == (750.0, 50.0)


def test_arrow_points_from_origin_to_target() -> None:
    board = (10.0, 20.0, 400.0, 400.0)
    shape = arrow_shape(chess.Move.from_uci("e2e4"), board, True)
    assert shape.end == square_center(chess.E4, board, True)
    assert shape.polygon[3] == shape.end  # arrow tip
    flipped = arrow_shape(chess.Move.from_uci("e2e4"), board, False)
    assert flipped.end[1] < flipped.start[1] or flipped.end[1] > flipped.start[1]
    assert flipped.end == square_center(chess.E4, board, False)
    assert shape.end[1] < shape.start[1]       # white at bottom: e4 is above e2
    assert flipped.end[1] > flipped.start[1]   # black at bottom: e4 is below e2


def test_eval_fraction() -> None:
    assert eval_fraction(None) == 0.5
    assert eval_fraction(Cp(0)) == pytest.approx(0.5)
    assert eval_fraction(Cp(300)) > 0.7
    assert eval_fraction(Mate(2)) == 1.0 and eval_fraction(Mate(-1)) == 0.0




# --- Qt widgets (offscreen) -------------------------------------------------------------

pytest.importorskip("PyQt6")


def lines(*ucis: str) -> list[PVLine]:
    b = chess.Board()
    return [PVLine(i + 1, chess.Move.from_uci(u), b.san(chess.Move.from_uci(u)), Cp(30 - 10 * i))
            for i, u in enumerate(ucis)]


@pytest.mark.gui
def test_overlay_capture_image(qtbot) -> None:
    from chessvision.config import OverlayConfig, Region
    from chessvision.ui.overlay import OverlayWindow

    cfg = OverlayConfig(arrow_opacity=0.75)
    ov = OverlayWindow(cfg)
    qtbot.addWidget(ov)
    ov.set_region(Region(100, 100, 400, 400))
    ov.set_board_rect((0, 0, 400, 400))
    ov.set_capture_size(800, 800)  # e.g. Retina: capture is 2x the logical region
    ov.set_analysis(lines("e2e4", "d2d4", "g1f3"), Cp(30))
    img, changed = ov.capture_overlay((800, 800))
    assert img is not None and img.shape == (800, 800, 4) and changed > 0
    assert img[..., 3].max() <= int(0.85 * 255)
    # Midpoint of e2->e4 (file e, between ranks 2 and 4) in capture pixels: green arrow.
    x, y = int((4 + 0.5) * 100), int((8 - 3) * 100)
    b, g, r, a = img[y, x]
    assert a > 150 and g > 200 and r < 50
    assert ov.capture_overlay((600, 600))[0] is None  # size mismatch → no unblend
    cfg.show_arrows = False
    ov.set_config(cfg)
    assert ov.capture_overlay((800, 800))[0] is None
    # Window is click-through and frameless
    from PyQt6.QtCore import Qt
    assert ov.windowFlags() & Qt.WindowType.WindowTransparentForInput
    assert ov.windowFlags() & Qt.WindowType.FramelessWindowHint
    assert ov.geometry().width() == 400 + cfg.eval_bar_width_px


@pytest.mark.gui
def test_overlay_paints_eval_bar(qtbot) -> None:
    from chessvision.config import OverlayConfig, Region
    from chessvision.ui.overlay import OverlayWindow

    ov = OverlayWindow(OverlayConfig())
    qtbot.addWidget(ov)
    ov.set_region(Region(0, 0, 400, 400))
    ov.set_board_rect((0, 0, 400, 400))
    ov.set_analysis(lines("e2e4"), Mate(3))
    img = ov.grab_image()
    bar_px = img.pixelColor(5, 300)  # below the midline
    assert bar_px.lightness() > 200  # White is mating: bar is white


@pytest.mark.gui
def test_preview_and_review_table(qtbot) -> None:
    from chessvision.analysis.review import GameReviewer
    from chessvision.chesslogic.placement import placement_to_labels
    from chessvision.config import AnalysisConfig
    from chessvision.ui.widgets import BoardPreview, ReviewTable
    from test_analysis import fixture_analyser, fools_mate

    prev = BoardPreview()
    qtbot.addWidget(prev)
    prev.resize(240, 240)
    prev.set_position(placement_to_labels(chess.STARTING_BOARD_FEN), {chess.E2: 0.1}, True)
    assert prev._square_at(4 * 30 + 5, 6 * 30 + 5) == chess.E2
    prev.white_bottom = False
    assert prev._square_at(5, 5) == chess.H1

    game, table = fools_mate()
    review = GameReviewer(fixture_analyser(table), AnalysisConfig(use_opening_book=False)).review(game)
    t = ReviewTable()
    qtbot.addWidget(t)
    t.show_review(review)
    assert t.rowCount() == 4 and "Blunder" in t.item(2, 5).text()


@pytest.mark.gui
def test_main_window_smoke(qtbot, tmp_path: Path, stockfish_path: str) -> None:
    from chessvision.config import AppConfig, load_config, save_config
    from chessvision.ui.app import MainWindow

    cfg = AppConfig()
    cfg.engine.path = stockfish_path
    cfg.recognition.data_dir = str(tmp_path / "data")
    cfg.fair_play_acknowledged = True
    cfg_path = tmp_path / "config.json"
    save_config(cfg, cfg_path)
    win = MainWindow(load_config(cfg_path), cfg_path)
    qtbot.addWidget(win)
    assert win.engine is not None
    win.toggle_arrows()
    win.flip_board()
    assert not win.cfg.board.white_at_bottom
    saved = load_config(cfg_path)
    assert saved.board.flipped and not saved.overlay.show_arrows
    # Feed a position straight into the tracker and get engine lines back.
    ev = win.tracker.update(chess.STARTING_BOARD_FEN)
    win._on_event(ev, None)  # type: ignore[arg-type]
    qtbot.waitUntil(lambda: win.top_moves.count() == 3, timeout=20000)
    assert win.eval_label.text().startswith(("+", "-"))
    win.close()


# --- real screen capture on a virtual X display -------------------------------------------

@pytest.mark.gui
@pytest.mark.skipif(not os.environ.get("DISPLAY") or os.environ.get("QT_QPA_PLATFORM") != "xcb",
                    reason="needs an X display (run under xvfb-run with QT_QPA_PLATFORM=xcb)")
def test_capture_real_screen_and_recognise(qtbot) -> None:
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QPixmap
    from PyQt6.QtWidgets import QLabel

    from chessvision.capture.screen import PhysRect, ScreenGrabber
    from chessvision.vision.classifier import TemplateClassifier, piece_set_from_position
    from chessvision.vision.grid import detect_grid, slice_squares, warp_board
    from chessvision.vision.recognizer import Recognizer
    from chessvision.ui.widgets import bgr_to_qimage
    from synth_board import RenderSpec, random_position, render

    import time

    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance()
    grabber = ScreenGrabber()
    rect = PhysRect(30, 20, 520, 520)
    keep: list[QLabel] = []

    def pump(seconds: float) -> None:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            app.processEvents()
            time.sleep(0.02)

    def show(img: np.ndarray) -> QLabel:
        lbl = QLabel()
        lbl.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        lbl.setPixmap(QPixmap.fromImage(bgr_to_qimage(img)))
        lbl.move(50, 40)
        lbl.resize(img.shape[1], img.shape[0])
        lbl.show()
        keep.append(lbl)
        pump(1.0)  # Xvfb has no compositor; give the X server time to show the pixels
        return lbl

    start = render(chess.BaseBoard(), RenderSpec(square=56, margin=(6, 6, 6, 6)))
    first = show(start)
    shot = grabber.grab(rect)
    grid = detect_grid(shot)
    assert grid is not None
    ps = piece_set_from_position("screen", slice_squares(warp_board(shot, grid.quad), True))
    first.close()
    pump(0.3)

    b = random_position(21)
    show(render(b, RenderSpec(square=56, margin=(6, 6, 6, 6))))
    res = Recognizer(TemplateClassifier(ps)).recognize(grabber.grab(rect), True)
    for w in keep:
        w.close()
    assert res.placement == b.board_fen()


@pytest.mark.gui
def test_board_flow_in_main_window(qtbot, tmp_path: Path, stockfish_path: str) -> None:
    from chessvision.config import AppConfig, load_config, save_config
    from chessvision.ui.app import MainWindow

    cfg = AppConfig()
    cfg.engine.path = stockfish_path
    cfg.engine.depth, cfg.engine.time_limit_s = 8, 0.5
    cfg.recognition.data_dir = str(tmp_path / "data")
    cfg.fair_play_acknowledged = True
    path = tmp_path / "config.json"
    save_config(cfg, path)
    win = MainWindow(load_config(path), path)
    qtbot.addWidget(win)
    win.on_board_move(chess.Move.from_uci("e2e4"))
    win.on_board_move(chess.Move.from_uci("e7e5"))
    assert win.game.cursor == 2 and win.move_list.sans == ["e4", "e5"]
    win.go_back()
    assert win.board_view.board.turn == chess.BLACK
    win.go_forward()
    win.take_back()  # undo the shown move (...e5)
    assert [m.uci() for m in win.game.moves] == ["e2e4"]
    qtbot.waitUntil(lambda: win.top_moves.count() == 3, timeout=20000)
    win.play_best()
    assert len(win.game.moves) == 2
    win.fen_edit.setText("8/8/8/4k3/8/8/4K3/8 w - - 0 1")
    win.load_from_field()
    assert win.game.board.board_fen() == "8/8/8/4k3/8/8/4K3/8"
    win.clear_board()
    assert win.board_view.edit_mode and "king" in win.top_moves.message.lower()
    win.reset_board()
    assert win.game.board.fen() == chess.STARTING_FEN and not win.board_view.edit_mode
    win.toggle_arrows()
    assert not win.board_view.show_arrows and not win.chk_arrows.isChecked()
    win.show()
    win.resize(800, 700)
    qtbot.waitUntil(lambda: win._drawer, timeout=2000)
    win.toggle_side_panel()
    qtbot.waitUntil(lambda: win.side_panel.isVisible(), timeout=2000)
    win.close()


@pytest.mark.gui
def test_checked_box_shows_tick_when_path_has_spaces(qtbot, tmp_path: Path, monkeypatch) -> None:
    """A space or accent in the install path (e.g. a Windows user name) must not break the stylesheet:
    an unquoted url() made Qt drop the :checked rule, so ticked boxes looked empty."""
    import shutil

    from PyQt6.QtWidgets import QCheckBox, QWidget

    from chessvision.ui import style
    from chessvision.ui.theme import PALETTE, assets_dir

    assets = tmp_path / "My Folder é" / "assets"
    shutil.copytree(assets_dir() / "icons", assets / "icons")
    monkeypatch.setattr(style, "assets_dir", lambda: assets)
    host = QWidget()
    host.setStyleSheet(style.stylesheet())
    box = QCheckBox("Arrows", host)
    box.setChecked(True)
    host.resize(140, 40)
    qtbot.addWidget(host)
    host.show()
    img = box.grab().toImage()
    box_px = [img.pixelColor(x, y) for x in range(0, 20) for y in range(img.height())]  # the indicator
    assert sum(c.name().upper() == PALETTE.accent.upper() for c in box_px) > 60  # filled: it looks checked
    assert any(c.red() > 220 and c.green() > 200 and c.blue() > 150 for c in box_px)  # the cream tick
