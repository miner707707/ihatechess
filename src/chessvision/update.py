"""Update check (online): offer a newer installer from our own site, and install it only if its SHA-256 matches.

The Website workflow publishes ``download/version.json`` ({"version", "installer", "sha256"}) next to the
installer it built from the same commit.
"""

from __future__ import annotations

import hashlib
import json
import re
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin

from chessvision.appinfo import __version__

VERSION_URL = "https://miner707707.github.io/ihatechess/download/version.json"
TRUSTED = ("https://miner707707.github.io/ihatechess/download/", "https://ihatechess.io/download/")
_VERSION = re.compile(r"^\d+(\.\d+){0,3}$")


class UpdateError(Exception):
    pass


@dataclass(frozen=True)
class UpdateInfo:
    version: str
    url: str
    sha256: str


def parse_version(text: str) -> tuple[int, ...] | None:
    return tuple(int(p) for p in text.split(".")) if _VERSION.match(text or "") else None


def _fetch_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": f"Ihatechess/{__version__}"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read())


def check(current: str, fetch_json: Callable[[str], dict] = _fetch_json, url: str = VERSION_URL) -> UpdateInfo | None:
    """The newer version on offer, or None (up to date, offline, or an answer we don't trust)."""
    try:
        data = fetch_json(url)
        new, cur = parse_version(str(data["version"])), parse_version(current)
        target = urljoin(url, str(data["installer"]))
        digest = str(data["sha256"]).lower()
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if new is None or cur is None or new <= cur or not target.startswith(TRUSTED) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        return None
    return UpdateInfo(str(data["version"]), target, digest)


def _fetch_bytes(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": f"Ihatechess/{__version__}"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def download(info: UpdateInfo, folder: Path, fetch_bytes: Callable[[str], bytes] = _fetch_bytes) -> Path:
    """Download the installer; raises UpdateError (and keeps nothing) unless its SHA-256 matches."""
    try:
        data = fetch_bytes(info.url)
    except OSError as exc:
        raise UpdateError(f"Download failed: {exc}") from exc
    if hashlib.sha256(data).hexdigest() != info.sha256:
        raise UpdateError("The download does not match its checksum, so it was not installed.")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"Ihatechess-Setup-{info.version}.exe"
    path.write_bytes(data)
    return path
