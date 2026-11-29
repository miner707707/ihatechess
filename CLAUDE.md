# CLAUDE.md: conventions for working on Ihatechess

## What this is
Python 3.11+ desktop app: screen capture (mss) → board/piece recognition
(OpenCV, scikit-learn) → legal-move game tracking (python-chess) → Stockfish
analysis (python-chess UCI) → PyQt6 click-through overlay + post-game review.
The app name is a placeholder: it lives only in `src/chessvision/appinfo.py`
and `pyproject.toml`. `APP_ID = "chessvision"` names config/data folders; keep
it stable across renames.

## Non-negotiables
* **Fair play.** Keep the notice in the README, the first-run dialog and the
  main window. Never add features that hide the app or its overlay from
  screen capture, anti-cheat or proctoring (no `WDA_EXCLUDEFROMCAPTURE`, no
  `NSWindowSharingNone`, no hidden or renamed processes, no input automation).
* **GUI boundary.** Only `src/chessvision/ui/` imports Qt. Everything else must
  import and test without a display. `ui/geometry.py` is deliberately Qt-free.
* **No global mutable state.** State lives in dataclasses or objects passed in.
  Config is loaded once and passed down.
* **All thresholds in config.** New tunables go into `config.py` dataclasses
  with a default and a comment, never as literals in logic.
* **Scores are White-POV `chess.engine.Score`** everywhere outside the engine
  boundary. Convert to the mover's view only at the point of use (`mover_cp`).
* **Chess state comes from history.** Castling rights, en passant and the
  counters come from `GameTracker`'s board, never from a picture (the only
  exception is the documented first-frame assumption in `board_from_placement`).
* Licence is GPLv3 (PyQt6 + Stockfish). Don't add dependencies under
  GPL-incompatible licences.

## Commands
```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt && pip install -e . --no-deps
pytest                                              # full suite (~1 min); Stockfish tests skip if absent
STOCKFISH_PATH=/path/to/stockfish pytest tests/test_engine.py
QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1280x900x24 +extension Composite" \
  bash -c 'xcompmgr -n >/dev/null 2>&1 & RUN_E2E=1 pytest tests/test_ui.py tests/test_e2e_gui.py; kill %1'
python -m chessvision --debug                       # run the app with verbose logs
```

## Code style
* Type hints on every function; `from __future__ import annotations` at the top.
* `dataclasses` for state and results; `Protocol` for pluggable parts
  (`SquareClassifier`). Win-probability models are registered by name in `win_prob.py`.
* `logging.getLogger(__name__)`; no `print` outside `__main__.py` and `tools/`.
* Worker threads never touch widgets: they call callbacks that emit `Bridge`
  signals (queued to the GUI thread).
* Keep modules small and single-purpose; match the existing package layout.

## Tests
* Every behaviour change needs a test. Chess logic and analysis use fixed
  fixtures (see `fixture_analyser` in `tests/test_analysis.py`), so they don't
  need an engine.
* Vision tests render boards with `tests/synth_board.py`. Add themes and
  effects there rather than checking in screenshots.
* Mark engine tests with `@pytest.mark.engine` and use the `stockfish_path`
  fixture. Mark Qt tests with `@pytest.mark.gui`.
* When a hand-calculated expectation fails, recompute it before changing code
  (twice in this project the test value was wrong, not the formula).

## Gotchas learned so far
* The engine always runs at full strength (`FULL_STRENGTH` in `engine/strength.py`).
  There is deliberately no Elo/difficulty setting; the bot plays the top line.
* Board animations go through `BoardView`'s queue (`set_board(..., animate=)`);
  a plain `set_board` cancels it. The bot only starts thinking on `idle`.
* Do not set `MultiPV` through `configure()`; python-chess manages it via the
  `multipv=` argument.
* `mss` objects are per-thread (`ScreenGrabber` handles that); mss ≥ 10 renamed
  `mss.mss` to `mss.MSS`.
* Overlay alpha must stay ≤ 0.85 and arrows are drawn with
  `CompositionMode_Source`, or overlay removal breaks.
* macOS Tool windows hide when the app is inactive unless
  `WA_MacAlwaysShowToolWindow` is set.
* Under Xvfb, wait by pumping events (see `tests/test_ui.py`); `qtbot.wait`
  timing proved unreliable for real-screen pixels.
* Our own control panel can cover the board; `_grab_clean` hides it for
  calibration captures, but live sync needs it out of the way.

## UI structure
* `ui/theme.py`: all colours, fonts, sizes and category colours. `ui/style.py`: the QSS built from them.
* `ui/main_parts.py`: window layout plus board actions (mixin used by `MainWindow` in `ui/app.py`).
* `ui/board_view.py`: interactive board; `ui/panels.py`: right-column widgets; `ui/icons.py`: category badges.
* `game.py` (no Qt): moves/cursor/editing/import. The board shows `GameModel`; screen sync feeds it.
* `ui/loading.py` + `ui/launcher.py`: splash and loading screens. `gallery/`: user pictures (never committed).

## Where things are
* Classification rules and their order: `analysis/move_classifier.py` docstring.
* Accuracy formula: `analysis/accuracy.py`. Rating table: `analysis/rating_estimate.py`.
* Engine strength (always full) and search limits: `engine/strength.py`.
* Website: `site/` (static pages, deployed as-is by `.github/workflows/pages.yml`; `/play/` is a copy of
  `mobile/`). Checks: `tools/check.py`, `tools/browser_test.py`. See `site/README.md`.
* Opening book data: `src/chessvision/data/openings.tsv.gz` (rebuild with `tools/build_openings.py`).
