"""Updates are only offered when newer, only from our site, and only installed if the checksum matches;
crashes while running are written to a report the user can find, and shown instead of killing the app."""

from __future__ import annotations

import hashlib
import sys
import threading
from pathlib import Path

import pytest

from chessvision.update import UpdateError, check, download, parse_version

SITE = "https://miner707707.github.io/ihatechess/download/"
BLOB = b"MZ fake installer bytes"
INFO = {"version": "2.1.0", "installer": "Ihatechess-Setup.exe", "sha256": hashlib.sha256(BLOB).hexdigest()}


@pytest.mark.parametrize("text,want", [("2.0.0", (2, 0, 0)), ("10.2", (10, 2)), ("v2.0.0", None), ("2.x", None),
                                       ("", None), ("2.0.0-beta", None)])
def test_parse_version(text: str, want: tuple[int, ...] | None) -> None:
    assert parse_version(text) == want


def test_offers_only_newer_versions() -> None:
    assert check("2.0.0", lambda url: INFO).version == "2.1.0"
    assert check("2.1.0", lambda url: INFO) is None
    assert check("3.0.0", lambda url: INFO) is None
    assert check("2.0.0", lambda url: {**INFO, "version": "nonsense"}) is None


def test_offline_or_broken_answer_means_no_update() -> None:
    def offline(url: str) -> dict:
        raise OSError("no network")
    assert check("2.0.0", offline) is None
    assert check("2.0.0", lambda url: ["not", "a", "dict"]) is None  # type: ignore[arg-type,return-value]


def test_installer_url_must_be_on_our_site() -> None:
    info = check("2.0.0", lambda url: {**INFO, "installer": "https://evil.example/setup.exe"})
    assert info is None
    assert check("2.0.0", lambda url: INFO).url == SITE + "Ihatechess-Setup.exe"


def test_download_checks_the_sha256(tmp_path: Path) -> None:
    info = check("2.0.0", lambda url: INFO)
    path = download(info, tmp_path, lambda url: BLOB)
    assert path.read_bytes() == BLOB
    with pytest.raises(UpdateError):
        download(info, tmp_path, lambda url: BLOB + b"tampered")
    assert not any(p.suffix == ".exe" and p.read_bytes() != BLOB for p in tmp_path.iterdir())


def test_crash_report_is_written_and_shown(tmp_path: Path) -> None:
    from chessvision.crash import install

    shown: list[str] = []
    old = sys.excepthook, threading.excepthook
    try:
        install(tmp_path, shown.append)
        try:
            raise ValueError("boom in a slot")
        except ValueError:
            sys.excepthook(*sys.exc_info())  # type: ignore[arg-type]
        t = threading.Thread(target=lambda: 1 / 0)
        t.start()
        t.join()
    finally:
        sys.excepthook, threading.excepthook = old
    reports = sorted(tmp_path.glob("crash-*.txt"))
    assert len(reports) == 2 and "ValueError: boom in a slot" in reports[0].read_text()
    assert "ZeroDivisionError" in reports[1].read_text()
    assert len(shown) == 2 and str(reports[0]) in shown[0]


@pytest.mark.gui
def test_services_show_crash_and_skip_update_offline(qtbot, tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from PyQt6.QtWidgets import QMessageBox, QWidget

    from chessvision.ui import app_services

    shown: list[str] = []
    monkeypatch.setattr(QMessageBox, "warning", lambda parent, title, msg: shown.append(msg))
    old = sys.excepthook, threading.excepthook
    try:
        w = QWidget()
        qtbot.addWidget(w)
        app_services.start(w, tmp_path, check_updates=False)
        t = threading.Thread(target=lambda: [][1])
        t.start()
        t.join()
        qtbot.waitUntil(lambda: bool(shown), timeout=2000)  # shown on the GUI thread, app keeps running
    finally:
        sys.excepthook, threading.excepthook = old
    assert "IndexError" not in shown[0] and "saved to" in shown[0] and list(tmp_path.glob("crash-*.txt"))
