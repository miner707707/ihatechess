-- Rating maths: expected score, Elo update with floor, rank lookup, matchmaking window.
local Config = require(script and script.Parent.Config or "Config")

local R = Config.Rating
local Elo = {}

-- Expected score of a player rated `a` against `b`.
function Elo.expected(a, b)
	return 1 / (1 + 10 ^ ((b - a) / 400))
end

-- score: 1 win, 0.5 draw, 0 loss. games: games played before this one (picks K).
-- Returns new rating and the change actually applied (after the floor).
function Elo.update(rating, opponent, score, games)
	local k = (games or 0) < R.kNewGames and R.kNew or R.k
	local delta = math.floor(k * (score - Elo.expected(rating, opponent)) + 0.5)
	local new = math.max(R.floor, rating + delta)
	return new, new - rating
end

-- Highest Config.Ranks entry whose min <= rating.
function Elo.rank(rating)
	local best = Config.Ranks[1]
	for _, r in ipairs(Config.Ranks) do
		if rating >= r.min then
			best = r
		end
	end
	return best
end

-- Rating window for a player who has waited `seconds` in the queue.
function Elo.window(seconds)
	return math.min(R.matchWindowMax, R.matchWindowStart + seconds * R.matchWindowGrowth)
end

return Elo
