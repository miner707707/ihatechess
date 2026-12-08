-- Engine specs: rules (perft + targeted), search and analysis.
-- Loads in Roblox (ServerScriptService.Tests) and in plain Lua 5.1 (tests/run_plain.lua).
local Shared = script and game:GetService("ReplicatedStorage").Shared
local Board = require(Shared and Shared.Chess.Board or "Board")
local Search = require(Shared and Shared.Chess.Search or "Search")
local Analysis = require(Shared and Shared.Chess.Analysis or "Analysis")
local Config = require(Shared and Shared.Config or "Config")

local START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
local KIWIPETE = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq -"
local POS3 = "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - -"

-- Studio kills scripts that run ~10s without yielding; perft runs ~200k nodes.
local yieldCount = 0
local function perft(pos, depth)
	local moves = pos:legalMoves()
	if depth == 1 then
		yieldCount = yieldCount + 1
		if task and yieldCount % 2000 == 0 then
			task.wait()
		end
		return #moves
	end
	local n = 0
	for i = 1, #moves do
		pos:make(moves[i])
		n = n + perft(pos, depth - 1)
		pos:unmake()
	end
	return n
end

local function playUci(pos, list)
	for _, u in ipairs(list) do
		local m = pos:find(Board.sq(u:sub(1, 2)), Board.sq(u:sub(3, 4)), u:sub(5, 5) ~= "" and u:sub(5, 5) or nil)
		assert(m, "illegal test move " .. u)
		pos:play(m)
	end
end

local function move(pos, u)
	return pos:find(Board.sq(u:sub(1, 2)), Board.sq(u:sub(3, 4)), u:sub(5, 5) ~= "" and u:sub(5, 5) or nil)
end

local function has(list, x)
	for _, v in ipairs(list) do
		if v == x then
			return true
		end
	end
	return false
end

return function(t)
	-- Perft (standard published counts).
	local function perftCase(name, fen, counts)
		t.test("perft " .. name, function()
			local pos = Board.new(fen)
			for d, want in ipairs(counts) do
				t.eq(perft(pos, d), want, name .. " depth " .. d)
			end
			t.eq(pos:fen(), Board.new(fen):fen(), "perft leaves the position unchanged")
		end)
	end
	perftCase("start", nil, { 20, 400, 8902, 197281 })
	perftCase("kiwipete", KIWIPETE, { 48, 2039, 97862 })
	perftCase("position 3", POS3, { 14, 191, 2812, 43238 })

	t.test("squares", function()
		t.eq(Board.sq("a1"), 0)
		t.eq(Board.sq("h1"), 7)
		t.eq(Board.sq("a8"), 56)
		t.eq(Board.sq("e4"), 28)
		t.eq(Board.name(28), "e4")
		t.eq(Board.sq("z9"), nil, "bad square name")
	end)

	t.test("fen round trip", function()
		t.eq(Board.new():fen(), START)
		t.eq(Board.new(KIWIPETE):fen(), KIWIPETE .. " 0 1")
		local f = "rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3"
		t.eq(Board.new(f):fen(), f)
		t.eq(Board.new("4k3/8/8/8/8/8/8/R3K3 b Q - 12 40"):fen(), "4k3/8/8/8/8/8/8/R3K3 b Q - 12 40")
	end)

	t.test("at, turn, play and undo", function()
		local pos = Board.new()
		t.eq(pos:at(Board.sq("e1")), "wK")
		t.eq(pos:at(Board.sq("e4")), nil)
		t.eq(pos.turn, "w")
		playUci(pos, { "e2e4" })
		t.eq(pos:fen(), "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1")
		t.eq(pos.turn, "b")
		pos:undo()
		t.eq(pos:fen(), START)
	end)

	t.test("clone is independent", function()
		local a = Board.new()
		local b = a:clone()
		playUci(b, { "e2e4" })
		t.eq(a:fen(), START)
		b:undo()
		t.eq(b:fen(), START, "clone keeps history for undo")
	end)

	t.test("castling allowed both sides", function()
		local pos = Board.new("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
		local k = move(pos, "e1g1")
		local q = move(pos, "e1c1")
		t.ok(k and k.castle == "K", "O-O")
		t.ok(q and q.castle == "Q", "O-O-O")
		t.eq(pos:san(k), "O-O")
		t.eq(pos:san(q), "O-O-O")
		pos:play(k)
		t.eq(pos:fen(), "r3k2r/8/8/8/8/8/8/R4RK1 b kq - 1 1")
		pos:undo()
		pos:play(q)
		t.eq(pos:fen(), "r3k2r/8/8/8/8/8/8/2KR3R b kq - 1 1")
	end)

	t.test("no castling through or out of check", function()
		local through = Board.new("r3kr2/8/8/8/8/8/8/R3K2R w KQq - 0 1")
		t.eq(move(through, "e1g1"), nil, "f1 attacked")
		t.ok(move(through, "e1c1"), "queen side still fine")
		local inCheck = Board.new("4r1k1/8/8/8/8/8/8/R3K2R w KQ - 0 1")
		t.eq(move(inCheck, "e1g1"), nil, "in check")
		t.eq(move(inCheck, "e1c1"), nil, "in check")
		local bAttacked = Board.new("1r2k3/8/8/8/8/8/8/R3K2R w KQ - 0 1")
		t.ok(move(bAttacked, "e1c1"), "b1 attacked does not stop O-O-O")
		local blocked = Board.new("4k3/8/8/8/8/8/8/RN2K2R w KQ - 0 1")
		t.eq(move(blocked, "e1c1"), nil, "b1 occupied")
	end)

	t.test("castling rights lost by king move and rook capture", function()
		local pos = Board.new("r3k2r/8/8/8/8/8/1B6/R3K2R w KQkq - 0 1")
		playUci(pos, { "b2h8" })
		t.eq(pos:fen(), "r3k2B/8/8/8/8/8/8/R3K2R b KQq - 0 1")
		local p2 = Board.new("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
		playUci(p2, { "e1f1", "a8b8", "f1e1" })
		t.eq(p2:fen(), "1r2k2r/8/8/8/8/8/8/R3K2R b k - 3 2")
		t.eq(move(p2, "e8c8"), nil, "black queen side gone after rook moved")
	end)

	t.test("en passant", function()
		local pos = Board.new("rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3")
		local ep = move(pos, "e5f6")
		t.ok(ep and ep.ep == true and ep.captured == "bP", "ep move")
		t.eq(move(pos, "e5d6"), nil, "d-pawn did not just double-step")
		t.eq(pos:san(ep), "exf6")
		pos:play(ep)
		t.eq(pos:at(Board.sq("f5")), nil, "captured pawn removed")
		t.eq(pos:at(Board.sq("f6")), "wP")
		pos:undo()
		t.eq(pos:at(Board.sq("f5")), "bP", "undo puts it back")
	end)

	t.test("en passant that exposes the king is illegal", function()
		local pos = Board.new("8/8/8/KPp4r/8/8/8/4k3 w - c6 0 1")
		t.eq(move(pos, "b5c6"), nil)
	end)

	t.test("promotion", function()
		local pos = Board.new("8/P7/8/8/8/8/8/k6K w - - 0 1")
		local n = 0
		for _, m in ipairs(pos:legalMoves()) do
			if m.promo then
				n = n + 1
			end
		end
		t.eq(n, 4, "q r b n")
		t.eq(move(pos, "a7a8"), nil, "promotion needs a piece")
		local q = move(pos, "a7a8q")
		t.eq(pos:san(q), "a8=Q+")
		t.eq(pos:uci(q), "a7a8q")
		t.eq(pos:san(move(pos, "a7a8n")), "a8=N")
		pos:play(q)
		t.eq(pos:at(Board.sq("a8")), "wQ")
		pos:undo()
		t.eq(pos:at(Board.sq("a7")), "wP")
	end)

	t.test("san basics and disambiguation", function()
		local pos = Board.new()
		t.eq(pos:san(move(pos, "g1f3")), "Nf3")
		t.eq(pos:san(move(pos, "e2e4")), "e4")
		local cap = Board.new("rnbqkbnr/ppp1pppp/8/3p4/4P3/8/PPPP1PPP/RNBQKBNR w KQkq d6 0 2")
		t.eq(cap:san(move(cap, "e4d5")), "exd5")
		local rooks = Board.new("7k/R7/8/8/8/8/8/R3K3 w - - 0 1")
		t.eq(rooks:san(move(rooks, "a1a4")), "R1a4")
		t.eq(rooks:san(move(rooks, "a7a4")), "R7a4")
		local knights = Board.new("7k/8/8/8/8/8/8/1N1NK3 w - - 0 1")
		t.eq(knights:san(move(knights, "b1c3")), "Nbc3")
		t.eq(knights:san(move(knights, "d1c3")), "Ndc3")
		local queens = Board.new("7k/8/8/8/Q1Q5/8/Q7/4K3 w - - 0 1")
		t.eq(queens:san(move(queens, "a4b3")), "Qa4b3")
		local mate = Board.new("rnbqkbnr/pppp1ppp/8/4p3/6P1/5P2/PPPPP2P/RNBQKBNR b KQkq g3 0 2")
		t.eq(mate:san(move(mate, "d8h4")), "Qh4#")
		local check = Board.new("4k3/8/8/8/8/8/8/R3K3 w - - 0 1")
		t.eq(check:san(move(check, "a1a8")), "Ra8+")
	end)

	t.test("find rejects illegal input", function()
		local pos = Board.new()
		t.eq(move(pos, "e2e5"), nil)
		t.eq(move(pos, "e7e5"), nil, "not your piece")
		t.eq(pos:find(-1, 99), nil)
	end)

	t.test("check and attacked", function()
		local pos = Board.new("rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3")
		t.ok(pos:inCheck(), "in check")
		t.ok(pos:attacked(Board.sq("e1"), "b"))
		t.ok(not pos:attacked(Board.sq("a5"), "w"))
	end)

	t.test("checkmate and stalemate", function()
		t.eq(Board.new("rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3"):status(), "checkmate")
		t.eq(Board.new("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1"):status(), "stalemate")
		t.eq(Board.new():status(), "ongoing")
	end)

	t.test("fifty-move rule", function()
		t.eq(Board.new("4k3/8/8/8/8/8/8/R3K3 w - - 100 80"):status(), "fifty")
		local pos = Board.new("4k3/8/8/8/8/8/8/R3K3 w - - 99 80")
		t.eq(pos:status(), "ongoing")
		playUci(pos, { "a1a2" })
		t.eq(pos:status(), "fifty")
	end)

	t.test("checkmate beats the fifty-move rule", function()
		t.eq(Board.new("R6k/8/6K1/8/8/8/8/8 b - - 100 90"):status(), "checkmate")
	end)

	t.test("insufficient material", function()
		t.eq(Board.new("4k3/8/8/8/8/8/8/4K3 w - - 0 1"):status(), "insufficient")
		t.eq(Board.new("4k3/8/8/8/8/8/8/4KN2 w - - 0 1"):status(), "insufficient")
		t.eq(Board.new("4k3/8/8/8/8/8/8/4KB2 w - - 0 1"):status(), "insufficient")
		t.eq(Board.new("2b1k3/8/8/8/8/8/8/4KB2 w - - 0 1"):status(), "insufficient", "same-colour bishops")
		t.eq(Board.new("3bk3/8/8/8/8/8/8/4KB2 w - - 0 1"):status(), "ongoing", "opposite bishops")
		t.eq(Board.new("3nk3/8/8/8/8/8/8/4KN2 w - - 0 1"):status(), "ongoing", "N v N can mate")
		t.eq(Board.new("4k3/8/8/8/8/8/8/4KNN1 w - - 0 1"):status(), "ongoing", "two knights")
		t.eq(Board.new("4k3/8/8/8/8/8/4P3/4K3 w - - 0 1"):status(), "ongoing")
	end)

	t.test("threefold repetition", function()
		local pos = Board.new()
		playUci(pos, { "g1f3", "g8f6", "f3g1", "f6g8", "g1f3", "g8f6", "f3g1" })
		t.eq(pos:status(), "ongoing")
		playUci(pos, { "f6g8" })
		t.eq(pos:status(), "repetition")
	end)

	t.test("repetition ignores an en passant square nobody can use", function()
		local pos = Board.new()
		playUci(pos, { "e2e4", "b8c6", "g1f3", "c6b8", "f3g1", "b8c6", "g1f3", "c6b8" })
		t.eq(pos:status(), "ongoing")
		playUci(pos, { "f3g1" })
		t.eq(pos:status(), "repetition")
	end)

	t.test("lost castling rights make a different position", function()
		local pos = Board.new("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
		playUci(pos, { "e1f1", "e8f8", "f1e1", "f8e8", "e1f1", "e8f8", "f1e1", "f8e8" })
		t.eq(pos:status(), "ongoing", "start had rights, the repeats do not")
		playUci(pos, { "e1f1", "e8f8", "f1e1", "f8e8" })
		t.eq(pos:status(), "repetition")
	end)

	-- Search
	t.test("search finds mate in one", function()
		local pos = Board.new("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1")
		local m, score = Search.best(pos, { depth = 1 })
		t.eq(pos:uci(m), "a1a8")
		t.eq(score, Config.Engine.mateScore - 1)
		t.eq(pos:fen(), "6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1", "search restores the position")
	end)

	t.test("search finds mate in two", function()
		local pos = Board.new("2r3k1/5ppp/8/8/8/8/3Q1PPP/3R2K1 w - - 0 1")
		local m, score = Search.best(pos, { depth = 3 })
		t.eq(pos:uci(m), "d2d8")
		t.eq(score, Config.Engine.mateScore - 3)
	end)

	t.test("search takes a free queen and avoids losing one", function()
		local pos = Board.new("4k3/8/8/8/3q4/8/8/3RK3 w - - 0 1")
		local m = Search.best(pos, { depth = 2 })
		t.eq(pos:uci(m), "d1d4")
		local p2 = Board.new("4k3/8/8/2p5/8/8/8/3QK3 w - - 0 1")
		local m2 = Search.best(p2, { depth = 3 })
		t.ok(p2:uci(m2) ~= "d1d4", "does not walk into the pawn")
	end)

	t.test("search with no legal moves", function()
		local m, score = Search.best(Board.new("rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3"), { depth = 2 })
		t.eq(m, nil)
		t.eq(score, -Config.Engine.mateScore)
		local m2, s2 = Search.best(Board.new("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1"), { depth = 2 })
		t.eq(m2, nil)
		t.eq(s2, 0)
	end)

	t.test("search respects the node cap and yields", function()
		local yields = 0
		local pos = Board.new(KIWIPETE)
		local m, _, nodes = Search.best(pos, { depth = 8, maxNodes = 5000, yield = function()
			yields = yields + 1
		end })
		t.ok(m ~= nil, "still returns a move")
		t.ok(nodes <= 5000, "node cap")
		t.eq(yields, math.floor(nodes / Config.Engine.yieldEveryNodes), "yield every N nodes")
		t.eq(pos:fen(), KIWIPETE .. " 0 1", "aborted search restores the position")
	end)

	-- Analysis
	t.test("review: best move is Best with zero loss", function()
		local pos = Board.new()
		local best = Search.best(pos, { depth = 2 })
		local r = Analysis.review(pos, best, { depth = 2 })
		t.eq(r.label, "Best")
		t.eq(r.cpl, 0)
		t.eq(r.bestUci, pos:uci(best))
		t.eq(pos:fen(), START, "review does not change the position")
	end)

	t.test("review: checkmate", function()
		local pos = Board.new("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1")
		local r = Analysis.review(pos, move(pos, "a1a8"))
		t.ok(has(r.events, "CHECKMATE"), "CHECKMATE")
		t.ok(not has(r.events, "KING_ATTACK"), "mate is not also a plain check")
		t.eq(r.threats[Board.sq("g8")], "dead")
		t.eq(r.label, "Best")
		t.eq(r.evalAfter, Config.Engine.mateScore - 1)
	end)

	t.test("review: missed mate in one is a blunder and one job", function()
		local pos = Board.new("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1")
		local r = Analysis.review(pos, move(pos, "g1f1"))
		t.eq(r.label, "Blunder")
		t.ok(has(r.events, "MISSED_MATE"), "MISSED_MATE")
		t.ok(has(r.events, "ONE_JOB"), "ONE_JOB")
		t.ok(has(r.events, "BLUNDER"), "BLUNDER")
		t.ok(not has(r.events, "CHECKMATE"), "no mate")
	end)

	t.test("review: knight forks", function()
		local pos = Board.new("r3k3/8/8/3N4/8/8/8/4K3 w - - 0 1")
		local r = Analysis.review(pos, move(pos, "d5c7"))
		t.ok(has(r.events, "DOUBLE_FORK"), "DOUBLE_FORK")
		t.ok(has(r.events, "KING_ATTACK"), "check")
		t.eq(r.threats[Board.sq("a8")], "sweat")
		t.eq(r.threats[Board.sq("e8")], "sweat")
		local p3 = Board.new("r3k3/8/8/1q1N4/8/8/8/4K3 w - - 0 1")
		local r3 = Analysis.review(p3, move(p3, "d5c7"))
		t.ok(has(r3.events, "TRIPLE_FORK"), "TRIPLE_FORK")
		t.ok(not has(r3.events, "DOUBLE_FORK"), "only the bigger fork")
	end)

	t.test("review: no fork on defended cheaper pieces", function()
		-- Queen on d5 hits two defended knights: worth less than her and defended.
		local pos = Board.new("4k3/3p4/2n1n3/8/8/8/8/3QK3 w - - 0 1")
		local r = Analysis.review(pos, move(pos, "d1d5"), { depth = 1 })
		t.ok(not has(r.events, "DOUBLE_FORK"), "no fork")
	end)

	t.test("review: queen sacrifice into mate", function()
		local pos = Board.new("2r3k1/5ppp/8/8/8/8/3Q1PPP/3R2K1 w - - 0 1")
		local r = Analysis.review(pos, move(pos, "d2d8"))
		t.eq(r.label, "Best")
		t.ok(has(r.events, "QUEEN_SAC"), "QUEEN_SAC")
		t.ok(has(r.events, "KING_ATTACK"), "check")
	end)

	t.test("review: hanging the queen", function()
		local pos = Board.new("4k3/8/8/2p5/8/8/8/3QK3 w - - 0 1")
		local r = Analysis.review(pos, move(pos, "d1d4"))
		t.eq(r.label, "Blunder")
		t.ok(has(r.events, "BLUNDER"), "BLUNDER")
		t.ok(has(r.events, "COOKED"), "COOKED")
		t.ok(not has(r.events, "QUEEN_SAC"), "a blunder is not a sacrifice")
		t.eq(r.threats[Board.sq("d4")], "cry")
	end)

	t.test("review: ignoring a free queen", function()
		local pos = Board.new("4k3/8/8/8/3q4/8/8/3RK3 w - - 0 1")
		local r = Analysis.review(pos, move(pos, "e1f1"))
		t.eq(r.label, "Blunder")
		t.ok(has(r.events, "ONE_JOB"), "ONE_JOB")
		t.ok(not has(r.events, "MISSED_MATE"), "no mate was there")
	end)

	t.test("review: scared queen", function()
		local pos = Board.new("4k3/8/8/3q4/8/8/8/4KB2 w - - 0 1")
		local r = Analysis.review(pos, move(pos, "f1c4"), { depth = 1 })
		t.eq(r.threats[Board.sq("d5")], "scared")
	end)

	t.test("review: forced move", function()
		local pos = Board.new("7k/8/8/8/8/8/6q1/7K w - - 0 1")
		local r = Analysis.review(pos, move(pos, "h1g2"))
		t.eq(r.label, "Forced")
	end)

	t.test("publicEvents only shows rule facts", function()
		local pos = Board.new("r3k3/8/8/3N4/8/8/8/4K3 w - - 0 1")
		local r = Analysis.publicEvents(pos, move(pos, "d5c7"))
		t.ok(has(r.events, "KING_ATTACK"), "check is public")
		t.ok(not has(r.events, "DOUBLE_FORK"), "forks stay hidden")
		t.eq(r.label, nil)
		local mate = Board.new("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1")
		local rm = Analysis.publicEvents(mate, move(mate, "a1a8"))
		t.ok(has(rm.events, "CHECKMATE"), "mate is public")
		t.eq(rm.threats[Board.sq("g8")], "dead")
		local cap = Board.new("7k/8/8/8/8/8/6q1/7K w - - 0 1")
		t.eq(Analysis.publicEvents(cap, move(cap, "h1g2")).captured, "bQ")
	end)
end
