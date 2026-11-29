"""Render every screen of the app into PNGs with fixed sizes and demo state.

    QT_QPA_PLATFORM=offscreen python tools/ui_screenshots.py docs/before [--scale 1.25]

Runs headless. Uses a real Stockfish (if found) for engine lines and the
review, and the synthetic board renderer from tests/ for the overlay backdrop.
Used for the before/after comparison of the UI redesign, so it only drives
public behaviour of the windows.
"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import chess  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--scale", default="1", help="QT_SCALE_FACTOR, e.g. 1.25 or 1.5")
    args = ap.parse_args()
    os.environ["QT_SCALE_FACTOR"] = args.scale
    args.out.mkdir(parents=True, exist_ok=True)

    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QColor, QImage, QPainter
    from PyQt6.QtWidgets import QApplication

    from chessvision.analysis.review import GameReviewer, engine_analyser
    from chessvision.chesslogic.placement import placement_to_labels
    from chessvision.config import AppConfig, Region, save_config, load_config
    from chessvision.engine.discovery import find_stockfish
    from chessvision.ui import app as appmod
    from chessvision.ui.dialogs import EngineDialog, LabelTool
    from chessvision.ui.overlay import OverlayWindow
    from chessvision.ui.widgets import CornerDialog
    from chessvision.vision.grid import quad_from_rect
    from chessvision.vision.samples import SampleStore
    from synth_board import RenderSpec, render

    qapp = QApplication.instance() or QApplication([])

    def pump(t: float) -> None:
        end = time.monotonic() + t
        while time.monotonic() < end:
            qapp.processEvents()
            time.sleep(0.02)

    def save(widget, name: str) -> None:  # type: ignore[no-untyped-def]
        widget.grab().save(str(args.out / f"{name}.png"))
        print("wrote", args.out / f"{name}.png")

    tmp = Path(tempfile.mkdtemp(prefix="cv-shots-"))
    sf = find_stockfish("")
    cfg = AppConfig()
    cfg.engine.path = str(sf) if sf else ""
    cfg.engine.depth, cfg.engine.time_limit_s = 14, 1.0
    cfg.recognition.data_dir = str(tmp / "data")
    cfg.fair_play_acknowledged = True
    cfg.capture.region = Region(100, 100, 480, 480)
    cfg_path = tmp / "config.json"
    save_config(cfg, cfg_path)

    # Demo game: a Ruy Lopez with an inaccuracy, a mistake and a blunder.
    game = chess.Board()
    for san in ["e4", "e5", "Nf3", "Nc6", "Bb5", "a6", "Ba4", "Nf6", "O-O", "Be7", "Re1", "b5",
                "Bb3", "d6", "c3", "O-O", "h3", "Na5", "Bc2", "c5", "d4", "Qc7", "Nbd2", "Bd7",
                "Nf1", "Rfe8", "Ng3", "g6", "Bh6", "Bf8", "Qd2", "Bxh6", "Qxh6", "Nh5"]:
        game.push_san(san)

    win = appmod.MainWindow(load_config(cfg_path), cfg_path)
    win.resize(1280, 800)
    win.show()
    win.tracker.reset(game.copy())
    labels = placement_to_labels(game.board_fen())
    conf = {sq: 0.95 for sq in chess.SQUARES}
    conf[chess.H5] = 0.4  # one low-confidence square, to show the warning state
    win.preview.set_position(labels, conf, True)
    win.refresh()
    win.analyse_current()
    pump(4.0)
    save(win, "01_main_live")

    if sf:
        with engine_analyser(str(sf), depth=10) as analyse:
            review = GameReviewer(analyse, cfg.analysis).review(game)
        win._on_review_done(review)
    tabs = None  # ponytail: pre-redesign tool; the window has no tabs now
    if tabs is not None:
        tabs.setCurrentIndex(1)
    pump(0.3)
    save(win, "02_main_review")
    if tabs is not None:
        tabs.setCurrentIndex(0)

    win.resize(720, 800)  # narrow window
    pump(0.3)
    save(win, "03_main_narrow")
    win.resize(1280, 800)

    dlg = EngineDialog(cfg.engine, win.engine_info, win)
    dlg.show()
    pump(0.2)
    save(dlg, "04_engine_settings")
    dlg.close()

    board_img = render(game, RenderSpec(square=60, theme="blue"))
    cd = CornerDialog(board_img, quad_from_rect(4, 6, 470, 468), win)
    cd.show()
    pump(0.2)
    save(cd, "05_adjust_corners")
    cd.close()

    store = SampleStore(tmp / "data" / "samples")
    from chessvision.vision.grid import slice_squares, warp_board
    for sq, crop in list(slice_squares(warp_board(board_img, quad_from_rect(0, 0, 480, 480)), True).items())[:24]:
        store.save(labels[sq], crop)
    lt = LabelTool(store)
    lt.resize(820, 520)
    lt.show()
    pump(0.2)
    save(lt, "06_label_tool")
    lt.close()

    # Overlay composited over a rendered board (what the user sees on the site).
    ov = OverlayWindow(cfg.overlay)
    ov.set_region(Region(0, 0, 480, 480))
    ov.set_board_rect((0, 0, 480, 480))
    ov.set_orientation(True)
    lines = win.overlay.lines or []
    ov.set_analysis(lines, lines[0].score if lines else None)
    ov.resize(ov.geometry().size())
    over = ov.grab_image()
    canvas = QImage(over.width(), over.height(), QImage.Format.Format_ARGB32)
    canvas.fill(QColor(48, 46, 43))
    p = QPainter(canvas)
    rgb = board_img[:, :, ::-1].copy()
    board_q = QImage(rgb.data, 480, 480, 3 * 480, QImage.Format.Format_RGB888)
    x_off = cfg.overlay.eval_bar_width_px if cfg.overlay.eval_bar_side == "left" else 0
    p.drawImage(x_off, 0, board_q)
    p.drawImage(0, 0, over)
    p.end()
    canvas.save(str(args.out / "07_overlay.png"))
    print("wrote", args.out / "07_overlay.png")

    win.close()
    pump(0.3)
    del Qt


if __name__ == "__main__":
    main()
