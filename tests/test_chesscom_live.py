"""Live check against Chess.com's public API (skipped unless RUN_NETWORK=1): the real data still parses."""

from __future__ import annotations

import os

import pytest

from chessvision.sources.chesscom import ChessCom

pytestmark = pytest.mark.skipif(os.environ.get("RUN_NETWORK") != "1", reason="set RUN_NETWORK=1 to call Chess.com")


def test_public_archive_parses() -> None:
    api = ChessCom()
    months = api.archives("erik")  # a long-standing public account (Chess.com's co-founder)
    assert months
    month = api.month("erik", months[-1], etag="")
    assert all(g.pgn and g.result in ("1-0", "0-1", "1/2-1/2") for g in month.games)
