-- Global rating leaderboard (OrderedDataStore) with a cached top list, plus leaderstats.
local Players = game:GetService("Players")
local DataStoreService = game:GetService("DataStoreService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Config = require(ReplicatedStorage.Shared.Config)
local Elo = require(ReplicatedStorage.Shared.Elo)

local TOP_N = 50
local REFRESH_SECONDS = 60 -- ponytail: both could move to Config.Data if they need tuning

local Leaderboard = {}
Leaderboard.onRefresh = nil -- function(rows) called after each refresh (lobby board)
local store
local top = {} -- { {userId, name, rating, rank} }
local names = {} -- [userId] = name cache

local function nameOf(userId)
	if not names[userId] then
		local p = Players:GetPlayerByUserId(userId)
		local ok, n = pcall(function()
			return p and p.Name or Players:GetNameFromUserIdAsync(userId)
		end)
		names[userId] = ok and n or ("Player" .. userId)
	end
	return names[userId]
end

function Leaderboard.update(userId, rating)
	if not store then
		return
	end
	task.spawn(function()
		local ok, err = pcall(function()
			store:SetAsync(tostring(userId), math.floor(rating))
		end)
		if not ok then
			warn("[Leaderboard] " .. tostring(err))
		end
	end)
end

function Leaderboard.top()
	return top
end

-- leaderstats (Rating, Rank) and nametag attributes (Rating, Rank, Title).
function Leaderboard.show(player, rating, titleName)
	local stats = player:FindFirstChild("leaderstats")
	if not stats then
		stats = Instance.new("Folder")
		stats.Name = "leaderstats"
		local r = Instance.new("IntValue")
		r.Name = "Rating"
		r.Parent = stats
		local k = Instance.new("StringValue")
		k.Name = "Rank"
		k.Parent = stats
		stats.Parent = player
	end
	local rank = Elo.rank(rating).name
	stats.Rating.Value = rating
	stats.Rank.Value = rank
	player:SetAttribute("Rating", rating)
	player:SetAttribute("Rank", rank)
	player:SetAttribute("Title", titleName or "")
end

local function refresh()
	local ok, err = pcall(function()
		local page = store:GetSortedAsync(false, TOP_N):GetCurrentPage()
		local rows = {}
		for _, e in ipairs(page) do
			local userId = tonumber(e.key)
			if userId then
				rows[#rows + 1] = { userId = userId, name = nameOf(userId), rating = e.value, rank = Elo.rank(e.value).name }
			end
		end
		top = rows
	end)
	if not ok then
		warn("[Leaderboard] refresh: " .. tostring(err))
	end
	if Leaderboard.onRefresh then
		pcall(Leaderboard.onRefresh, top)
	end
end

function Leaderboard.init()
	local ok, s = pcall(DataStoreService.GetOrderedDataStore, DataStoreService, Config.Data.leaderboardStore)
	if not ok then
		warn("[Leaderboard] no store: " .. tostring(s))
		return
	end
	store = s
	task.spawn(function()
		while true do
			refresh()
			task.wait(REFRESH_SECONDS)
		end
	end)
end

return Leaderboard
