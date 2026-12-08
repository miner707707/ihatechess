-- Remotes, payload validation, per-player rate limiting. Every client message enters here.
-- Handlers get a sanitized copy holding only whitelisted, type/range-checked fields.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Config = require(ReplicatedStorage.Shared.Config)

local Net = {}
local handlers, queries, buckets = {}, {}, {}
local Action, State, Query

-- Validators ------------------------------------------------------------------------------
local function int(lo, hi)
	return function(v)
		return type(v) == "number" and v == v and v % 1 == 0 and v >= lo and v <= hi
	end
end
local function str(v)
	return type(v) == "string" and #v > 0 and #v <= Config.Net.maxPayloadString
end
local function oneOf(set)
	return function(v)
		return type(v) == "string" and set[v] == true
	end
end
local function opt(f)
	return function(v)
		return v == nil or f(v)
	end
end
local function bool(v)
	return type(v) == "boolean"
end

local tcs, emojis = {}, {}
for id in pairs(Config.TimeControls) do
	tcs[id] = true
end
for _, e in ipairs(Config.ReactionEmoji) do
	emojis[e] = true
end
local sq = int(0, 63)
local tc = oneOf(tcs)
local id = str
local userId = int(-2 ^ 53, 2 ^ 53) -- Studio test players are -1, -2...; GetPlayerByUserId rejects unknown ids

-- kind -> { field = validator }. Unknown kinds and unknown fields are dropped.
local SCHEMA = {
	queue = { mode = oneOf({ ranked = true, casual = true }), tc = tc },
	cancelQueue = {},
	move = { id = id, from = sq, to = sq, promo = opt(oneOf({ q = true, r = true, b = true, n = true })) },
	resign = { id = id },
	offerDraw = { id = id },
	answerDraw = { id = id, yes = bool },
	rematch = { id = id },
	playAI = { level = int(1, #Config.Engine.levels), tc = tc },
	challenge = { userId = userId, tc = tc },
	answerChallenge = { fromId = userId, yes = bool },
	spectate = { id = id },
	leaveMatch = {},
	react = { id = id, emoji = oneOf(emojis) },
	puzzleStart = { kind = oneOf({ daily = true, rush = true }) },
	puzzleMove = { from = sq, to = sq, promo = opt(oneOf({ q = true, r = true, b = true, n = true })) },
	equip = { itemId = str },
	buy = { itemId = str },
	settings = {}, -- filled below: every Config.DefaultSettings key, optional boolean
}
for k in pairs(Config.DefaultSettings) do
	SCHEMA.settings[k] = opt(bool)
end
local QUERIES = { profile = true, leaderboard = true, matches = true, shop = true }

-- Copy of payload with only schema fields; nil if any field fails its validator.
local function sanitize(schema, payload)
	local clean = {}
	for field, check in pairs(schema) do
		local v = payload[field]
		if not check(v) then
			return nil
		end
		clean[field] = v
	end
	return clean
end

-- Token bucket: Config.Net.maxActionsPerSecond refill, Config.Net.burst capacity. Shared by Action and Query.
local function allow(player)
	local now = os.clock()
	local b = buckets[player]
	if not b then
		b = { tokens = Config.Net.burst, t = now }
		buckets[player] = b
	end
	b.tokens = math.min(Config.Net.burst, b.tokens + (now - b.t) * Config.Net.maxActionsPerSecond)
	b.t = now
	if b.tokens < 1 then
		return false
	end
	b.tokens = b.tokens - 1
	return true
end

-- API ---------------------------------------------------------------------------------------
function Net.on(kind, fn)
	assert(SCHEMA[kind], "unknown action kind " .. tostring(kind))
	handlers[kind] = fn
end

function Net.onQuery(kind, fn)
	assert(QUERIES[kind], "unknown query kind " .. tostring(kind))
	queries[kind] = fn
end

function Net.send(player, kind, payload)
	if player and player.Parent == Players then
		local ok, err = pcall(State.FireClient, State, player, kind, payload)
		if not ok then
			warn("[Net] send " .. kind .. ": " .. tostring(err))
		end
	end
end

function Net.toast(player, text)
	Net.send(player, "toast", { text = text })
end

function Net.init()
	local folder = ReplicatedStorage:FindFirstChild("Remotes") or Instance.new("Folder")
	folder.Name = "Remotes"
	local function remote(class, name)
		local r = folder:FindFirstChild(name) or Instance.new(class)
		r.Name = name
		r.Parent = folder
		return r
	end
	Action = remote("RemoteEvent", "Action")
	State = remote("RemoteEvent", "State")
	Query = remote("RemoteFunction", "Query")
	folder.Parent = ReplicatedStorage

	Action.OnServerEvent:Connect(function(player, kind, payload)
		if type(kind) ~= "string" or not allow(player) then
			return
		end
		local schema, fn = SCHEMA[kind], handlers[kind]
		if not schema or not fn or (payload ~= nil and type(payload) ~= "table") then
			return
		end
		local clean = sanitize(schema, payload or {})
		if not clean then
			return
		end
		local ok, err = pcall(fn, player, clean)
		if not ok then
			warn("[Net] " .. kind .. " from " .. player.UserId .. ": " .. tostring(err))
		end
	end)

	Query.OnServerInvoke = function(player, kind)
		if type(kind) ~= "string" or not QUERIES[kind] or not queries[kind] or not allow(player) then
			return nil
		end
		local ok, res = pcall(queries[kind], player)
		if not ok then
			warn("[Net] query " .. kind .. ": " .. tostring(res))
			return nil
		end
		return res
	end

	Players.PlayerRemoving:Connect(function(player)
		buckets[player] = nil
	end)
end

return Net
