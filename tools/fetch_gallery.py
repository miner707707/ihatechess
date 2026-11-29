"""Download freely licensed photos of famous players into the gallery folder.

    python tools/fetch_gallery.py ["Magnus Carlsen" "Judit Polgár" ...]

Uses each person's English Wikipedia lead image, only when it is hosted on
Wikimedia Commons under CC BY, CC BY-SA, CC0 or public domain. The file is
saved as "<Person>.jpg" (so the caption is their name, taken from the article
title, not guessed from a face) and the author/licence go into
gallery/credits.json, which the slideshow shows as a photo credit.
"""

from __future__ import annotations

import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GALLERY = ROOT / "gallery"
UA = {"User-Agent": "Ihatechess-gallery/0.1 (personal chess app; contact: none)"}
FREE = ("CC BY", "CC0", "Public domain", "PD")
DEFAULT_PEOPLE = ["Magnus Carlsen", "Hikaru Nakamura", "Bobby Fischer", "Judit Polgár",
                  "Garry Kasparov", "Gukesh Dommaraju"]


def fetch(url: str, binary: bool = False, tries: int = 5) -> bytes | dict:
    delay = 3.0
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                data = r.read()
            return data if binary else json.loads(data)
        except (urllib.error.HTTPError, urllib.error.URLError, json.JSONDecodeError) as exc:
            if attempt == tries - 1:
                raise
            print(f"  retry in {delay:.0f}s ({exc})")
            time.sleep(delay)
            delay *= 2
    raise RuntimeError("unreachable")


def main(people: list[str]) -> None:
    GALLERY.mkdir(exist_ok=True)
    credits_path = GALLERY / "credits.json"
    credits = json.loads(credits_path.read_text("utf-8")) if credits_path.exists() else {}
    for person in people:
        time.sleep(2.0)
        try:
            d = fetch("https://en.wikipedia.org/w/api.php?action=query&format=json&prop=pageimages"
                      "&piprop=name&redirects=1&titles=" + urllib.parse.quote(person))
            page = next(iter(d["query"]["pages"].values()))  # type: ignore[index]
            fname = page.get("pageimage")
            if not fname:
                print(f"{person}: no lead image")
                continue
            time.sleep(2.0)
            info = fetch("https://commons.wikimedia.org/w/api.php?action=query&format=json&prop=imageinfo"
                         "&iiprop=url|extmetadata&iiurlwidth=640&titles=" + urllib.parse.quote("File:" + fname))
            pg = next(iter(info["query"]["pages"].values()))  # type: ignore[index]
            if "imageinfo" not in pg:
                print(f"{person}: image is not on Commons (probably not free); skipped")
                continue
            ii = pg["imageinfo"][0]
            md = ii["extmetadata"]
            lic = md.get("LicenseShortName", {}).get("value", "")
            if not lic.startswith(FREE):
                print(f"{person}: licence {lic!r} not free enough; skipped")
                continue
            artist = re.sub("<[^>]+>", "", html.unescape(md.get("Artist", {}).get("value", ""))).strip()
            time.sleep(2.0)
            data = fetch(ii["thumburl"], binary=True)
            out = GALLERY / f"{person}.jpg"
            out.write_bytes(data)  # type: ignore[arg-type]
            credits[out.name] = f"Photo: {artist or 'unknown'} · {lic} · Wikimedia Commons"
            credits_path.write_text(json.dumps(credits, indent=1, ensure_ascii=False), "utf-8")
            print(f"{person}: saved ({lic}, {artist[:40]})")
        except Exception as exc:  # noqa: BLE001 - one failure should not stop the rest
            print(f"{person}: failed ({exc})")


if __name__ == "__main__":
    main(sys.argv[1:] or DEFAULT_PEOPLE)
