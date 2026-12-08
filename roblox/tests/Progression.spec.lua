-- Progression: pure profile maths (XP, levels, streaks, titles, dailies, seasons, review stats).
local Progression = require(script and game:GetService("ServerScriptService").Server.Progression or "Progression")
local Config = require(script and game:GetService("ReplicatedStorage").Shared.Config or "Config")

local P = Config.Progression
local DAY = 86400
local NOW = P.seasonEpoch + 10 * DAY

return function(t)
	t.test("new profile starts at the start rating and level 1", function()
		local p = Progression.newProfile()
		t.eq(p.rating, Config.Rating.start)
		t.eq(p.level, 1)
		t.eq(p.coins, 0)
		t.eq(#p.history, 0)
		t.eq(p.equipped.board, Config.DefaultEquip.board)
		t.eq(p.settings.banners, true)
	end)

	t.test("levels every xpPerLevel", function()
		t.eq(Progression.level(0), 1)
		t.eq(Progression.level(P.xpPerLevel - 1), 1)
		t.eq(Progression.level(P.xpPerLevel), 2)
		t.eq(Progression.level(P.xpPerLevel * 5 + 3), 6)
	end)

	t.test("seasons start at 1 on the epoch", function()
		t.eq(Progression.season(P.seasonEpoch), 1)
		t.eq(Progression.season(P.seasonEpoch + P.seasonLengthDays * DAY - 1), 1)
		t.eq(Progression.season(P.seasonEpoch + P.seasonLengthDays * DAY), 2)
	end)

	t.test("day number is the UTC day", function()
		t.eq(Progression.day(0), 0)
		t.eq(Progression.day(DAY - 1), 0)
		t.eq(Progression.day(P.seasonEpoch), 20430) -- 2025-12-08
	end)

	t.test("a ranked win adds games, wins, streak, xp, coins and rating", function()
		local p = Progression.newProfile()
		local out = Progression.applyResult(p, { result = "win", ranked = true, ratingDelta = 20, opponent = "Bob", pgn = "1. e4 *" }, NOW)
		t.eq(p.games, 1)
		t.eq(p.wins, 1)
		t.eq(p.streak, 1)
		t.eq(p.bestStreak, 1)
		t.eq(p.xp, P.xpWin)
		t.eq(p.coins >= P.coinsWin, true)
		t.eq(p.rating, Config.Rating.start + 20)
		t.eq(p.history[1].opponent, "Bob")
		t.eq(p.history[1].delta, 20)
		t.ok(out.titles and out.challenges, "returns unlock lists")
	end)

	t.test("a loss resets the streak but keeps the best streak", function()
		local p = Progression.newProfile()
		Progression.applyResult(p, { result = "win" }, NOW)
		Progression.applyResult(p, { result = "win" }, NOW)
		Progression.applyResult(p, { result = "loss" }, NOW)
		t.eq(p.streak, 0)
		t.eq(p.bestStreak, 2)
		t.eq(p.losses, 1)
	end)

	t.test("an unranked game ignores ratingDelta", function()
		local p = Progression.newProfile()
		Progression.applyResult(p, { result = "loss", ranked = false, ratingDelta = -30 }, NOW)
		t.eq(p.rating, Config.Rating.start)
	end)

	t.test("rating never goes below the floor", function()
		local p = Progression.newProfile()
		p.rating = Config.Rating.floor + 5
		Progression.applyResult(p, { result = "loss", ranked = true, ratingDelta = -40 }, NOW)
		t.eq(p.rating, Config.Rating.floor)
	end)

	t.test("history keeps the newest 20 games", function()
		local p = Progression.newProfile()
		for i = 1, 25 do
			Progression.applyResult(p, { result = "draw", opponent = "o" .. i }, NOW)
		end
		t.eq(#p.history, 20)
		t.eq(p.history[1].opponent, "o25")
		t.eq(p.history[20].opponent, "o6")
	end)

	t.test("daily challenges: 3 distinct, same for the same day", function()
		local a = Progression.dailyChallenges(NOW)
		local b = Progression.dailyChallenges(NOW + 3600)
		t.eq(#a, 3)
		t.ok(a[1].id ~= a[2].id and a[1].id ~= a[3].id and a[2].id ~= a[3].id, "distinct")
		for i = 1, 3 do
			t.eq(a[i].id, b[i].id)
		end
	end)

	t.test("daily challenges differ across days", function()
		local same = true
		for d = 1, 7 do
			local x, y = Progression.dailyChallenges(NOW), Progression.dailyChallenges(NOW + d * DAY)
			for i = 1, 3 do
				if x[i].id ~= y[i].id then
					same = false
				end
			end
		end
		t.eq(same, false)
	end)

	t.test("rollover resets dailies on a new UTC day only", function()
		local p = Progression.newProfile()
		Progression.rollover(p, NOW)
		p.daily.puzzleDone = true
		Progression.rollover(p, NOW + 60)
		t.eq(p.daily.puzzleDone, true)
		Progression.rollover(p, NOW + DAY)
		t.eq(p.daily.puzzleDone, false)
		t.eq(p.daily.day, Progression.day(NOW + DAY))
		t.eq(#p.daily.challenges, 3)
	end)

	t.test("tracking completes a challenge once and pays its coins once", function()
		local p = Progression.newProfile()
		Progression.rollover(p, NOW)
		local c = p.daily.challenges[1]
		local def = Progression.challengeDef(c.id)
		local done = Progression.track(p, def.stat, def.goal, NOW)
		t.eq(#done, 1)
		t.eq(p.coins, def.coins)
		t.eq(#Progression.track(p, def.stat, def.goal, NOW), 0)
		t.eq(p.coins, def.coins)
	end)

	t.test("titles unlock at their threshold, once", function()
		local p = Progression.newProfile()
		p.stats.blunders = 24
		t.eq(#Progression.checkTitles(p), 0)
		local out = Progression.applyStats(p, { blunders = 1 }, NOW)
		t.eq(#out.titles, 1)
		t.eq(out.titles[1].id, "blunderer")
		t.eq(p.titles.blunderer, true)
		t.eq(p.title, "blunderer")
		t.eq(#Progression.checkTitles(p), 0)
	end)

	t.test("rating title reads the top-level rating", function()
		local p = Progression.newProfile()
		p.rating = 1600
		local got = Progression.checkTitles(p)
		t.eq(#got, 1)
		t.eq(got[1].id, "ihatechess")
	end)

	t.test("brilliant moves give bonus xp", function()
		local p = Progression.newProfile()
		Progression.applyStats(p, { brilliants = 2 }, NOW)
		t.eq(p.xp, 2 * P.xpBrilliant)
	end)

	t.test("first daily puzzle solve pays xp and coins once", function()
		local p = Progression.newProfile()
		Progression.puzzleSolved(p, true, NOW)
		t.eq(p.xp, P.xpPuzzle)
		t.eq(p.daily.puzzleDone, true)
		t.eq(p.stats.puzzles, 1)
		local coins = p.coins
		t.ok(coins >= P.coinsDailyPuzzle, "daily coins")
		Progression.puzzleSolved(p, true, NOW)
		t.eq(p.xp, P.xpPuzzle)
		t.eq(p.coins, coins)
	end)

	t.test("a failed daily puzzle pays nothing on a later solve", function()
		local p = Progression.newProfile()
		Progression.rollover(p, NOW)
		p.daily.puzzleFailed = true
		Progression.puzzleSolved(p, true, NOW)
		t.eq(p.xp, 0)
		t.eq(p.coins, 0)
	end)

	t.test("rush puzzles pay xp but no coins", function()
		local p = Progression.newProfile()
		Progression.puzzleSolved(p, false, NOW)
		Progression.puzzleSolved(p, false, NOW)
		t.eq(p.xp, 2 * P.xpPuzzle)
		t.eq(p.stats.puzzles, 2)
		t.eq(p.daily.puzzleDone, false)
	end)

	t.test("rush xp stops after the daily cap", function()
		local p = Progression.newProfile()
		for _ = 1, P.rushPaidPerDay + 5 do
			Progression.puzzleSolved(p, false, NOW)
		end
		t.eq(p.stats.puzzles, P.rushPaidPerDay)
	end)

	t.test("game stats are counted for one colour from the review", function()
		local review = {
			{ color = "w", label = "Blunder", events = { "BLUNDER" }, evalAfter = 700 },
			{ color = "b", label = "Blunder", events = { "BLUNDER" }, evalAfter = -50 },
			{ color = "w", label = "Brilliant", events = { "BRILLIANT", "DOUBLE_FORK" }, evalAfter = 650 },
			{ color = "w", label = "Best", events = { "TRIPLE_FORK", "QUEEN_SAC" }, evalAfter = 0, promo = "q" },
			{ color = "w", label = "Best", events = { "CHECKMATE" }, evalAfter = 0 },
		}
		local s = Progression.gameStats(review, "w", "win")
		t.eq(s.blunders, 1)
		t.eq(s.brilliants, 1)
		t.eq(s.forks, 2)
		t.eq(s.queenSacs, 1)
		t.eq(s.promotions, 1)
		t.eq(s.checkmates, 1)
		t.eq(s.lostWinning, 0)
		t.eq(Progression.gameStats(review, "w", "loss").lostWinning, 1)
		t.eq(Progression.gameStats(review, "b", "loss").lostWinning, 0)
	end)
end
