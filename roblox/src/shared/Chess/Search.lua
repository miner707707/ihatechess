-- Alpha-beta search: negamax + quiescence, MVV-LVA ordering, material + piece-square eval.
-- Scores are centipawns from the side to move; mate = +-(Config.Engine.mateScore - plies).
local Config = require(script and script.Parent.Parent.Config or "Config")
local Board = require(script and script.Parent.Board or "Board")

local Search = {}

local MATE = Config.Engine.mateScore
local INF = MATE * 2
local VAL = Config.PieceValue
local TYPE, OPP = Board.TYPE, Board.OPP
local LVA = { P = 1, N = 2, B = 3, R = 4, Q = 5, K = 6 }
local PROMO_VAL = { q = VAL.Q, r = VAL.R, b = VAL.B, n = VAL.N }

-- Piece-square tables from White's side, rank 8 first (Michniewski's simplified evaluation).
local PST = {
	P = {
		0, 0, 0, 0, 0, 0, 0, 0,
		50, 50, 50, 50, 50, 50, 50, 50,
		10, 10, 20, 30, 30, 20, 10, 10,
		5, 5, 10, 25, 25, 10, 5, 5,
		0, 0, 0, 20, 20, 0, 0, 0,
		5, -5, -10, 0, 0, -10, -5, 5,
		5, 10, 10, -20, -20, 10, 10, 5,
		0, 0, 0, 0, 0, 0, 0, 0,
	},
	N = {
		-50, -40, -30, -30, -30, -30, -40, -50,
		-40, -20, 0, 0, 0, 0, -20, -40,
		-30, 0, 10, 15, 15, 10, 0, -30,
		-30, 5, 15, 20, 20, 15, 5, -30,
		-30, 0, 15, 20, 20, 15, 0, -30,
		-30, 5, 10, 15, 15, 10, 5, -30,
		-40, -20, 0, 5, 5, 0, -20, -40,
		-50, -40, -30, -30, -30, -30, -40, -50,
	},
	B = {
		-20, -10, -10, -10, -10, -10, -10, -20,
		-10, 0, 0, 0, 0, 0, 0, -10,
		-10, 0, 5, 10, 10, 5, 0, -10,
		-10, 5, 5, 10, 10, 5, 5, -10,
		-10, 0, 10, 10, 10, 10, 0, -10,
		-10, 10, 10, 10, 10, 10, 10, -10,
		-10, 5, 0, 0, 0, 0, 5, -10,
		-20, -10, -10, -10, -10, -10, -10, -20,
	},
	R = {
		0, 0, 0, 0, 0, 0, 0, 0,
		5, 10, 10, 10, 10, 10, 10, 5,
		-5, 0, 0, 0, 0, 0, 0, -5,
		-5, 0, 0, 0, 0, 0, 0, -5,
		-5, 0, 0, 0, 0, 0, 0, -5,
		-5, 0, 0, 0, 0, 0, 0, -5,
		-5, 0, 0, 0, 0, 0, 0, -5,
		0, 0, 0, 5, 5, 0, 0, 0,
	},
	Q = {
		-20, -10, -10, -5, -5, -10, -10, -20,
		-10, 0, 0, 0, 0, 0, 0, -10,
		-10, 0, 5, 5, 5, 5, 0, -10,
		-5, 0, 5, 5, 5, 5, 0, -5,
		0, 0, 5, 5, 5, 5, 0, -5,
		-10, 5, 5, 5, 5, 5, 0, -10,
		-10, 0, 5, 0, 0, 0, 0, -10,
		-20, -10, -10, -5, -5, -10, -10, -20,
	},
	K = {
		-30, -40, -40, -50, -50, -40, -40, -30,
		-30, -40, -40, -50, -50, -40, -40, -30,
		-30, -40, -40, -50, -50, -40, -40, -30,
		-30, -40, -40, -50, -50, -40, -40, -30,
		-20, -30, -30, -40, -40, -30, -30, -20,
		-10, -20, -20, -20, -20, -20, -20, -10,
		20, 20, 0, 0, 0, 0, 20, 20,
		20, 30, 10, 0, 0, 10, 30, 20,
	},
}

-- PSQ["wN"][sq]: material + square bonus, White-positive. Kings carry no material (always both).
-- ponytail: middlegame tables only, add an endgame king table if the bot walks its king badly late.
local PSQ = {}
for _, c in ipairs({ "w", "b" }) do
	for t, tbl in pairs(PST) do
		local row = {}
		for sq = 0, 63 do
			local f, r = sq % 8, math.floor(sq / 8)
			local v = (t == "K" and 0 or VAL[t]) + (c == "w" and tbl[(7 - r) * 8 + f + 1] or tbl[r * 8 + f + 1])
			row[sq] = c == "w" and v or -v
		end
		PSQ[c .. t] = row
	end
end

-- ponytail: full-board scan per leaf; incremental eval in make/unmake if profiling says so.
local function evaluate(pos)
	local b, s = pos.b, 0
	for sq = 0, 63 do
		local p = b[sq]
		if p then
			s = s + PSQ[p][sq]
		end
	end
	if pos.turn == "w" then
		return s
	end
	return -s
end

local function same(a, b)
	return a ~= nil and b ~= nil and a.from == b.from and a.to == b.to and a.promo == b.promo
end

-- Scores for move ordering: first (previous best) > captures by MVV-LVA / promotions > quiet (0).
local function order(list, first)
	local sc = {}
	for i = 1, #list do
		local m = list[i]
		local s = 0
		if first and same(m, first) then
			s = INF
		else
			if m.captured then
				s = VAL[TYPE[m.captured]] * 8 - LVA[TYPE[m.piece]] + 8
			end
			if m.promo then
				s = s + PROMO_VAL[m.promo]
			end
		end
		sc[i] = s
	end
	return sc
end

-- Selection step: move the best remaining move to slot i; returns its score.
local function pick(list, sc, i)
	local bi, bs = i, sc[i]
	for j = i + 1, #list do
		if sc[j] > bs then
			bi, bs = j, sc[j]
		end
	end
	if bi ~= i then
		list[i], list[bi] = list[bi], list[i]
		sc[i], sc[bi] = sc[bi], sc[i]
	end
	return bs
end

local function tick(ctx)
	local n = ctx.nodes + 1
	ctx.nodes = n
	if ctx.yield and n % ctx.every == 0 then
		ctx.yield()
	end
	if n >= ctx.maxNodes or (ctx.deadline and n % 256 == 0 and os.clock() > ctx.deadline) then
		ctx.aborted = true
	end
	return ctx.aborted
end

-- Captures only, except when in check: then every evasion (so mates are seen at the horizon).
local function quiesce(pos, alpha, beta, ply, ctx)
	if tick(ctx) then
		return 0
	end
	local c = pos.turn
	local o = OPP[c]
	local inCheck = pos:attacked(pos.kings[c], o)
	local best = -INF
	if not inCheck then
		best = evaluate(pos)
		if best >= beta then
			return best
		end
		if best > alpha then
			alpha = best
		end
	end
	local list = Board._gen(pos, {}, not inCheck)
	local sc = order(list, nil)
	local sorting, legal = true, false
	for i = 1, #list do
		if sorting and pick(list, sc, i) <= 0 then
			sorting = false
		end
		local m = list[i]
		pos:make(m)
		if pos:attacked(pos.kings[c], o) then
			pos:unmake()
		else
			legal = true
			local s = -quiesce(pos, -beta, -alpha, ply + 1, ctx)
			pos:unmake()
			if ctx.aborted then
				return 0
			end
			if s > best then
				best = s
				if s > alpha then
					alpha = s
					if s >= beta then
						return s
					end
				end
			end
		end
	end
	if inCheck and not legal then
		return -(MATE - ply)
	end
	return best
end

-- ponytail: no transposition table or repetition detection inside the tree; add a TT if depth 5+ is needed.
local function negamax(pos, depth, alpha, beta, ply, ctx)
	if depth <= 0 then
		return quiesce(pos, alpha, beta, ply, ctx)
	end
	if tick(ctx) then
		return 0
	end
	local c = pos.turn
	local o = OPP[c]
	local list = Board._gen(pos, {}, false)
	local sc = order(list, nil)
	local best, legal, sorting = -INF, false, true
	for i = 1, #list do
		if sorting and pick(list, sc, i) <= 0 then
			sorting = false
		end
		local m = list[i]
		pos:make(m)
		if pos:attacked(pos.kings[c], o) then
			pos:unmake()
		else
			legal = true
			local s = -negamax(pos, depth - 1, -beta, -alpha, ply + 1, ctx)
			pos:unmake()
			if ctx.aborted then
				return 0
			end
			if s > best then
				best = s
				if s > alpha then
					alpha = s
					if s >= beta then
						return s
					end
				end
			end
		end
	end
	if not legal then
		return pos:attacked(pos.kings[c], o) and -(MATE - ply) or 0
	end
	if pos.halfmove >= 100 then
		return 0
	end
	return best
end

local function newCtx(opts)
	return {
		nodes = 0,
		maxNodes = opts.maxNodes or math.huge,
		deadline = opts.deadline, -- os.clock() time to stop; best move of the last full depth is kept
		yield = opts.yield,
		every = Config.Engine.yieldEveryNodes,
		aborted = false,
	}
end

-- Search.best(pos, {depth, maxNodes, yield, exclude}) -> move, score, nodes.
-- exclude (a move) skips that root move: Analysis uses it for the second-best line.
function Search.best(pos, opts)
	opts = opts or {}
	local ctx = newCtx(opts)
	local moves = pos:legalMoves()
	if opts.exclude then
		local kept = {}
		for i = 1, #moves do
			if not same(moves[i], opts.exclude) then
				kept[#kept + 1] = moves[i]
			end
		end
		if #kept == 0 then
			return nil, nil, 0
		end
		moves = kept
	end
	if #moves == 0 then
		return nil, pos:inCheck() and -MATE or 0, 0
	end
	local bestMove, bestScore
	for d = 1, math.max(1, opts.depth or 1) do
		local sc = order(moves, bestMove)
		local alpha, iterMove, iterScore = -INF, nil, nil
		local sorting = true
		for i = 1, #moves do
			if sorting and pick(moves, sc, i) <= 0 then
				sorting = false
			end
			local m = moves[i]
			pos:make(m)
			local s = -negamax(pos, d - 1, -INF, -alpha, 1, ctx)
			pos:unmake()
			if ctx.aborted then
				break
			end
			if s > alpha then
				alpha, iterMove, iterScore = s, m, s
			end
		end
		-- A cut-short iteration still counts: the previous best was searched first.
		if iterMove then
			bestMove, bestScore = iterMove, iterScore
		end
		if ctx.aborted or bestScore >= MATE / 2 then
			break
		end
	end
	if not bestMove then
		bestMove, bestScore = moves[1], evaluate(pos)
	end
	return bestMove, bestScore, ctx.nodes
end

-- Search.score(pos, depth, {maxNodes, yield, ply}) -> score (side to move), nodes.
-- ply = plies already played from the caller's root, so mate distances line up.
function Search.score(pos, depth, opts)
	opts = opts or {}
	local ctx = newCtx(opts)
	local last
	for d = 0, math.max(0, depth) do
		local s = negamax(pos, d, -INF, INF, opts.ply or 0, ctx)
		if ctx.aborted then
			break
		end
		last = s
		if s >= MATE / 2 or s <= -MATE / 2 then
			break
		end
	end
	return last or evaluate(pos), ctx.nodes
end

Search.evaluate = evaluate
return Search
