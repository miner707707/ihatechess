-- Server-authoritative matches: clocks, legality (Board:find), results, draws, disconnects,
-- rematches, spectators, reactions, AI games, friend challenges, review + rewards at the end.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local Elo = require(Shared.Elo)
local Board = require(Shared.Chess.Board)
local Search = require(Shared.Chess.Search)
local Analysis = require(Shared.Chess.Analysis)
local Progression = require(script.Parent.Progression)

local M = Config.Match
-- ponytail: these three could move to Config.Match if they need tuning
local REACT_COOLDOWN = 1.5 -- seconds between reactions per player
local CHALLENGE_TTL = 60 -- seconds a friend challenge stays answerable
local TICK = 0.1 -- flag / abort / disconnect check interval

local MatchService = {}
local deps -- see MatchService.init
local matches = {} -- [id] = match
local byUser = {} -- [userId] = id of the player's latest match (playing or just ended)
local watching = {} -- [userId] = id of the match a spectator watches
local challenges = {} -- [targetUserId] = { [fromUserId] = {tc, at} }
local reactAt = {} -- [userId] = os.clock() of last reaction
local nextId = 0

local OTHER = { w = "b", b = "w" }

local function yield()
	task.wait()
end

local function round1(x)
	return math.max(0, math.floor(x * 10 + 0.5) / 10)
end

local function wire(threats)
	local o = {}
	for k, v in pairs(threats or {}) do
		o[tostring(k)] = v -- string keys: sparse number keys do not survive remotes reliably
	end
	return o
end

local function sideOf(match, userId)
	if match.side.w.userId == userId then
		return "w"
	elseif match.side.b.userId == userId then
		return "b"
	end
	return nil
end

local function playerOf(side)
	return side.userId and Players:GetPlayerByUserId(side.userId) or nil
end

local function activeMatch(userId)
	local m = matches[byUser[userId]]
	return m and m.status == "playing" and m or nil
end

function MatchService.isBusy(userId)
	return activeMatch(userId) ~= nil
end

local function who(side)
	return { name = side.name, rating = side.rating, userId = side.userId or 0, title = side.title or "", ai = side.ai and true or nil, bot = side.bot }
end

local function audience(match)
	local list = {}
	for _, c in ipairs({ "w", "b" }) do
		local p = playerOf(match.side[c])
		if p then
			list[#list + 1] = p
		end
	end
	for userId in pairs(match.spectators) do
		local p = Players:GetPlayerByUserId(userId)
		if p then
			list[#list + 1] = p
		end
	end
	return list
end

local function broadcast(match, kind, payload)
	for _, p in ipairs(audience(match)) do
		deps.Net.send(p, kind, payload)
	end
end

-- The side to move's clock runs only after both sides made a first move, never during a live
-- review pause (busy). The bot's clock runs too, so it can flag.
local function running(match)
	return match.status == "playing" and match.ply >= 2 and not match.busy
end

local function clocksNow(match)
	local c = { w = match.clocks.w, b = match.clocks.b }
	if running(match) then
		local t = match.pos.turn
		c[t] = c[t] - (os.clock() - match.turnStart)
	end
	return { w = round1(c.w), b = round1(c.b) }
end

local function sendStart(match, player, color)
	deps.Net.send(player, "matchStart", {
		id = match.id, white = who(match.side.w), black = who(match.side.b), fen = match.pos:fen(),
		tc = match.tc, color = color, ranked = match.ranked, mode = match.mode,
		spectator = color == nil, clocks = clocksNow(match),
	})
	if color and match.drawOffer == OTHER[color] then
		deps.Net.send(player, "drawOffer", { id = match.id, from = match.drawOffer })
	end
end

local function pgnOf(match)
	local function q(s)
		return (string.gsub(tostring(s), '"', ""))
	end
	local out = { '[White "' .. q(match.side.w.name) .. '"]', '[Black "' .. q(match.side.b.name) .. '"]', '[Result "' .. match.result .. '"]', "" }
	local moves = {}
	for i, san in ipairs(match.sans) do
		moves[#moves + 1] = (i % 2 == 1) and (((i + 1) / 2) .. ". " .. san) or san
	end
	moves[#moves + 1] = match.result
	out[#out + 1] = table.concat(moves, " ")
	return table.concat(out, "\n")
end

-- Can `color` still mate with what it has left? (FIDE-ish: lone king or king + one minor cannot.)
-- ponytail: K+N vs K+Q helpmates count as "cannot"; same shortcut as most sites.
local function cannotMate(pos, color)
	local minors, other = 0, 0
	for sq = 0, 63 do
		local p = pos:at(sq)
		if p and string.sub(p, 1, 1) == color then
			local t = string.sub(p, 2, 2)
			if t == "N" or t == "B" then
				minors = minors + 1
			elseif t ~= "K" then
				other = other + 1
			end
		end
	end
	return other == 0 and minors <= 1
end

-- Review ----------------------------------------------------------------------------------
local function reviewEntry(match, e)
	local ok, r = pcall(Analysis.review, e.before, e.move, {
		depth = Config.Engine.reviewDepth, maxNodes = Config.Engine.reviewMaxNodes, yield = yield,
	})
	if not ok then
		warn("[Match] review failed: " .. tostring(r))
		r = {}
	end
	local entry = {
		ply = e.ply, color = e.color, san = e.san, uci = e.uci, promo = e.move.promo,
		label = r.label, cpl = r.cpl, bestUci = r.bestUci, evalAfter = r.evalAfter,
		events = r.events or {}, threats = wire(r.threats),
	}
	match.review[e.ply] = entry
	return entry
end

-- Background reviews (ranked): one worker per match, in ply order.
local function enqueue(match, e)
	table.insert(match.queue, e)
	if match.reviewing then
		return
	end
	match.reviewing = true
	task.spawn(function()
		while #match.queue > 0 do
			reviewEntry(match, table.remove(match.queue, 1))
		end
		match.reviewing = false
	end)
end

-- End of game -------------------------------------------------------------------------------
local function notify(userId, out)
	local p = Players:GetPlayerByUserId(userId)
	if p and deps.onProfile then
		deps.onProfile(p, out)
	end
end

local function settle(match)
	local aborted = match.reason == "abort"
	-- Too short to count: no Elo or rewards (anti-farming). Result is still shown.
	local unrated = aborted or match.ply < Config.Match.minRewardPly
	local ratings = {}
	local scoreW = match.result == "1-0" and 1 or (match.result == "0-1" and 0 or 0.5)
	local function outcome(c)
		local s = c == "w" and scoreW or 1 - scoreW
		return s == 1 and "win" or (s == 0 and "loss" or "draw")
	end
	if not unrated then
		local w, b = match.side.w, match.side.b
		if match.ranked then
			local nw, dw = Elo.update(w.rating, b.rating, scoreW, w.games)
			local nb, db = Elo.update(b.rating, w.rating, 1 - scoreW, b.games)
			ratings.w = { old = w.rating, new = nw, delta = dw }
			ratings.b = { old = b.rating, new = nb, delta = db }
		end
		local pgn = pgnOf(match)
		for _, c in ipairs({ "w", "b" }) do
			local s = match.side[c]
			if s.userId then
				local out
				local r = {
					result = outcome(c), ranked = match.ranked, ratingDelta = ratings[c] and ratings[c].delta,
					opponent = match.side[OTHER[c]].name, pgn = pgn, mode = match.mode,
					pid = game.JobId .. ":" .. tostring(match.id) .. ":" .. c, -- unique id for the pending queue
				}
				local ok, profile = deps.DataService.update(s.userId, function(p)
					out = Progression.applyResult(p, r, os.time())
				end, r)
				local pl = Players:GetPlayerByUserId(s.userId)
				if ok and match.ranked and not (pl and deps.DataService.isTemporary(pl)) then
					deps.Leaderboard.update(s.userId, profile.rating)
				end
				if out then
					notify(s.userId, out)
				end
			end
		end
	end
	-- Ranked reviews ran in the background; wait for the last ones.
	while match.reviewing do
		task.wait(0.2)
	end
	local review = {}
	for i = 1, match.ply do
		review[i] = match.review[i] or { ply = i, san = match.sans[i], events = {}, threats = {} }
	end
	broadcast(match, "matchEnd", { id = match.id, result = match.result, reason = match.reason, ratings = ratings, review = review })
	if not unrated then
		for _, c in ipairs({ "w", "b" }) do
			local s = match.side[c]
			if s.userId then
				local out
				deps.DataService.update(s.userId, function(p)
					out = Progression.applyStats(p, Progression.gameStats(review, c, outcome(c)), os.time())
				end)
				if out then
					notify(s.userId, out)
				end
			end
		end
	end
	task.delay(M.rematchWindowSeconds, function()
		matches[match.id] = nil
		for _, c in ipairs({ "w", "b" }) do
			local u = match.side[c].userId
			if u and byUser[u] == match.id then
				byUser[u] = nil
			end
		end
		for u in pairs(match.spectators) do
			if watching[u] == match.id then
				watching[u] = nil
			end
		end
	end)
end

-- result: "1-0" | "0-1" | "1/2-1/2" | "*" (aborted)
local function finish(match, result, reason)
	if match.status ~= "playing" then
		return
	end
	match.clocks = clocksNow(match) -- before the status change, while the clock still runs
	match.status = "ended"
	match.result, match.reason = result, reason
	match.endedAt = os.clock()
	task.spawn(settle, match)
end

local function winFor(c)
	return c == "w" and "1-0" or "0-1"
end

local function flag(match, c)
	match.clocks[c] = 0
	if cannotMate(match.pos, OTHER[c]) then
		finish(match, "1/2-1/2", "timeout")
	else
		finish(match, winFor(OTHER[c]), "timeout")
	end
end

-- Moves ---------------------------------------------------------------------------------------
local applyMove -- forward

local function aiMove(match)
	local level = Config.Engine.levels[match.aiLevel]
	local ply = match.ply
	local pos = match.pos:clone()
	-- The bot's clock runs like a human's: budget = min(level cap, clock/25 + increment).
	local left = clocksNow(match)[pos.turn] or 60
	local budget = math.max(0.2, math.min(level.maxSeconds or 2, left / 25 + (Config.TimeControls[match.tc].inc or 0)))
	local deadline = os.clock() + budget
	local opts = { depth = level.depth, maxNodes = level.maxNodes, yield = yield, deadline = deadline }
	local ok, m, score = pcall(Search.best, pos, opts)
	if ok and m and level.randomCp > 0 and math.random() < 0.5 then
		-- Weaker levels sometimes play the second-best move if it is within randomCp.
		local ok2, m2, s2 = pcall(Search.best, pos, { depth = level.depth, maxNodes = level.maxNodes, yield = yield, exclude = m, deadline = deadline + budget / 2 })
		if ok2 and m2 and s2 and score and s2 >= score - level.randomCp then
			m = m2
		end
	end
	if match.status ~= "playing" or match.ply ~= ply then
		return
	end
	local real = ok and m and match.pos:find(m.from, m.to, m.promo)
	if not real then
		warn("[Match] bot failed: " .. tostring(m))
		finish(match, "*", "abort")
		return
	end
	applyMove(match, match.pos.turn, real)
end

local STATUS = { checkmate = true, stalemate = true, repetition = true, fifty = true, insufficient = true }

applyMove = function(match, color, move)
	local now = os.clock()
	if match.ply >= 2 and not match.side[color].ai then
		local left = match.clocks[color] - (now - match.turnStart)
		if left <= 0 then
			flag(match, color)
			return
		end
		match.clocks[color] = left + Config.TimeControls[match.tc].inc
	end
	local pos = match.pos
	local before = pos:clone()
	local san, uci = pos:san(move), pos:uci(move)
	pos:play(move)
	match.ply = match.ply + 1
	match.sans[match.ply] = san
	if match.drawOffer and match.drawOffer ~= color then
		match.drawOffer = nil -- moving declines a pending offer
	end
	local e = { ply = match.ply, color = color, san = san, uci = uci, move = move, before = before }
	local pkt = { id = match.id, uci = uci, san = san, fen = pos:fen() }
	if match.live then
		match.busy = true -- clocks paused while the server grades the move
		local r = reviewEntry(match, e)
		match.busy = false
		pkt.events, pkt.threats, pkt.label = r.events, r.threats, r.label
	else
		local ok, pub = pcall(Analysis.publicEvents, before, move)
		pkt.events = ok and pub.events or {}
		pkt.threats = ok and wire(pub.threats) or {}
		enqueue(match, e)
	end
	if match.status ~= "playing" then
		return -- resigned / abandoned while the move was being graded
	end
	match.turnStart = os.clock()
	pkt.clocks = clocksNow(match)
	broadcast(match, "move", pkt)
	local status = pos:status()
	if status == "checkmate" then
		finish(match, winFor(color), "checkmate")
	elseif STATUS[status] then
		finish(match, "1/2-1/2", status)
	elseif match.side[pos.turn].ai then
		task.spawn(aiMove, match)
	end
end

-- Create --------------------------------------------------------------------------------------
local function humanSide(player)
	local profile = deps.DataService.get(player)
	return {
		userId = player.UserId, name = player.DisplayName,
		rating = profile and profile.rating or Config.Rating.start,
		games = profile and profile.games or 0,
		title = profile and profile.title or "",
	}
end

-- opts = {mode, tc, white = Player|nil, black = Player|nil, aiLevel}. nil side = bot.
function MatchService.create(opts)
	local cfg = Config.Modes[opts.mode]
	local tc = Config.TimeControls[opts.tc]
	if not cfg or not tc then
		return nil
	end
	for _, p in ipairs({ opts.white or false, opts.black or false }) do
		if p and (p.Parent ~= Players or MatchService.isBusy(p.UserId)) then
			return nil
		end
	end
	nextId = nextId + 1
	local id = game.JobId:sub(1, 8) .. "-" .. nextId
	local function side(p)
		if p then
			return humanSide(p)
		end
		local level = Config.Engine.levels[opts.aiLevel]
		return { ai = true, bot = opts.aiLevel, name = level.avatar .. " " .. level.name, title = "BOT" }
	end
	local match = {
		id = id, mode = opts.mode, tc = tc.id, ranked = cfg.ranked, live = cfg.liveAnalysis,
		aiLevel = opts.aiLevel, side = { w = side(opts.white), b = side(opts.black) },
		pos = Board.new(), clocks = { w = tc.base, b = tc.base }, turnStart = os.clock(), ply = 0,
		sans = {}, review = {}, queue = {}, reviewing = false, busy = false, status = "playing",
		lastOffer = { w = -1000, b = -1000 }, gone = {}, spectators = {}, rematch = {},
	}
	matches[id] = match
	for _, c in ipairs({ "w", "b" }) do
		local p = playerOf(match.side[c])
		if p then
			byUser[p.UserId] = id
			if watching[p.UserId] then
				local old = matches[watching[p.UserId]]
				if old then
					old.spectators[p.UserId] = nil
				end
				watching[p.UserId] = nil
			end
			if deps.onMatchStart then
				deps.onMatchStart(p)
			end
			sendStart(match, p, c)
		end
	end
	if match.side.w.ai then
		task.spawn(aiMove, match)
	end
	return match
end

-- Action handlers (payloads already validated by Net) ---------------------------------------
local function mine(player, id)
	local match = matches[id]
	if not match then
		return nil
	end
	return match, sideOf(match, player.UserId)
end

function MatchService.onMove(player, p)
	local match, c = mine(player, p.id)
	if not match or not c or match.status ~= "playing" or match.busy or match.pos.turn ~= c then
		return
	end
	local move = match.pos:find(p.from, p.to, p.promo)
	if not move then
		deps.Net.toast(player, "Illegal move")
		sendStart(match, player, c) -- resync the board
		return
	end
	applyMove(match, c, move)
end

function MatchService.onResign(player, p)
	local match, c = mine(player, p.id)
	if match and c and match.status == "playing" then
		finish(match, winFor(OTHER[c]), "resign")
	end
end

function MatchService.onOfferDraw(player, p)
	local match, c = mine(player, p.id)
	if not match or not c or match.status ~= "playing" then
		return
	end
	if match.side[OTHER[c]].ai then
		deps.Net.toast(player, "The bot never takes draws.")
		return
	end
	if match.ply - match.lastOffer[c] < M.drawOfferCooldownMoves * 2 then
		deps.Net.toast(player, "Make a few moves before offering again.")
		return
	end
	match.lastOffer[c] = match.ply
	match.drawOffer = c
	local opp = playerOf(match.side[OTHER[c]])
	if opp then
		deps.Net.send(opp, "drawOffer", { id = match.id, from = c })
	end
end

function MatchService.onAnswerDraw(player, p)
	local match, c = mine(player, p.id)
	if not match or not c or match.status ~= "playing" or match.drawOffer ~= OTHER[c] then
		return
	end
	match.drawOffer = nil
	if p.yes then
		finish(match, "1/2-1/2", "agreement")
	else
		local opp = playerOf(match.side[OTHER[c]])
		if opp then
			deps.Net.toast(opp, "Draw declined.")
		end
	end
end

function MatchService.onRematch(player, p)
	local match, c = mine(player, p.id)
	if not match or not c or match.status ~= "ended" or os.clock() - match.endedAt > M.rematchWindowSeconds then
		return
	end
	local mode = match.ranked and "casual" or match.mode -- ranked rematches are casual: no rating farming
	local opp = match.side[OTHER[c]]
	if opp.ai then
		local swapped = { mode = mode, tc = match.tc, aiLevel = match.aiLevel }
		swapped[c == "w" and "black" or "white"] = player
		MatchService.create(swapped)
		return
	end
	match.rematch[c] = true
	local oppPlayer = playerOf(opp)
	if not oppPlayer then
		deps.Net.toast(player, "Your opponent left.")
	elseif match.rematch[OTHER[c]] then
		match.rematch = {}
		local white, black = playerOf(match.side.b), playerOf(match.side.w) -- colours swap
		if not MatchService.create({ mode = mode, tc = match.tc, white = white, black = black }) then
			deps.Net.toast(player, "Rematch unavailable.")
		end
	else
		deps.Net.toast(oppPlayer, player.DisplayName .. " wants a rematch!")
	end
end

function MatchService.onSpectate(player, p)
	local match = matches[p.id]
	if not match or match.status ~= "playing" or sideOf(match, player.UserId) or MatchService.isBusy(player.UserId) then
		return
	end
	local old = matches[watching[player.UserId]]
	if old then
		old.spectators[player.UserId] = nil
	end
	watching[player.UserId] = match.id
	match.spectators[player.UserId] = true
	sendStart(match, player, nil)
end

function MatchService.onLeave(player)
	local userId = player.UserId
	local w = matches[watching[userId]]
	if w then
		w.spectators[userId] = nil
	end
	watching[userId] = nil
	local match = activeMatch(userId)
	if match then
		finish(match, winFor(OTHER[sideOf(match, userId)]), "resign")
	end
end

function MatchService.onReact(player, p)
	local match = matches[p.id]
	local userId = player.UserId
	if not match or not (match.spectators[userId] or sideOf(match, userId)) then
		return
	end
	local now = os.clock()
	if reactAt[userId] and now - reactAt[userId] < REACT_COOLDOWN then
		return
	end
	reactAt[userId] = now
	broadcast(match, "reaction", { id = match.id, from = player.DisplayName, emoji = p.emoji })
end

function MatchService.onPlayAI(player, p)
	if MatchService.isBusy(player.UserId) then
		return
	end
	local opts = { mode = "ai", tc = p.tc, aiLevel = p.level }
	opts[math.random() < 0.5 and "white" or "black"] = player
	MatchService.create(opts)
end

function MatchService.onChallenge(player, p)
	local target = Players:GetPlayerByUserId(p.userId)
	if not target or target == player then
		return
	end
	if MatchService.isBusy(player.UserId) or MatchService.isBusy(target.UserId) then
		deps.Net.toast(player, "They are busy right now.")
		return
	end
	challenges[target.UserId] = challenges[target.UserId] or {}
	local prev = challenges[target.UserId][player.UserId]
	if prev and os.clock() - prev.at < 5 then
		return -- one challenge per 5s per pair: no popup spam
	end
	challenges[target.UserId][player.UserId] = { tc = p.tc, at = os.clock() }
	deps.Net.send(target, "challenge", { from = { userId = player.UserId, name = player.DisplayName }, tc = p.tc })
end

function MatchService.onAnswerChallenge(player, p)
	local list = challenges[player.UserId]
	local c = list and list[p.fromId]
	if not c then
		return
	end
	list[p.fromId] = nil
	local from = Players:GetPlayerByUserId(p.fromId)
	if not from or os.clock() - c.at > CHALLENGE_TTL then
		deps.Net.toast(player, "That challenge expired.")
		return
	end
	if not p.yes then
		deps.Net.toast(from, player.DisplayName .. " declined your challenge.")
		return
	end
	local flip = math.random() < 0.5
	if not MatchService.create({ mode = "friend", tc = c.tc, white = flip and from or player, black = flip and player or from }) then
		deps.Net.toast(player, "Could not start the game.")
	end
end

function MatchService.list()
	local out = {}
	for id, m in pairs(matches) do
		if m.status == "playing" and #out < 20 then
			out[#out + 1] = { id = id, white = who(m.side.w), black = who(m.side.b), tc = m.tc, ranked = m.ranked }
		end
	end
	return out
end

-- Connection events ----------------------------------------------------------------------------
function MatchService.playerAdded(player)
	local match = activeMatch(player.UserId)
	if not match then
		return
	end
	local c = sideOf(match, player.UserId)
	match.gone[c] = nil
	sendStart(match, player, c)
	local opp = playerOf(match.side[OTHER[c]])
	if opp then
		deps.Net.toast(opp, "Your opponent is back.")
	end
end

function MatchService.playerRemoving(player)
	local userId = player.UserId
	local w = matches[watching[userId]]
	if w then
		w.spectators[userId] = nil
	end
	watching[userId] = nil
	challenges[userId] = nil
	reactAt[userId] = nil
	local match = activeMatch(userId)
	if match then
		local c = sideOf(match, userId)
		match.gone[c] = os.clock()
		local opp = playerOf(match.side[OTHER[c]])
		if opp then
			deps.Net.toast(opp, "Opponent disconnected. They have " .. M.disconnectGraceSeconds .. "s to come back.")
		end
	end
end

local function tick()
	local now = os.clock()
	for _, match in pairs(matches) do
		if match.status == "playing" and not match.busy then
			local t = match.pos.turn
			if match.ply < 2 then
				if now - match.turnStart > M.abortIfNoFirstMoveSeconds and not match.side[t].ai then
					finish(match, "*", "abort")
				end
			elseif running(match) and match.clocks[t] - (now - match.turnStart) <= 0 then
				flag(match, t)
			end
			for _, c in ipairs({ "w", "b" }) do
				local since = match.gone[c]
				if since and match.status == "playing" and now - since > M.disconnectGraceSeconds then
					if match.ply < 2 then
						finish(match, "*", "abort")
					else
						finish(match, winFor(OTHER[c]), "abandon")
					end
				end
			end
		end
	end
end

-- d = {Net, DataService, Leaderboard, onProfile = function(player, out), onMatchStart = function(player)}
function MatchService.init(d)
	deps = d
	task.spawn(function()
		while true do
			task.wait(TICK)
			local ok, err = pcall(tick)
			if not ok then
				warn("[Match] tick: " .. tostring(err))
			end
		end
	end)
end

return MatchService
