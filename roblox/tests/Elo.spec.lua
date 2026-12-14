-- Elo maths. Pure: runs in Studio (ServerScriptService.Tests) or a plain Lua 5.1 runner.
local Elo = require(script and game:GetService("ReplicatedStorage").Shared.Elo or "Elo")
local Config = require(script and game:GetService("ReplicatedStorage").Shared.Config or "Config")

return function(t)
	t.test("expected score of equal ratings is one half", function()
		t.eq(Elo.expected(1200, 1200), 0.5)
	end)

	t.test("expected score 400 points down is 1/11", function()
		t.ok(math.abs(Elo.expected(1000, 1400) - 1 / 11) < 1e-9, "1/11")
	end)

	t.test("new player beating an equal gains kNew/2", function()
		local new, delta = Elo.update(800, 800, 1, 0)
		t.eq(delta, Config.Rating.kNew / 2)
		t.eq(new, 800 + Config.Rating.kNew / 2)
	end)

	t.test("established player uses k", function()
		local _, delta = Elo.update(1500, 1500, 0, Config.Rating.kNewGames)
		t.eq(delta, -Config.Rating.k / 2)
	end)

	t.test("draw between equals changes nothing", function()
		local new, delta = Elo.update(1000, 1000, 0.5, 50)
		t.eq(new, 1000)
		t.eq(delta, 0)
	end)

	t.test("upset win against a stronger player is worth more", function()
		local _, up = Elo.update(1000, 1400, 1, 50)
		local _, even = Elo.update(1000, 1000, 1, 50)
		t.ok(up > even, "upset bonus")
		t.eq(up, 22) -- 24 * (1 - 1/11) = 21.8 -> 22
	end)

	t.test("rating never drops below the floor", function()
		local f = Config.Rating.floor
		local new, delta = Elo.update(f + 5, f + 5, 0, 50)
		t.eq(new, f)
		t.eq(delta, -5)
	end)

	t.test("rank names by rating", function()
		t.eq(Elo.rank(0).name, "Bronze")
		t.eq(Elo.rank(899).name, "Bronze")
		t.eq(Elo.rank(900).name, "Silver")
		t.eq(Elo.rank(1200).name, "Gold")
		t.eq(Elo.rank(2000).name, "Master")
		t.eq(Elo.rank(2399).name, "Grandmaster")
		t.eq(Elo.rank(5000).name, "Chess Demon")
	end)

	t.test("matchmaking window grows with waiting time and is capped", function()
		t.eq(Elo.window(0), Config.Rating.matchWindowStart)
		t.eq(Elo.window(10), Config.Rating.matchWindowStart + 10 * Config.Rating.matchWindowGrowth)
		t.eq(Elo.window(100000), Config.Rating.matchWindowMax)
	end)
end
