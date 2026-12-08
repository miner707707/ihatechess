# iHateChess Roblox: module contract

Every agent codes against this file. Change it only through the lead.

## Rules for all code
* Luau that also parses as **Lua 5.1**: no type annotations, no `continue`, no `+=`, no `//`,
  no string interpolation (backticks), no `if`-expressions. Reason: lets a plain Lua
  runtime syntax-check and test the shared modules outside Studio.
* Requires work in both worlds: `local Board = require(script and script.Parent.Board or "Board")`.
* No global mutable state; modules return tables. Thresholds live in `shared/Config.lua`.
* Server is authoritative: client never decides legality, results, clocks, Elo, XP or currency.
* No Roblox asset IDs are invented. Asset IDs live in `shared/Assets.lua`; an empty string means
  "not uploaded yet" and code must fall back (pieces fall back to Unicode glyph text).
* No real payments are switched on. Developer product / game pass IDs stay 0 until the owner
  sets them (see docs/SETUP.md). Purchases are cosmetic only.

## Layout (Rojo, `default.project.json`)
```
src/shared  -> ReplicatedStorage.Shared   (ModuleScripts)
  Chess/Board.lua      rules, FEN, SAN, draws          (engine agent)
  Chess/Search.lua     alpha-beta AI                   (engine agent)
  Chess/Analysis.lua   move grades + tactic events     (engine agent)
  Config.lua           all tunables, modes, events, titles, cosmetics (lead)
  Assets.lua           asset ids (lead)
  Elo.lua              rating maths                    (server agent)
src/server  -> ServerScriptService.Server
  Main.server.lua, MatchService.lua, Matchmaking.lua, DataService.lua,
  Progression.lua, Puzzles.lua, Shop.lua, Net.lua      (server agent)
  World/Lobby.lua                                      (world agent)
src/client  -> StarterPlayer.StarterPlayerScripts.Client
  Main.client.lua, UI/*.lua, Fx/*.lua                  (client agent)
tests       -> ServerScriptService.Tests  (run in Studio; see docs/TESTING.md)
```

## Chess engine API (`Shared.Chess.Board`)
Squares are integers 0..63, a1 = 0, h1 = 7, a8 = 56. Pieces are strings `"wP" "bK"` etc.
```
Board.new(fen?)            -> pos   (start position if fen nil)
Board.sq("e4") -> 28 ; Board.name(28) -> "e4"
pos.turn                   "w" | "b"
pos:fen()                  -> string
pos:at(sq)                 -> piece string or nil
pos:legalMoves()           -> { move }  move = {from=, to=, piece=, captured=, promo= ("q"/"r"/"b"/"n" or nil),
                                                 castle= ("K"/"Q" or nil), ep= bool}
pos:find(from, to, promo)  -> move or nil   (the only way the server turns client input into a move)
pos:play(move)             pushes; keeps history for repetition and undo
pos:undo()
pos:inCheck()              -> bool (side to move)
pos:attacked(sq, byColor)  -> bool
pos:status()               -> "ongoing" | "checkmate" | "stalemate" | "repetition" | "fifty" | "insufficient"
pos:san(move)              -> "Nxe5+" (call before play)
pos:uci(move)              -> "e7e8q"
pos:clone()                -> pos
```
## Search (`Shared.Chess.Search`)
```
Search.best(pos, opts) -> move, score     opts = {depth=, maxNodes=, yield=function() end}
```
score is centipawns from the side to move; mate = ±(Config.Engine.mateScore - plies).
`opts.yield` is called every ~2000 nodes so the server can `task.wait()`.

## Analysis (`Shared.Chess.Analysis`)
```
Analysis.review(posBefore, move, opts) -> {
  label = "Brilliant"|"Great"|"Best"|"Excellent"|"Good"|"Inaccuracy"|"Mistake"|"Blunder"|"Forced"|"Book",
  cpl = number, bestUci = string, evalBefore = cp, evalAfter = cp (mover POV),
  events = { "BRILLIANT", "BLUNDER", "DOUBLE_FORK", "TRIPLE_FORK", "QUEEN_SAC", "MISSED_MATE",
             "COOKED", "KING_ATTACK", "ONE_JOB", "CHECKMATE" },     -- ids from Config.Events
  threats = { [sq] = emojiKey }   -- emojiKey from Config.Emoji ("scared","dead","sweat","cold","cry")
}
Analysis.publicEvents(posBefore, move) -> same shape but only rule-based, non-engine facts
  (CHECKMATE, KING_ATTACK on check, captures). Used live in ranked so no hidden tactics leak.
```
Grades follow the desktop app's rules (src/chessvision/analysis/move_classifier.py): expected-points
drop with the thresholds in Config.Analysis. Brilliant needs a real sacrifice found by static exchange.

## Network (`ReplicatedStorage.Remotes`, created by `server/Net.lua`)
One RemoteEvent `Action` (client -> server) and one RemoteEvent `State` (server -> client),
plus RemoteFunction `Query` for read-only requests (profile, leaderboard, shop catalogue).
`Action:FireServer(kind, payload)`; server validates kind against a whitelist, payload types and
sizes, and rate-limits per player (Config.Net). Kinds:
`queue{mode,tc}` `cancelQueue` `move{id,from,to,promo}` `resign{id}` `offerDraw{id}` `answerDraw{id,yes}`
`rematch{id}` `playAI{level,tc}` `challenge{userId,tc}` `answerChallenge{fromId,yes}` `spectate{id}`
`leaveMatch` `react{id,emoji}` `puzzleStart{kind}` `puzzleMove{from,to,promo}` `settings{...}`
`equip{itemId}` `buy{itemId}`
`State:FireClient(player, kind, payload)` kinds:
`profile` `queue` `matchStart{id,white,black,fen,tc,color,ranked,mode,spectator}`
`move{id,uci,san,fen,clocks={w,b},events,threats,label}` `drawOffer` `matchEnd{id,result,reason,ratings,review}`
`challenge{from,tc}` `puzzle{fen,goal,rating}` `puzzleResult` `toast{text}` `reaction{id,from,emoji}`
In ranked, `move.events/threats/label` carry only `Analysis.publicEvents`; the full review is sent in `matchEnd.review`.
