"""AI coach client: sends only the analysis facts and the coach's id to our backend; errors become messages."""

from __future__ import annotations

import json

import pytest

from chessvision.coach.ai import AIError, ask


def test_sends_facts_and_returns_text() -> None:
    sent = {}

    def fake(url: str, body: bytes) -> tuple[int, bytes]:
        sent.update(url=url, body=json.loads(body))
        return 200, b'{"text": "Guard the bishop.", "remaining": 39}'

    assert ask("https://api.example", "tok", "pip", ["12.Ba6 left your bishop..."], fake) == "Guard the bishop."
    assert sent["url"] == "https://api.example/v1/coach"
    assert sent["body"] == {"licence": "tok", "persona": "pip", "facts": ["12.Ba6 left your bishop..."]}


@pytest.mark.parametrize("status,needle", [(403, "Pro licence"), (429, "used up"), (502, "could not answer")])
def test_backend_errors_are_shown(status: int, needle: str) -> None:
    msgs = {403: "A valid Pro licence is needed", 429: "replies are used up", 502: "could not answer this one"}
    with pytest.raises(AIError, match=needle):
        ask("https://api.example", "tok", "pip", ["x"], lambda u, b: (status, json.dumps({"error": msgs[status]}).encode()))


def test_offline_or_no_server_is_explained() -> None:
    def down(url: str, body: bytes) -> tuple[int, bytes]:
        raise OSError("no network")
    with pytest.raises(AIError, match="internet"):
        ask("https://api.example", "tok", "pip", ["x"], down)
    with pytest.raises(AIError, match="not set up"):
        ask("", "tok", "pip", ["x"], down)
