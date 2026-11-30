"""What every online game source provides (Chess.com now; Lichess can be added as another GameSource)."""

from __future__ import annotations

import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, Protocol

from chessvision.library.store import StoredGame

ErrorKind = Literal["invalid_name", "not_found", "rate_limited", "offline", "server", "bad_data"]

# (url, request headers) -> (status, response headers, body). Injected so tests never touch the network.
Fetch = Callable[[str, dict[str, str]], tuple[int, dict[str, str], bytes]]


class SourceError(Exception):
    def __init__(self, kind: ErrorKind, message: str) -> None:
        super().__init__(message)
        self.kind = kind


@dataclass(frozen=True)
class MonthResult:
    games: list[StoredGame]
    etag: str
    not_modified: bool
    skipped: int  # games left out: other variants, or no PGN


class GameSource(Protocol):
    name: str

    def archives(self, username: str) -> list[str]: ...

    def month(self, username: str, archive: str, etag: str) -> MonthResult: ...

    def archive_closed(self, archive: str, now: float) -> bool:
        """True when no more games can appear in this archive, so it never needs fetching again."""
        ...


def urllib_fetch(timeout: float) -> Fetch:
    def fetch(url: str, headers: dict[str, str]) -> tuple[int, dict[str, str], bytes]:
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, dict(r.headers), r.read()
        except urllib.error.HTTPError as e:  # 304, 404, 429, 5xx: a real answer, not a network failure
            return e.code, dict(e.headers or {}), e.read() or b""
    return fetch
