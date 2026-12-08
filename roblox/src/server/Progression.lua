-- Profile maths: default profile, XP/levels, streaks, coins, titles, daily challenges, seasons,
-- per-game stats from a review. Pure (no Roblox services) so tests run anywhere.
local Config = require(script and game:GetService("ReplicatedStorage").Shared.Config or "Config")

local P = Config.Progression
local DAY = 86400
local HISTORY_MAX = 20 -- ponytail: move to Config.Data if it ever needs tuning

-- Daily challenge pool. Each stat appears once, so one bump completes at most one challenge.
-- ponytail: lives here, not in Config, because only Progression reads it; the lead may move it.
local CHALLENGES = {
	{ id = "win2", text = "Win 2 games", stat = "wins", goal = 2, coins = 20 },
	{ id = "fork", text = "Play a fork", stat = "forks", goal = 1, coins = 15 },
	{ id = "daily", text = "Solve the daily puzzle", stat = "dailyPuzzle", goal = 1, coins = 10 },
	{ id = "play3", text = "Play 3 games", stat = "games", goal = 3, coins = 15 },
	{ id = "mate", text = "Checkmate someone", stat = "checkmates", goal = 1, coins = 15 },
	{ id = "promote", text = "Promote a pawn", stat = "promotions", goal = 1, coins = 15 },
	{ id = "brilliant", text = "Play a brilliant move", stat = "brilliants", goal = 1, coins = 25 },
	{ id = "puzzles5", text = "Solve 5 puzzles", stat = "puzzles", goal = 5, coins = 15 },
}

local Progression = {}

local function copy(t)
	local c = {}
	for k, v in pairs(t) do
		c[k] = v
	end
	return c
end

function Progression.newProfile()
	return {
		version = 1,
		rating = Config.Rating.start,
		games = 0, wins = 0, losses = 0, draws = 0,
		streak = 0, bestStreak = 0,
		xp = 0, level = 1, coins = 0,
		stats = {}, -- blunders, forks, queenSacs, checkmates, promotions, lostWinning, brilliants, puzzles, rushBest
		titles = {}, -- [titleId] = true
		title = "", -- shown title id (latest unlocked)
		equipped = copy(Config.DefaultEquip),
		owned = {}, -- [itemId] = true; price-0 items are always owned
		history = {}, -- newest first: {opponent, result, delta, pgn, mode, time}
		daily = { day = -1, puzzleDone = false, puzzleFailed = false, challenges = {} },
		season = 0, seasonXp = 0,
		settings = copy(Config.DefaultSettings),
		receipts = {}, -- processed Robux receipt ids (unused while product ids are 0)
		appliedPending = {}, -- pids of queued results already applied (DataService pending queue)
	}
end

-- Fill fields missing from an older saved profile (one level deep for nested tables).
function Progression.reconcile(profile)
	for k, v in pairs(Progression.newProfile()) do
		if profile[k] == nil then
			profile[k] = v
		elseif type(v) == "table" and type(profile[k]) == "table" and k ~= "history" then
			for k2, v2 in pairs(v) do
				if profile[k][k2] == nil then
					profile[k][k2] = v2
				end
			end
		end
	end
	return profile
end

function Progression.level(xp)
	return math.floor(xp / P.xpPerLevel) + 1
end

function Progression.season(now)
	return math.floor((now - P.seasonEpoch) / (P.seasonLengthDays * DAY)) + 1
end

-- UTC day number (days since 1970-01-01): the key for dailies and the daily puzzle.
function Progression.day(now)
	return math.floor(now / DAY)
end

function Progression.challengeDef(id)
	for _, c in ipairs(CHALLENGES) do
		if c.id == id then
			return c
		end
	end
	return nil
end

-- 3 distinct challenges, deterministic from the UTC day number (Park-Miller LCG).
function Progression.dailyChallenges(now)
	local s = Progression.day(now) % 2147483646 + 1
	local picks, used = {}, {}
	while #picks < 3 do
		s = (s * 16807) % 2147483647
		local i = s % #CHALLENGES + 1
		if not used[i] then
			used[i] = true
			picks[#picks + 1] = CHALLENGES[i]
		end
	end
	return picks
end

-- New UTC day resets dailies; new season resets season XP.
function Progression.rollover(profile, now)
	local day = Progression.day(now)
	if profile.daily.day ~= day then
		local list = {}
		for _, c in ipairs(Progression.dailyChallenges(now)) do
			list[#list + 1] = { id = c.id, progress = 0, done = false }
		end
		profile.daily = { day = day, puzzleDone = false, puzzleFailed = false, challenges = list }
	end
	local season = Progression.season(now)
	if profile.season ~= season then
		profile.season = season
		profile.seasonXp = 0
	end
end

-- Advance today's challenges that count `stat`. Returns the defs completed by this call.
function Progression.track(profile, stat, n, now)
	Progression.rollover(profile, now)
	local done = {}
	if not n or n <= 0 then
		return done
	end
	for _, c in ipairs(profile.daily.challenges) do
		local def = Progression.challengeDef(c.id)
		if def and def.stat == stat and not c.done then
			c.progress = math.min(def.goal, c.progress + n)
			if c.progress >= def.goal then
				c.done = true
				profile.coins = profile.coins + def.coins
				done[#done + 1] = def
			end
		end
	end
	return done
end

local function statValue(profile, stat)
	local v = profile[stat]
	if type(v) ~= "number" then
		v = profile.stats[stat]
	end
	return v or 0
end

-- Unlock titles whose rule now holds. Returns newly unlocked Config.Titles entries.
function Progression.checkTitles(profile)
	local got = {}
	for _, t in ipairs(Config.Titles) do
		if not profile.titles[t.id] and statValue(profile, t.rule.stat) >= t.rule.atLeast then
			profile.titles[t.id] = true
			profile.title = t.id
			got[#got + 1] = t
		end
	end
	return got
end

function Progression.titleName(id)
	for _, t in ipairs(Config.Titles) do
		if t.id == id then
			return t.name
		end
	end
	return ""
end

local function addXp(profile, xp)
	local before = profile.level
	profile.xp = profile.xp + xp
	profile.seasonXp = (profile.seasonXp or 0) + xp
	profile.level = Progression.level(profile.xp)
	return profile.level > before
end

local function append(dst, src)
	for _, v in ipairs(src) do
		dst[#dst + 1] = v
	end
end

-- r = {result = "win"|"loss"|"draw", ranked, ratingDelta, opponent, pgn, mode}
-- Returns {titles = {...}, challenges = {...}, levelUp = bool}.
function Progression.applyResult(profile, r, now)
	Progression.rollover(profile, now)
	local out = { titles = {}, challenges = {}, levelUp = false }
	profile.games = profile.games + 1
	local xp, coins
	if r.result == "win" then
		profile.wins = profile.wins + 1
		profile.streak = profile.streak + 1
		profile.bestStreak = math.max(profile.bestStreak, profile.streak)
		xp, coins = P.xpWin, P.coinsWin
	elseif r.result == "draw" then
		profile.draws = profile.draws + 1
		profile.streak = 0
		xp, coins = P.xpDraw, math.floor((P.coinsWin + P.coinsLoss) / 2)
	else
		profile.losses = profile.losses + 1
		profile.streak = 0
		xp, coins = P.xpLoss, P.coinsLoss
	end
	local delta = 0
	if r.ranked and r.ratingDelta then
		local new = math.max(Config.Rating.floor, profile.rating + r.ratingDelta)
		delta = new - profile.rating
		profile.rating = new
	end
	profile.coins = profile.coins + coins
	out.levelUp = addXp(profile, xp)
	table.insert(profile.history, 1, {
		opponent = r.opponent or "?", result = r.result, delta = delta,
		pgn = r.pgn or "", mode = r.mode or "", time = now,
	})
	while #profile.history > HISTORY_MAX do
		table.remove(profile.history)
	end
	append(out.challenges, Progression.track(profile, "games", 1, now))
	if r.result == "win" then
		append(out.challenges, Progression.track(profile, "wins", 1, now))
	end
	append(out.titles, Progression.checkTitles(profile))
	return out
end

-- stats = {blunders = n, forks = n, ...} (from gameStats or puzzles). Same return shape.
function Progression.applyStats(profile, stats, now)
	Progression.rollover(profile, now)
	local out = { titles = {}, challenges = {}, levelUp = false }
	for k, v in pairs(stats) do
		if v > 0 then
			profile.stats[k] = (profile.stats[k] or 0) + v
			append(out.challenges, Progression.track(profile, k, v, now))
		end
	end
	if (stats.brilliants or 0) > 0 then
		out.levelUp = addXp(profile, stats.brilliants * P.xpBrilliant)
	end
	append(out.titles, Progression.checkTitles(profile))
	return out
end

-- A solved puzzle: xp for every rush puzzle and for the first daily attempt (+ daily coins).
-- Replaying a daily that was already solved or failed today pays nothing.
function Progression.puzzleSolved(profile, daily, now)
	Progression.rollover(profile, now)
	local d = profile.daily
	if daily and (d.puzzleDone or d.puzzleFailed) then
		return { titles = {}, challenges = {}, levelUp = false }
	end
	if not daily then
		d.rushPaid = (d.rushPaid or 0) + 1
		if d.rushPaid > P.rushPaidPerDay then
			return { titles = {}, challenges = {}, levelUp = false }
		end
	end
	local out = Progression.applyStats(profile, { puzzles = 1, dailyPuzzle = daily and 1 or 0 }, now)
	out.levelUp = addXp(profile, P.xpPuzzle) or out.levelUp
	if daily then
		d.puzzleDone = true
		profile.coins = profile.coins + P.coinsDailyPuzzle
	end
	return out
end

local function has(list, id)
	for _, v in ipairs(list or {}) do
		if v == id then
			return true
		end
	end
	return false
end

-- review: list of {color, label, events, evalAfter (mover POV), promo}. result: "win"|"loss"|"draw".
function Progression.gameStats(review, color, result)
	local s = { blunders = 0, brilliants = 0, forks = 0, queenSacs = 0, promotions = 0, checkmates = 0, lostWinning = 0 }
	local wasWinning = false
	for _, r in ipairs(review) do
		if r.color == color then
			if r.label == "Blunder" then
				s.blunders = s.blunders + 1
			elseif r.label == "Brilliant" then
				s.brilliants = s.brilliants + 1
			end
			if has(r.events, "DOUBLE_FORK") or has(r.events, "TRIPLE_FORK") then
				s.forks = s.forks + 1
			end
			if has(r.events, "QUEEN_SAC") then
				s.queenSacs = s.queenSacs + 1
			end
			if has(r.events, "CHECKMATE") then
				s.checkmates = s.checkmates + 1
			end
			if r.promo then
				s.promotions = s.promotions + 1
			end
			if (r.evalAfter or 0) >= Config.Analysis.decided then
				wasWinning = true
			end
		end
	end
	if result == "loss" and wasWinning then
		s.lostWinning = 1
	end
	return s
end

return Progression
