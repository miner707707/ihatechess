#!/usr/bin/env python3
"""Browser test for the website: 9 pages at 360, 768 and 1280 px, the 404 page, the menu, the play engine.

    python tools/browser_test.py                                   # serves site/ locally, like GitHub Pages
    python tools/browser_test.py --url https://miner707707.github.io/ihatechess/   # the live site

Locally, site/ is served twice the way GitHub Pages serves it: under /ihatechess/ (as on
miner707707.github.io/ihatechess/) and at the root (as on ihatechess.io), with 404.html for missing paths.
Every page load must: return 200 (404 for the missing page), request nothing from other hosts, log no
errors, not scroll sideways, load its images, and keep all visible text at WCAG AA contrast (4.5:1, or 3:1
for large text) and, outside the play app, at 12px or more. Also: the 404 page's links work with and without JavaScript on both hosts, the mobile menu
works with Tab, Enter and Escape, the play page's engine answers and a move can be played, and the
animations (motion.js) show every element they hide and stay off for "reduce motion". With --url,
every download button must give a file (HTTP 200, not a page).

Needs Playwright: pip install playwright && playwright install chromium. Exit status 1 if anything fails.
"""

from __future__ import annotations

import argparse
import http.server
import mimetypes
import sys
import threading
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

from playwright.sync_api import Page, sync_playwright

SITE = Path(__file__).resolve().parents[1] / "site"
PROJECT_URL = "https://miner707707.github.io/ihatechess/"
DOMAIN_URL = "https://ihatechess.io/"
OWN_HOSTS = {"miner707707.github.io", "ihatechess.io", "www.ihatechess.io", "127.0.0.1"}
PAGES = ["", "features/", "download/", "play/", "pro/", "fair-play/", "about/", "licence/", "privacy/", "no-such-page/"]
WIDTHS = [360, 768, 1280]
mimetypes.add_type("application/wasm", ".wasm")

# Contrast of every visible text element against its effective background (WCAG 2.x formula).
CONTRAST_JS = """(minSize) => {
  const cv = document.createElement('canvas'); cv.width = cv.height = 1;
  const cx = cv.getContext('2d', { willReadFrequently: true });
  const rgba = (css) => { cx.clearRect(0, 0, 1, 1); cx.fillStyle = 'rgba(0,0,0,0)'; cx.fillStyle = css;
    cx.fillRect(0, 0, 1, 1); const d = cx.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255]; };
  const over = (t, b) => [0, 1, 2].map((i) => t[i] * t[3] + b[i] * (1 - t[3])).concat(1);
  const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
  const covers = (cs) => cs.content !== 'none' && cs.position === 'absolute' &&
    (cs.clipPath === 'none' || /^inset\\(0(%|px)?[ )]/.test(cs.clipPath));
  const fails = [], small = []; let checked = 0;
  for (const el of document.body.querySelectorAll('*')) {
    const text = [...el.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent).join('').trim();
    // Board coordinates are part of the board picture (WCAG 1.4.3 exempts text in a picture with other
    // significant visual content); they use the board theme's square colours, not the site palette.
    if (!text || el.closest('[aria-hidden="true"], script, style, noscript, .sq')) continue;
    const cs = getComputedStyle(el), r = el.getBoundingClientRect();
    if (cs.visibility === 'hidden' || r.width === 0 || r.height === 0 || r.right <= 0 || r.bottom <= 0
        || r.left >= innerWidth) continue;
    // The background is whatever is stacked under the text (parents, or siblings positioned beneath it):
    // ask the browser for the elements under the text's centre; fall back to the parent chain.
    if (r.top < 0 || r.bottom > innerHeight) { el.scrollIntoView({ block: 'center' }); }
    const c = el.getBoundingClientRect();
    const stack = document.elementsFromPoint(c.left + c.width / 2, c.top + c.height / 2);
    const chain = []; for (let e = el; e; e = e.parentElement) chain.push(e);
    const at = stack.indexOf(el), layers = at >= 0 ? stack.slice(at + 1).reverse() : chain.slice(1).reverse();
    let bg = [255, 255, 255, 1], unknown = false, alpha = 1;
    for (const e of chain) alpha *= parseFloat(getComputedStyle(e).opacity);
    for (const e of [...layers, el]) {
      const s = getComputedStyle(e);
      if (s.backgroundImage !== 'none') unknown = true;
      bg = over(rgba(s.backgroundColor), bg);
      const b = getComputedStyle(e, '::before');
      if (covers(b)) bg = over(rgba(b.backgroundColor), bg);
    }
    if (unknown) continue;
    const fg = rgba(cs.color); fg[3] *= alpha;
    const L1 = lum(over(fg, bg)), L2 = lum(bg), ratio = (Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05);
    const size = parseFloat(cs.fontSize), large = size >= 24 || (size >= 18.66 && +cs.fontWeight >= 700);
    checked++;
    if (minSize && size < minSize && !el.closest('.sq')) small.push(`${size}px <${el.tagName.toLowerCase()}> "${text.slice(0, 30)}"`);
    if (ratio < (large ? 3 : 4.5)) fails.push(`${ratio.toFixed(2)}:1 (${size}px) <${el.tagName.toLowerCase()}`
      + `${el.className && typeof el.className === 'string' ? ' class=' + el.className : ''}> "${text.slice(0, 40)}"`);
  }
  return { checked, fails, small };
}"""


def make_handler(prefix: str) -> type[http.server.BaseHTTPRequestHandler]:
    class PagesHandler(http.server.BaseHTTPRequestHandler):
        """GitHub Pages behaviour: folders need a trailing slash (301), missing paths get 404.html (404)."""

        def do_GET(self) -> None:  # noqa: N802
            path = unquote(urlsplit(self.path).path)
            target = SITE / path[len(prefix):] if path.startswith(prefix) else None
            if target is not None and SITE.resolve() in [target.resolve(), *target.resolve().parents]:
                if target.is_dir() and not path.endswith("/"):
                    self.send_response(301)
                    self.send_header("Location", path + "/")
                    self.end_headers()
                    return
                if target.is_dir():
                    target = target / "index.html"
                if target.is_file():
                    return self._send(200, target)
            self._send(404, SITE / "404.html")

        def _send(self, status: int, file: Path) -> None:
            body = file.read_bytes()
            self.send_response(status)
            self.send_header("Content-Type", mimetypes.guess_type(file.name)[0] or "application/octet-stream")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass  # the browser dropped the request (page closed mid-load)

        def log_message(self, *args: object) -> None:
            pass

    return PagesHandler


def serve(prefix: str) -> str:
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), make_handler(prefix))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_port}{prefix}"


class Run:
    def __init__(self) -> None:
        self.checks = 0
        self.fails: list[str] = []

    def check(self, ok: bool, what: str) -> None:
        self.checks += 1
        if not ok:
            self.fails.append(what)
            print("FAIL", what)


def load_page(run: Run, page: Page, url: str, label: str, expect_status: int) -> None:
    external: list[str] = []
    errors: list[str] = []
    page.on("request", lambda r: urlsplit(r.url).scheme in ("http", "https")
            and urlsplit(r.url).hostname not in OWN_HOSTS and external.append(r.url))
    page.on("pageerror", lambda e: errors.append(f"page error: {e}"))
    page.on("console", lambda m: m.type == "error" and not (expect_status == 404 and "404" in m.text)
            and errors.append(f"console: {m.text}"))
    resp = page.goto(url, wait_until="networkidle")
    run.check(resp is not None and resp.status == expect_status,
              f"{label}: HTTP {resp.status if resp else 'none'}, expected {expect_status}")
    page.wait_for_timeout(300)
    run.check(not external, f"{label}: requests other hosts: {sorted(set(external))[:4]}")
    run.check(not errors, f"{label}: {errors[:3]}")
    # Without a declared icon the browser asks the host root for /favicon.ico: a 404 and an empty tab icon.
    run.check(page.evaluate("() => !!document.querySelector('link[rel~=icon]')"), f"{label}: no <link rel=icon>")
    over = page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
    run.check(over <= 0, f"{label}: scrolls sideways by {over}px")
    for src in page.evaluate("() => [...document.images].map((i) => i.currentSrc || i.src)"):
        st = page.evaluate("async (s) => { const r = await fetch(s); return [r.status, r.headers.get('content-type')]; }", src)
        run.check(st[0] == 200 and (st[1] or "").startswith("image/"), f"{label}: image {src} -> {st}")
    contrast = page.evaluate(CONTRAST_JS, 0 if "/play/" in label else 12)  # the play app keeps its own sizes
    run.check(not contrast["fails"], f"{label}: low contrast ({len(contrast['fails'])} of {contrast['checked']}): "
              + "; ".join(contrast["fails"][:4]))
    run.check(not contrast["small"], f"{label}: text under 12px ({len(contrast['small'])}): "
              + "; ".join(contrast["small"][:4]))


def test_404_links(run: Run, browser, base: str, prod_base: str, js: bool) -> None:
    """Links on the 404 page, reached at a deep missing path, lead to real pages."""
    ctx = browser.new_context(java_script_enabled=js)
    page = ctx.new_page()
    page.goto(urljoin(base, "no/such/deep/page/"))
    hrefs = page.evaluate("() => [...document.querySelectorAll('main a')].map((a) => a.href)")
    run.check(len(hrefs) == 3, f"404 page ({base}, js={js}): expected 3 links, found {len(hrefs)}")
    for href in hrefs:
        # Absolute links to the production site are checked against the local copy of the same path.
        for prod in (PROJECT_URL, DOMAIN_URL):
            if href.startswith(prod) and not href.startswith(base):
                href = base + href[len(prod):]
        resp = page.goto(href)
        ok = resp is not None and resp.status == 200 and page.title() != "Page not found: Ihatechess"
        run.check(ok, f"404 page ({prod_base}, js={js}): link {href} -> {resp.status if resp else 'none'}")
    ctx.close()


def test_menu_keyboard(run: Run, browser, base: str) -> None:
    """At phone width the menu opens with Enter, its links take focus, Escape closes it and focus returns."""
    ctx = browser.new_context(viewport={"width": 360, "height": 740})
    page = ctx.new_page()
    page.goto(base)
    focused = ""
    for _ in range(6):
        page.keyboard.press("Tab")
        focused = page.evaluate("() => document.activeElement.className")
        if "menu-btn" in focused:
            break
    run.check("menu-btn" in focused, f"menu: Tab never reaches the menu button (last focus: {focused!r})")
    page.keyboard.press("Enter")
    run.check(page.get_attribute(".menu-btn", "aria-expanded") == "true" and page.is_visible("#rail-nav a"),
              "menu: Enter does not open the menu")
    page.keyboard.press("Tab")
    run.check(page.evaluate("() => !!document.activeElement.closest('#rail-nav')"),
              "menu: Tab after opening does not move into the menu links")
    page.keyboard.press("Escape")
    run.check(page.get_attribute(".menu-btn", "aria-expanded") == "false" and not page.is_visible("#rail-nav a"),
              "menu: Escape does not close the menu")
    run.check(page.evaluate("() => document.activeElement.classList.contains('menu-btn')"),
              "menu: after Escape, keyboard focus is lost instead of returning to the menu button")
    ctx.close()


def test_play_engine(run: Run, browser, base: str) -> None:
    """The browser engine finds a mate in one and gives three lines; a tapped move is played."""
    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    page = ctx.new_page()
    page.goto(urljoin(base, "play/"))
    page.wait_for_function("() => window.__ihc && document.querySelector('.sq[data-sq=\"e2\"]')", timeout=30000)
    res = page.evaluate("""async () => {
      const e = window.__ihc.engine;
      const mate = await e.analyse('rnbqkbnr/pppp1ppp/8/4p3/6P1/5P2/PPPPP2P/RNBQKBNR b KQkq - 0 2', 500, 3);
      const start = await e.analyse('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1', 700, 3);
      return { mateMove: mate && mate[0].pv[0], mateScore: mate && mate[0].score.mate, lines: start && start.length };
    }""")
    run.check(res["mateMove"] == "d8h4" and res["mateScore"] == -1, f"play: engine missed mate in one: {res}")
    run.check(res["lines"] == 3, f"play: engine gave {res['lines']} lines instead of 3")
    page.wait_for_timeout(3500)
    for sel in ("#loader", "#splash"):
        if page.is_visible(sel):
            page.click(sel)
    page.get_by_role("button", name="Reset").click()
    page.wait_for_timeout(600)
    page.click('.sq[data-sq="e2"]', force=True)
    page.click('.sq[data-sq="e4"]', force=True)
    page.wait_for_timeout(800)
    moved = page.evaluate("() => !!document.querySelector('#layer img[data-sq=\"e4\"]') "
                          "&& !document.querySelector('#layer img[data-sq=\"e2\"]')")
    run.check(moved, "play: tapping e2 then e4 did not play 1.e4")
    ctx.close()


def test_downloads(run: Run, browser, base: str) -> None:
    """Live site only (the Pages workflow builds the files): every download button gives a file, not a 404."""
    ctx = browser.new_context()
    page = ctx.new_page()
    page.goto(urljoin(base, "download/"))
    hrefs = page.evaluate("() => [...document.querySelectorAll('a[download]')].map((a) => a.href)")
    run.check(len(hrefs) == 4, f"download: expected 4 download links, found {len(hrefs)}")
    for href in hrefs:
        r = ctx.request.head(href)
        kind = r.headers.get("content-type", "")
        run.check(r.status == 200 and "html" not in kind, f"download: {href} -> HTTP {r.status} {kind}")
    ctx.close()


def test_motion(run: Run, browser, base: str) -> None:
    """Motion never hides content: after scrolling through a page every animated element has been shown,
    and with "reduce motion" or without JavaScript nothing is animated at all."""
    for path in [p for p in PAGES[:-1] if p != "play/"]:
        ctx = browser.new_context(viewport={"width": 1280, "height": 800})
        page = ctx.new_page()
        page.goto(urljoin(base, path), wait_until="networkidle")
        page.evaluate("""async () => { for (let y = 0; y < document.documentElement.scrollHeight; y += 300) {
                           scrollTo(0, y); await new Promise((r) => setTimeout(r, 60)); } }""")
        page.wait_for_timeout(1500)
        left = page.evaluate("""() => document.documentElement.dataset.motion !== 'ready' ? -1 :
            [...document.querySelectorAll('.rv, .rise, .unveil, .plans, .foot .mark')].filter((e) => !e.classList.contains('is-in')).length""")
        run.check(left == 0, f"motion /{path}: " + ("motion.js did not start" if left < 0 else f"{left} element(s) never shown"))
        ctx.close()
    for opts, what in (({"reduced_motion": "reduce"}, "reduce motion"), ({"java_script_enabled": False}, "no JavaScript")):
        ctx = browser.new_context(**opts)
        page = ctx.new_page()
        page.goto(base)
        run.check(not page.evaluate("() => document.documentElement.classList.contains('motion')"), f"motion: animates with {what}")
        ctx.close()


def test_phone_layout(run: Run, p, browser, base: str) -> None:
    """On a phone every page renders in standards mode at the phone's width (doctype + viewport meta)."""
    ctx = browser.new_context(**p.devices["iPhone 13"])
    page = ctx.new_page()
    for path in PAGES[:-1]:
        page.goto(urljoin(base, path), wait_until="domcontentloaded")
        mode, width = page.evaluate("() => [document.compatMode, document.documentElement.clientWidth]")
        run.check(mode == "CSS1Compat" and width == 390,
                  f"phone /{path}: {mode}, laid out {width}px wide instead of 390 (doctype or viewport meta missing)")
    ctx.close()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--url", help="test a live copy instead, e.g. https://miner707707.github.io/ihatechess/")
    args = ap.parse_args()
    if args.url:
        project = args.url if args.url.endswith("/") else args.url + "/"
        hosts = [(project, project)]
    else:
        project = serve("/ihatechess/")
        hosts = [(project, PROJECT_URL), (serve("/"), DOMAIN_URL)]
    run = Run()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for width in WIDTHS:
            for path in PAGES:
                # Measured on the settled page: fade-ins would read as low contrast mid-way (test_motion covers them).
                ctx = browser.new_context(viewport={"width": width, "height": 900}, reduced_motion="reduce")
                label = f"{width}px /{path}"
                load_page(run, ctx.new_page(), urljoin(project, path), label, 404 if path.startswith("no-") else 200)
                ctx.close()
                print(f"  {label}: done")
        for base, prod in hosts:
            for js in (True, False):
                test_404_links(run, browser, base, prod, js)
        test_menu_keyboard(run, browser, project)
        test_phone_layout(run, p, browser, project)
        test_play_engine(run, browser, project)
        test_motion(run, browser, project)
        if args.url:
            test_downloads(run, browser, project)
        browser.close()
    print(f"browser_test.py: {run.checks} checks, {len(run.fails)} failure(s)")
    return 1 if run.fails else 0


if __name__ == "__main__":
    sys.exit(main())
