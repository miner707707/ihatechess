"""The local game library: games from online sources, kept in SQLite on the user's PC (works offline)."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from dataclasses import astuple, dataclass, fields
from pathlib import Path

SCHEMA_VERSION = 2  # 2: coach facts and reports


class LibraryError(Exception):
    """The library file cannot be opened or used (locked, corrupt, not a database)."""


@dataclass(frozen=True)
class StoredGame:
    id: str  # "<source>:<source id>", e.g. "chesscom:3f2a…"
    source: str
    username: str  # whose history this game belongs to
    url: str
    white: str
    black: str
    white_elo: int | None
    black_elo: int | None
    result: str  # "1-0", "0-1", "1/2-1/2"
    time_class: str  # bullet, blitz, rapid, daily
    end_time: int  # unix seconds
    eco: str
    pgn: str


@dataclass(frozen=True)
class ArchiveState:
    source: str
    username: str
    archive: str  # the source's id for one batch of games (Chess.com: a monthly archive URL)
    etag: str
    fetched_at: int
    complete: bool  # True once the batch can no longer change (a finished month)


_COLS = [f.name for f in fields(StoredGame)]


class Library:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._db = conn

    def close(self) -> None:
        self._db.close()

    def _run(self, sql: str, args: tuple = ()) -> sqlite3.Cursor:
        try:
            return self._db.execute(sql, args)
        except sqlite3.DatabaseError as exc:
            raise LibraryError(str(exc)) from exc

    def upsert(self, games: Iterable[StoredGame]) -> int:
        """Store games; ones already stored (same id) are left as they are. Returns how many were new."""
        before = self._db.total_changes
        try:
            with self._db:
                self._db.executemany(f"INSERT OR IGNORE INTO games VALUES ({','.join('?' * len(_COLS))})",
                                     [astuple(g) for g in games])
        except sqlite3.DatabaseError as exc:
            raise LibraryError(str(exc)) from exc
        return self._db.total_changes - before

    def games(self, username: str | None = None, limit: int = 200, offset: int = 0) -> list[StoredGame]:
        where, args = ("WHERE username = ?", (username,)) if username else ("", ())
        rows = self._run(f"SELECT * FROM games {where} ORDER BY end_time DESC, id LIMIT ? OFFSET ?",
                         (*args, limit, offset))
        return [StoredGame(*r) for r in rows]

    def count(self, username: str | None = None) -> int:
        where, args = ("WHERE username = ?", (username,)) if username else ("", ())
        return self._run(f"SELECT COUNT(*) FROM games {where}", args).fetchone()[0]

    def get(self, game_id: str) -> StoredGame | None:
        row = self._run("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
        return StoredGame(*row) if row else None

    def archive_state(self, source: str, username: str, archive: str) -> ArchiveState | None:
        row = self._run("SELECT * FROM archives WHERE source = ? AND username = ? AND archive = ?",
                        (source, username, archive)).fetchone()
        return ArchiveState(*row[:5], bool(row[5])) if row else None

    def set_archive_state(self, st: ArchiveState) -> None:
        with self._db:
            self._run("INSERT OR REPLACE INTO archives VALUES (?, ?, ?, ?, ?, ?)",
                      (st.source, st.username, st.archive, st.etag, st.fetched_at, int(st.complete)))

    def save_facts(self, game_id: str, data: str) -> None:
        with self._db:
            self._run("INSERT OR REPLACE INTO facts VALUES (?, ?)", (game_id, data))

    def load_facts(self, game_ids: list[str]) -> dict[str, str]:
        out: dict[str, str] = {}
        for i in range(0, len(game_ids), 500):  # SQLite caps the number of ? in one statement
            chunk = game_ids[i:i + 500]
            out.update(self._run(f"SELECT game_id, data FROM facts WHERE game_id IN ({','.join('?' * len(chunk))})",
                                 tuple(chunk)).fetchall())
        return out

    def save_report(self, username: str, persona: str, text: str, created: int) -> None:
        with self._db:
            self._run("INSERT INTO reports VALUES (?, ?, ?, ?)", (username, persona, created, text))

    def reports(self, username: str) -> list[tuple[int, str, str]]:
        """(created, persona, text), newest first."""
        rows = self._run("SELECT created, persona, text FROM reports WHERE username = ? ORDER BY created DESC",
                         (username,))
        return [tuple(r) for r in rows]  # type: ignore[misc]


def open_library(path: Path) -> Library:
    """Open (or create) the library at ``path``. Raises LibraryError if the file is unusable."""
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        conn = sqlite3.connect(path, check_same_thread=False)
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if version < SCHEMA_VERSION:
            with conn:  # every statement is idempotent, so any older library is brought up to date
                conn.execute(f"CREATE TABLE IF NOT EXISTS games ({', '.join(_COLS)}, PRIMARY KEY (id))")
                conn.execute("CREATE INDEX IF NOT EXISTS games_by_user ON games (username, end_time)")
                conn.execute("CREATE TABLE IF NOT EXISTS archives (source, username, archive, etag, fetched_at,"
                             " complete, PRIMARY KEY (source, username, archive))")
                conn.execute("CREATE TABLE IF NOT EXISTS facts (game_id PRIMARY KEY, data)")
                conn.execute("CREATE TABLE IF NOT EXISTS reports (username, persona, created, text)")
                conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
    except sqlite3.DatabaseError as exc:
        raise LibraryError(f"{path}: {exc}") from exc
    return Library(conn)
