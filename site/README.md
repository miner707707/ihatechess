# Ihatechess website

Plain HTML, CSS and a few lines of JavaScript. No build step: this folder is published as it is.
Everything (fonts, scripts, images) is served from this site; no CDN, trackers, analytics or cookies.

| Path | Page |
|---|---|
| `index.html` | Home |
| `features/`, `download/`, `fair-play/`, `about/`, `licence/`, `privacy/` | One `index.html` per page |
| `play/` | Play in browser: a copy of `mobile/` (edit `mobile/`, then copy it here again) |
| `404.html` | Shown by GitHub Pages for any missing address |
| `assets/site.css`, `assets/site.js` | Shared style and the mobile menu |
| `fonts/`, `img/` | Anton and Work Sans (OFL), screenshots |
| `sitemap.xml`, `robots.txt`, `CNAME`, `.nojekyll` | Search engines, custom domain, plain-file publishing |

## Edit a page

1. Open the page's `index.html` and change the text inside `<main>`. The header and footer are
   repeated on every page: change them on all pages.
2. Links between pages are relative (`../download/`), so they work at
   `miner707707.github.io/ihatechess/` and at `ihatechess.io`. Never start a link with `/`.
3. New page: copy a page folder, edit it, add it to the menu on every page and to `sitemap.xml`.
4. Run the checks below, commit, push to `main`.

## Look at it locally

```bash
python3 -m http.server 8000 --directory site
```

Open <http://localhost:8000/>.

## Checks

From the project folder:

```bash
python tools/check.py site
python tools/browser_test.py
```

- `check.py` (no browser): links, `#anchors`, ids, image alt text, placeholders, nothing loaded from
  other hosts, `sitemap.xml` lists exactly the pages. Add `--online` to request every external link.
- `browser_test.py` (Playwright): every page at 360, 768 and 1280 px, served like GitHub Pages
  (under `/ihatechess/` and at the root): status, no other hosts, no errors, no sideways scrolling,
  images, WCAG AA contrast, the 404 page's links (with and without JavaScript), the mobile menu with
  the keyboard, and the play page's engine. `--url https://miner707707.github.io/ihatechess/` tests the
  live site. Needs `pip install playwright` and `playwright install chromium` once.

Both exit with status 1 if anything fails.

## Deploy

1. GitHub → **Settings → Pages → Build and deployment → Source: GitHub Actions** (once).
2. Push to `main`. The **Website** workflow (`.github/workflows/pages.yml`) publishes this folder
   to <https://miner707707.github.io/ihatechess/>. Watch it under **Actions**.

### Custom domain ihatechess.io (after buying it)

1. At the registrar (GoDaddy → My Products → Domain → **DNS**): delete the default `A` record for `@`
   ("Parked") and any forwarding; then add:
   - `A` `@` → `185.199.108.153`, `185.199.109.153`, `185.199.110.153`, `185.199.111.153`
   - `AAAA` `@` → `2606:50c0:8000::153`, `2606:50c0:8001::153`, `2606:50c0:8002::153`, `2606:50c0:8003::153`
   - `CNAME` `www` → `miner707707.github.io`
2. GitHub → **Settings → Pages → Custom domain**: `ihatechess.io` → Save. When the DNS check is
   green, tick **Enforce HTTPS**. From then on the github.io address redirects to ihatechess.io.
   (The `CNAME` file here records the domain; with Actions publishing, the Settings field is what counts.)
3. Recommended: GitHub → your account **Settings → Pages → Add a domain** (verified domains), and add the
   `TXT` record it shows at GoDaddy, so nobody else can use the domain for their Pages site.

### Release with the .exe

The Download page links to `releases/latest/download/Ihatechess.exe`, so the file must be named
exactly `Ihatechess.exe`.

1. On Windows, run `build.bat`; it leaves `Ihatechess.exe` in the project folder.
2. GitHub → **Releases** → open the latest release (or draft `v1.0.1`) → attach `Ihatechess.exe` → Publish.
