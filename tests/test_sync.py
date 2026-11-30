"""Incremental sync: finished months are fetched once, the current month again; failures keep what is stored."""

from __future__ import annotations

import calendar
from pathlib import Path

from chessvision.library.store import StoredGame, open_library
from chessvision.sources.base import MonthResult, SourceError
from chessvision.sources.chesscom import ChessCom
from chessvision.sources.sync import sync_user

A = "https://api.chess.com/pub/player/ihc_alpha/games/"
NOW = calendar.timegm((2026, 10, 15, 12, 0, 0))  # mid-October 2026: September is finished, October is not


def _g(n: int) -> StoredGame:
    return StoredGame(f"chesscom:{n}", "chesscom", "ihc_alpha", "", "ihc_alpha", "b", None, None, "1-0", "blitz",
                      n, "", "1. e4 1-0")


class FakeSource:
    name = "chesscom"

    def __init__(self, months: dict[str, list[StoredGame]], fail_on: str = "", kind: str = "offline") -> None:
        self.months, self.fail_on, self.kind, self.calls = months, fail_on, kind, []
        self.archive_closed = ChessCom().archive_closed  # the real rule for Chess.com month URLs

    def archives(self, username: str) -> list[str]:
        return list(self.months)

    def month(self, username: str, archive: str, etag: str) -> MonthResult:
        self.calls.append((archive, etag))
        if archive == self.fail_on:
            raise SourceError(self.kind, "boom")  # type: ignore[arg-type]
        return MonthResult(self.months[archive], f"etag-{archive[-2:]}", False, 1)


def test_first_sync_imports_all_months(tmp_path: Path) -> None:
    lib = open_library(tmp_path / "l.db")
    src = FakeSource({A + "2026/09": [_g(1), _g(2)], A + "2026/10": [_g(3)]})
    res = sync_user(src, lib, "IHC_Alpha", now=lambda: NOW)
    assert (res.new, res.months_checked, res.skipped, res.error) == (3, 2, 2, None)
    assert lib.count("ihc_alpha") == 3


def test_second_sync_fetches_only_open_months(tmp_path: Path) -> None:
    lib = open_library(tmp_path / "l.db")
    src = FakeSource({A + "2026/09": [_g(1)], A + "2026/10": [_g(3)]})
    sync_user(src, lib, "ihc_alpha", now=lambda: NOW)
    src.calls.clear()
    res = sync_user(src, lib, "ihc_alpha", now=lambda: NOW + 3600)
    assert src.calls == [(A + "2026/10", "etag-10")]  # September skipped; October asked with its ETag
    assert res.new == 0


def test_offline_midway_keeps_stored_games(tmp_path: Path) -> None:
    lib = open_library(tmp_path / "l.db")
    src = FakeSource({A + "2026/09": [_g(1), _g(2)], A + "2026/10": [_g(3)]}, fail_on=A + "2026/10")
    res = sync_user(src, lib, "ihc_alpha", now=lambda: NOW)
    assert res.error is not None and res.error.kind == "offline"
    assert lib.count("ihc_alpha") == 2 and res.new == 2
    assert lib.archive_state("chesscom", "ihc_alpha", A + "2026/09").complete


def test_rate_limited_stops_and_reports(tmp_path: Path) -> None:
    lib = open_library(tmp_path / "l.db")
    src = FakeSource({A + "2026/08": [_g(1)], A + "2026/09": [_g(2)], A + "2026/10": [_g(3)]},
                     fail_on=A + "2026/09", kind="rate_limited")
    res = sync_user(src, lib, "ihc_alpha", now=lambda: NOW)
    assert res.error.kind == "rate_limited" and [c[0][-2:] for c in src.calls] == ["08", "09"]


def test_archive_list_failure_changes_nothing(tmp_path: Path) -> None:
    lib = open_library(tmp_path / "l.db")

    class Down(FakeSource):
        def archives(self, username: str) -> list[str]:
            raise SourceError("not_found", "no such player")

    res = sync_user(Down({}), lib, "ihc_alpha", now=lambda: NOW)
    assert res.error.kind == "not_found" and lib.count() == 0


def test_progress_reports_each_month(tmp_path: Path) -> None:
    seen: list[tuple[int, int]] = []
    src = FakeSource({A + "2026/09": [_g(1)], A + "2026/10": [_g(3)]})
    sync_user(src, open_library(tmp_path / "l.db"), "ihc_alpha", progress=lambda d, t: seen.append((d, t)), now=lambda: NOW)
    assert seen == [(1, 2), (2, 2)]


def test_archive_closed_rule() -> None:
    closed = ChessCom().archive_closed
    assert closed(A + "2026/09", NOW) and not closed(A + "2026/10", NOW)
    assert not closed(A + "2026/09", calendar.timegm((2026, 10, 1, 6, 0, 0)))  # a day of grace after month end
    assert not closed("https://example.com/whatever", NOW)
