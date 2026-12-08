-- Daily puzzle (same for everyone, by UTC date) and Puzzle Rush (timed, strikes).
-- The server holds the position and checks every move; the client only shows it.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Config = require(ReplicatedStorage.Shared.Config)
local Board = require(ReplicatedStorage.Shared.Chess.Board)
local Progression = require(script.Parent.Progression)
local DATA = require(script.Parent.PuzzleData)

-- ponytail: Rush rules straight from the design; move to Config if they need tuning
local RUSH_SECONDS = 180
local RUSH_STRIKES = 3

local Puzzles = {}
local deps -- {Net, DataService, onProfile(player, out)}
local sessions = {} -- [userId] = {kind, index, pos, step, strikes, score, deadline}

function Puzzles.dailyIndex(now)
	return math.floor(now / 86400) % #DATA + 1
end

local function timeLeft(s)
	return s.deadline and math.max(0, math.floor(s.deadline - os.clock())) or nil
end

local function common(s, t)
	t.kind, t.strikes, t.maxStrikes, t.score, t.timeLeft = s.kind, s.strikes, s.kind == "rush" and RUSH_STRIKES or nil, s.score, timeLeft(s)
	return t
end

local function present(player, s)
	local pz = DATA[s.index]
	s.pos, s.step = Board.new(pz.fen), 1
	deps.Net.send(player, "puzzle", common(s, { fen = pz.fen, goal = pz.goal, rating = pz.rating }))
end

local function reward(player, daily)
	local profile = deps.DataService.get(player)
	if profile then
		deps.onProfile(player, Progression.puzzleSolved(profile, daily, os.time()))
	end
end

local function endRush(player, s, text)
	if sessions[player.UserId] ~= s then
		return
	end
	sessions[player.UserId] = nil
	local profile = deps.DataService.get(player)
	if profile and s.score > (profile.stats.rushBest or 0) then
		profile.stats.rushBest = s.score
		text = text .. " New best!"
		deps.onProfile(player, nil)
	end
	deps.Net.send(player, "puzzleResult", common(s, { correct = false, finished = true, solved = s.score > 0, fen = s.pos:fen(), text = text }))
end

local function nextRush(player, s)
	s.index = s.index + 1
	if s.index > #DATA then
		endRush(player, s, "You cleared every puzzle!")
	else
		present(player, s)
	end
end

function Puzzles.start(player, kind)
	local s = { kind = kind, strikes = 0, score = 0 }
	if kind == "daily" then
		s.index = Puzzles.dailyIndex(os.time())
	else
		s.index = 1
		s.deadline = os.clock() + RUSH_SECONDS
		task.delay(RUSH_SECONDS, function()
			endRush(player, s, "Time's up!")
		end)
	end
	sessions[player.UserId] = s
	present(player, s)
end

local function parse(uci)
	local promo = string.sub(uci, 5, 5)
	return Board.sq(string.sub(uci, 1, 2)), Board.sq(string.sub(uci, 3, 4)), promo ~= "" and promo or nil
end

function Puzzles.move(player, p)
	local s = sessions[player.UserId]
	if not s then
		return
	end
	if s.deadline and os.clock() > s.deadline then
		endRush(player, s, "Time's up!")
		return
	end
	local pz = DATA[s.index]
	local m = s.pos:find(p.from, p.to, p.promo)
	if not m then
		deps.Net.send(player, "puzzleResult", common(s, { correct = false, finished = false, fen = s.pos:fen(), text = "Illegal move" }))
		return
	end
	local uci = s.pos:uci(m)
	local last = s.step == #pz.moves
	s.pos:play(m)
	local ok = uci == pz.moves[s.step] or (last and pz.mate and s.pos:status() == "checkmate")
	if not ok then
		s.pos:undo()
		local answer = "Answer: " .. pz.moves[s.step]
		if s.kind == "daily" then
			sessions[player.UserId] = nil
			local profile = deps.DataService.get(player)
			if profile and not profile.daily.puzzleDone then
				profile.daily.puzzleFailed = true
			end
			deps.Net.send(player, "puzzleResult", common(s, { correct = false, finished = true, solved = false, fen = s.pos:fen(), text = answer }))
			return
		end
		s.strikes = s.strikes + 1
		if s.strikes >= RUSH_STRIKES then
			endRush(player, s, answer)
			return
		end
		deps.Net.send(player, "puzzleResult", common(s, { correct = false, finished = false, fen = s.pos:fen(), text = answer }))
		nextRush(player, s)
		return
	end
	s.step = s.step + 1
	if s.step > #pz.moves then
		reward(player, s.kind == "daily")
		if s.kind == "daily" then
			sessions[player.UserId] = nil
			deps.Net.send(player, "puzzleResult", common(s, { correct = true, finished = true, solved = true, fen = s.pos:fen(), uci = uci }))
		else
			s.score = s.score + 1
			deps.Net.send(player, "puzzleResult", common(s, { correct = true, finished = false, fen = s.pos:fen(), uci = uci }))
			nextRush(player, s)
		end
		return
	end
	local reply = pz.moves[s.step]
	s.pos:play(s.pos:find(parse(reply)))
	s.step = s.step + 1
	deps.Net.send(player, "puzzleResult", common(s, { correct = true, finished = false, fen = s.pos:fen(), uci = reply }))
end

function Puzzles.stop(player)
	sessions[player.UserId] = nil
end

-- d = {Net, DataService, onProfile}
function Puzzles.init(d)
	deps = d
end

Puzzles.data = DATA
return Puzzles
