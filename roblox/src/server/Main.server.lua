-- Server entry: wires remotes, profiles, matches, matchmaking, puzzles, shop, leaderboard, lobby.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"))

local Server = script.Parent
local Net = require(Server.Net)
local DataService = require(Server.DataService)
local Leaderboard = require(Server.Leaderboard)
local Progression = require(Server.Progression)
local MatchService = require(Server.MatchService)
local Matchmaking = require(Server.Matchmaking)
local Puzzles = require(Server.Puzzles)
local Shop = require(Server.Shop)

Net.init()
DataService.init()
Leaderboard.init()

-- Profile as the client sees it (no lock, receipts or PGNs).
local function view(player, p)
	local stats = {}
	for k, v in pairs(p.stats) do
		stats[k] = v
	end
	for _, k in ipairs({ "games", "wins", "losses", "draws", "streak", "bestStreak" }) do
		stats[k] = p[k]
	end
	local history = {}
	for i, h in ipairs(p.history) do
		history[i] = { opponent = h.opponent, result = h.result, delta = h.delta, mode = h.mode, time = h.time }
	end
	local challenges = {}
	for i, c in ipairs(p.daily.challenges) do
		local def = Progression.challengeDef(c.id)
		if def then
			challenges[i] = { id = c.id, text = def.text, goal = def.goal, coins = def.coins, progress = c.progress, done = c.done }
		end
	end
	return {
		name = player.DisplayName, rating = p.rating, coins = p.coins, level = p.level, xp = p.xp,
		xpPerLevel = Config.Progression.xpPerLevel, title = p.title, titles = p.titles, owned = p.owned,
		equipped = p.equipped, settings = p.settings, stats = stats, history = history,
		daily = { puzzleDone = p.daily.puzzleDone, challenges = challenges }, season = p.season, seasonXp = p.seasonXp,
	}
end

local function refresh(player)
	local p = DataService.get(player)
	if p then
		Leaderboard.show(player, p.rating, Progression.titleName(p.title))
		Net.send(player, "profile", view(player, p))
	end
end

-- out = {titles, challenges, levelUp} from Progression (or nil): toasts, then fresh profile.
local function onProfile(player, out)
	refresh(player)
	if not out then
		return
	end
	for _, t in ipairs(out.titles or {}) do
		Net.toast(player, "Title unlocked: " .. t.name)
	end
	for _, c in ipairs(out.challenges or {}) do
		Net.toast(player, "Daily challenge done: " .. c.text .. " (+" .. c.coins .. " coins)")
	end
	if out.levelUp then
		local p = DataService.get(player)
		Net.toast(player, "Level up! Level " .. (p and p.level or "?"))
	end
end

MatchService.init({
	Net = Net, DataService = DataService, Leaderboard = Leaderboard, onProfile = onProfile,
	onMatchStart = function(player)
		Matchmaking.leave(player)
		Puzzles.stop(player)
	end,
})
Matchmaking.init({ Net = Net, DataService = DataService, MatchService = MatchService })
Puzzles.init({ Net = Net, DataService = DataService, onProfile = onProfile })
Shop.initReceipts({ DataService = DataService, onGranted = refresh })

-- Actions -----------------------------------------------------------------------------------
-- Every action waits for the profile to load (no playing at a fake 800 rating meanwhile).
local rawOn = Net.on
Net.on = function(kind, fn)
	rawOn(kind, function(player, p)
		if DataService.get(player) then
			return fn(player, p)
		end
		Net.toast(player, "Still loading your profile...")
	end)
end
Net.on("queue", Matchmaking.join)
Net.on("cancelQueue", Matchmaking.leave)
Net.on("move", MatchService.onMove)
Net.on("resign", MatchService.onResign)
Net.on("offerDraw", MatchService.onOfferDraw)
Net.on("answerDraw", MatchService.onAnswerDraw)
Net.on("rematch", MatchService.onRematch)
Net.on("spectate", MatchService.onSpectate)
Net.on("leaveMatch", MatchService.onLeave)
Net.on("react", MatchService.onReact)
Net.on("playAI", MatchService.onPlayAI)
Net.on("challenge", MatchService.onChallenge)
Net.on("answerChallenge", MatchService.onAnswerChallenge)

Net.on("puzzleStart", function(player, p)
	if MatchService.isBusy(player.UserId) then
		Net.toast(player, "Finish your game first.")
		return
	end
	Puzzles.start(player, p.kind)
end)
Net.on("puzzleMove", Puzzles.move)

Net.on("settings", function(player, p)
	local profile = DataService.get(player)
	if profile then
		for k, v in pairs(p) do -- Net kept only Config.DefaultSettings keys with boolean values
			profile.settings[k] = v
		end
	end
end)

local function shopAction(fn)
	return function(player, p)
		local profile = DataService.get(player)
		if not profile then
			return
		end
		local _, msg = fn(profile, p.itemId)
		Net.toast(player, msg)
		refresh(player)
	end
end
Net.on("equip", shopAction(Shop.equip))
Net.on("buy", shopAction(Shop.buy))

-- Queries -------------------------------------------------------------------------------------
Net.onQuery("profile", function(player)
	local p = DataService.get(player)
	return p and view(player, p) or nil
end)
Net.onQuery("leaderboard", function()
	local rows = {}
	for i, r in ipairs(Leaderboard.top()) do
		rows[i] = { name = r.name, rating = r.rating, userId = r.userId, rank = r.rank }
	end
	return rows
end)
Net.onQuery("matches", function()
	return MatchService.list()
end)
Net.onQuery("shop", function(player)
	local p = DataService.get(player)
	return p and { coins = p.coins, owned = p.owned, equipped = p.equipped } or nil
end)

-- Lobby ---------------------------------------------------------------------------------------
local okLobby, Lobby = pcall(require, Server.World.Lobby)
if okLobby then
	Lobby.onTableFilled = function(white, black)
		if not MatchService.create({ mode = "casual", tc = Config.DefaultTimeControl, white = white, black = black }) then
			Net.toast(white, "Game could not start. Finish your other game, then sit again.")
			Net.toast(black, "Game could not start. Finish your other game, then sit again.")
		end
	end
	Lobby.onPrompt = function(player, kind)
		Net.send(player, "openMenu", { menu = kind })
	end
	Leaderboard.onRefresh = function(rows)
		local top = {}
		for i = 1, math.min(10, #rows) do
			top[i] = { name = rows[i].name, rating = rows[i].rating, rank = rows[i].rank }
		end
		Lobby.setLeaderboard(top)
	end
	local okBuild, err = pcall(Lobby.build)
	if not okBuild then
		warn("[Main] lobby build: " .. tostring(err))
	end
else
	warn("[Main] no lobby: " .. tostring(Lobby))
end

-- Players -------------------------------------------------------------------------------------
local function onJoin(player)
	local profile = DataService.load(player)
	if not profile then
		if player.Parent == Players then
			player:Kick("Your profile is still open on another server. Please rejoin in a minute.")
		end
		return
	end
	if DataService.isTemporary(player) then
		Net.toast(player, "Saving is unavailable right now: progress from this session won't be kept.")
	else
		Leaderboard.update(player.UserId, profile.rating)
	end
	refresh(player)
	MatchService.playerAdded(player)
	Matchmaking.playerJoined(player)
end

Players.PlayerAdded:Connect(onJoin)
for _, p in ipairs(Players:GetPlayers()) do
	task.spawn(onJoin, p)
end

Players.PlayerRemoving:Connect(function(player)
	Matchmaking.playerRemoving(player)
	Puzzles.stop(player)
	MatchService.playerRemoving(player)
	DataService.release(player)
end)
