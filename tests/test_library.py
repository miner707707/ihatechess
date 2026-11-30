"""The local game library: SQLite on the user's PC, so synced games stay available offline."""

from __future__ import annotations

from pathlib import Path

import pytest

from chessvision.library.store import ArchiveState, LibraryError, StoredGame, open_library


def _game(n: int, user: str = "ihc_alpha") -> StoredGame:
    return StoredGame(id=f"chesscom:g{n}", source="chesscom", username=user, url=f"https://www.chess.com/game/live/{n}",
                      white=user, black="ihc_beta", white_elo=1200, black_elo=1180, result="1-0",
                      time_class="blitz", end_time=n, eco="C20", pgn=f"[Event \"{n}\"]\n\n1. e4 e5 1-0")


def test_upsert_is_idempotent(tmp_path: Path) -> None:
    lib = open_library(tmp_path / "lib.sqlite3")
    assert lib.upsert([_game(1), _game(2)]) == 2
    assert lib.upsert([_game(1), _game(2)]) == 0
    assert lib.count() == 2


def test_games_newest_first_and_paged(tmp_path: Path) -> None:
    lib = open_library(tmp_path / "lib.sqlite3")
    lib.upsert([_game(1), _game(2), _game(3)])
    assert [g.id for g in lib.games(limit=2)] == ["chesscom:g3", "chesscom:g2"]
    assert [g.id for g in lib.games(limit=2, offset=2)] == ["chesscom:g1"]
    lib.upsert([_game(9, user="someone_else")])
    assert lib.count("ihc_alpha") == 3


def test_survives_reopen(tmp_path: Path) -> None:
    path = tmp_path / "lib.sqlite3"
    lib = open_library(path)
    lib.upsert([_game(1)])
    lib.close()
    again = open_library(path)
    assert again.get("chesscom:g1") == _game(1)
    assert again.get("chesscom:missing") is None


def test_archive_state_roundtrip(tmp_path: Path) -> None:
    lib = open_library(tmp_path / "lib.sqlite3")
    st = ArchiveState("chesscom", "ihc_alpha", "https://api.chess.com/pub/player/ihc_alpha/games/2026/10",
                      etag='W/"abc"', fetched_at=100, complete=True)
    lib.set_archive_state(st)
    assert lib.archive_state(st.source, st.username, st.archive) == st
    assert lib.archive_state("chesscom", "ihc_alpha", "other") is None


def test_corrupt_file_raises_library_error(tmp_path: Path) -> None:
    bad = tmp_path / "lib.sqlite3"
    bad.write_bytes(b"this is not a database at all" * 100)
    with pytest.raises(LibraryError):
        open_library(bad)
