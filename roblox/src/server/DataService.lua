-- Player profiles in DataStoreService: UpdateAsync only, retries with backoff, session lock
-- (jobId + time) so two servers never overwrite each other, autosave, BindToClose.
local Players = game:GetService("Players")
local DataStoreService = game:GetService("DataStoreService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Config = require(ReplicatedStorage.Shared.Config)
local Progression = require(script.Parent.Progression)

local D = Config.Data
-- A lock not refreshed for this long belongs to a dead server. Autosave refreshes it.
local LOCK_STALE = D.autosaveSeconds * 3 -- ponytail: derived, add Config.Data.lockStaleSeconds if tuning is needed

local DataService = {}
local profiles = {} -- [userId] = profile (live sessions on this server)
local noSave = {} -- [userId] = true when the store failed on load: never write a blank profile over real data
local store

local function key(userId)
	return "u_" .. userId
end

-- Calls fn with retries and exponential backoff. Returns ok, result.
local function retry(fn)
	local ok, res
	for attempt = 1, D.retries do
		ok, res = pcall(fn)
		if ok then
			return true, res
		end
		warn("[Data] attempt " .. attempt .. ": " .. tostring(res))
		task.wait(2 ^ attempt)
	end
	return false, res
end

local function lockedByOther(data, now)
	return data and data.lock and data.lock.jobId ~= game.JobId and now - (data.lock.time or 0) < LOCK_STALE
end

local function pendingKey(userId)
	return "pending_" .. tostring(userId)
end

-- Applies and clears results queued while another server held the profile.
local function applyPending(userId, profile)
	local ok, list = pcall(store.RemoveAsync, store, pendingKey(userId))
	if not ok then
		warn("[Data] pending " .. userId .. ": " .. tostring(list))
		return
	end
	if type(list) == "table" then
		for _, r in ipairs(list) do
			Progression.applyResult(profile, r, os.time())
		end
	end
end

function DataService.init()
	local ok, s = pcall(DataStoreService.GetDataStore, DataStoreService, D.storeName)
	store = ok and s or nil -- nil in Studio without API access: everyone plays on temporary profiles
	task.spawn(function()
		while true do
			task.wait(D.autosaveSeconds)
			for userId in pairs(profiles) do
				task.spawn(DataService.save, userId, false)
			end
		end
	end)
	game:BindToClose(function()
		local pending = 0
		for userId in pairs(profiles) do
			pending = pending + 1
			task.spawn(function()
				DataService.save(userId, true)
				pending = pending - 1
			end)
		end
		while pending > 0 do
			task.wait(0.1)
		end
	end)
end

-- Loads and locks the profile. Returns profile, or nil if the player must be kicked (held elsewhere).
function DataService.load(player)
	local userId = player.UserId
	local profile, held = nil, false
	for attempt = 1, store and D.retries + 1 or 0 do
		held = false
		local ok, err = pcall(function()
			store:UpdateAsync(key(userId), function(data)
				local now = os.time()
				held = lockedByOther(data, now) and true or false
				if held then
					return nil -- cancel: another live server owns this session
				end
				data = Progression.reconcile(data or Progression.newProfile())
				data.lock = { jobId = game.JobId, time = now }
				profile = data
				return data
			end)
		end)
		if ok and not held then
			break
		end
		if not ok then
			warn("[Data] load " .. userId .. ": " .. tostring(err))
			if game:GetService("RunService"):IsStudio() then
				break -- Studio without API access: use a temporary profile now, not after ~14s of retries
			end
		end
		profile = nil
		if attempt <= D.retries then
			task.wait(2 ^ attempt)
		end
	end
	if held then
		return nil
	end
	if not profile then
		-- Store down (or Studio without API access): play on a temporary profile, never save it.
		noSave[userId] = true
		profile = Progression.newProfile()
	end
	if player.Parent ~= Players then
		return nil -- left while loading; the lock expires on its own
	end
	if store and not noSave[userId] then
		applyPending(userId, profile)
	end
	Progression.rollover(profile, os.time())
	profiles[userId] = profile
	return profile
end

function DataService.get(player)
	return player and profiles[player.UserId]
end

function DataService.getById(userId)
	return profiles[userId]
end

function DataService.isTemporary(player)
	return noSave[player.UserId] == true
end

-- Writes the live profile. release=true drops the session lock (player leaving).
function DataService.save(userId, release)
	local profile = profiles[userId]
	if not profile or noSave[userId] or not store then
		return true
	end
	local ok = retry(function()
		store:UpdateAsync(key(userId), function(data)
			if lockedByOther(data, os.time()) then
				return nil -- someone else took over the session; do not clobber it
			end
			profile.lock = (not release) and { jobId = game.JobId, time = os.time() } or nil
			return profile
		end)
	end)
	return ok
end

function DataService.release(player)
	local userId = player.UserId
	local p = profiles[userId]
	DataService.save(userId, true)
	if profiles[userId] == p then -- they may have rejoined while the save yielded
		profiles[userId] = nil
		noSave[userId] = nil
	end
end

-- Change a profile whether or not the player is on this server (e.g. a ranked leaver's loss).
-- fn(profile) mutates in place. If another live server holds the session, the edit cannot be
-- written; then `pending` (a game result for Progression.applyResult) is queued under its own key
-- and applied on the player's next load, so leaving and rejoining elsewhere cannot dodge a loss.
function DataService.update(userId, fn, pending)
	local live = profiles[userId]
	if live then
		fn(live)
		return true, live
	end
	if not store then
		return false, nil
	end
	local result, held
	local ok = retry(function()
		store:UpdateAsync(key(userId), function(data)
			held = lockedByOther(data, os.time()) and true or false
			if not data or held then
				return nil
			end
			data = Progression.reconcile(data)
			fn(data)
			result = data
			return data
		end)
	end)
	if held and pending then
		retry(function()
			store:UpdateAsync(pendingKey(userId), function(list)
				list = type(list) == "table" and list or {}
				if #list < 20 then
					table.insert(list, pending)
				end
				return list
			end)
		end)
	end
	return ok and result ~= nil, result
end


return DataService
