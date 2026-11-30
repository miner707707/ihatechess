"""User pictures and banner names for the loading screens (no Qt).

Folder layout (``<app folder>/gallery`` by default; ``assets/photos`` when no gallery has pictures)::

    gallery/
        Magnus Carlsen.jpg     caption = file name
        picture-2.jpg          "picture-N" = no caption
        banner.txt             one banner name per line
        captions.json          optional {"file.jpg": "Caption"} overrides
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp"}
DEFAULT_BANNER = ("Ihatechess",)
_UNNAMED = re.compile(r"^(picture|image|img|photo|pic)[\s_-]*\d*$", re.IGNORECASE)


@dataclass(frozen=True)
class Picture:
    path: Path
    caption: str
    credit: str = ""


def default_gallery_dir() -> Path:
    from chessvision.appinfo import resource_root, user_root

    # A gallery next to the .exe wins over the bundled one; with no pictures in either, the bundled
    # openly licensed photos (assets/photos, credited in CREDITS.md) are shown.
    for folder in (user_root() / "gallery", resource_root() / "gallery"):
        if load_pictures(folder):
            return folder
    return resource_root() / "assets" / "photos"


def gallery_dir_for(configured: str) -> Path:
    return Path(configured).expanduser() if configured else default_gallery_dir()


def caption_from_name(path: Path) -> str:
    stem = path.stem.strip()
    if _UNNAMED.match(stem):
        return ""
    return re.sub(r"[_]+", " ", stem).strip()


def load_pictures(folder: Path) -> list[Picture]:
    if not folder.is_dir():
        return []
    overrides: dict[str, str] = {}
    cap_file = folder / "captions.json"
    if cap_file.exists():
        try:
            data = json.loads(cap_file.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                overrides = {str(k): str(v) for k, v in data.items()}
        except (OSError, ValueError) as exc:
            log.warning("ignoring %s: %s", cap_file, exc)
    credits = _read_json_map(folder / "credits.json")
    pics = []
    for p in sorted(folder.iterdir(), key=lambda q: q.name.lower()):
        if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES:
            pics.append(Picture(p, overrides.get(p.name, caption_from_name(p)), credits.get(p.name, "")))
    return pics


def _read_json_map(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        log.warning("ignoring %s: %s", path, exc)
        return {}
    return {str(k): str(v) for k, v in data.items()} if isinstance(data, dict) else {}


def load_banner(folder: Path, pictures: list[Picture] | None = None) -> list[str]:
    """Names for the scrolling banner.

    banner.txt (one name per line) wins if it has any names; otherwise the
    captions of the pictures are used, so the banner only names people who
    are actually in the gallery.
    """
    names: list[str] = []
    try:
        lines = (folder / "banner.txt").read_text(encoding="utf-8").splitlines()
        names = [n.strip() for n in lines if n.strip() and not n.strip().startswith("#")]
    except OSError:
        pass
    if not names and pictures is not None:
        names = list(dict.fromkeys(p.caption for p in pictures if p.caption))
    return names or list(DEFAULT_BANNER)
