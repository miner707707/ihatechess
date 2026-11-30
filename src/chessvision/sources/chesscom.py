"""Chess.com's public, read-only Published-Data API (unofficial use; no login, finished games only)."""

from __future__ import annotations

import calendar
import http.client
import json
import re
import urllib.error

from chessvision.appinfo import __version__
from chessvision.library.store import StoredGame
from chessvision.sources.base import Fetch, MonthResult, SourceError, urllib_fetch

API = "https://api.chess.com/pub/player/"
USER_AGENT = f"Ihatechess/{__version__} (+https://github.com/miner707707/ihatechess)"
UNOFFICIAL = "Unofficial: not affiliated with or endorsed by Chess.com."
_NAME = re.compile(r"^[A-Za-z0-9_-]{3,25}$")
_MONTH = re.compile(r"/games/(\d{4})/(\d{2})$")
GRACE_S = 86400  # a game ending at midnight can land in the archive a little late
_HEADER = re.compile(r'^\[(\w+) "([^"]*)"\]$', re.M)


def valid_username(name: str) -> bool:
    return bool(_NAME.match(name))


def parse_game(item: dict, username: str) -> StoredGame | None:
    """One archive entry -> StoredGame, or None for variants (Chess960, bughouse...) and entries without a PGN."""
    pgn = item.get("pgn") or ""
    if item.get("rules") != "chess" or not pgn:
        return None
    tags = dict(_HEADER.findall(pgn))
    white, black = item.get("white") or {}, item.get("black") or {}
    return StoredGame(
        id=f"chesscom:{item.get('uuid') or item.get('url')}", source="chesscom", username=username.lower(),
        url=item.get("url", ""), white=white.get("username", tags.get("White", "")),
        black=black.get("username", tags.get("Black", "")), white_elo=white.get("rating"),
        black_elo=black.get("rating"), result=tags.get("Result", "*"), time_class=item.get("time_class", ""),
        end_time=int(item.get("end_time") or 0), eco=tags.get("ECO", ""), pgn=pgn)


class ChessCom:
    name = "chesscom"

    def __init__(self, fetch: Fetch | None = None, timeout: float = 20.0) -> None:
        self._fetch = fetch or urllib_fetch(timeout)

    def _get(self, url: str, etag: str = "") -> tuple[int, dict[str, str], bytes]:
        headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
        if etag:
            headers["If-None-Match"] = etag
        try:
            status, resp_headers, body = self._fetch(url, headers)
        except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException, ValueError) as exc:
            raise SourceError("offline", f"Can't reach Chess.com ({exc}). Your saved games are still here.") from exc
        if status in (404, 410):
            raise SourceError("not_found", "Chess.com has no player with that username.")
        if status == 429:
            raise SourceError("rate_limited", "Chess.com asked us to slow down. Try again in a minute.")
        if status >= 500 or status not in (200, 304):
            raise SourceError("server", f"Chess.com answered with an error (HTTP {status}). Try again later.")
        return status, {k.lower(): v for k, v in resp_headers.items()}, body

    @staticmethod
    def _json(body: bytes) -> dict:
        try:
            data = json.loads(body)
        except ValueError as exc:
            raise SourceError("bad_data", "Chess.com sent something that isn't game data.") from exc
        if not isinstance(data, dict):
            raise SourceError("bad_data", "Chess.com sent something that isn't game data.")
        return data

    def _check(self, username: str) -> str:
        if not valid_username(username):
            raise SourceError("invalid_name", "A Chess.com username has 3 to 25 letters, digits, _ or -.")
        return username.lower()

    def archive_closed(self, archive: str, now: float) -> bool:
        m = _MONTH.search(archive)
        if not m:
            return False
        year, month = int(m.group(1)), int(m.group(2))
        next_month = calendar.timegm((year + month // 12, month % 12 + 1, 1, 0, 0, 0))
        return now >= next_month + GRACE_S

    def archives(self, username: str) -> list[str]:
        user = self._check(username)
        _, _, body = self._get(f"{API}{user}/games/archives")
        archives = self._json(body).get("archives")
        if not isinstance(archives, list):
            raise SourceError("bad_data", "Chess.com sent an archive list we can't read.")
        return [a for a in archives if isinstance(a, str) and a.startswith(f"{API}{user}/games/")]

    def month(self, username: str, archive: str, etag: str) -> MonthResult:
        user = self._check(username)
        if not archive.startswith(f"{API}{user}/games/"):
            raise SourceError("bad_data", "That archive does not belong to this player.")
        status, headers, body = self._get(archive, etag)
        if status == 304:
            return MonthResult([], etag, True, 0)
        games, skipped = [], 0
        for item in self._json(body).get("games") or []:
            try:
                g = parse_game(item, user) if isinstance(item, dict) else None
            except (AttributeError, TypeError, ValueError, KeyError):
                g = None  # an entry we can't read: skip it and count it, never stop the import
            if g is None:
                skipped += 1
            else:
                games.append(g)
        return MonthResult(games, headers.get("etag", ""), False, skipped)
