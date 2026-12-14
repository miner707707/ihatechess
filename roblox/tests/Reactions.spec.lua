-- Reaction line picker. Pure: runs in Studio or the plain Lua 5.1 runner.
local Reactions = require(script and game:GetService("ReplicatedStorage").Shared.Reactions or "Reactions")
local Config = require(script and game:GetService("ReplicatedStorage").Shared.Config or "Config")

return function(t)
	t.test("every event has a pool with common, rare and legendary lines", function()
		for id, ev in pairs(Config.Events) do
			local seen = {}
			for _, l in ipairs(ev.lines or {}) do
				seen[l[2]] = true
			end
			t.ok(seen.common and seen.rare and seen.legendary, id .. " pool")
		end
	end)

	t.test("pick never repeats the previous line", function()
		local r = 0
		local function rand()
			r = (r * 7 + 3) % 100
			return r / 100
		end
		local last
		for _ = 1, 200 do
			local line = Reactions.pick("BLUNDER", last, rand)
			t.ok(line ~= last, "repeat: " .. tostring(line))
			last = line
		end
	end)

	t.test("rarity weights: low roll is legendary, high roll is common", function()
		local _, rar = Reactions.pick("BLUNDER", nil, function() return 0.01 end)
		t.eq(rar, "legendary")
		local _, rar2 = Reactions.pick("BLUNDER", nil, function() return 0.99 end)
		t.eq(rar2, "common")
	end)

	t.test("unknown event gives nil", function()
		t.eq(Reactions.pick("NOPE", nil, math.random), nil)
	end)
end
