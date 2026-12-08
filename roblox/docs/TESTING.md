# Testing iHateChess on Roblox

## In Roblox Studio (the real test)
1. Open the place (`iHateChess.rbxlx`, or sync with Rojo; see SETUP.md).
2. To run the tests: select **ServerScriptService**, add the attribute `RunTests` (boolean,
   ticked), then press **Play**. The runner `ServerScriptService.Tests.Runner` runs every `*.spec`
   module and prints `PASS name` / `FAIL name: reason` and a total in the **Output** window.
   Without the attribute the tests do not run, so normal play is not slowed down.
3. Two-player check: **Test → Clients and Servers → 2 Players → Start**. Queue Casual on both, play
   a game to checkmate, try resign / draw offer / rematch, and play one game against the AI.

## Outside Studio (what was run while building)
There is no Luau runtime in the build container. What was run there:
* Every `.lua` file compiles under Lua 5.4 (system `liblua5.4`): 30 files, 0 syntax errors.
* `tests/Engine.spec.lua` was run on a small Lua 5.1 interpreter written in Python for this
  purpose; `Elo.spec.lua` and `Progression.spec.lua` were run on Lua 5.4 and on that interpreter.
* The 30 puzzles in `src/server/PuzzleData.lua` were checked with python-chess and Stockfish 16.

Not run anywhere yet: everything that uses Roblox services (UI, remotes, DataStores, MemoryStores,
teleports, lobby). Those need Studio. See STATUS.md for the list.
