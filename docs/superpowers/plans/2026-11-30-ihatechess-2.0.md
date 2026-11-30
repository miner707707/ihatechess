# Ihatechess 2.0 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn Ihatechess into a desktop chess-improvement platform: Chess.com game history, a coach that explains mistakes and finds recurring weaknesses, offline use, a real installer with updates, and a Pro tier with genuine entitlement checks, without breaking 1.0.

**Architecture:** Keep the PyQt6 desktop app and its rule that only `ui/` imports Qt. New Qt-free packages: `library/` (local SQLite game store), `sources/` (game sources behind one Protocol; Chess.com first, Lichess later), `coach/` (engine-backed insights plus explanations, coach personas), `pro/` (signed licence tokens checked in the services, not only the UI), `update/` (update check). UI gets Library, Coach, Progress and Pro sections next to the existing Analyse view.

**Tech Stack:** Python 3.11+, PyQt6, python-chess, Stockfish (existing); stdlib `sqlite3` and `urllib` (no new dependency for Stages 1–2); `cryptography` (Apache-2.0/BSD, GPL-compatible) for Ed25519 licence checks in Stage 3; Inno Setup for the installer (built in GitHub Actions); optional Claude API (via a small backend) in Stage 5.

**Spec:** the user's "IHATECHESS 2.0 — Major Upgrade" brief (2026-11-30), sections 1–10. Business and launch parts: `docs/2.0/business-and-launch.md`.

## What exists (inspected 2026-11-30)

- 1.0.0: 8,200 lines in `src/chessvision/`. Board and game model (`game.py`: `GameModel.load_text()` takes PGN, FEN or a Lichess link), Stockfish service (`engine/`), review that grades every move (`analysis/review.py`: `GameReviewer.review(board) -> GameReview` with `MoveRow` categories Blunder…Brilliant, accuracy, estimated rating), openings (`analysis/openings.py`), screen capture + overlay (`capture/`, `vision/`), loading screens, settings (`config.py` dataclasses, platformdirs data/config folders), logging (`log.py`).
- Website (`site/`, GitHub Pages) with download buttons fed by the Website workflow, which also builds `Ihatechess.exe` (PyInstaller) and can publish GitHub release v1.0.0 when started by hand.
- 216 tests pass; `tools/check.py` and `tools/browser_test.py` check the site.
- Verified now: `https://api.chess.com/pub/player/<name>/games/archives` answers from the build environment (HTTP 200).

## Limits found before promising anything

1. **Chess.com:** only the public, read-only PubAPI. No login, no passwords, no private data; finished games only (the archives contain no live games, which also keeps the fair-play rule). Ihatechess is not affiliated with Chess.com and must say so on every Chess.com screen.
2. **Open source vs. Pro:** the app is GPLv3, so anyone can rebuild it without a client-side check. A licence check in the app is real (signed, verified) but only server-side features (the hosted AI coach) can be enforced against a modified build. The business plan prices Pro around those.
3. **AI coach:** an API key cannot ship inside a desktop app. Cloud narration needs a small backend that holds the key and checks the licence (Stage 5). Everything else in the coach runs locally from Stockfish + python-chess and works offline.
4. **Payments:** nothing live until the developer's parent/guardian and the legal, tax and account steps are done (Stage 7). Stripe accounts for under-18s need a legal guardian as owner; merchant-of-record providers (Paddle, Lemon Squeezy) handle VAT/sales tax.
5. **Coach personalities:** original fictional coaches with their own names and badges. No real players' names, photos or likeness, and no claim that any player endorses Ihatechess; the brief's list is used only as teaching styles.
6. **Releases:** this build session may not create GitHub releases. The "Release update" workflow publishes them when the owner starts it in GitHub Actions.
7. **Installer signing:** without a code-signing certificate Windows SmartScreen warns on first run. Signing is optional and paid (see business plan).

## Global Constraints

- Only `src/chessvision/ui/` imports Qt; every new package imports and tests without a display.
- No global mutable state; new tunables go in `config.py` dataclasses with a default and a comment.
- Scores are White-POV `chess.engine.Score` outside the engine boundary.
- Licence stays GPLv3; no dependency under a GPL-incompatible licence.
- Fair-play notice stays in README, first-run dialog and main window; never add anti-detection or live-game assistance. Coach and sync work on finished games only.
- Chess.com screens show: "Unofficial: not affiliated with or endorsed by Chess.com."
- Never ask for or store a Chess.com password; store only the public username.
- User data stays on the device (SQLite in the platformdirs data folder); nothing is uploaded except, in Stage 5, the analysis summary sent to the AI backend when the user asks for an AI explanation.
- Every behaviour change has a test; network code is tested with recorded-shape fixtures and an injected fetch function. Live API tests are marked `network` and skipped by default.

## Review Focus

1. Chess.com unreachable mid-sync (offline, timeout, 429): the library keeps everything already stored, the status line says what happened, nothing is half-written. Test in Task 3.
2. A username that does not exist or has spaces/odd characters: clear message, no request for invalid names. Test in Task 2.
3. Very large histories (10,000+ games): sync is incremental (past months fetched once, current month with ETag) and the list pages, so the UI never freezes. Test in Task 3 (request count on second sync) and Task 4 (paging).
4. Non-standard games in archives (Chess960, bughouse, missing PGN): skipped and counted, never crash the import. Test in Task 2.
5. Database file locked or corrupt at start: the app still opens; the Library shows an error and offers a fresh library. Test in Task 1.

---

## Stage overview

| Stage | Delivers | Needs from you |
|---|---|---|
| 1 | Local game library (SQLite, offline) + Chess.com import/sync + Library screen + "Analyse this game" | Nothing |
| 2 | Coach engine (offline): mistake explanations from engine + board facts, recurring weaknesses, opening stats, progress over time, saved reports; 6 polished coaches; Coach and Progress screens | Nothing |
| 3 | Pro: signed licence tokens (Ed25519) checked in the services, Free vs Pro screen, developer licence tool; no payments | Keep the private signing key off GitHub |
| 4 | Real desktop app: Inno Setup installer (Start Menu + desktop shortcut, clean uninstall), update check with SHA-256 check, crash dialog + crash log, "Release update" workflow | Start the workflow; optional signing certificate |
| 5 | AI narration: coach personas talk through the Claude API via a small backend (Cloudflare Workers free tier) that checks the licence | Anthropic API account and key, choice of model, guardian OK |
| 6 | Remaining 6 coaches, dashboard polish, website 2.0 pages (Coach, Pro "coming soon"), launch assets | Nothing |
| 7 | Live payments (merchant of record), webhooks issue licences | Guardian, payment-provider account, legal pages |

Stages 2–7 get their own detailed plan when they start (same format as Stage 1 below), so each plan is written against the code as it is then.

### Key interfaces of later stages (so Stage 1 leaves room for them)

- `coach/detectors.py`: `find_moments(review: GameReview, game: chess.pgn.Game) -> list[Moment]` (hung piece, missed mate, missed win of material, allowed fork, bad trade, time-trouble collapse) from python-chess attack maps + engine lines.
- `coach/insights.py`: `profile(games: list[StoredGame], reviews: dict[str, GameReview]) -> PlayerProfile` (recurring mistake types, opening results by ECO and colour, accuracy trend by month).
- `coach/personas.py`: `Persona(id, name, focus, tone, badge_glyph, colour)`, 12 entries, 6 marked `polished` in Stage 2.
- `coach/narrator.py`: `explain(moment: Moment, persona: Persona) -> str` (offline, template + facts); Stage 5 adds `explain_ai(...)` behind the backend.
- `coach/training.py`: `plan(profile: PlayerProfile) -> list[Exercise]`: exercises built from the player's own missed moments (find the move you missed, play the endgame you spoiled, opening lines you lose with), checked by the engine; saved with the report in the library.
- `coach/reports.py`: `ImprovementReport` saved in the SQLite library (offline), exportable as HTML.
- Every screen marks network features with an "online" tag (Chess.com sync, AI conversation, update check); everything else is labelled as working offline.
- `pro/licence.py`: `verify(token: str, public_key: bytes, now: datetime) -> Licence | None`; `pro/entitlement.py`: `require(feature: Feature) -> None` raising `ProRequired`, called by `sources/sync.py`, `coach/insights.py` long-term views and `coach/narrator.explain_ai`.
- `update/check.py`: `latest(current: str, fetch) -> UpdateInfo | None` from the GitHub Releases API, compared as versions, asset checked against `SHA256SUMS.txt`.

---

## Stage 1: Game library and Chess.com import

**Files:**
- Create: `src/chessvision/library/__init__.py`, `src/chessvision/library/store.py`
- Create: `src/chessvision/sources/__init__.py`, `src/chessvision/sources/base.py`, `src/chessvision/sources/chesscom.py`, `src/chessvision/sources/sync.py`
- Create: `src/chessvision/ui/library_view.py`
- Modify: `src/chessvision/config.py` (new `LibraryConfig`), `src/chessvision/ui/main_parts.py` (Library section + open-game hook), `README.md`
- Test: `tests/test_library.py`, `tests/test_chesscom.py`, `tests/test_sync.py`, `tests/test_library_view.py`, fixtures in `tests/fixtures/chesscom/`

### Task 1: Local game library (SQLite)

**Interfaces:**
- Produces: `StoredGame` (frozen dataclass: `id: str` = `"chesscom:<uuid>"`, `source: str`, `username: str`, `url: str`, `white: str`, `black: str`, `white_elo: int | None`, `black_elo: int | None`, `result: str` ("1-0"/"0-1"/"1/2-1/2"), `time_class: str`, `end_time: int` (unix s), `eco: str`, `pgn: str`); `open_library(path: Path) -> Library`; `Library.upsert(games: Iterable[StoredGame]) -> int` (number new); `Library.games(username: str | None = None, limit: int = 200, offset: int = 0) -> list[StoredGame]` newest first; `Library.count(username: str | None = None) -> int`; `Library.get(game_id: str) -> StoredGame | None`; `Library.archive_state(source, username, archive) -> ArchiveState | None` and `Library.set_archive_state(ArchiveState)` (`etag: str`, `fetched_at: int`, `complete: bool`); `LibraryError` for an unusable file. `LibraryConfig.path: str = ""` (empty = `default_data_dir() / "library.sqlite3"`).

- [ ] **Step 1: Write the failing tests** in `tests/test_library.py`: `test_upsert_is_idempotent` (insert 2 games twice → second call returns 0, `count() == 2`); `test_games_newest_first_and_paged` (3 games with end_time 1,2,3 → `games(limit=2)` ids are [3,2], `games(limit=2, offset=2)` is [1]); `test_survives_reopen` (close, `open_library` same path → same games: offline browsing); `test_archive_state_roundtrip`; `test_corrupt_file_raises_library_error` (write b"not sqlite" → `pytest.raises(LibraryError)`).
- [ ] **Step 2: Run** `pytest tests/test_library.py -v` → FAIL (module missing).
- [ ] **Step 3: Implement** `library/store.py` with stdlib `sqlite3` (WAL mode, `PRAGMA user_version = 1` for later migrations, `INSERT OR IGNORE` on `id`); wrap `sqlite3.DatabaseError` in `LibraryError`. Add `LibraryConfig` to `config.py`.
- [ ] **Step 4: Run** `pytest tests/test_library.py -v` → PASS; `pytest` → all pass.
- [ ] **Step 5: Commit** `feat(library): local SQLite game library`.

### Task 2: Chess.com PubAPI client

**Interfaces:**
- Consumes: `StoredGame` (Task 1).
- Produces in `sources/base.py`: `SourceError(Exception)` with `kind: Literal["invalid_name", "not_found", "rate_limited", "offline", "server", "bad_data"]` and a user-readable `str()`; `Fetch = Callable[[str, dict[str, str]], tuple[int, dict[str, str], bytes]]` (url, request headers → status, response headers, body); `GameSource` Protocol (`name: str`, `archives(username) -> list[str]`, `month(username, archive, etag) -> MonthResult`). In `sources/chesscom.py`: `ChessCom(fetch: Fetch = urllib_fetch)`, `valid_username(name: str) -> bool` (`^[A-Za-z0-9_-]{3,25}$`), `parse_game(item: dict, username: str) -> StoredGame | None`, `MonthResult(games: list[StoredGame], etag: str, not_modified: bool, skipped: int)`. User-Agent: `Ihatechess/<__version__> (+https://github.com/miner707707/ihatechess)`.

- [ ] **Step 1: Write fixtures** `tests/fixtures/chesscom/archives.json` and `2026-10.json` with the PubAPI shape (fields `url`, `pgn`, `time_class`, `rules`, `end_time`, `uuid`, `white{username,rating,result}`, `black{...}`, `eco` URL); invented players `ihc_alpha`, `ihc_beta`; one `"rules": "chess960"` game and one without `pgn`.
- [ ] **Step 2: Write the failing tests** in `tests/test_chesscom.py`: `test_parse_month_keeps_standard_games` (fixture → 2 games, `skipped == 2`, results "1-0"/"1/2-1/2" mapped from `win`/`agreed`); `test_invalid_username_makes_no_request` (`"bad name!"` → `SourceError(kind="invalid_name")`, fake fetch never called); `test_404_is_not_found`, `test_429_is_rate_limited`, `test_url_error_is_offline` (fake fetch raising `urllib.error.URLError`); `test_etag_sent_and_304_is_not_modified`; `test_user_agent_names_the_app`.
- [ ] **Step 3: Run** `pytest tests/test_chesscom.py -v` → FAIL.
- [ ] **Step 4: Implement** `sources/base.py` and `sources/chesscom.py` (stdlib `urllib.request`, timeout from `LibraryConfig.timeout_s: float = 20.0`).
- [ ] **Step 5: Run** → PASS. **Commit** `feat(sources): Chess.com PubAPI client`.

### Task 3: Incremental sync

**Interfaces:**
- Consumes: `Library` (Task 1), `GameSource` (Task 2).
- Produces: `sync_user(source: GameSource, library: Library, username: str, progress: Callable[[int, int], None] | None = None, now: Callable[[], int] = time.time) -> SyncResult` with `SyncResult(new: int, months_checked: int, skipped: int, error: SourceError | None)`. Past months marked `complete` once fetched after the month ended are never fetched again; the current month is re-fetched with its ETag.

- [ ] **Step 1: Write the failing tests** in `tests/test_sync.py` with a fake source counting calls: `test_first_sync_imports_all_months`; `test_second_sync_fetches_only_open_months` (calls on second run == 1); `test_offline_midway_keeps_stored_games` (second month raises `SourceError("offline")` → result.error.kind == "offline", first month's games stored, its state saved); `test_rate_limited_stops_and_reports`.
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement** `sources/sync.py` (one transaction per month). **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(sources): incremental Chess.com sync`.

### Task 4: Library screen

**Interfaces:**
- Consumes: `sync_user`, `Library`, `ChessCom`; existing `GameModel.load_text(pgn)` and the review action in `ui/main_parts.py`.
- Produces: `LibraryView(QWidget)` with `set_library(library)`, signal `open_game(str)` (PGN); username field + Sync button + status line ("Synced 2 minutes ago · 1,234 games · offline: showing saved games"), the unofficial notice, a paged table (date, opponent, colour, result, time class, opening), "Analyse" button. Sync runs on a worker thread and reports back through `Bridge` signals (worker threads never touch widgets).

- [ ] **Step 1: Write the failing tests** (`@pytest.mark.gui`) in `tests/test_library_view.py`: `test_sync_fills_table_and_status` (fake source, process events until done → 2 rows, status mentions "2 games"); `test_offline_status_keeps_rows`; `test_analyse_emits_pgn` (select row 0, click Analyse → `open_game` carries that game's PGN); `test_unofficial_notice_visible`.
- [ ] **Step 2: Run** with `QT_QPA_PLATFORM=offscreen` → FAIL. **Step 3: Implement** the view and wire it into `main_parts.py` as a "Library" section; `open_game` → `GameModel.load_text` → existing review. Username saved in `config.json` (`LibraryConfig.chesscom_username: str = ""`).
- [ ] **Step 4: Run** → PASS; full `pytest` → PASS; launch the app (`python -m chessvision --debug`) and sync a public account by hand.
- [ ] **Step 5: Commit** `feat(ui): Library screen with Chess.com sync`.

### Task 5: Docs and live check

- [ ] **Step 1:** `tests/test_chesscom_live.py` marked `network` (skipped unless `RUN_NETWORK=1`): archives for a public account return ≥ 1 month and the newest month parses with 0 `bad_data`.
- [ ] **Step 2:** README section "Chess.com games (unofficial)": what is fetched (public games only), where it is stored, how to delete it (delete `library.sqlite3`), offline behaviour.
- [ ] **Step 3: Run** `RUN_NETWORK=1 pytest tests/test_chesscom_live.py` and full `pytest`. **Commit** `docs: Chess.com import`.
