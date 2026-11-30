"""Start-up sequence: show the animated splash first, load heavy modules behind it.

Only Qt, the theme and the loading widgets are imported before the splash
appears; OpenCV, NumPy, python-chess and the main window are imported on a
background thread while the splash keeps animating.
"""

from __future__ import annotations

import importlib
import logging
import sys
import threading
import time
from pathlib import Path

from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

from chessvision.appinfo import APP_NAME
from chessvision.config import default_config_path, load_config
from chessvision.gallery import gallery_dir_for, load_banner, load_pictures
from chessvision.log import setup_logging
from chessvision.ui.loading import SplashScreen, pump_until
from chessvision.ui.theme import brand_file, load_fonts

log = logging.getLogger(__name__)

HEAVY_MODULES = ("numpy", "cv2", "chess.engine", "chessvision.ui.app")


def _import_in_background(errors: list[BaseException]) -> threading.Thread:
    def work() -> None:
        try:
            for name in HEAVY_MODULES:
                importlib.import_module(name)
        except BaseException as exc:  # noqa: BLE001 - reported on the GUI thread
            errors.append(exc)

    th = threading.Thread(target=work, name="startup-imports", daemon=True)
    th.start()
    return th


def run(debug: bool = False, cfg_path: Path | None = None, splash: bool = True) -> int:
    cfg_path = cfg_path or default_config_path()
    cfg = load_config(cfg_path)
    if debug:
        cfg.debug = True
    setup_logging(cfg.debug, cfg_path.parent / "chessvision.log")
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    icon = brand_file("app_icon.png")
    if icon.exists():
        app.setWindowIcon(QIcon(str(icon)))
    load_fonts()
    from chessvision.ui.style import stylesheet

    app.setStyleSheet(stylesheet())

    started = time.monotonic()
    screen: SplashScreen | None = None
    if splash and cfg.ui.show_splash:
        folder = gallery_dir_for(cfg.ui.gallery_dir)
        pics = load_pictures(folder)
        screen = SplashScreen(pics, load_banner(folder, pics))
        screen.center_on_screen()
        screen.set_status("Setting up the board…", None)
        screen.show()
        app.processEvents()

    errors: list[BaseException] = []
    loader = _import_in_background(errors)
    if screen is not None:
        pump_until(app, lambda: not loader.is_alive(), timeout=300)
        screen.set_status("Waking up Stockfish…", 0.6)
        app.processEvents()
    loader.join()
    if errors:
        raise errors[0]

    from chessvision.ui.app import MainWindow
    from chessvision.ui.dialogs import show_fair_play

    win = MainWindow(cfg, cfg_path)

    if screen is not None:
        screen.set_status("Ready! Click to continue", 1.0)
        skip = {"now": False}
        screen.clicked.connect(lambda: skip.update(now=True))
        pump_until(app, lambda: skip["now"] or time.monotonic() - started >= cfg.ui.splash_min_seconds,
                   timeout=cfg.ui.splash_min_seconds + 1)
        done = {"v": False}
        screen.fade_out(lambda: done.update(v=True))
        pump_until(app, lambda: done["v"], timeout=3)

    win.show()
    from chessvision.config import default_data_dir
    from chessvision.ui import app_services

    win._services = app_services.start(win, default_data_dir() / "crash-reports", cfg.ui.check_updates)
    if not cfg.fair_play_acknowledged and show_fair_play(win):
        cfg.fair_play_acknowledged = True
        win.save()
    win.offer_stockfish_help()
    return app.exec()
