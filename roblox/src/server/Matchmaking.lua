-- Queues per (mode, tc). Pairs players on this server first; ranked uses a rating window that
-- grows while waiting (Elo.window). Cross-server: waiting players are posted to a MemoryStore
-- SortedMap per tc; a server that claims an opponent reserves a server, writes the match record
-- and both servers teleport their player there. The reserved server trusts only the MemoryStore
-- record (TeleportData comes through the client). Any MemoryStore/Teleport failure just leaves
-- the player in the local queue (Studio never goes cross-server).
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local HttpService = game:GetService("HttpService")
local TeleportService = game:GetService("TeleportService")
local MemoryStoreService = game:GetService("MemoryStoreService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Config = require(ReplicatedStorage.Shared.Config)
local Elo = require(ReplicatedStorage.Shared.Elo)

-- ponytail: timings for the MemoryStore path; move to Config if they need tuning
local TICK = 1 -- local pairing interval
local CROSS_TICK = 3 -- MemoryStore poll interval (keeps us far inside request quotas)
local ENTRY_TTL = 30 -- queue entry expiry; re-posted every CROSS_TICK while waiting
local MATCH_TTL = 300 -- match record expiry
local ARRIVE_SECONDS = 60 -- reserved server waits this long for both players

local Matchmaking = {}
local deps -- {Net, DataService, MatchService}
local queue = {} -- [userId] = {player, mode, tc, rating, since, posted}
local maps = {} -- [tc] = SortedMap
local records -- SortedMap of match records
local cross = false

local function entryKey(userId)
	return tostring(userId)
end

local function compatible(mode, ra, wa, rb, wb)
	if mode ~= "ranked" then
		return true
	end
	return math.abs(ra - rb) <= math.min(Elo.window(wa), Elo.window(wb))
end

local function unpost(e)
	if e.posted and maps[e.tc] then
		pcall(maps[e.tc].RemoveAsync, maps[e.tc], entryKey(e.player.UserId))
	end
	e.posted = nil
end

local function remove(userId, notify)
	local e = queue[userId]
	if not e then
		return
	end
	queue[userId] = nil
	task.spawn(unpost, e)
	if notify then
		deps.Net.send(e.player, "queue", { searching = false, mode = e.mode, tc = e.tc })
	end
end

function Matchmaking.join(player, p)
	if deps.MatchService.isBusy(player.UserId) then
		deps.Net.toast(player, "Finish your game first.")
		return
	end
	local profile = deps.DataService.get(player)
	if not profile or (p.mode == "ranked" and deps.DataService.isTemporary(player)) then
		deps.Net.toast(player, "Your save did not load, so ranked is off this session.")
		return
	end
	remove(player.UserId, false)
	queue[player.UserId] = {
		player = player, mode = p.mode, tc = p.tc, since = os.clock(),
		rating = profile and profile.rating or Config.Rating.start,
	}
	deps.Net.send(player, "queue", { searching = true, mode = p.mode, tc = p.tc })
end

function Matchmaking.leave(player)
	remove(player.UserId, true)
end

local function start(mode, tc, a, b)
	local flip = math.random() < 0.5
	return deps.MatchService.create({ mode = mode, tc = tc, white = flip and a or b, black = flip and b or a })
end

-- Local pairing: oldest waiter first.
local function pairLocal()
	local list = {}
	for _, e in pairs(queue) do
		if not e.claiming then
			list[#list + 1] = e
		end
	end
	table.sort(list, function(x, y)
		return x.since < y.since
	end)
	local now, used = os.clock(), {}
	for i, a in ipairs(list) do
		for j = i + 1, #list do
			local b = list[j]
			if not used[a] and not used[b] and a.mode == b.mode and a.tc == b.tc
				and compatible(a.mode, a.rating, now - a.since, b.rating, now - b.since) then
				used[a], used[b] = true, true
				remove(a.player.UserId, false)
				remove(b.player.UserId, false)
				if not start(a.mode, a.tc, a.player, b.player) then
					deps.Net.send(a.player, "queue", { searching = false })
					deps.Net.send(b.player, "queue", { searching = false })
				end
			end
		end
	end
end

-- Cross-server ------------------------------------------------------------------------------
local function teleport(player, accessCode, data)
	local opts = Instance.new("TeleportOptions")
	opts.ReservedServerAccessCode = accessCode
	opts:SetTeleportData(data)
	local ok, err = pcall(TeleportService.TeleportAsync, TeleportService, game.PlaceId, { player }, opts)
	if not ok then
		warn("[MM] teleport: " .. tostring(err))
		deps.Net.toast(player, "Could not reach the match server.")
	end
end

-- Mark our own entry as taken (by us) so nobody else claims it while we claim someone.
local function lockSelf(map, userId)
	local ok, v = pcall(map.UpdateAsync, map, entryKey(userId), function(old)
		if old and not old.claimed then
			old.claimed = { by = userId }
			return old
		end
		return nil
	end, ENTRY_TTL)
	return ok and v ~= nil
end

local function unlockSelf(map, userId)
	pcall(map.UpdateAsync, map, entryKey(userId), function(old)
		if old and old.claimed and old.claimed.by == userId and not old.claimed.matchKey then
			old.claimed = nil
			return old
		end
		return nil
	end, ENTRY_TTL)
end

local function tryClaim(e, map, v)
	local me = e.player.UserId
	e.claiming = true -- keeps pairLocal off this entry while we yield
	if queue[me] ~= e or not lockSelf(map, me) then
		e.claiming = nil
		return false
	end
	local okR, accessCode = pcall(TeleportService.ReserveServer, TeleportService, game.PlaceId)
	if not okR then
		unlockSelf(map, me)
		return false
	end
	local matchKey = HttpService:GenerateGUID(false)
	local flip = math.random() < 0.5
	local record = { white = flip and me or v.userId, black = flip and v.userId or me, tc = e.tc, mode = e.mode }
	local okW = pcall(records.SetAsync, records, matchKey, record, MATCH_TTL)
	local claimed = false
	if okW then
		local okC, res = pcall(map.UpdateAsync, map, entryKey(v.userId), function(old)
			if old and not old.claimed then
				old.claimed = { by = me, matchKey = matchKey, accessCode = accessCode }
				return old
			end
			return nil
		end, ENTRY_TTL)
		claimed = okC and res ~= nil
	end
	if not claimed or queue[me] ~= e then
		unlockSelf(map, me)
		e.claiming = nil
		return false
	end
	queue[me] = nil
	pcall(map.RemoveAsync, map, entryKey(me))
	teleport(e.player, accessCode, { matchKey = matchKey, white = record.white, black = record.black, tc = e.tc })
	return true
end

local function crossTick()
	local ranges = {}
	local now, wall = os.clock(), os.time()
	local snapshot = {}
	for userId, e in pairs(queue) do
		snapshot[userId] = e
	end
	-- ponytail: a player claimed remotely can still be paired locally in the <= CROSS_TICK gap;
	-- the remote opponent then times out back to the lobby (ARRIVE_SECONDS).
	for userId, e in pairs(snapshot) do
		local map = maps[e.tc]
		local key = entryKey(userId)
		-- Were we claimed by another server?
		local okG, mine = pcall(map.GetAsync, map, key)
		if queue[userId] ~= e then
			-- matched locally or left while we yielded
		elseif okG and mine and mine.claimed and mine.claimed.matchKey and mine.claimed.by ~= userId then
			queue[userId] = nil
			pcall(map.RemoveAsync, map, key)
			teleport(e.player, mine.claimed.accessCode, { matchKey = mine.claimed.matchKey, tc = e.tc })
		elseif okG and not (mine and mine.claimed) then
			-- (Re)post ourselves, then look for someone on another server.
			local since = wall - math.floor(now - e.since)
			e.posted = pcall(map.SetAsync, map, key,
				{ userId = userId, rating = e.rating, mode = e.mode, jobId = game.JobId, since = since },
				ENTRY_TTL, e.rating) or nil
			if not ranges[e.tc] then
				local okR, items = pcall(map.GetRangeAsync, map, Enum.SortDirection.Ascending, 100)
				ranges[e.tc] = okR and items or {}
			end
			for _, item in ipairs(ranges[e.tc]) do
				local v = item.value
				if type(v) == "table" and v.jobId ~= game.JobId and not v.claimed and v.mode == e.mode
					and compatible(e.mode, e.rating, now - e.since, v.rating, wall - (v.since or wall)) then
					if tryClaim(e, map, v) then
						break
					end
				end
			end
		end
	end
end

-- Reserved match server ------------------------------------------------------------------------
local pending = {} -- [matchKey] = record (once verified)

-- Called for every player after their profile loaded. No-op on public servers.
function Matchmaking.playerJoined(player)
	if game.PrivateServerId == "" or game.PrivateServerOwnerId ~= 0 or not records then
		return
	end
	local data = player:GetJoinData().TeleportData
	local matchKey = type(data) == "table" and data.matchKey
	if type(matchKey) ~= "string" or #matchKey > Config.Net.maxPayloadString then
		return
	end
	local record = pending[matchKey]
	if not record then
		local ok, r = pcall(records.GetAsync, records, matchKey)
		if not ok or type(r) ~= "table" or not Config.TimeControls[r.tc] or not Config.Modes[r.mode] then
			return
		end
		record = r
		pending[matchKey] = record
	end
	if player.UserId ~= record.white and player.UserId ~= record.black then
		return -- forged or stale TeleportData
	end
	local w, b = Players:GetPlayerByUserId(record.white), Players:GetPlayerByUserId(record.black)
	if w and b and not record.started then
		record.started = true
		pcall(records.RemoveAsync, records, matchKey)
		deps.MatchService.create({ mode = record.mode, tc = record.tc, white = w, black = b })
		return
	end
	task.delay(ARRIVE_SECONDS, function()
		if not record.started and player.Parent == Players then
			deps.Net.toast(player, "Your opponent never arrived. Back to the lobby!")
			pcall(TeleportService.TeleportAsync, TeleportService, game.PlaceId, { player })
		end
	end)
end

function Matchmaking.init(d)
	deps = d
	if not RunService:IsStudio() then
		cross = pcall(function()
			for id in pairs(Config.TimeControls) do
				maps[id] = MemoryStoreService:GetSortedMap("mmq_" .. id)
			end
			records = MemoryStoreService:GetSortedMap("mm_matches")
		end)
	end
	task.spawn(function()
		while true do
			task.wait(TICK)
			local ok, err = pcall(pairLocal)
			if not ok then
				warn("[MM] " .. tostring(err))
			end
		end
	end)
	if cross then
		task.spawn(function()
			while true do
				task.wait(CROSS_TICK)
				local ok, err = pcall(crossTick)
				if not ok then
					warn("[MM] cross: " .. tostring(err))
				end
			end
		end)
	end
end

function Matchmaking.playerRemoving(player)
	remove(player.UserId, false)
end

return Matchmaking
