"""Errors while the app runs: write a crash report, show it, keep going (instead of PyQt6 aborting the app)."""

from __future__ import annotations

import logging
import sys
import threading
import time
import traceback
from collections.abc import Callable
from pathlib import Path

from chessvision.appinfo import __version__

log = logging.getLogger(__name__)


def write_report(folder: Path, exc_type: type[BaseException], exc: BaseException, tb: object) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    path = folder / f"crash-{stamp}-{time.time_ns() % 1_000_000_000:09d}.txt"  # sorts by time
    text = "".join(traceback.format_exception(exc_type, exc, tb))  # type: ignore[arg-type]
    path.write_text(f"Ihatechess {__version__} on {sys.platform}\n\n{text}", encoding="utf-8")
    return path


def install(folder: Path, show: Callable[[str], None]) -> None:
    """Route uncaught exceptions (main and worker threads) to a report file plus ``show(message)``.

    ``show`` may be called from a worker thread: give it something thread-safe (a queued Qt signal's emit).
    """
    def handle(exc_type: type[BaseException], exc: BaseException, tb: object) -> None:
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc, tb)  # type: ignore[arg-type]
            return
        log.error("uncaught error", exc_info=(exc_type, exc, tb))  # type: ignore[arg-type]
        try:
            path = write_report(folder, exc_type, exc, tb)
        except OSError:
            path = None
        show(f"Ihatechess hit a problem: {exc}\n\nThe details were saved to:\n{path}\n\n"
             "You can keep working; if something looks wrong, restart the app." if path else
             f"Ihatechess hit a problem: {exc}")

    sys.excepthook = handle
    threading.excepthook = lambda a: handle(a.exc_type, a.exc_value, a.exc_traceback)  # type: ignore[arg-type]
