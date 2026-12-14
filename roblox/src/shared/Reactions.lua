-- Picks a reaction line for an event: weighted rarity (legendary 5%, rare 25%, common 70%),
-- never the same line twice in a row. rand() returns [0, 1).
local Config = require(script and script.Parent.Config or "Config")

local Reactions = {}

function Reactions.pick(eventId, last, rand)
	local ev = Config.Events[eventId]
	if not ev or not ev.lines then
		return nil
	end
	local roll = rand()
	local want = roll < 0.05 and "legendary" or (roll < 0.30 and "rare" or "common")
	local bucket, any = {}, {}
	for _, l in ipairs(ev.lines) do
		if l[1] ~= last then
			table.insert(any, l)
			if l[2] == want then
				table.insert(bucket, l)
			end
		end
	end
	if #bucket == 0 then
		bucket = any
	end
	if #bucket == 0 then
		return ev.text, "common"
	end
	local l = bucket[math.min(#bucket, math.floor(rand() * #bucket) + 1)]
	return l[1], l[2]
end

return Reactions
