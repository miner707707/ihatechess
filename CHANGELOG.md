# Changelog

## 2.0.0: the release update

- **Follow [@chesshatei on TikTok](https://www.tiktok.com/@chesshatei)** for updates.
- **Coming in 2.2:** Premium (Pro) for a fixed price. Until then every Pro feature is free (early access).

- **Chess.com games (unofficial):** sync your public game history by username (no password), saved on your PC
  and available offline; open any game for analysis. Lichess can be added later as another game source.
- **Coach:** explains mistakes in plain words (a piece left hanging, a mate allowed or missed, material missed,
  a positional slip) with the better move, in the voice of one of twelve original coaches; reports across your
  games (recurring mistakes, weakest openings, accuracy per month) and training positions from your own games.
- **Pro:** signed licence keys checked on your PC; Free vs Pro screen. Pro is not on sale yet, so every copy
  has the Pro features for now (early access).
- **Desktop app:** Windows installer (Start Menu, desktop shortcut, clean uninstall), update check with a
  SHA-256-verified installer, crash reports instead of sudden exits.

### Earlier in 2.0 development

- Website: the Download buttons now give real files (`Ihatechess.exe` and both 1.0 zips), built from each commit
  by the Website workflow; no GitHub release needed. The live check (`tools/browser_test.py --url`) tests them.
- Website: openly licensed photos and three original memes, animations re-created from the 8B design without
  libraries (`site/assets/motion.css`, `motion.js`; off for "reduce motion"), finer type.
- App: with no pictures in `gallery/`, the loading screens show the licensed photos in `assets/photos`.
- README banner and layout; `CREDITS.md` lists every third-party part and photo.

## 1.0.0

**Play**
- **Play vs bot**: Stockfish plays the side at the top of the board at full strength (its top line after a
  fixed 2-second think); flip the board to swap sides. Take back undoes its reply and your move.
- Move animations through one queue: slides, captured pieces fade and shrink, castling moves king and rook,
  en passant, promotion pop. An illegal move slides back and its square flashes red.
- Turn indicator under the board ("Your move", a pulsing "Bot is thinking…", checkmate or draw).
- The opening name is shown while you play. **Space** plays the best move.

**Engine**
- Always full strength (Skill Level 20). The Elo/difficulty setting is gone.

**Look and settings**
- *Reduce motion* (Settings → Board) replaces *Animate moves*; the system's reduce-motion setting counts too.
- Hover states on checkboxes, fields and fold buttons; side-panel pages fade in.

**Fixes**
- Ticked checkboxes looked empty (and part of the theme was missing) when the app's folder path contains a
  space or an accent, for example a Windows user name.
- Ticking an impossible castling box, or the side to move that was already selected, wiped the game's moves.
  Impossible castling boxes are now greyed out.
- The bot could stop after edit mode, play into a game while screen sync ran, or keep "thinking" after the
  engine crashed. You can no longer move for the bot with Play best move.
- Fun fact: the increment clock is named after Fischer.

**Mobile / browser**
- The browser version now runs Stockfish 19 (lite build, 1.7 MB) instead of Stockfish 10. The full 94 MB build
  needs special server headers and is too big for phones. Review grades are unchanged.

**Install and build**
- Start scripts install the pinned `requirements.txt`; developer tools are in `requirements-dev.txt`.
- The Desktop shortcut starts the app without a console window. `build.bat` cleans up `.buildenv`
  (keep it with `--keep-env`).

**Website**
- `site/`: Home, Features, Download, Play in browser, Fair play, About & credits, Licence, Privacy, 404;
  deployed to GitHub Pages by `.github/workflows/pages.yml`.

## 0.1.0 (first release)

**Board and analysis**
- Playable board: drag-and-drop or tap-tap for both sides, promotion picker, sliding move animations.
- Stockfish analysis as you go: top 3 moves as arrows (green, blue, yellow; can be hidden), evaluation bar,
  "Play best move", think time, back/forward/first/last, take back, reset, flip.
- Game Analysis card: load from PGN, FEN or a Lichess link, paste or upload a .pgn file, then **Analyse**.
- Set up any position: clear board, piece palette, side to move, castling rights.

**Review (Blunder to Brilliant)**
- Grading on Chess.com's published expected-points scale: Best, Excellent (≤ 0.02), Good (≤ 0.05),
  Inaccuracy (≤ 0.10), Mistake (≤ 0.20), Blunder (> 0.20).
- Brilliant = a good piece sacrifice: best or nearly best, a piece really given up (also when the
  opponent declines it or it is taken later in the line), better position afterwards, and not already
  completely winning. Great = the only good move. Plus Book, Forced, Miss and Missed Win.
- Accuracy per side, estimated performance, badges in the move list and on the board, move-by-move table,
  annotated PGN export.

**Look**
- New name **Ihatechess** with a winged-king logo, cream/espresso design, Lucide icons.
- Settings: 4 board colour themes (Green default) and 10 freely licensed piece designs (Celtic default),
  coordinates, animations, arrows, grading mode, loading screen. About page with all credits.
- Animated loading screens with your pictures and chess fun facts; photo credits moved to About.

**Also**
- Screen sync (read a board from the screen and draw arrows over it) from earlier builds.
- Mobile version (web page that works on phones and desktops).
- Double-click launchers for Windows and macOS.

## Planned for the next update
- Mobile: Lichess game links (needs a small download relay), photo slideshow, position editor.
- Desktop: one-file installer (.exe / .app) so Python isn't needed; signed builds.
- Sounds for moves and captures; move-by-move "coach" explanations.
- Opening explorer and saving reviewed games to a library.
- Real-device checks of screen sync on Windows (125 %/150 % scaling) and macOS.
