# iHateChess on Roblox: status

Last updated 2026-12-08. Branch `roblox`. Nothing has been run inside Roblox Studio yet.

## What exists
| Part | Files | How it was checked |
|---|---|---|
| Chess rules (all of them: castling, en passant, promotion, check, mate, stalemate, repetition, 50-move, insufficient material) | `src/shared/Chess/Board.lua` | Perft counts match the published numbers (start to depth 4, Kiwipete 3, position 3 to 4). 32 random games, 8,928 positions compared with python-chess: 0 differences. |
| Engine (alpha-beta + quiescence) and 4 AI levels | `Search.lua`, `Config.Engine` | Specs (finds mates, takes hanging pieces). Speed in real Luau not measured. |
| Move grades and reaction events (Brilliant, Blunder, forks, queen sac, missed mate, cooked, king attack, one job, checkmate) | `Analysis.lua` | Specs. Brilliant and Great are not covered by a test. |
| Elo, ranks, titles, XP, coins, daily challenges, seasons | `src/shared/Elo.lua`, `src/server/Progression.lua` | 30 specs pass. |
| Server: matches, clocks, ranked/casual/bullet/blitz/rapid, AI, friend challenge, spectate, rematch, draw offers, disconnect grace | `src/server/MatchService.lua`, `Matchmaking.lua` | Code review only (needs Roblox services). |
| Saving, leaderboards, shop (coins only), daily puzzle, puzzle rush (30 puzzles) | `DataService.lua`, `Leaderboard.lua`, `Shop.lua`, `Puzzles.lua`, `PuzzleData.lua` | Puzzles checked with python-chess + Stockfish 16. The rest: code review only. |
| Client UI: menu, 2D board, match screen, replay/highlights, puzzles, effects | `src/client/` | Code review only. |
| 3D lobby with chess tables, leaderboard wall, prompts | `src/server/World/Lobby.lua` | Code review only. |
| Promo art | `promo/` | Looked at by eye. |

Totals: 69 specs pass, 0 fail, on a Lua 5.1 interpreter (not Luau). All 30 Lua files compile with 0 syntax errors.

## Reviews done
- Security review: 3 high and 6 medium findings. Fixed: games under 6 plies pay no Elo or rewards (stops alt-account farming), temporary profiles cannot play ranked or touch the leaderboard, no action works before the profile loads, rush XP capped at 60 solves a day, challenge spam cooldown (5s), rejoin-while-saving race, and a game result for a player who is on another server is queued and applied on their next join (so leaving cannot dodge a ranked loss).
- Integration review: 2 bugs and 6 risks. Fixed: stale place file, negative Studio test UserIds rejected, ~14s load delay in Studio, tests slowing every Play, move list wiped on resync, client clock ticking for the bot, "Rush over" popup after Exit, lobby table stuck when a game cannot start.

## Known gaps (not fixed)
- A result queued for a player who is on another server is applied when they next join, not straight away. The game stats (forks, brilliants) of that game are not queued.
- Server shutdown does not settle games in progress.
- `DataService.save` can overwrite newer data if this server's lock went stale (autosave stalled 6+ minutes).
- Friend and lobby games pay the same coins/XP as AI games (only very short games are blocked).
- Engine has no transposition table and does not see repetition draws while searching.
- No opening book, so the "Book" grade never appears.

## You still need to do (in Studio)
1. Open `iHateChess.rbxlx` (File → Open from File), then File → Save to Roblox As → Place1.
2. Game Settings → Security: turn on **Enable Studio Access to API Services** (needed for saving and leaderboards).
3. Upload the piece images and sounds in `assets/` and paste the ids into `src/shared/Assets.lua` (see SETUP.md). Until then pieces show as letters/glyphs and there is no sound.
4. Run the tests once (see TESTING.md) and play a 2-player test.
5. Do not publish or turn on Robux products yet. Every shop item costs coins only; Robux product ids are 0 on purpose.
