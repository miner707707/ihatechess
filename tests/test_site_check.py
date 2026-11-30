"""tools/check.py finds each kind of website break, and stays quiet on a clean site."""

from __future__ import annotations

import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("site_check", Path(__file__).resolve().parents[1] / "tools" / "check.py")
site_check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(site_check)  # type: ignore[union-attr]

PAGE = '<!doctype html><html lang="en"><head><title>t</title>{head}</head><body>{body}</body></html>'


def _site(tmp_path: Path, pages: dict[str, tuple[str, str]]) -> Path:
    for rel, (head, body) in pages.items():
        f = tmp_path / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(PAGE.format(head=head, body=body), encoding="utf-8")
    return tmp_path


def _sitemap(site: Path, *urls: str) -> None:
    locs = "".join(f"<url><loc>{u}</loc></url>" for u in urls)
    (site / "sitemap.xml").write_text(f'<?xml version="1.0"?><urlset>{locs}</urlset>', encoding="utf-8")


def test_clean_site_has_no_problems(tmp_path: Path) -> None:
    site = _site(tmp_path, {
        "index.html": ('<link rel="stylesheet" href="a.css">',
                       '<a href="#main">skip</a><main id="main"><a href="./">Home</a><a href="sub/">Sub</a>'
                       '<a href="https://example.org/x">out</a><img src="i.png" alt=""></main>'),
        "sub/index.html": ("", '<a href="../">Home</a><a href="https://miner707707.github.io/ihatechess/sub/">abs</a>'),
        "404.html": ('<meta name="robots" content="noindex">', '<a href="https://ihatechess.io/">Home</a>'),
    })
    (site / "a.css").write_text("body{background:url(i.png)}", encoding="utf-8")
    (site / "i.png").write_bytes(b"png")
    _sitemap(site, "https://ihatechess.io/", "https://ihatechess.io/sub/")
    assert site_check.check_site(site, online=False) == []


def test_downloads_built_on_deploy_are_not_missing(tmp_path: Path) -> None:
    # The Pages workflow builds these three into download/ just before publishing; they are not in git.
    site = _site(tmp_path, {
        "download/index.html": ("", '<a href="Ihatechess-Setup.exe">setup</a><a href="Ihatechess.exe">exe</a>'
                                    '<a href="Ihatechess-windows.zip">zip</a><a href="Ihatechess-mobile.zip">offline</a>'
                                    '<a href="Ihatechess-0.9-windows.zip">old</a>'),
        "404.html": ('<meta name="robots" content="noindex">', ""),
    })
    _sitemap(site, "https://ihatechess.io/download/")
    assert site_check.check_site(site, online=False) == [
        "download/index.html: Ihatechess-0.9-windows.zip -> missing download/Ihatechess-0.9-windows.zip"]


def test_each_break_is_reported(tmp_path: Path) -> None:
    site = _site(tmp_path, {
        "index.html": ('<script src="https://cdn.example.com/lib.js"></script>',
                       '<a href="missing/">gone</a><a href="/download/">root</a>'
                       '<a href="https://github.com/__REPO__">src</a><a href="">empty</a>'
                       '<a href="#nowhere">frag</a><img src="i.png"><p id="x"></p><p id="x"></p>'),
        "404.html": ("", ""),
    })
    (site / "i.png").write_bytes(b"png")
    assert sorted(site_check.check_site(site, online=False)) == sorted([
        "404.html: missing <meta name=robots content=noindex>",
        "index.html: duplicate id ['x']",
        "index.html: 1 <img> without alt",
        "index.html: loads https://cdn.example.com/lib.js from another host",
        "index.html: missing/ -> missing missing/index.html",
        "index.html: root-absolute link /download/ breaks under /ihatechess/",
        "index.html: placeholder in https://github.com/__REPO__",
        "index.html: empty href on <a>",
        "index.html: #nowhere has no matching id",
        "sitemap.xml: missing",
    ])


def test_sitemap_lists_exactly_the_pages(tmp_path: Path) -> None:
    site = _site(tmp_path, {"index.html": ("", ""), "sub/index.html": ("", ""),
                            "404.html": ('<meta name="robots" content="noindex">', "")})
    _sitemap(site, "https://ihatechess.io/", "https://ihatechess.io/gone/")
    assert sorted(site_check.check_site(site, online=False)) == [
        "sitemap.xml: https://ihatechess.io/gone/ is not a page",
        "sitemap.xml: missing https://ihatechess.io/sub/",
    ]
