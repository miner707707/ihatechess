"""The Games (library) screen: sync in the background, list games, open one for analysis, work offline."""

from __future__ import annotations

from pathlib import Path

import pytest

from chessvision.library.store import StoredGame, open_library
from chessvision.sources.base import MonthResult, SourceError

pytestmark = pytest.mark.gui
A = "https://api.chess.com/pub/player/ihc_alpha/games/"


def _g(n: int) -> StoredGame:
    return StoredGame(f"chesscom:{n}", "chesscom", "ihc_alpha", "", "ihc_alpha", f"opp{n}", 1200, 1100, "1-0",
                      "blitz", 1790000000 + n, "C50", f'[White "ihc_alpha"]\n[Black "opp{n}"]\n\n1. e4 e5 {n} 1-0')


class FakeSource:
    name = "chesscom"

    def __init__(self, fail: SourceError | None = None) -> None:
        self.fail = fail

    def archives(self, username: str) -> list[str]:
        if self.fail:
            raise self.fail
        return [A + "2026/10"]

    def month(self, username: str, archive: str, etag: str) -> MonthResult:
        return MonthResult([_g(1), _g(2)], "e", False, 0)

    def archive_closed(self, archive: str, now: float) -> bool:
        return False


def _view(qtbot, tmp_path: Path, source: FakeSource):  # type: ignore[no-untyped-def]
    from chessvision.ui.library_view import LibraryView

    v = LibraryView(open_library(tmp_path / "l.db"), source, username="ihc_alpha")
    qtbot.addWidget(v)
    return v


def test_sync_fills_table_and_status(qtbot, tmp_path: Path) -> None:
    v = _view(qtbot, tmp_path, FakeSource())
    v.sync()
    qtbot.waitUntil(lambda: v.table.rowCount() == 2, timeout=5000)
    assert "2 new" in v.status.text()
    assert v.table.item(0, 1).text() == "opp2"  # newest first


def test_offline_status_keeps_rows(qtbot, tmp_path: Path) -> None:
    v = _view(qtbot, tmp_path, FakeSource())
    v.sync()
    qtbot.waitUntil(lambda: v.table.rowCount() == 2, timeout=5000)
    v.source = FakeSource(SourceError("offline", "Can't reach Chess.com"))
    v.sync()
    qtbot.waitUntil(lambda: "Can't reach" in v.status.text(), timeout=5000)
    assert v.table.rowCount() == 2


def test_analyse_emits_pgn(qtbot, tmp_path: Path) -> None:
    v = _view(qtbot, tmp_path, FakeSource())
    v.sync()
    qtbot.waitUntil(lambda: v.table.rowCount() == 2, timeout=5000)
    v.table.selectRow(1)
    with qtbot.waitSignal(v.open_game, timeout=2000) as sig:
        v.analyse.click()
    assert "opp1" in sig.args[0]


def test_bad_username_is_explained_without_sync(qtbot, tmp_path: Path) -> None:
    v = _view(qtbot, tmp_path, FakeSource())
    v.username.setText("bad name!")
    v.sync()
    assert "3 to 25" in v.status.text() and v.table.rowCount() == 0


def test_unofficial_notice_visible(qtbot, tmp_path: Path) -> None:
    from chessvision.sources.chesscom import UNOFFICIAL

    v = _view(qtbot, tmp_path, FakeSource())
    v.show()
    assert v.notice.text() == UNOFFICIAL and v.notice.isVisible()


class Exploding(FakeSource):
    def __init__(self, exc: Exception) -> None:
        super().__init__()
        self.exc = exc

    def month(self, username: str, archive: str, etag: str) -> MonthResult:
        raise self.exc


@pytest.mark.parametrize("exc", [RuntimeError("socket gone"), __import__("chessvision.library.store",
                                 fromlist=["LibraryError"]).LibraryError("database is locked")])
def test_unexpected_sync_error_does_not_jam_the_button(qtbot, tmp_path: Path, exc: Exception) -> None:
    v = _view(qtbot, tmp_path, Exploding(exc))
    v.sync()
    qtbot.waitUntil(lambda: v.sync_btn.isEnabled(), timeout=5000)
    assert "Sync stopped" in v.status.text() and str(exc) in v.status.text() and not v._busy


def test_paging_reaches_older_games(qtbot, tmp_path: Path) -> None:
    from chessvision.ui.library_view import LibraryView

    lib = open_library(tmp_path / "l.db")
    lib.upsert([_g(n) for n in range(1, 6)])  # 5 games, newest is opp5
    v = LibraryView(lib, FakeSource(), username="ihc_alpha", page_size=2)
    qtbot.addWidget(v)
    assert [v.table.item(r, 1).text() for r in range(v.table.rowCount())] == ["opp5", "opp4"]
    assert not v.newer.isEnabled() and "1–2 of 5" in v.page_label.text()
    v.older.click()
    v.older.click()
    assert [v.table.item(r, 1).text() for r in range(v.table.rowCount())] == ["opp1"] and not v.older.isEnabled()
    v.newer.click()
    assert [v.table.item(r, 1).text() for r in range(v.table.rowCount())] == ["opp3", "opp2"]
