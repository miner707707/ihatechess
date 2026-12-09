-- Client entry: builds the app shell, owns the `app` context and routes server State to screens.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local GuiService = game:GetService("GuiService")

local player = Players.LocalPlayer
-- The default player list covers the side panel; the game shows players itself.
pcall(function()
	game:GetService("StarterGui"):SetCoreGuiEnabled(Enum.CoreGuiType.PlayerList, false)
end)
local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local UI = script.Parent:WaitForChild("UI")
local Kit = require(UI:WaitForChild("Kit"))
local Menu = require(UI:WaitForChild("Menu"))
local Match = require(UI:WaitForChild("Match"))
local Puzzle = require(UI:WaitForChild("Puzzle"))
local Fx = require(script.Parent:WaitForChild("Fx"):WaitForChild("Fx"))

local Remotes = ReplicatedStorage:WaitForChild("Remotes")
local Action = Remotes:WaitForChild("Action")
local State = Remotes:WaitForChild("State")
local Query = Remotes:WaitForChild("Query")

local TOP_H = 64

local app = { player = player, rankedLive = false, uiScale = 1, current = "home" }

function app.send(kind, payload)
	Action:FireServer(kind, payload or {})
end

function app.query(kind, payload)
	local ok, res = pcall(function()
		return Query:InvokeServer(kind, payload or {})
	end)
	if ok then
		return res
	end
	return nil
end

local function asSet(t)
	local s = {}
	for k, v in pairs(t or {}) do
		if type(k) == "number" then
			s[v] = true
		elseif v then
			s[k] = true
		end
	end
	return s
end

local function merged(defaults, t)
	local out = {}
	for k, v in pairs(defaults) do
		out[k] = v
	end
	for k, v in pairs(t or {}) do
		out[k] = v
	end
	return out
end

local function normalize(p)
	p = p or {}
	p.name = p.name or player.DisplayName
	p.rating = p.rating or Config.Rating.start
	p.coins = p.coins or 0
	p.equipped = merged(Config.DefaultEquip, p.equipped)
	p.settings = merged(Config.DefaultSettings, p.settings)
	p.owned = asSet(p.owned)
	for _, c in ipairs(Config.Cosmetics) do
		if c.price == 0 then
			p.owned[c.id] = true
		end
	end
	p.titles = asSet(p.titles)
	p.stats = p.stats or {}
	p.history = p.history or {}
	return p
end

app.profile = normalize(nil)

function app.settings()
	return app.profile.settings
end
function app.equipped()
	return app.profile.equipped
end
function app.ranked()
	return app.rankedLive
end
function app.scale()
	return app.uiScale
end

-- Shell -------------------------------------------------------------------------------------
local gui = Kit.new("ScreenGui", {
	Name = "iHateChess",
	IgnoreGuiInset = true,
	ResetOnSpawn = false,
	ZIndexBehavior = Enum.ZIndexBehavior.Sibling,
	Parent = player:WaitForChild("PlayerGui"),
})
app.gui = gui
local root = Kit.frame(gui, { Name = "Root", Size = UDim2.fromScale(1, 1), BackgroundColor3 = Color3.new(1, 1, 1) }) -- gradient below colours it
app.root = root
local uiScale = Kit.new("UIScale", { Parent = root })
Kit.new("UIGradient", {
	Rotation = 90,
	Color = ColorSequence.new(Kit.C.panel, Kit.C.bg),
	Parent = root,
})

local top = Kit.frame(root, { Name = "TopBar", Size = UDim2.new(1, 0, 0, TOP_H), BackgroundColor3 = Kit.C.panel, ZIndex = 5 })
Kit.new("UIStroke", { Color = Kit.C.accent, Transparency = 0.6, Parent = top })
Kit.new("UIPadding", { PaddingLeft = UDim.new(0, 16), PaddingRight = UDim.new(0, 16), Parent = top })
local topList = Kit.list(top, true, 10)
app.top = top

local logo = Kit.text(top, '<font color="#F3E3BF">i</font><font color="#A4161A">HATE</font><font color="#F3E3BF">CHESS</font>', {
	Size = UDim2.new(0, 230, 0, 46),
	Font = Kit.Display,
	RichText = true,
	TextXAlignment = Enum.TextXAlignment.Left,
	LayoutOrder = 1,
}, 44)
local spacer = Kit.new("Frame", { BackgroundTransparency = 1, Size = UDim2.new(0, 0, 1, 0), LayoutOrder = 2, Parent = top })

local coins = Kit.frame(top, { Size = UDim2.new(0, 116, 0, 44), BackgroundColor3 = Kit.C.panel2, LayoutOrder = 3 })
Kit.corner(coins, 22)
local coinsText = Kit.text(coins, "🪙 0", { Size = UDim2.fromScale(1, 1), Font = Kit.Bold, TextColor3 = Kit.C.gold }, 20)
Kit.pad(coins, 8)

local chip = Kit.new("TextButton", { Text = "", AutoButtonColor = false, Size = UDim2.new(0, 250, 0, 52), BackgroundColor3 = Kit.C.panel2, LayoutOrder = 4, Parent = top })
Kit.corner(chip, 26)
local chipStroke = Kit.stroke(chip, Kit.C.accent, 2)
local avatar = Kit.new("ImageLabel", { Size = UDim2.fromOffset(44, 44), Position = UDim2.fromOffset(4, 4), BackgroundColor3 = Kit.C.panel, Parent = chip })
Kit.corner(avatar, 22)
local avatarStroke = Kit.stroke(avatar, Kit.C.accent, 2)
local chipName = Kit.text(chip, player.DisplayName, { Size = UDim2.new(1, -60, 0, 20), Position = UDim2.fromOffset(54, 4), Font = Kit.Bold, TextXAlignment = Enum.TextXAlignment.Left }, 18)
local chipRank = Kit.text(chip, "", { Size = UDim2.new(1, -60, 0, 14), Position = UDim2.fromOffset(54, 23), Font = Kit.Bold, TextXAlignment = Enum.TextXAlignment.Left, RichText = true }, 14)
local chipTitle = Kit.text(chip, "", { Size = UDim2.new(1, -60, 0, 12), Position = UDim2.fromOffset(54, 37), TextColor3 = Kit.C.muted, TextXAlignment = Enum.TextXAlignment.Left }, 12)

local menuToggle = Kit.button(top, "X", "ghost", nil, { Size = UDim2.fromOffset(52, 52), LayoutOrder = 5 })

task.spawn(function()
	local ok, img = pcall(function()
		return Players:GetUserThumbnailAsync(player.UserId, Enum.ThumbnailType.HeadShot, Enum.ThumbnailSize.Size100x100)
	end)
	if ok then
		avatar.Image = img
	end
end)

local stage = Kit.new("Frame", { Name = "Stage", BackgroundTransparency = 1, ClipsDescendants = true, Parent = root })
app.stage = stage
local modals = Kit.new("Frame", { Name = "Modals", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = 20, Parent = root })
app.layer = Kit.new("Frame", { Name = "Fx", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = 30, Parent = root })
app.modals = modals

local function inset()
	local ok, v = pcall(function()
		return GuiService:GetGuiInset()
	end)
	return ok and v.Y or 36
end

local function layout()
	local vp = gui.AbsoluteSize
	if vp.X <= 0 then
		vp = Vector2.new(1280, 720)
	end
	local s = math.clamp(math.min(vp.X, vp.Y) / 700, 0.85, 1.2)
	app.uiScale = s
	uiScale.Scale = s
	root.Size = UDim2.fromScale(1 / s, 1 / s)
	local w = vp.X / s
	local y0 = inset() / s
	top.Position = UDim2.fromOffset(0, y0)
	logo.Visible = w > 700
	chip.Size = UDim2.new(0, w > 520 and 250 or 190, 0, 52)
	spacer.Size = UDim2.new(0, math.max(0, w - 32 - (logo.Visible and 240 or 0) - 126 - chip.Size.X.Offset - 10 - 62), 1, 0)
	local y1 = y0 + (top.Visible and TOP_H or 0)
	stage.Position = UDim2.fromOffset(0, y1)
	stage.Size = UDim2.new(1, 0, 1, -y1)
end
gui:GetPropertyChangedSignal("AbsoluteSize"):Connect(layout)

local function refreshTop()
	local p = app.profile
	local rank = Kit.rank(p.rating)
	coinsText.Text = "🪙 " .. tostring(p.coins)
	chipName.Text = p.name
	chipRank.Text = '<font color="' .. rank.color .. '">' .. rank.name .. "</font>  " .. tostring(p.rating)
	chipTitle.Text = Kit.titleName(p.title)
	chipStroke.Color = Kit.hex(rank.color)
	avatarStroke.Color = (p.equipped.frame == "frame_gold") and Kit.C.gold or Kit.hex(rank.color)
end

-- Shared overlays -------------------------------------------------------------------------
function app.toast(text)
	local old = app.layer:FindFirstChild("Toast")
	if old then
		old:Destroy()
	end
	local t = Kit.frame(app.layer, { Name = "Toast", Size = UDim2.new(0.9, 0, 0, 48), AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, -60), BackgroundColor3 = Kit.C.panel2, ZIndex = 60 })
	Kit.new("UISizeConstraint", { MaxSize = Vector2.new(520, 48), Parent = t })
	Kit.corner(t, 24)
	Kit.stroke(t, Kit.C.accent, 1.5)
	Kit.text(t, tostring(text or ""), { Size = UDim2.new(1, -24, 1, -12), Position = UDim2.fromOffset(12, 6), Font = Kit.Bold, ZIndex = 61 }, 18)
	Kit.tween(t, 0.25, { Position = UDim2.new(0.5, 0, 0, inset() / app.uiScale + 8) }, Enum.EasingStyle.Back)
	task.delay(2.6, function()
		if t.Parent then
			Kit.tween(t, 0.2, { Position = UDim2.new(0.5, 0, 0, -60) })
			task.delay(0.25, function()
				t:Destroy()
			end)
		end
	end)
end

-- buttons = { {label, style, fn} } ; fn returning true keeps the modal open. Returns modal, card, close.
function app.modal(title, body, buttons)
	local dim = Kit.frame(modals, { Size = UDim2.fromScale(1, 1), BackgroundColor3 = Color3.new(0, 0, 0), BackgroundTransparency = 0.45, Active = true })
	local card = Kit.frame(dim, { Size = UDim2.new(0.92, 0, 0, 0), AutomaticSize = Enum.AutomaticSize.Y, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5) })
	Kit.new("UISizeConstraint", { MaxSize = Vector2.new(520, 2000), Parent = card })
	Kit.corner(card, 16)
	Kit.stroke(card, Kit.C.accent, 2)
	Kit.pad(card, 18)
	Kit.list(card, false, 12, Enum.HorizontalAlignment.Center)
	Kit.text(card, title, { Size = UDim2.new(1, 0, 0, 46), Font = Kit.Display, LayoutOrder = 1 }, 44)
	if body and body ~= "" then
		Kit.text(card, body, { Size = UDim2.new(1, 0, 0, 44), TextColor3 = Kit.C.muted, LayoutOrder = 2 }, 20)
	end
	local function close()
		dim:Destroy()
	end
	local row = Kit.new("Frame", { BackgroundTransparency = 1, Size = UDim2.new(1, 0, 0, 52), LayoutOrder = 100, Parent = card })
	Kit.list(row, true, 10, Enum.HorizontalAlignment.Center)
	local n = math.max(1, #(buttons or {}))
	for i, b in ipairs(buttons or {}) do
		Kit.button(row, b[1], b[2], function()
			if not (b[3] and b[3]()) then
				close()
			end
		end, { Size = UDim2.new(1 / n, -10, 1, 0), LayoutOrder = i })
	end
	local sc = Kit.new("UIScale", { Scale = 0.85, Parent = card })
	Kit.tween(sc, 0.2, { Scale = 1 }, Enum.EasingStyle.Back)
	return dim, card, close
end

-- Screens ----------------------------------------------------------------------------------
app.fx = Fx.new(app)
app.menu = Menu.new(app)
app.match = Match.new(app)
app.puzzle = Puzzle.new(app)

-- name: "home" | "match" | "puzzle" | "lobby" (menu closed, walk around the 3D lobby)
function app.show(name)
	app.current = name
	app.menu.frame.Visible = name == "home"
	app.match.frame.Visible = name == "match"
	app.puzzle.frame.Visible = name == "puzzle"
	top.Visible = name == "home" or name == "lobby"
	root.BackgroundTransparency = (name == "lobby") and 1 or 0
	menuToggle.Text = (name == "lobby") and "=" or "X"
	menuToggle.Visible = name == "home" or name == "lobby"
	layout()
end

menuToggle.Activated:Connect(function()
	app.show(app.current == "lobby" and "home" or "lobby")
end)
chip.Activated:Connect(function()
	app.show("home")
	app.menu:open("profile")
end)

local function setProfile(p)
	app.profile = normalize(p)
	refreshTop()
	app.menu:refresh()
	app.match:refreshCosmetics()
	app.puzzle:refreshCosmetics()
end

local handlers = {
	profile = setProfile,
	queue = function(p)
		app.menu:queue(p)
	end,
	matchStart = function(p)
		app.menu:queue({ searching = false })
		app.match:start(p)
		app.show("match")
	end,
	move = function(p)
		app.match:onMove(p)
	end,
	drawOffer = function(p)
		app.match:onDrawOffer(p)
	end,
	matchEnd = function(p)
		app.match:onEnd(p)
	end,
	challenge = function(p)
		app.menu:challenge(p)
	end,
	puzzle = function(p)
		app.puzzle:show(p)
		app.show("puzzle")
	end,
	puzzleResult = function(p)
		if app.current ~= "puzzle" then
			return -- player left the puzzle screen; the Rush timer may still end on the server
		end
		app.puzzle:result(p)
	end,
	toast = function(p)
		app.toast(p.text)
	end,
	reaction = function(p)
		app.match:onReaction(p)
	end,
	openMenu = function(p)
		if app.current == "match" or app.current == "puzzle" then
			return
		end
		app.show("home")
		app.menu:open(p.menu)
	end,
}

State.OnClientEvent:Connect(function(kind, payload)
	local h = handlers[kind]
	if h then
		local ok, err = pcall(h, payload or {})
		if not ok then
			warn("[iHateChess] State " .. tostring(kind) .. ": " .. tostring(err))
		end
	end
end)

layout()
refreshTop()
app.show("home")
task.spawn(function()
	local p = app.query("profile")
	if type(p) == "table" then
		setProfile(p)
	end
end)
