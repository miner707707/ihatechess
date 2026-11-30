"""AI coach (online, Pro): sends the analysis facts and the coach's id to the Ihatechess backend, which holds
the API key and checks the licence. Only these facts leave the PC; games, usernames and files stay local."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable

from chessvision.appinfo import __version__

Post = Callable[[str, bytes], tuple[int, bytes]]


class AIError(Exception):
    pass


def _post(url: str, body: bytes) -> tuple[int, bytes]:
    req = urllib.request.Request(url, data=body, method="POST", headers={
        "Content-Type": "application/json", "User-Agent": f"Ihatechess/{__version__}"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read() or b"{}"


def ask(base_url: str, licence: str, persona_id: str, facts: list[str], post: Post = _post) -> str:
    if not base_url:
        raise AIError("The AI coach is not set up in this copy yet; the offline coach above still works.")
    try:
        status, raw = post(base_url.rstrip("/") + "/v1/coach",
                           json.dumps({"licence": licence, "persona": persona_id, "facts": facts}).encode())
    except OSError as exc:
        raise AIError(f"The AI coach needs an internet connection ({exc}).") from exc
    try:
        data = json.loads(raw or b"{}")
    except ValueError:
        data = {}
    if status != 200 or "text" not in data:
        raise AIError(str(data.get("error") or f"The AI coach is unavailable right now (HTTP {status})."))
    return str(data["text"])
