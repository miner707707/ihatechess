-- Juice: banners, emoji, shake, glow, particles, zoom, checkmate celebration, sounds.
-- Every effect checks the player's settings; competitive mode turns visuals off in ranked.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local SoundService = game:GetService("SoundService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local Assets = require(Shared:WaitForChild("Assets"))
local Reactions = require(Shared:WaitForChild("Reactions"))
local Kit = require(script.Parent.Parent:WaitForChild("UI"):WaitForChild("Kit"))

local Fx = {}
Fx.__index = Fx

local BIG = { BRILLIANT = true, QUEEN_SAC = true, CHECKMATE = true, TRIPLE_FORK = true, COOKED = true }
local CONFETTI = { "#F3E3BF", "#A4161A", "#F7C631", "#1BA7A0", "#8A5A2B", "#81B64C" }
local FIRE = { "#FF6A00", "#A4161A", "#F7C631", "#E58F2A" }

-- app: { layer = full-screen Frame on top, stage = GuiObject to shake,
--        settings = function() -> table, ranked = function() -> bool, equipped = function() -> table }
function Fx.new(app)
	return setmetatable({ app = app, sounds = {}, shaking = false }, Fx)
end

function Fx:on(key)
	local s = self.app.settings()
	if s[key] == false then
		return false
	end
	if key ~= "sounds" and s.competitive and self.app.ranked() then
		return false
	end
	return true
end

function Fx:sound(key)
	if not self:on("sounds") then
		return
	end
	local id = Assets.Sounds[key or ""]
	if not id or id == "" then
		return -- not uploaded yet
	end
	local s = self.sounds[key]
	if not s then
		s = Kit.new("Sound", { Name = "Fx_" .. key, SoundId = id, Volume = 0.6, Parent = SoundService })
		self.sounds[key] = s
	end
	SoundService:PlayLocalSound(s)
end

function Fx:bannerText(text, color, slow)
	if not self:on("banners") then
		return
	end
	local old = self.app.layer:FindFirstChild("Banner")
	if old then
		old:Destroy()
	end
	local l = Kit.text(self.app.layer, text, {
		Name = "Banner",
		Size = UDim2.fromScale(0.92, 0.16),
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.42),
		Font = Kit.Display,
		TextColor3 = color,
		Rotation = -6,
		ZIndex = 50,
	}, 96)
	Kit.new("UIStroke", { Color = Kit.C.inkDark, Thickness = 4, Parent = l })
	local sc = Kit.new("UIScale", { Scale = 2.6, Parent = l })
	Kit.tween(sc, 0.28, { Scale = 1 }, Enum.EasingStyle.Back)
	Kit.tween(l, 0.28, { Rotation = -2 }, Enum.EasingStyle.Back)
	local hold = slow and 1.8 or 1.0
	task.delay(hold, function()
		if l.Parent then
			Kit.tween(sc, 0.25, { Scale = 1.25 })
			Kit.tween(l, 0.25, { TextTransparency = 1 })
			Kit.tween(l.UIStroke, 0.25, { Transparency = 1 })
			task.delay(0.3, function()
				l:Destroy()
			end)
		end
	end)
end

local BANNER_COOLDOWN = 1.2 -- seconds; inside it only the sound plays (no banner spam)

-- Line from the event's pool: legendary lines are gold and tagged, never the same line twice.
function Fx:reactionLine(eventId)
	self.lastLine = self.lastLine or {}
	local text, rarity = Reactions.pick(eventId, self.lastLine[eventId], math.random)
	self.lastLine[eventId] = text
	return text, rarity
end

function Fx:banner(eventId, slow)
	local ev = Config.Events[eventId]
	if not ev then
		return
	end
	self:sound(ev.sound)
	if os.clock() - (self.lastBanner or -99) < BANNER_COOLDOWN and not slow then
		return
	end
	self.lastBanner = os.clock()
	local text, rarity = self:reactionLine(eventId)
	if rarity == "legendary" then
		self:bannerText("LEGENDARY\n" .. text, Kit.hex("#BC8B52"), true)
	else
		self:bannerText(text, Kit.hex(ev.color), slow or rarity == "rare")
	end
	self:shake(ev.shake)
end

function Fx:shake(amount)
	local target = self.stage or self.app.stage -- Replay points self.stage at its overlay
	if not amount or amount <= 0 or self.shaking or not target or not self:on("shake") then
		return
	end
	self.shaking = true
	local home = target.Position
	local px = amount * 22
	task.spawn(function()
		for i = 1, 10 do
			local k = px * (1 - i / 11)
			target.Position = home + UDim2.fromOffset(math.random(-100, 100) / 100 * k, math.random(-100, 100) / 100 * k)
			task.wait(0.03)
		end
		target.Position = home
		self.shaking = false
	end)
end

function Fx:emoji(view, sq, key)
	local e = Config.Emoji[key] or key
	if not self:on("emoji") or not e then
		return
	end
	local c = view:center(sq)
	local l = Kit.text(view.overlay, e, {
		Size = UDim2.fromScale(0.12, 0.12),
		AnchorPoint = Vector2.new(0.5, 1),
		Position = c - UDim2.fromScale(0, 0.03),
		ZIndex = 6,
	}, 80)
	local sc = Kit.new("UIScale", { Scale = 0.2, Parent = l })
	Kit.tween(sc, 0.25, { Scale = 1 }, Enum.EasingStyle.Back)
	Kit.tween(l, 1.6, { Position = c - UDim2.fromScale(0, 0.1) }, Enum.EasingStyle.Sine)
	task.delay(1.3, function()
		Kit.tween(l, 0.4, { TextTransparency = 1 })
		task.delay(0.45, function()
			l:Destroy()
		end)
	end)
end

function Fx:glow(view, sq, color)
	local tint = view.squares[sq] and view.squares[sq]:FindFirstChild("Tint")
	if not tint then
		return
	end
	local old = tint:FindFirstChild("Glow")
	if old then
		old:Destroy()
	end
	local s = Kit.new("UIStroke", { Name = "Glow", Color = color or Kit.C.gold, Thickness = 0, ApplyStrokeMode = Enum.ApplyStrokeMode.Border, Parent = tint })
	task.spawn(function()
		for _ = 1, 2 do
			Kit.tween(s, 0.18, { Thickness = 5 }, Enum.EasingStyle.Sine)
			task.wait(0.2)
			Kit.tween(s, 0.22, { Thickness = 1.5 }, Enum.EasingStyle.Sine)
			task.wait(0.24)
		end
		Kit.tween(s, 0.4, { Transparency = 1 })
		task.wait(0.45)
		s:Destroy()
	end)
end

function Fx:burst(view, sq, colors, n)
	if not self:on("banners") then -- particles ride with the banner toggle
		return
	end
	local c = view:center(sq)
	for _ = 1, n or 14 do
		local p = Kit.frame(view.overlay, {
			Size = UDim2.fromOffset(math.random(5, 10), math.random(5, 10)),
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = c,
			BackgroundColor3 = Kit.hex(colors[math.random(1, #colors)]),
			Rotation = math.random(0, 90),
			ZIndex = 7,
		})
		local a = math.random() * math.pi * 2
		local r = 0.06 + math.random() * 0.12
		Kit.tween(p, 0.55, { Position = c + UDim2.fromScale(math.cos(a) * r, math.sin(a) * r), BackgroundTransparency = 1, Rotation = p.Rotation + 180 })
		task.delay(0.6, function()
			p:Destroy()
		end)
	end
end

function Fx:zoom(view)
	if not self:on("zoom") then
		return
	end
	Kit.tween(view.scale, 0.12, { Scale = 1.06 })
	task.delay(0.14, function()
		Kit.tween(view.scale, 0.35, { Scale = 1 }, Enum.EasingStyle.Sine)
	end)
end

-- Slow-mo mate: dim, king topples, confetti (or fire with the Burning Board cosmetic), then done().
function Fx:mate(view, done)
	local layer = self.app.layer
	local dim = Kit.frame(layer, { Name = "MateDim", Size = UDim2.fromScale(1, 1), BackgroundColor3 = Color3.new(0, 0, 0), BackgroundTransparency = 1, ZIndex = 40 })
	self:sound("mate")
	if self:on("banners") then
		Kit.tween(dim, 0.6, { BackgroundTransparency = 0.55 })
		local loser = view:turn()
		local k = loser and view:kingSquare(loser)
		local _, g = view:pieceAt(k or -1)
		if g then
			g.ZIndex = 5
			Kit.tween(g, 1.2, { Rotation = loser == "w" and 90 or -90 }, Enum.EasingStyle.Bounce)
		end
		local fire = (self.app.equipped().mateFx or "") == "mate_fire"
		local pal = fire and FIRE or CONFETTI
		for _ = 1, 60 do
			local x = math.random()
			local p = Kit.frame(layer, {
				Size = UDim2.fromOffset(math.random(6, 12), math.random(10, 18)),
				Position = UDim2.fromScale(x, fire and 1.05 or -0.05),
				BackgroundColor3 = Kit.hex(pal[math.random(1, #pal)]),
				Rotation = math.random(0, 360),
				ZIndex = 45,
			})
			local endY = fire and (0.2 + math.random() * 0.5) or 1.05
			Kit.tween(p, 1.6 + math.random() * 1.2, { Position = UDim2.fromScale(x + (math.random() - 0.5) * 0.2, endY), Rotation = p.Rotation + 540, BackgroundTransparency = fire and 1 or 0 }, Enum.EasingStyle.Sine)
			task.delay(3.2, function()
				p:Destroy()
			end)
		end
		self:bannerText((self:reactionLine("CHECKMATE")), Kit.hex(Config.Events.CHECKMATE.color), true)
		self:shake(Config.Events.CHECKMATE.shake)
	end
	task.delay(2.6, function()
		dim:Destroy()
		if done then
			done()
		end
	end)
end

function Fx.squares(uci)
	if type(uci) ~= "string" or #uci < 4 then
		return nil
	end
	local function sq(s)
		return (string.byte(s, 2) - 49) * 8 + (string.byte(s, 1) - 97)
	end
	return { from = sq(string.sub(uci, 1, 2)), to = sq(string.sub(uci, 3, 4)) }
end

-- One move's worth of effects (live match, spectating and highlights all use this).
-- m: { uci, san, events, threats, label } ; slow = highlight replay pacing.
function Fx:move(view, m, slow)
	local sq = Fx.squares(m.uci)
	local san = m.san or ""
	local first = nil
	for _, id in ipairs(m.events or {}) do
		if Config.Events[id] and id ~= "CHECKMATE" then
			first = first or id
		end
	end
	if first then
		self:banner(first, slow)
		if BIG[first] then
			self:zoom(view)
		end
	elseif string.find(san, "x", 1, true) then
		self:sound("capture")
	elseif string.find(san, "+", 1, true) then
		self:sound("check")
	elseif not string.find(san, "#", 1, true) then
		self:sound("move")
	end
	if sq then
		local g = Kit.Grades[m.label or ""]
		self:glow(view, sq.to, g and g.color or nil)
		if first and BIG[first] or m.label == "Brilliant" then
			self:burst(view, sq.to, CONFETTI, 22)
		elseif string.find(san, "x", 1, true) then
			self:burst(view, sq.to, { "#F3E3BF", "#8A5A2B" }, 8)
		end
	end
	for k, key in pairs(m.threats or {}) do
		local n = tonumber(k) -- remote tables with sparse number keys arrive with string keys
		if n then
			self:emoji(view, n, key)
		end
	end
end

return Fx
