#!/usr/bin/env python3
"""Static checks for the website (no browser, standard library only).

    python tools/check.py [SITE_DIR] [--online]

Exit status 1 if anything fails. For every .html page under SITE_DIR (default: site):
  * internal links and sources resolve to a file (a folder means its index.html), #fragments to an id;
    the downloads in BUILT_ON_DEPLOY count as present (the Pages workflow builds them)
  * no root-absolute internal link ("/page/"): GitHub Pages serves this site under /ihatechess/
  * no duplicate id; every <img> has an alt attribute
  * no empty href and no placeholder left in a URL (OWNER, __REPO__, <owner>)
  * nothing loaded from another host: scripts, styles, fonts, images, frames (CSS files too)
  * 404.html stays noindex; sitemap.xml lists exactly the pages (as https://ihatechess.io/...)
--online also requests every external link: 404/410/5xx fail; 401/403/429 are reported as unverified.
"""

from __future__ import annotations

import argparse
import re
import sys
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urldefrag, urlsplit

SITE_URLS = ("https://miner707707.github.io/ihatechess/", "https://ihatechess.io/")  # this site, absolute
PLACEHOLDERS = re.compile(r"__REPO__|\bOWNER\b|<owner>|<github-username>")
RESOURCE_ATTRS = {("script", "src"), ("img", "src"), ("source", "src"), ("iframe", "src"),
                  ("video", "src"), ("audio", "src"), ("embed", "src")}
RESOURCE_RELS = {"stylesheet", "icon", "preload", "modulepreload", "manifest", "preconnect", "dns-prefetch"}
CSS_URL = re.compile(r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)|@import\s+['\"]([^'\"]+)['\"]")
# Made by .github/workflows/pages.yml just before publishing (not in git): keep the two lists in step.
BUILT_ON_DEPLOY = {"download/Ihatechess-Setup.exe", "download/Ihatechess.exe", "download/Ihatechess-windows.zip",
                   "download/Ihatechess-mobile.zip", "download/SHA256SUMS.txt", "download/version.json"}


class Page(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: list[str] = []
        self.links: list[tuple[str, str, str]] = []  # (tag, attr, url)
        self.resources: list[str] = []
        self.imgs_without_alt = 0
        self.noindex = False
        self.styles: list[str] = []
        self._in_style = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k: (v or "") for k, v in attrs}
        if "id" in a:
            self.ids.append(a["id"])
        if tag == "img" and "alt" not in a:
            self.imgs_without_alt += 1
        if tag == "meta" and a.get("name", "").lower() == "robots" and "noindex" in a.get("content", "").lower():
            self.noindex = True
        if tag == "style":
            self._in_style = True
        if "style" in a:
            self.styles.append(a["style"])
        for attr in ("href", "src"):
            if attr in a:
                self.links.append((tag, attr, a[attr]))
        if (tag, "src") in RESOURCE_ATTRS and "src" in a:
            self.resources.append(a["src"])
        if tag == "link" and RESOURCE_RELS & set(a.get("rel", "").lower().split()):
            self.resources.append(a.get("href", ""))

    def handle_endtag(self, tag: str) -> None:
        if tag == "style":
            self._in_style = False

    def handle_data(self, data: str) -> None:
        if self._in_style:
            self.styles.append(data)


def is_external(url: str) -> bool:
    return url.startswith("//") or (bool(re.match(r"https?://", url)) and not url.startswith(SITE_URLS))


def local_target(site: Path, page: Path, url: str) -> Path | None:
    """The file a same-site URL points at, or None for external/special URLs."""
    if url.startswith(SITE_URLS):
        base = next(u for u in SITE_URLS if url.startswith(u))
        path = site / unquote(urlsplit(url[len(base):]).path)
    elif re.match(r"[a-z][a-z0-9+.-]*:", url, re.I) or url.startswith("//"):
        return None  # mailto:, data:, javascript:, other hosts
    else:
        path = (page.parent / unquote(urlsplit(url).path)).resolve()
    return path / "index.html" if path.is_dir() or not path.suffix else path


def check_site(site: Path, online: bool) -> list[str]:
    problems: list[str] = []
    pages = {p: Page() for p in sorted(site.rglob("*.html"))}
    for path, parsed in pages.items():
        parsed.feed(path.read_text(encoding="utf-8"))
    external_links: set[str] = set()
    for path, parsed in pages.items():
        rel = path.relative_to(site).as_posix()
        dupes = sorted({i for i in parsed.ids if parsed.ids.count(i) > 1})
        if dupes:
            problems.append(f"{rel}: duplicate id {dupes}")
        if parsed.imgs_without_alt:
            problems.append(f"{rel}: {parsed.imgs_without_alt} <img> without alt")
        if rel == "404.html" and not parsed.noindex:
            problems.append("404.html: missing <meta name=robots content=noindex>")
        for res in parsed.resources:
            if is_external(res):
                problems.append(f"{rel}: loads {res} from another host")
        for css in parsed.styles:
            for m in CSS_URL.finditer(css):
                if is_external(m.group(1) or m.group(2)):
                    problems.append(f"{rel}: inline CSS loads {m.group(1) or m.group(2)} from another host")
        for tag, attr, url in parsed.links:
            if not url.strip():
                problems.append(f"{rel}: empty {attr} on <{tag}>")
                continue
            if PLACEHOLDERS.search(url):
                problems.append(f"{rel}: placeholder in {url}")
                continue
            if url.startswith("/") and not url.startswith("//"):
                problems.append(f"{rel}: root-absolute link {url} breaks under /ihatechess/")
                continue
            target_url, frag = urldefrag(url)
            if not target_url:  # same-page #fragment
                if frag and frag not in parsed.ids:
                    problems.append(f"{rel}: #{frag} has no matching id")
                continue
            target = local_target(site, path, target_url)
            if target is None:
                if tag == "a" and is_external(target_url):
                    external_links.add(target_url)
                continue
            built = site in target.parents and target.relative_to(site).as_posix() in BUILT_ON_DEPLOY
            if not target.is_file() and not built:
                problems.append(f"{rel}: {url} -> missing {target.relative_to(site) if site in target.parents else target}")
            elif frag and target.suffix == ".html" and frag not in pages.get(target, Page()).ids:
                problems.append(f"{rel}: {url} -> no id #{frag} in {target.relative_to(site)}")
    sitemap = site / "sitemap.xml"
    if not sitemap.is_file():
        problems.append("sitemap.xml: missing")
    else:
        listed = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", sitemap.read_text(encoding="utf-8"))
        page_urls = {SITE_URLS[1] + ("" if p.parent == site else p.parent.relative_to(site).as_posix() + "/")
                     for p in pages if p.name == "index.html"}
        problems += [f"sitemap.xml: {u} is not a page" for u in listed if u not in page_urls]
        problems += [f"sitemap.xml: missing {u}" for u in sorted(page_urls - set(listed))]
    for css_file in sorted(site.rglob("*.css")):
        for m in CSS_URL.finditer(css_file.read_text(encoding="utf-8")):
            url = m.group(1) or m.group(2)
            if is_external(url):
                problems.append(f"{css_file.relative_to(site)}: loads {url} from another host")
            elif not url.startswith("data:") and not (css_file.parent / unquote(url)).resolve().is_file():
                problems.append(f"{css_file.relative_to(site)}: {url} -> missing file")
    if online:
        problems += check_online(sorted(external_links))
    return problems


def check_online(urls: list[str]) -> list[str]:
    problems = []
    for url in urls:
        req = urllib.request.Request(url, headers={"User-Agent": "ihatechess-link-check"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                status = r.status
        except urllib.error.HTTPError as e:
            status = e.code
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            problems.append(f"link {url}: {e}")
            continue
        if status in (401, 403, 429):
            print(f"  unverified ({status}): {url}")
        elif status >= 400:
            problems.append(f"link {url}: HTTP {status}")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("site", nargs="?", default="site", type=Path)
    ap.add_argument("--online", action="store_true", help="also request every external link")
    args = ap.parse_args()
    site = args.site.resolve()
    problems = check_site(site, args.online)
    pages = len(list(site.rglob("*.html")))
    for p in problems:
        print("FAIL", p)
    print(f"check.py: {pages} pages, {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
