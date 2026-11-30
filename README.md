<p align="center"><img src="docs/banner.webp" alt="Ihatechess: free chess analysis for Windows, macOS and the web" width="100%"></p>

<p align="center">
  <a href="https://miner707707.github.io/ihatechess/download/"><b>Download</b></a> &nbsp;&middot;&nbsp;
  <a href="https://miner707707.github.io/ihatechess/play/"><b>Play in browser</b></a> &nbsp;&middot;&nbsp;
  <a href="https://miner707707.github.io/ihatechess/">Website</a> &nbsp;&middot;&nbsp;
  <a href="CREDITS.md">Credits</a> &nbsp;&middot;&nbsp;
  <a href="https://www.tiktok.com/@chesshatei"><b>TikTok @chesshatei</b></a>
</p>

> **Ihatechess 2.0, the release update.** Follow [@chesshatei on TikTok](https://www.tiktok.com/@chesshatei) for updates.
> **Premium (Pro) arrives in update 2.1 for a fixed price;** until then every Pro feature is free.

# Ihatechess 2.0

A desktop chess analysis app (plus a mobile web version). Play or paste a game on its board and Stockfish
calculates as you go. It shows the top 3 moves as arrows, an evaluation bar,
and a full review that grades every move from Blunder to Brilliant. It can
also read a board from your screen (Screen sync) and draw the analysis over it.

<p align="center">
  <img src="docs/main_analyse.png" alt="Analyse view" width="49%">
  <img src="docs/main_review.png" alt="Review view" width="49%">
</p>
<p align="center"><img src="docs/overlay.png" alt="Overlay with the engine's three best moves and the evaluation bar" width="56%"></p>

> ## ⚠️ Fair play
> This tool shows engine moves in real time. Using engine help during rated or
> casual games against other people breaks the rules of Chess.com, Lichess and
> every other major site, and those sites ban accounts for it.
> **Use it for finished games, studying positions, broadcasts, games against
> bots, and boards you own.** The app shows this notice on first start and in
> its main window. It has no features to hide itself: the overlay is an
> ordinary window that shows up in screenshots, recordings and screen sharing.

Platforms: **Windows 10/11** and **macOS 12+**. Linux with X11 works if a
compositing window manager is running (most desktops have one). Wayland is not
supported, because `mss` cannot capture the screen there.

---

## Easiest way to start (no typing)

Unzip the folder and double-click **Start Ihatechess** (`.bat` on Windows,
`.command` on a Mac; on a Mac, right-click it → **Open** the very first time).
The first start installs everything, including Python on Windows if needed, and
adds a Desktop shortcut. See **START HERE.txt** for the step-by-step version.
For the chess engine, unzip Stockfish into the same folder; the app also offers
a download button when it's missing. The manual install steps below are for
developers.

## What's new in 1.0
**Play vs bot** at full strength, move animations (captures, castling, promotion, a red flash for illegal
moves), the opening name as you play, **Space** for *Play best move*, *Reduce motion*, and fixes for
checkboxes that looked empty. See [CHANGELOG.md](CHANGELOG.md).

Earlier, in 0.1: the **Game Analysis** card (paste or upload a game,
press **Analyse**), Chess.com-style grading with real piece-sacrifice Brilliants, **Settings** for board
colours and 10 piece designs, and a phone-friendly mobile version in `mobile/` (open `mobile/index.html`
through any web server, or use the published link).

## Settings
Click the gear icon (top right or on the Game Analysis card).
* **Board**: colour theme (Green, Blue, Brown, Slate), piece design (Celtic, Classic, Merida, Papercut,
  Chessnut, Fantasy, Spatial, Wood, Modern, Totoy or the built-in Simple set), coordinates, *Reduce motion*, arrows.
  *Reduce motion* turns off sliding pieces and keeps fades short; the system's reduce-motion setting
  (Windows: *Show animations* off; macOS: *Reduce motion*) does the same.
* **Analysis**: calculate automatically, grading mode (Chess.com-style expected points, centipawn loss or
  Lichess-style), engine settings, loading screen and the pictures folder.
* **About**: version and credits (engine, piece designs, fonts, icons, photos).

Your own logo: run `python tools/make_icon.py --from your-logo.png` (dark artwork on a light background).
It is written to `assets/brand/`, which the app prefers over the built-in logo.

## Using the board

* **Play moves** by dragging a piece, or by clicking it and then its target square. You move
  both sides, so enter your opponent's moves the same way. Promotions ask which piece you want.
  An illegal move slides back and its square flashes red; nothing else changes.
* **Play vs bot**: tick it under the board. The bot plays the side at the top (flip the board to
  swap sides) and always plays Stockfish's best move: full strength, 2 seconds per move
  (`engine.bot_think_s`). "Best" means best within that time. There is no difficulty setting.
  Take back undoes the bot's reply and your move.
* **Engine**: with *Calculate automatically* on, every position is analysed. The top 3 moves
  appear as numbered rows (01–03) and as arrows: green is best, blue second, yellow third.
  Untick *Show arrows* to hide the arrows while analysis continues. Use *Think time* to set
  how long the engine thinks, *Play best move* (or **Space**) to play the green arrow, or click a row to play
  that line's move.
* **Navigate** with ⏮ ◀ ▶ ⏭ under the board, the keyboard arrows, Home/End, or by clicking
  a move in the list. **Take back** (Ctrl+Z) undoes the shown move, **Reset** starts a new game,
  and **Flip** (F) turns the board.
* **Load a game or position**: paste a FEN into the field and press Enter, or click **Paste…**
  for a whole PGN. On Chess.com use *Share → PGN → Copy PGN*; on Lichess use *Share & export*.
  Lichess game links (`lichess.org/abcd1234`) and analysis links download automatically.
  Chess.com links can't be downloaded directly, so copy the PGN there.
* **Set up a position**: **Clear** (or **✎ Edit**) shows a piece palette under the board.
  Click squares to place the chosen piece; right-click removes one. Set the side to move and
  castling rights in the Position section. Problems such as a missing king are shown in red.
* **Review**: open the **Review** tab and press **Review game**. A loading screen with
  progress appears, then you get the accuracy per side, counts per category, a badge on
  each move in the list and on the board, and a move-by-move table.
* On narrow windows the right column becomes a drawer behind **☰**.

## Chess.com games (unofficial)

**Games** (the fourth section) downloads your **public** Chess.com games through Chess.com's public API.
Type your username and click **Sync**: no password, no login, and Ihatechess never asks for one.
Ihatechess is not affiliated with or endorsed by Chess.com.

* Only finished games are fetched (the public archives contain no games in progress), so fair play is unchanged.
* Games are saved on your PC in `library.sqlite3` in the Ihatechess data folder
  (Windows: `%LOCALAPPDATA%\ChessVision\chessvision\`), so they stay available **offline**. Delete that file to remove them.
* Syncing again fetches only the current month (finished months never change).
* Select a game and click **Analyse this game** (or double-click it): it opens on the board and the review starts.
* Chess960 and other variants are skipped. If Chess.com is unreachable, the status line says so and your saved games stay.

## Coach (works offline)

**Coach** (the fifth section) explains mistakes instead of only showing numbers. Stockfish on your PC finds them;
the coach says *why* each one hurts (a piece left hanging, a mate allowed or missed, material missed, a
positional slip) and what to play instead, in its own voice.

* **Coaches:** Pip (beginners), Professor Wren (detailed teaching), Ida Storm (attack), Atlas (strategy),
  Sol Marín (endgames), Blitz Kade (tactics), Maestro Vale (piece quality), Nora Bright (fundamentals),
  Quinn (precision), Lian (prophylaxis), Jo Spark (dynamic play) and Mira Calc (calculation). All are
  original characters. Free includes Pip and Professor Wren; the others are part of Pro.
* **The game on the board:** review a game (Review section); the coach explains its biggest mistakes.
* **Your games:** after syncing (Games section), *Analyse my recent games* finds your recurring mistakes, your
  weakest openings and your accuracy per month, writes a report (saved, available offline) and builds training
  positions from your own games: pick one and click *Practise this position*.
* Small inaccuracies are left out on purpose: the coach talks about mistakes that cost games.

## Free and Pro

Free keeps the core: board, Stockfish analysis, arrows, evaluation bar, PGN/FEN/Lichess import, the full move
review and coach explanations for the game on the board (coaches Pip and Professor Wren).
**Pro** ($4.99 a month or $39.99 a year) adds Chess.com sync, all coaches, reports across your games
(recurring mistakes, openings, progress, training) and, later, AI conversations with a coach.

* **Early access:** Pro is not on sale yet: Premium arrives in update 2.1 for a fixed price. Until then every
  copy has the Pro features (the Pro section says so).
* A Pro licence is a signed key, checked on your PC (works offline). Paste it in the Pro section.
* For the developer: `python tools/licence_tool.py keygen <path outside the project>` makes the signing key and
  writes the public half into `src/chessvision/pro/keys.py`; `issue` makes licence keys. Sales open when
  `SALES_OPEN = True` and `BUY_URL` is set there, after the steps in `docs/2.0/business-and-launch.md`.

## Loading screens and your pictures

While the app starts, and while a game is being analysed, an animated loading
screen appears. It shows your pictures with a slow zoom, a knight hopping
around a mini board, fun facts and tips, and a scrolling banner of names.
Click it to skip once loading is done.

* **Pictures**: put `.jpg`/`.png` files in the `gallery` folder. The caption
  is the file name, so rename `picture-1.jpg` to `Magnus Carlsen.jpg` to
  caption it. Files named like `picture-1` or `IMG_2041` show no caption.
  Without pictures of your own, it shows the openly licensed photos and memes in
  `assets/photos` (see [CREDITS.md](CREDITS.md)).
* **Banner**: edit `gallery/banner.txt` (one name per line).
* **Facts**: `src/chessvision/funfacts.py`.
* Turn it off with `"ui": {"show_splash": false}` in `config.json` or `--no-splash`.

The banner is a fan tribute and uses plain text names, not channel logos.
Pictures in `gallery/` belong to their photographers and artists; they are
kept out of git on purpose.

![Loading screen without pictures](docs/loading_screen.png)

## Windows installer, updates and crash reports

* **Install:** `Ihatechess-Setup.exe` from the [Download page](https://miner707707.github.io/ihatechess/download/)
  installs for your user only (no admin rights), adds Ihatechess to the Start Menu and, if you keep the box
  ticked, the desktop. Uninstall it in Settings → Apps. Your settings, games and reports stay in your user folder.
* **Updates (online):** when Ihatechess starts it asks the website whether a newer version exists. If so it
  offers to download it, checks the download's SHA-256 against the published one and only then runs the
  installer. Turn it off with `"ui": {"check_updates": false}` in `config.json`.
* **Crash reports:** if something goes wrong while the app runs, it shows a message and saves the details in
  `crash-reports` in the data folder, instead of closing.
* The installer is built by the Website workflow (`installer/Ihatechess.iss`, Inno Setup) from every commit.

## Windows .exe

**Get it:** the [Download page](https://miner707707.github.io/ihatechess/download/) has the latest `Ihatechess.exe`, built from this
repository by the Website workflow (`.github/workflows/pages.yml`).

**Run it:** double-click `Ihatechess.exe`. It opens in its own window, with no console and no browser.
It does not need Python. Settings and logs go to `%LOCALAPPDATA%\ChessVision\chessvision\`, so the
.exe can live in any folder. Put Stockfish (`stockfish*.exe`) next to it, or pick it in Settings → Engine.

**Rebuild it:** on a Windows PC, double-click `build.bat`. It finds (or asks you to install)
Python 3.11+, installs the pinned packages into `.buildenv\`, runs PyInstaller with
`Ihatechess.spec`, copies `Ihatechess.exe` here and removes `build\`, `dist\` and `.buildenv\`.
Run `build.bat --keep-env` (from a Command Prompt) to keep `.buildenv\` and make the next build faster.

**Known risks**
- The .exe can only be built on Windows: PyInstaller does not cross-compile.
- Unsigned PyInstaller programs are sometimes flagged by antivirus or SmartScreen as a false
  positive. Click "More info → Run anyway", or sign the .exe with a code-signing certificate.
- One-file .exe: each start unpacks itself to a temp folder, so it takes a few seconds before the
  splash appears. The file is large (about 180 MB) because it carries Qt, OpenCV and scikit-learn.
- No WebView2 needed: the app uses Qt's own native window, not a browser engine.

## Contents
1. [Install on Windows](#1-install-on-windows)
2. [Install on macOS](#2-install-on-macos)
3. [Get Stockfish and set its path](#3-get-stockfish-and-set-its-path)
4. [First run: calibrate the board region](#4-first-run-calibrate-the-board-region)
5. [Piece recognition: calibrate, collect samples, train, verify](#5-piece-recognition)
6. [Using the app](#6-using-the-app)
7. [How the numbers are computed](#7-how-the-numbers-are-computed)
8. [Running the tests](#8-running-the-tests)
9. [Known limitations](#9-known-limitations)
10. [Project layout and design choices](#10-project-layout-and-design-choices)

---

## 1. Install on Windows

1. Install **Python 3.11 or newer** from <https://www.python.org/downloads/windows/>.
   In the installer, tick **"Add python.exe to PATH"**.
2. Open **PowerShell** and go to the project folder:
   ```powershell
   cd C:\path\to\chessvision
   ```
3. Create a virtual environment and install the app:
   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   pip install -e . --no-deps
   ```
   If PowerShell refuses to run `Activate.ps1`, first run
   `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.
4. Start it:
   ```powershell
   python -m chessvision
   ```

Display scaling (125 %, 150 %, mixed monitors) is handled automatically; see
[Section 10](#coordinates-and-dpi).

## 2. Install on macOS

1. Install Python 3.11+ (from <https://www.python.org/downloads/macos/> or
   `brew install python@3.12`).
2. In Terminal:
   ```bash
   cd /path/to/chessvision
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   pip install -e . --no-deps
   python -m chessvision
   ```
3. **Screen Recording permission.** The first capture triggers a macOS prompt.
   Open **System Settings → Privacy & Security → Screen Recording**, enable the
   app you launched from (Terminal, iTerm, VS Code, or the bundled app), then
   **quit and restart it**. Without this permission macOS returns blank images.
   The app detects that and shows a reminder.

## 3. Get Stockfish and set its path

Stockfish is a separate program (GPLv3). Download it from the official site:
<https://stockfishchess.org/download/>.

* **Windows:** download the build for your CPU (if unsure, use "AVX2"; very old
  CPUs need "x86-64"). Unzip it, for example to `C:\Program Files\stockfish\`.
* **macOS:** `brew install stockfish` (installs to `/opt/homebrew/bin/stockfish`)
  or download the macOS build from the site.

The app looks for Stockfish on `PATH`, in Homebrew and `/usr/local/bin`, in
`/usr/games`, and in `Program Files\stockfish*\` and `Downloads\stockfish*\` on
Windows. To point at a specific binary:

* In the app: **Engine settings… → Browse…**, then **Test**. Test runs the binary
  and completes the UCI handshake.
* From the command line: `python -m chessvision engine-check "C:\path\to\stockfish.exe"`
* Or set `"engine": {"path": "..."}` in `config.json` (see [Section 6](#settings-file)).

Developed and tested with **Stockfish 19** (built from the `sf_19` tag);
Stockfish 16–18 work the same way.

## 4. First run: calibrate the board region

1. Open the chess site, or the board you want to analyse, and leave it visible.
2. Click **⌖ Calibrate board region**. The screen dims. Drag a rectangle around
   the board. A little margin is fine, but include all 64 squares. Esc cancels.
3. The app looks for the 8×8 grid inside the rectangle. If it can't find it
   (unusual themes, 3D boards, a heavy board border), it opens **Adjust
   corners**: drag the four red handles onto the board's outer corners until
   the green grid lines up with the squares. The corners are saved; calibrate
   again to go back to automatic detection.
4. Choose **I play White / I play Black**. This sets which side is at the
   bottom. **⇅ Flip board** overrides it, for example when you flip the board
   on the site.

The region is saved to `config.json` and reloaded on start. If you move or
resize the browser window, the app first re-finds the board *inside* the
region. If the board has left the region, the status says
**Board not found: recalibrate** and you drag a new rectangle.

## 5. Piece recognition

Recognition needs to see the piece style you use once. There are two methods.

### 5a. Template matching (default, quickest)

1. Set up the **starting position** on the board (start a new game, open an
   analysis board, or reset), with the side you chose at the bottom.
2. Click **Capture piece set (start position)**. The app learns all 12 pieces
   from that one screenshot, plus the empty squares, and saves them as the piece
   set named in `recognition.piece_set` (default `default`).
3. Click **▶ Start screen sync**.

Templates ignore the square colours, so a piece set usually carries over to
other board themes that use the same pieces. If you change the *piece* style on
the site, capture a new set. To keep several sets, change
`recognition.piece_set` in `config.json` to a new name, then capture.

From the command line, using a screenshot of the start position:
```bash
python -m chessvision calibrate-pieces start.png --name lichess-cburnett
```

### 5b. Validate and correct

The **Detected position** preview shows what the app currently sees. Squares
with low confidence have a red outline. **Click any square to correct it.**
The correction is applied to the game straight away and the square's image is
saved as a labelled training sample in `<data dir>/samples/<label>/`.

### 5c. Machine-learning model (for difficult piece sets)

Use this when templates are not reliable, for example with very stylised or 3D
pieces, or streams with heavy compression.

1. **Collect samples.** Any of:
   * corrections you make in the preview (saved automatically),
   * **Capture piece set** (also saves its 64 squares as samples),
   * screenshots with a known position:
     ```bash
     # one screenshot (FEN can be just the placement field)
     python tools/generate_training_data.py --image shot.png --fen "r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R"
     # many screenshots: CSV with image,fen,orientation[,x,y,w,h]
     python tools/generate_training_data.py --manifest shots.csv
     ```
     Add `--black-bottom` when Black is at the bottom of the screenshot, and
     `--rect x,y,w,h` if the board cannot be found automatically.
2. **Review labels**: `python tools/label_squares.py` (or **Label samples…** in
   the app) shows every crop with a drop-down to fix its label.
3. **Train**:
   ```bash
   python tools/train_classifier.py --name mypieces              # ML model
   python tools/train_classifier.py --name mypieces --templates  # or a template set from the same samples
   ```
   It holds out 20 % of the samples, prints that accuracy and any confusions,
   then trains on everything and saves to `<data dir>/models/mypieces.joblib`
   (or `piece_sets/mypieces.npz`).
4. **Select it**: in `config.json` set `"recognition": {"method": "ml", "piece_set": "mypieces"}`.
5. **Verify** on screenshots that were *not* used for training:
   ```bash
   python tools/eval_recognizer.py --manifest test_shots.csv --method ml --piece-set mypieces
   ```
   This prints per-image square accuracy, the squares it got wrong and the
   lowest confidence.

The model is a scikit-learn **extra-trees** classifier on background-normalised
square features. It is small and fast on a CPU, and handles the class imbalance
of chess (many empty squares, two queens). In testing it beat SVM, logistic
regression and an MLP on board themes it had not seen. A CNN in PyTorch would
add a very large dependency for little gain on flat 2D piece sets.

*Data directory:* `%LOCALAPPDATA%\ChessVision\chessvision\` on Windows,
`~/Library/Application Support/chessvision/` on macOS,
`~/.local/share/chessvision/` on Linux. Override it with `recognition.data_dir`.

## 6. Using the app

| Control | What it does |
|---|---|
| ▶ Start / ■ Stop screen sync | Starts or stops capture → recognition → tracking → engine. |
| Show / Hide arrows | Hides the arrows; analysis keeps running and the eval bar stays. |
| ⇅ Flip board | Swaps which side is at the bottom. |
| ⌖ Calibrate board region | Drag a rectangle around the board. |
| Adjust corners… | Manual 4-corner fallback. |
| Capture piece set | Learns the pieces from the starting position. |
| I play White/Black | Player colour, which sets the board orientation. |
| White/Black to move | For games picked up mid-way, before the first move is seen. |
| Engine settings… | Stockfish path (with test), depth, time, lines (multi-PV 1–5), threads, hash, review depth. |
| New game | Clears the tracked game. |
| Export PGN… | Saves the game. Includes review annotations if a review has run. |
| Move summary tab | **Analyse game** runs the full review (see below). |
| Status | Capture running (and captures per second), engine state, board recognised, FEN confidence. |

**Overlay.** Arrows show the top 3 moves: best in **bright green**, second in
**blue**, third in **yellow**. Width and opacity are in `config.json`
(`overlay.arrow_width`, `overlay.arrow_opacity`, colours in
`overlay.arrow_colors`). The evaluation bar sits beside the board (left or
right) and shows the score in pawns, or `M3` for mate.

**Tracking.** Each stable position, meaning one seen identically in 2
consecutive captures, is checked against the legal moves from the previous
position, with up to 2 moves allowed between captures. Castling, en passant and
promotion are handled. Positions that no sequence of legal moves can reach are
rejected. If such a position stays on screen for several captures, the app
starts a new game segment from it. Going back up to 4 moves counts as a takeback.
Returning to the starting position starts a new game (unless it is simply a takeback of up to 4 plies). Castling rights, the
en passant square and the move counters come from the move history.

### Settings file
`config.json` lives in `%LOCALAPPDATA%\ChessVision\chessvision\` (Windows),
`~/Library/Application Support/chessvision/` (macOS) or `~/.config/chessvision/`
(Linux). Every threshold used in this README is a key in it. Unknown keys are
ignored, and missing keys fall back to defaults. Start with `--debug` for
verbose logs; the log file is next to the config.

### Command line
```bash
python -m chessvision engine-check [PATH]
python -m chessvision calibrate-pieces start.png --name default [--black-bottom]
python -m chessvision recognize shot.png [--black-bottom]
python -m chessvision review game.pgn [--depth 18]
```

## 7. How the numbers are computed

### Engine strength
Stockfish always runs at full strength: `UCI_LimitStrength=false`, `Skill Level=20`
(`engine/strength.py`), for live analysis, the bot and post-game review. There is
no Elo or difficulty setting, no randomness and no deliberate mistakes. "Best move"
means the engine's top line within the configured time or depth.

### Evaluation and win percentage
Scores are always from **White's point of view**: `+0.35`, `-1.20`, `M3`
(White mates in 3), `-M2` (Black mates in 2). Win percentage uses the Lichess
model, which can be swapped via `analysis.win_prob_model`:

```
win% = 50 + 50 · (2 / (1 + exp(−0.00368208 · cp)) − 1)     (cp clamped to ±1000)
```

### Move categories (`analysis/move_classifier.py`)
**Default since 0.1: Chess.com's published expected-points scale.** Expected points are win% / 100.
A move's "loss" is the drop in expected points: Best = engine's top move, Excellent ≤ 0.02,
Good ≤ 0.05, Inaccuracy ≤ 0.10, Mistake ≤ 0.20, Blunder > 0.20. Brilliant = a good *piece*
sacrifice (best or nearly best; a knight or more given up, found by static exchange and along the
engine's line, including sacrifices the opponent declines; still ≥ +1.00 afterwards; not already
completely winning). Great = the top move when every alternative loses ≥ 0.10. The rules below
describe the older centipawn mode (Settings → Analysis), which is still available.

CPL (centipawn loss) = best eval before the move − eval after it, from the
mover's side, floored at 0 and capped at 1000. A mate in N counts as
±(10000 − N). Rules are applied in this order:

| # | Category | Rule (default thresholds, all in `config.json → analysis`) |
|---|---|---|
| 1 | **Blunder ??** | allows a forced mate that did not exist, or loses a forced mate the mover had |
| 2 | **Brilliant !!** *(heuristic)* | engine's top move, gives up ≥ 2 pawns of material by static exchange, and the mover is still ≥ +1.00 afterwards |
| 3 | **Great !** *(heuristic)* | engine's top move, and the second-best move is ≥ 200 cp worse (only move) |
| 4 | **Book** | position after the move is in the bundled opening list (first 30 plies) |
| 0 | **Forced →** | the mover had only one legal move |
| – | **Missed Win −** | the mover was ≥ +3.00 and is now within ±1.00 |
| – | **Miss ✕** | the opponent's previous move was a Mistake/Blunder/Missed Win and this move loses 50–249 cp instead of punishing it |
| 5 | **Best ★** | engine's top move, or CPL < 10 |
| – | **Excellent ✓✓** | CPL < 25 |
| 6 | **Good ✓** | CPL < 50 |
| 7 | **Inaccuracy ?!** | 50 ≤ CPL < 100 |
| 8 | **Mistake ?** | 100 ≤ CPL < 250 |
| 9 | **Blunder ??** | CPL ≥ 250 |

The spec's Best and Good bands overlapped and left CPL 30–50 without a
category. Here Best is CPL < 10 and Good is CPL < 50. Set `good_max_cpl: 30`
if you prefer; CPL 30–50 then counts as an Inaccuracy.
With `classify_by: "win_pct"`, rules 5–9 use the drop in win percentage
instead (Best ≤ 1, Inaccuracy ≥ 5, Mistake ≥ 10, Blunder ≥ 15 points, the same
steps Lichess uses).

**Already-decided positions**: if the mover was beyond ±600 cp before the move
and is still beyond it on the same side afterwards, the result did not change.
Such moves are labelled Best or Good, never penalised, and **left out of the
CPL and accuracy averages**. A move that throws away a won position (+9 → +1)
is still a blunder.

The round category badges are this app's own drawings. Each one always appears with its
name, so colour is never the only cue.

> **Brilliant and Great are this app's own heuristics.** They are not
> Chess.com's or Lichess's (proprietary) rules and will sometimes disagree
> with them.

### Accuracy
Per move (the Lichess formula, from the mover's side):
```
drop     = max(0, win%_before − win%_after)
accuracy = clamp(103.1668 · exp(−0.04354 · drop) − 3.1669 + 1, 0, 100)
```
A drop of 0 scores 100, 10 points about 64.6, 30 points about 25.8.
**Per player: the plain average** of that player's counted moves. Lichess also
mixes in volatility weighting and a harmonic mean, so results can differ from
Lichess by a few points.

### Estimated performance rating
Average CPL is mapped through this table, with linear interpolation and the
values clamped at both ends. It is a rule of thumb and is **labelled
"estimated"** everywhere it appears.

| ACPL | 10 | 15 | 20 | 25 | 30 | 40 | 50 | 60 | 75 | 90 | 110 | 140 | 180 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Rating | 2700 | 2500 | 2300 | 2150 | 2000 | 1800 | 1600 | 1450 | 1250 | 1050 | 850 | 650 | 400 |

### Opening book
Bundled from the Lichess [`chess-openings`](https://github.com/lichess-org/chess-openings)
dataset (CC0): about 8,000 positions. Rebuild it with `tools/build_openings.py`.

## 8. Running the tests

```bash
pip install -r requirements-dev.txt   # requirements.txt + pytest, pytest-qt
pip install -e . --no-deps
pytest                       # ~200 tests, about a minute
```

* Tests that need Stockfish find it on `PATH` or through `STOCKFISH_PATH`; without
  it they are skipped.
* Vision tests use a built-in synthetic board renderer (Pillow + DejaVu Sans
  chess glyphs) with several themes, both orientations, last-move highlights,
  coordinate labels, blur, noise and different board sizes.
* GUI tests run headless (`QT_QPA_PLATFORM=offscreen` is set automatically).
* Real screen capture, and the full end-to-end scenario (live tracking through
  the overlay), run on a virtual X display on Linux:
  ```bash
  QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1280x900x24 +extension Composite" \
    bash -c 'xcompmgr -n >/dev/null 2>&1 & RUN_E2E=1 pytest tests/test_ui.py tests/test_e2e_gui.py; kill %1'
  ```

What the spec asked to be covered, and where:

| Area | File |
|---|---|
| FEN generation (castling, en passant, counters from history) | `tests/test_chesslogic.py` |
| Move diffing incl. castling, en passant, promotion | `tests/test_chesslogic.py` |
| CPL and category classification (fixed fixtures) | `tests/test_analysis.py` |
| Accuracy formula | `tests/test_analysis.py` |
| Full strength, bot plays the top line | `tests/test_engine.py`, `tests/test_play.py` |
| Animations, illegal-move feedback | `tests/test_board_view.py` |
| PGN export | `tests/test_chesslogic.py` |

**Manual checklist for Windows/macOS** (not testable in CI):
1. Region selector covers every monitor; the selection lands on the right board at 100 %, 125 % and 150 % scaling.
2. Arrows line up with squares on a Retina / high-DPI screen and on a second monitor.
3. Clicks pass through the overlay to the browser.
4. The overlay stays on top of the browser, also on macOS full-screen Spaces.
5. macOS: blank-capture warning appears before the Screen Recording permission is granted; capture works after granting and restarting.
6. Moving the browser window a little inside the region: the board is found again within a second or two.

## 9. Known limitations

### Limits of screen-based recognition
* **Lighting and colour.** On a digital screen "lighting" means display
  effects: night-light or True Tone colour shifts, HDR tone mapping, and
  compressed video (streams) that smears edges and adds blocky noise. The
  recogniser works from colour differences against each square's own
  background, so mild shifts are fine. Strong compression can make white pieces
  on light squares fade. Use the ML model with samples from that source.
  Camera photos of a physical board are **not** supported: perspective,
  shadows and glare need a different pipeline.
* **Piece-set changes.** Templates are tied to one piece style. Changing the
  piece set on the site (or a site update that redraws pieces) makes
  confidence drop and squares go red in the preview. Capture a new piece set
  (or retrain). Board colour themes alone usually carry over.
* **Animations.** While a piece slides, the board shows an in-between state.
  The app only accepts a position after it has been identical in 2 consecutive
  captures (about 0.8 s at the default rate), and it only accepts positions
  that legal moves can reach, so half-drawn moves and dragged pieces are
  ignored. Premoves and very fast bullet sequences can skip a ply; up to 2
  plies between captures are recovered automatically.
* **Highlighted squares.** Last-move, check, selection and premove highlights
  tint whole squares. The background is measured per square from its own
  border, so tints are handled. Arrows or circles drawn *by the site* (or by
  you) over pieces can hide them; clear them, or correct the square in the
  preview. Coordinate letters in square corners are masked out.
* **Partially hidden boards.** Anything covering the board (this app's control
  panel, pop-ups, chat, the mouse cursor over a piece) shows up as a wrong
  square. The app hides its own overlay and panel while capturing a piece set,
  and subtracts its own arrows during live capture, but it cannot see through
  other windows.

### Other limitations
* Wayland (Linux) is not supported, because `mss` cannot capture there. Linux on X11
  needs a compositing window manager, or the transparent overlay shows as black.
* Only flat, axis-aligned 2D boards are detected automatically. Others need
  manual corners, which also support skewed quads.
* The first frame of a game picked up mid-way has no history: castling rights
  are assumed where king and rook are on their home squares, and the side to
  move is a guess (set it with *White/Black to move*; it also corrects itself
  on the first move).
* The rating estimate and the Brilliant/Great labels are heuristics.

## 10. Project layout and design choices

```
src/chessvision/
  appinfo.py            name, version, fair-play text (rename here)
  config.py             dataclasses ⇄ config.json
  log.py                logging setup (--debug)
  capture/              mss grabbing, DPI/coordinate mapping, change detector, sync loop
  vision/               grid detection, square features, template + ML classifiers,
                        sample store, overlay removal, recogniser
  chesslogic/           placements, move diffing, game tracker, PGN export
  engine/               Stockfish discovery/validation, full-strength options, scores, service thread
  analysis/             win %, material/SEE, move classifier, accuracy, rating, openings, review
  ui/                   PyQt6 only: control panel, overlay, dialogs, widgets (+ Qt-free geometry.py)
tools/                  training data, labelling, training, evaluation, opening-book builder
tests/                  pytest suite + synthetic board renderer
```

Everything outside `ui/` is importable and testable without Qt or a display.

**Why python-chess instead of the `stockfish` PyPI package.**
`python-chess` (`chess.engine`) speaks UCI with any engine. It returns
multi-PV lines with typed scores (`Cp`, `Mate`) and a point-of-view helper
(`.white()`), so normalising to White's side and producing "M3" is
trivial. It can stop a running search as soon as a new position arrives, it
raises a specific error when the engine process dies (used to restart it), and
the app needs its move generation, SAN, FEN and PGN code anyway. The `stockfish`
package parses text output, has limited multi-PV and mate handling, and would
still need python-chess alongside it.

**Overlay vs. capture.** The overlay sits over the board, so captures contain
the arrows. Instead of hiding the overlay for every capture (flicker) or
excluding it from capture APIs (that would also hide it from other screen
recorders, which this project avoids), the app renders the same arrows at
capture resolution and inverts the alpha blend
(`board = (captured − α·arrow) / (1 − α)`, α ≤ 0.85). Overlapping arrows are
drawn so alpha never stacks.

<a id="coordinates-and-dpi"></a>**Coordinates and DPI.** The region is stored
in Qt logical pixels. Each Qt screen is paired with the matching `mss` monitor,
and their size ratio gives the scale, which handles 125 %/150 % scaling and
mixed-DPI monitor setups on Windows. On macOS `mss` uses points and returns
Retina-resolution images; the overlay maps image pixels back via the image size.

### Licence
GPLv3 or later (see `LICENSE`). PyQt6 is GPLv3. Stockfish is GPLv3 and is not
bundled; if you distribute a build that includes it, ship its source (or a
link to it) and its licence, as Stockfish's README requires.
