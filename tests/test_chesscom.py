"""Chess.com PubAPI client: parses public game archives, reports errors as SourceError, never logs in."""

from __future__ import annotations

import urllib.error
from pathlib import Path

import pytest

from chessvision.sources.base import SourceError
from chessvision.sources.chesscom import ChessCom, valid_username

FIX = Path(__file__).parent / "fixtures" / "chesscom"
ARCHIVE = "https://api.chess.com/pub/player/ihc_alpha/games/2026/10"


class FakeHttp:
    def __init__(self, routes: dict[str, tuple[int, dict[str, str], bytes]] | None = None,
                 error: Exception | None = None) -> None:
        self.routes, self.error, self.calls = routes or {}, error, []

    def __call__(self, url: str, headers: dict[str, str]) -> tuple[int, dict[str, str], bytes]:
        self.calls.append((url, dict(headers)))
        if self.error:
            raise self.error
        return self.routes.get(url, (404, {}, b'{"code":0,"message":"not found"}'))


def test_parse_month_keeps_standard_games() -> None:
    http = FakeHttp({ARCHIVE: (200, {"ETag": 'W/"m10"'}, (FIX / "2026-10.json").read_bytes())})
    month = ChessCom(http).month("IHC_Alpha", ARCHIVE, etag="")
    assert [(g.id, g.result, g.eco, g.time_class) for g in month.games] == [
        ("chesscom:g-win", "1-0", "C50", "blitz"), ("chesscom:g-draw", "1/2-1/2", "B01", "rapid")]
    assert month.skipped == 2  # Chess960 and the game without a PGN
    assert month.etag == 'W/"m10"' and not month.not_modified
    g = month.games[0]
    assert (g.username, g.white, g.black, g.white_elo, g.end_time) == ("ihc_alpha", "IHC_Alpha", "ihc_beta", 1210, 1790000100)
    assert "Qxf7#" in g.pgn


def test_archives_lists_months() -> None:
    url = "https://api.chess.com/pub/player/ihc_alpha/games/archives"
    http = FakeHttp({url: (200, {}, (FIX / "archives.json").read_bytes())})
    assert ChessCom(http).archives("IHC_Alpha")[-1] == ARCHIVE


@pytest.mark.parametrize("name", ["bad name!", "ab", "x" * 26, "", "a/b", "../etc"])
def test_invalid_username_makes_no_request(name: str) -> None:
    http = FakeHttp()
    with pytest.raises(SourceError) as e:
        ChessCom(http).archives(name)
    assert e.value.kind == "invalid_name" and http.calls == []
    assert not valid_username(name)


@pytest.mark.parametrize("status,kind", [(404, "not_found"), (429, "rate_limited"), (503, "server"), (410, "not_found")])
def test_http_errors_map_to_kinds(status: int, kind: str) -> None:
    http = FakeHttp({"https://api.chess.com/pub/player/ihc_alpha/games/archives": (status, {}, b"{}")})
    with pytest.raises(SourceError) as e:
        ChessCom(http).archives("ihc_alpha")
    assert e.value.kind == kind and str(e.value)


@pytest.mark.parametrize("err", [urllib.error.URLError("no network"), TimeoutError("timed out"), OSError("down")])
def test_network_failure_is_offline(err: Exception) -> None:
    with pytest.raises(SourceError) as e:
        ChessCom(FakeHttp(error=err)).archives("ihc_alpha")
    assert e.value.kind == "offline"


def test_garbage_body_is_bad_data() -> None:
    http = FakeHttp({ARCHIVE: (200, {}, b"<html>maintenance</html>")})
    with pytest.raises(SourceError) as e:
        ChessCom(http).month("ihc_alpha", ARCHIVE, etag="")
    assert e.value.kind == "bad_data"


def test_etag_sent_and_304_is_not_modified() -> None:
    http = FakeHttp({ARCHIVE: (304, {}, b"")})
    month = ChessCom(http).month("ihc_alpha", ARCHIVE, etag='W/"m10"')
    assert month.not_modified and month.games == [] and month.etag == 'W/"m10"'
    assert http.calls[0][1].get("If-None-Match") == 'W/"m10"'


def test_user_agent_names_the_app() -> None:
    http = FakeHttp({ARCHIVE: (304, {}, b"")})
    ChessCom(http).month("ihc_alpha", ARCHIVE, etag="x")
    assert http.calls[0][1]["User-Agent"].startswith("Ihatechess/")


def test_month_url_must_belong_to_the_player() -> None:
    http = FakeHttp()
    with pytest.raises(SourceError) as e:
        ChessCom(http).month("ihc_alpha", "https://evil.example/games/2026/10", etag="")
    assert e.value.kind == "bad_data" and http.calls == []


def test_dropped_connection_is_offline() -> None:
    import http.client

    with pytest.raises(SourceError) as e:
        ChessCom(FakeHttp(error=http.client.IncompleteRead(b"partial"))).archives("ihc_alpha")
    assert e.value.kind == "offline"


def test_malformed_entries_are_skipped_not_fatal() -> None:
    import json

    good = json.loads((FIX / "2026-10.json").read_bytes())["games"][0]
    weird = [{**good, "uuid": "w1", "white": "just-a-name"}, {**good, "uuid": "w2", "end_time": "soon"}, "not a dict"]
    http = FakeHttp({ARCHIVE: (200, {}, json.dumps({"games": [good, *weird]}).encode())})
    month = ChessCom(http).month("ihc_alpha", ARCHIVE, etag="")
    assert [g.id for g in month.games] == ["chesscom:g-win"] and month.skipped == 3
