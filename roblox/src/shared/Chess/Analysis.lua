-- Move grades and tactic events. Grading ports the desktop app's rules
-- (src/chessvision/analysis/move_classifier.py, expected-points mode); every event is a
-- checked fact about the position, never a guess.
local Config = require(script and script.Parent.Parent.Config or "Config")
local Board = require(script and script.Parent.Board or "Board")
local Search = require(script and script.Parent.Search or "Search")

local Analysis = {}

local A = Config.Analysis
local MATE = Config.Engine.mateScore
local VAL = Config.PieceValue
local TYPE, COLOR, OPP = Board.TYPE, Board.COLOR, Board.OPP
local PROMO_VAL = { q = VAL.Q, r = VAL.R, b = VAL.B, n = VAL.N }
local CLAMP = 1000 -- Lichess clamps cp to +-1000 before win%; desktop caps CPL at the same 1000

local function clamp(cp)
	return math.max(-CLAMP, math.min(CLAMP, cp))
end

local function winPct(cp)
	return 50 + 50 * (2 / (1 + math.exp(-A.winProbK * clamp(cp))) - 1)
end

local function same(a, b)
	return a ~= nil and b ~= nil and a.from == b.from and a.to == b.to and a.promo == b.promo
end

-- Best the side to move can gain by capturing on sq (>= 0): least valuable legal attacker first.
local function swap(pos, sq)
	local target = pos:at(sq)
	if not target then
		return 0
	end
	local best
	local moves = pos:legalMoves()
	for i = 1, #moves do
		local m = moves[i]
		if m.to == sq and (not best or VAL[TYPE[m.piece]] < VAL[TYPE[best.piece]]) then
			best = m
		end
	end
	if not best then
		return 0
	end
	pos:make(best)
	local gain = VAL[TYPE[target]] - swap(pos, sq)
	pos:unmake()
	return math.max(0, gain)
end

-- Static exchange: net material the mover wins on the destination (negative = gives it up).
local function see(pos, m)
	local gained = (m.captured and VAL[TYPE[m.captured]] or 0) + (m.promo and PROMO_VAL[m.promo] - VAL.P or 0)
	pos:make(m)
	local back = swap(pos, m.to)
	pos:unmake()
	return gained - back
end

-- swap() for a side that is not to move: a null move (turn flipped, no en passant) on a copy.
local function swapFor(pos, sq, color)
	if pos.turn == color then
		return swap(pos, sq)
	end
	local q = pos:clone()
	q.turn, q.ep = color, nil
	return swap(q, sq)
end

local function mateInOne(pos)
	local moves = pos:legalMoves()
	for i = 1, #moves do
		pos:make(moves[i])
		local mate = pos:inCheck() and #pos:legalMoves() == 0
		pos:unmake()
		if mate then
			return true
		end
	end
	return false
end

-- A legal capture of the enemy queen that wins material by static exchange.
local function freeQueen(pos)
	local moves = pos:legalMoves()
	for i = 1, #moves do
		local m = moves[i]
		if m.captured and TYPE[m.captured] == "Q" and see(pos, m) > 0 then
			return true
		end
	end
	return false
end

-- After the move: enemy pieces (not pawns) attacked by the piece on sq that are the king,
-- worth more than the attacker, or undefended.
local function forkTargets(pos, sq)
	local p = pos:at(sq)
	local enemy = pos.turn
	local mine = VAL[TYPE[p]]
	local out = {}
	local att = pos:attacksFrom(sq)
	for i = 1, #att do
		local t = att[i]
		local x = pos:at(t)
		if x and COLOR[x] == enemy and TYPE[x] ~= "P" then
			if TYPE[x] == "K" or VAL[TYPE[x]] > mine or not pos:attacked(t, enemy) then
				out[#out + 1] = t
			end
		end
	end
	return out
end

local function queens(pos, color)
	local out, q = {}, Board.PIECE[color].Q
	for sq = 0, 63 do
		if pos:at(sq) == q then
			out[#out + 1] = sq
		end
	end
	return out
end

local function gradeByLoss(isTop, epLoss)
	if isTop or epLoss <= 0 then
		return "Best"
	elseif epLoss <= A.excellent then
		return "Excellent"
	elseif epLoss <= A.good then
		return "Good"
	elseif epLoss <= A.inaccuracy then
		return "Inaccuracy"
	elseif epLoss <= A.mistake then
		return "Mistake"
	end
	return "Blunder"
end

local function findMove(pos, move)
	local m = move and pos:find(move.from, move.to, move.promo)
	if not m then
		error("Analysis: illegal move")
	end
	return m
end

-- Analysis.review(posBefore, move, {depth, maxNodes, yield, inBook}) -> see docs/CONTRACT.md.
-- ponytail: no opening book on Roblox; "Book" only when the caller passes opts.inBook.
function Analysis.review(posBefore, move, opts)
	opts = opts or {}
	local depth = opts.depth or Config.Engine.reviewDepth
	local sopts = { depth = depth, maxNodes = opts.maxNodes or Config.Engine.reviewMaxNodes, yield = opts.yield }
	local pos = posBefore:clone()
	local m = findMove(pos, move)
	local mover = pos.turn
	local enemy = OPP[mover]
	local legalCount = #pos:legalMoves()

	-- Facts before the move.
	local best, evalBefore = Search.best(pos, sopts)
	local isTop = same(best, m)
	local hadMateInOne = mateInOne(pos)
	local hadFreeQueen = freeQueen(pos)
	local seeGain = see(pos, m)
	local given = math.max(0, -seeGain)
	local offered = (TYPE[m.piece] ~= "P" and seeGain < 0) and VAL[TYPE[m.piece]] or 0

	-- Facts after the move.
	pos:play(m)
	local status = pos:status()
	local gaveCheck = pos:inCheck()
	local evalAfter
	if status == "checkmate" then
		evalAfter = MATE - 1
	elseif status ~= "ongoing" then
		evalAfter = 0
	elseif isTop then
		evalAfter = evalBefore
	else
		evalAfter = -Search.score(pos, depth - 1, { maxNodes = sopts.maxNodes, yield = sopts.yield, ply = 1 })
	end
	local forked = forkTargets(pos, m.to)
	local hanging = {} -- mover's queens the opponent can now win by exchange
	for _, sq in ipairs(queens(pos, mover)) do
		if swap(pos, sq) > 0 then
			hanging[#hanging + 1] = sq
		end
	end
	local scared = {} -- enemy queens the mover now threatens to win
	for _, sq in ipairs(queens(pos, enemy)) do
		if pos:attacked(sq, mover) and swapFor(pos, sq, mover) > 0 then
			scared[#scared + 1] = sq
		end
	end
	local matedKing = status == "checkmate" and pos.kings[enemy] or nil
	pos:undo()

	-- Grade (mover's point of view), rules in the desktop order.
	local cpl = math.min(CLAMP, math.max(0, evalBefore - evalAfter))
	local epLoss = math.max(0, winPct(evalBefore) - winPct(evalAfter)) / 100
	local decided = (evalBefore >= A.decided and evalAfter >= A.decided) or (evalBefore <= -A.decided and evalAfter <= -A.decided)
	local hadMate, stillMate = evalBefore >= MATE / 2, evalAfter >= MATE / 2
	local oppMateBefore, oppMateAfter = evalBefore <= -MATE / 2, evalAfter <= -MATE / 2
	local label
	if legalCount == 1 then
		label = "Forced"
	elseif (oppMateAfter and not oppMateBefore) or (hadMate and not stillMate) then
		label = "Blunder"
	else
		local nearBest = isTop or epLoss <= A.excellent
		local realSac = (offered >= 3 * VAL.P and given >= VAL.P)
			or (given >= A.brilliantMinSacrifice and (TYPE[m.piece] ~= "P" or given >= 3 * VAL.P))
		if nearBest and realSac and evalAfter >= A.brilliantMinEval and evalBefore < A.decided then
			label = "Brilliant"
		elseif isTop and not decided then
			local _, second = Search.best(pos, { depth = depth, maxNodes = sopts.maxNodes, yield = sopts.yield, exclude = m })
			if second and evalBefore - second >= A.greatGap then
				label = "Great"
			end
		end
		if not label and opts.inBook then
			label = "Book"
		end
		if not label then
			label = gradeByLoss(isTop, epLoss)
			if decided and label ~= "Best" and label ~= "Excellent" then
				label = "Good" -- decided positions: no penalties from loss alone
			end
		end
	end

	-- Events and emoji, each a checked fact.
	local events, threats = {}, {}
	local function ev(id)
		events[#events + 1] = id
	end
	if status == "checkmate" then
		ev("CHECKMATE")
	elseif gaveCheck then
		ev("KING_ATTACK")
	end
	if label == "Brilliant" then
		ev("BRILLIANT")
	end
	if #hanging > 0 and (label == "Best" or label == "Great" or label == "Brilliant") then
		ev("QUEEN_SAC")
	end
	if #forked >= 3 then
		ev("TRIPLE_FORK")
	elseif #forked == 2 then
		ev("DOUBLE_FORK")
	end
	if (hadMateInOne and status ~= "checkmate") or (hadMate and not stillMate) then
		ev("MISSED_MATE")
	end
	if label == "Blunder" and (hadMateInOne or hadFreeQueen) then
		ev("ONE_JOB")
	end
	if label == "Blunder" then
		ev("BLUNDER")
	end
	if clamp(evalBefore) - clamp(evalAfter) >= A.cookedSwing then
		ev("COOKED")
	end

	if #forked >= 2 then
		for _, sq in ipairs(forked) do
			threats[sq] = "sweat"
		end
	end
	for _, sq in ipairs(scared) do
		threats[sq] = "scared"
	end
	if label == "Blunder" then
		for _, sq in ipairs(hanging) do
			threats[sq] = "cry"
		end
	end
	if label == "Brilliant" then
		threats[m.to] = "cold"
	end
	if matedKing then
		threats[matedKing] = "dead"
	end

	return {
		label = label,
		cpl = cpl,
		bestUci = best and pos:uci(best) or "",
		evalBefore = evalBefore,
		evalAfter = evalAfter,
		events = events,
		threats = threats,
	}
end

-- Rule facts only (no engine), safe to show live in ranked games.
function Analysis.publicEvents(posBefore, move)
	local pos = posBefore:clone()
	local m = findMove(pos, move)
	pos:make(m)
	local events, threats = {}, {}
	if pos:inCheck() then
		if #pos:legalMoves() == 0 then
			events[1] = "CHECKMATE"
			threats[pos.kings[pos.turn]] = "dead"
		else
			events[1] = "KING_ATTACK"
		end
	end
	return { events = events, threats = threats, captured = m.captured }
end

return Analysis
