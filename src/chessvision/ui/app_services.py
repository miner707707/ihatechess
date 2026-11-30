"""Start-up services for the window: crash reports shown as dialogs, and the optional update check."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtWidgets import QApplication, QMessageBox, QWidget

from chessvision import crash, update
from chessvision.appinfo import __version__


class _Relay(QObject):  # any thread -> GUI thread
    crashed = pyqtSignal(str)
    update_found = pyqtSignal(object)
    downloaded = pyqtSignal(object)


def start(win: QWidget, crash_folder: Path, check_updates: bool) -> _Relay:
    relay = _Relay(win)
    relay.crashed.connect(lambda msg: QMessageBox.warning(win, "Ihatechess", msg))
    crash.install(crash_folder, relay.crashed.emit)
    relay.update_found.connect(lambda info: _offer(win, relay, info))
    relay.downloaded.connect(lambda result: _install(win, result))
    if check_updates:
        threading.Thread(target=lambda: relay.update_found.emit(update.check(__version__)),
                         daemon=True, name="update-check").start()
    return relay


def _offer(win: QWidget, relay: _Relay, info: update.UpdateInfo | None) -> None:
    if info is None:
        return
    if not (sys.platform == "win32" and getattr(sys, "frozen", False)):
        QMessageBox.information(win, "Update available", f"Ihatechess {info.version} is available on the website "
                                "(Download page).")
        return
    if QMessageBox.question(win, "Update available", f"Ihatechess {info.version} is available (you have "
                            f"{__version__}). Download and install it now?") != QMessageBox.StandardButton.Yes:
        return

    def work() -> None:
        try:
            relay.downloaded.emit(update.download(info, Path(tempfile.gettempdir()) / "ihatechess-update"))
        except update.UpdateError as exc:
            relay.downloaded.emit(exc)
    threading.Thread(target=work, daemon=True, name="update-download").start()


def _install(win: QWidget, result: object) -> None:
    if isinstance(result, Exception):
        QMessageBox.warning(win, "Update", str(result))
        return
    # The installer closes this copy, replaces the program files and keeps settings, games and reports.
    subprocess.Popen([str(result), "/SILENT", "/CLOSEAPPLICATIONS"], close_fds=True)  # noqa: S603
    QApplication.quit()
