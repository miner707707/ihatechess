# Bug fixes: checkboxes, castling boxes, bot after edit mode

- **Ticked checkboxes looked empty** (Arrows, Auto, Play vs bot, Settings). The stylesheet pointed at the tick
  image with an unquoted path. When the app's folder path contains a space or an accent (for example a Windows
  user name like "John Smith": the .exe unpacks under it), Qt could not parse the stylesheet, dropped the
  "checked" rule and half the theme. Now quoted (`ui/style.py`). Reproduced with the packaged build and fixed.
- **Castling boxes snapped back and wiped the game.** Ticking a castling right the position can't have (king or
  rook moved) silently unticked and restarted the game from the position, losing its moves. The same happened
  when clicking the side-to-move button that was already selected. Edits that change nothing now keep the game
  (`game.py`), and impossible castling boxes are greyed out with a tooltip.
- **The bot stopped after edit mode.** Turning edit mode on while a move was animating and off again left the
  board locked and the bot waiting. Switching edit mode now refreshes whose turn it is; the turn line says
  "Setting up the position" while editing.
- `tools/ui_screenshots.py` called a method removed in the redesign.

Tests: `test_ui.py` (tick drawn with a spaced path), `test_game.py` (no-op edits, castling availability),
`test_play.py` (greyed-out castling boxes, bot after edit mode).

---

# Move animations, full-strength bot, UI polish: changes

Desktop app only (PyQt6; the .exe is the same app). Qt's own animation classes, no new dependencies.

## Animations (`ui/board_view.py`)
| Event | Animation | Duration | Easing |
|---|---|---|---|
| Illegal drop | piece slides back from where it was dropped | 200 ms | ease-out |
| Illegal drop or click | target square flashes red, then fades | 400 ms | ease-in (stays red longest) |
| Your move (click-to-move) | piece slides (a dropped piece is already in place) | 350 ms | ease-in-out |
| Bot move | piece slides | 350 ms | ease-in-out |
| Capture / en passant | taken piece fades and shrinks to 60 % | 250 ms | ease-in |
| Castling | king and rook slide together | as the move | as the move |
| Promotion | pawn slides, then the new piece pops in | move + 180 ms | ease-out-back |
| Bot thinking | "Bot is thinking…" pulses | 1.2 s loop | ease-in-out |
| Side panel pages, "Set up position" | fade + 8 px rise | 200 ms | ease-out |
| Reduce motion | no slides or pops, fades at most 150 ms, eval bar jumps | – | – |

- One animation queue: a new animation waits for the running one, so your move and the bot's
  never overlap. A board change without animation (reset, jump to a move) cancels the queue.
- Only opacity, position and scale are animated. The drawer now animates its position, not its geometry.
- Illegal moves change nothing: no game state change, no engine call.

## Bot (`ui/main_parts.py`)
- **Play vs bot** switch under the board. The bot plays the side at the top; flip to swap sides.
- It starts thinking only after your move's animation ends, thinks a fixed 2 s
  (`engine.bot_think_s`) and plays the final top line. The board is locked while it thinks.
- Turn indicator under the board: whose move, *Your move* / *Bot is thinking…*, checkmate or draw.
- Take back undoes the bot's reply and your move together.

## Always full strength (`engine/strength.py`)
- Every engine use sends `Skill Level=20`, `UCI_LimitStrength=false`. "Best move" = Stockfish's top
  line within the time/depth limit.
- **The difficulty setting is removed entirely**: "Limit strength" + Elo in Engine settings,
  `engine.limit_strength` / `engine.elo` in the config (old values are ignored), `plan_strength`,
  the Elo notices, and `EngineInfo.elo_range` / `spin_options` that only fed them.

## UI polish
- Hover states for checkboxes, radio buttons, fields, combo boxes and the fold button (accent colour).
- Settings → Board: *Animate moves* is replaced by *Reduce motion*. The system's reduce-motion
  setting is followed too (Qt `MotionPreference`).

## Tests
- `tests/test_board_view.py`: illegal drop/click/off-board, capture, castling, en passant,
  promotion, dropped piece, queue order, cancel, reduce motion.
- `tests/test_play.py` (new): bot waits for the animation, plays exactly the top line, ignores partial
  results, bot off, flip, take back, illegal move never reaches the engine, panel fade, reduce motion.
- `tests/test_engine.py`: full-strength options; with real Stockfish, the bot's move equals
  Stockfish's own best move at the same depth. The Elo-mapping tests are gone with the feature.

---

# Windows .exe packaging: changes

Packaging path: **B** (the app is already a native PyQt6 desktop app). PyInstaller only, no pywebview.

## New files
- `launcher.py`: entry point for the .exe. Start-up crashes are written to `crash.log` in the
  settings folder and shown in a message box (a windowed .exe has no console).
- `Ihatechess.spec`: PyInstaller build (one file, no console, icon, bundles `assets/`, the opening
  book and `gallery/`).
- `build.bat`: one-click rebuild on Windows; puts `Ihatechess.exe` in this folder.

## Minimal code changes (no chess logic touched)
- `appinfo.py`: `resource_root()` / `user_root()`. Inside the .exe, bundled files live in
  PyInstaller's temp folder and the user's folder is the one holding the .exe.
- `ui/theme.py` (`assets_dir`), `engine/discovery.py` (`app_folder`), `gallery.py`
  (`default_gallery_dir`): use those two functions instead of counting folders up from `__file__`,
  which points into the temp folder in a bundle. A `gallery` folder next to the .exe wins over the
  bundled pictures.
- `engine/discovery.py`: `popen_engine()` starts Stockfish with `CREATE_NO_WINDOW` on Windows, so no
  black console window flashes up. `engine/service.py` and `analysis/review.py` use it instead of
  calling python-chess directly.
- `log.py`: only adds the console log handler when a console exists (`sys.stderr` is `None` in a
  windowed .exe).

## Build files
- `requirements.txt`: exact versions; `pyinstaller` added for the build.
- `.gitignore`: `build/`, `dist/`, `.buildenv/`, `Ihatechess.exe`.
