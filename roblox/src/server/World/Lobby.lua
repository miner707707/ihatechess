-- Procedural lobby hall (no Studio file, no asset ids). Server calls Lobby.build() once.
-- Server hooks: Lobby.onTableFilled(white, black, tableId), Lobby.onPrompt(player, kind),
-- Lobby.promptFired (BindableEvent, same args), Lobby.setLeaderboard(rows), Lobby.tables.
-- kinds: "puzzle" "ai" "shop" "spectate" "ranked".
local Players = game:GetService("Players")
local Lighting = game:GetService("Lighting")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"))

local Lobby = {}
Lobby.tables = {} -- { {model=, seatWhite=, seatBlack=, id=, prompt=, busy=} }
Lobby.onTableFilled = nil
Lobby.onPrompt = nil
Lobby.promptFired = Instance.new("BindableEvent")
Lobby._built = false
Lobby._rows = nil
Lobby._lb = nil -- leaderboard labels

local V = Vector3.new
local hex = Color3.fromHex
local C = {
	cream = hex("#F3E3BF"), ink = hex("#23110D"), walnut = hex("#8A5A2B"), red = hex("#A4161A"),
	neon = hex("#FF2A2A"), teal = hex("#1BACA6"), gold = hex("#F7C631"), floor = hex("#2E1A12"),
}
local DISPLAY = Enum.Font[Config.UI.fontDisplay]
local BODY = Enum.Font[Config.UI.fontBody]
local NEON = Enum.Material.Neon

local function part(parent, name, size, cf, color, mat, collide)
	local p = Instance.new("Part")
	p.Name = name
	p.Anchored = true
	p.Size = size
	p.CFrame = typeof(cf) == "Vector3" and CFrame.new(cf) or cf
	p.Color = color
	p.Material = mat or Enum.Material.SmoothPlastic
	p.CanCollide = collide ~= false
	p.CastShadow = size.Magnitude > 20 -- ponytail: only big pieces cast shadows (mobile perf)
	p.Parent = parent
	return p
end

local function light(parent, color, brightness, range)
	local l = Instance.new("PointLight")
	l.Color = color
	l.Brightness = brightness
	l.Range = range
	l.Shadows = false
	l.Parent = parent
end

local function surface(p, face, w, h)
	local g = Instance.new("SurfaceGui")
	g.Face = face
	g.SizingMode = Enum.SurfaceGuiSizingMode.FixedSize
	g.CanvasSize = Vector2.new(w, h)
	g.LightInfluence = 0
	g.Parent = p
	return g
end

local function text(parent, txt, color, font, x, y, w, h, align)
	local l = Instance.new("TextLabel")
	l.BackgroundTransparency = 1
	l.Position = UDim2.fromScale(x, y)
	l.Size = UDim2.fromScale(w, h)
	l.Text = txt
	l.TextColor3 = color
	l.Font = font
	l.TextScaled = true
	l.RichText = true
	l.TextXAlignment = align or Enum.TextXAlignment.Center
	l.Parent = parent
	return l
end

local function rankColor(name)
	for _, r in ipairs(Config.Ranks) do
		if r.name == name then
			return hex(r.color)
		end
	end
	return C.cream
end

local function prompt(parent, action, object, kind)
	local pp = Instance.new("ProximityPrompt")
	pp.ActionText = action
	pp.ObjectText = object
	pp.MaxActivationDistance = 12
	pp.RequiresLineOfSight = false
	pp.HoldDuration = 0.2
	pp.Parent = parent
	if kind then
		pp.Triggered:Connect(function(player)
			Lobby.promptFired:Fire(player, kind)
			if Lobby.onPrompt then
				Lobby.onPrompt(player, kind)
			end
		end)
	end
	return pp
end

-- Counter + two posts + glowing sign, all facing `target`. Returns its CFrame.
local function kiosk(root, name, pos, target, title, sub, accent, kind, action)
	local cf = CFrame.lookAt(pos, V(target.X, pos.Y, target.Z))
	local counter = part(root, name .. "Counter", V(7, 3.4, 3), cf * CFrame.new(0, 1.7, 0), C.walnut, Enum.Material.Wood)
	part(root, name .. "Trim", V(7.2, 0.25, 0.25), cf * CFrame.new(0, 3.45, -1.5), accent, NEON, false)
	for s = -1, 1, 2 do
		part(root, name .. "Post", V(0.5, 7, 0.5), cf * CFrame.new(s * 4.2, 3.5, 0), C.ink)
	end
	local screen = part(root, name .. "Sign", V(9, 4, 0.5), cf * CFrame.new(0, 7.8, 0), C.ink)
	local g = surface(screen, Enum.NormalId.Front, 900, 400)
	text(g, title, C.cream, DISPLAY, 0, 0.05, 1, 0.6)
	text(g, sub, accent, BODY, 0, 0.68, 1, 0.26)
	prompt(counter, action, title, kind)
	return cf, counter
end

local function buildHall(root)
	part(root, "Floor", V(164, 1, 164), V(0, -0.5, 0), C.floor, Enum.Material.WoodPlanks)
	part(root, "Ceiling", V(164, 1, 164), V(0, 31, 0), C.ink)
	part(root, "WallN", V(164, 30, 2), V(0, 15, -80), C.ink, Enum.Material.Concrete)
	part(root, "WallS", V(164, 30, 2), V(0, 15, 80), C.ink, Enum.Material.Concrete)
	part(root, "WallW", V(2, 30, 164), V(-80, 15, 0), C.ink, Enum.Material.Concrete)
	part(root, "WallE", V(2, 30, 164), V(80, 15, 0), C.ink, Enum.Material.Concrete)
	-- red cove neon under the ceiling
	part(root, "CoveN", V(158, 0.5, 0.5), V(0, 27, -78.7), C.red, NEON, false)
	part(root, "CoveS", V(158, 0.5, 0.5), V(0, 27, 78.7), C.red, NEON, false)
	part(root, "CoveW", V(0.5, 0.5, 158), V(-78.7, 27, 0), C.red, NEON, false)
	part(root, "CoveE", V(0.5, 0.5, 158), V(78.7, 27, 0), C.red, NEON, false)
	part(root, "Runner", V(12, 0.1, 40), V(0, 0.05, 40), hex("#5A0E10"), Enum.Material.Fabric, false)
	for _, x in ipairs({ -30, 0, 30 }) do
		local lamp = part(root, "Lamp", V(3, 0.4, 3), V(x, 29.6, -25), C.cream, NEON, false)
		light(lamp, C.cream, 0.8, 45)
	end

	local spawn = Instance.new("SpawnLocation")
	spawn.Name = "SpawnPad"
	spawn.Anchored = true
	spawn.Size = V(12, 1, 12)
	spawn.CFrame = CFrame.new(0, 0.5, 58) -- faces -Z, toward the sign
	spawn.Color = C.walnut
	spawn.Material = Enum.Material.Wood
	spawn.Neutral = true
	spawn.Duration = 0
	spawn.Parent = root
	part(root, "SpawnRing", V(12.4, 0.2, 12.4), V(0, 0.1, 58), C.red, NEON, false)

	-- big neon sign on the north wall
	local sign = part(root, "NeonSign", V(60, 12, 1), V(0, 20, -78.5), C.ink)
	local g = surface(sign, Enum.NormalId.Back, 1000, 200)
	text(g, 'iHATE<font color="#FF3B3B">CHESS</font>', C.cream, DISPLAY, 0, 0.03, 1, 0.94)
	for _, y in ipairs({ 14, 26 }) do
		part(root, "SignFrame", V(61, 0.5, 0.6), V(0, y, -77.8), C.neon, NEON, false)
	end
	for _, x in ipairs({ -30.25, 30.25 }) do
		part(root, "SignFrame", V(0.5, 12.5, 0.6), V(x, 20, -77.8), C.neon, NEON, false)
	end
	light(root.SignFrame, C.neon, 1.5, 40)
end

local function check(t)
	local function who(seat)
		local h = seat.Occupant
		return h and Players:GetPlayerFromCharacter(h.Parent)
	end
	local a, b = who(t.seatWhite), who(t.seatBlack)
	t.prompt.Enabled = not (t.seatWhite.Occupant and t.seatBlack.Occupant)
	if a and b and a ~= b then
		if not t.busy then
			t.busy = true
			if Lobby.onTableFilled then
				task.spawn(Lobby.onTableFilled, a, b, t.id)
			end
		end
	else
		t.busy = false
	end
end

local function buildTable(root, i, cx, cz)
	local m = Instance.new("Model")
	m.Name = "Table" .. i
	m.Parent = root
	local B = Config.Boards.board_walnut
	local light_, dark = hex(B.light), hex(B.dark)
	part(m, "Pedestal", V(1.4, 3.1, 1.4), V(cx, 1.55, cz), C.ink)
	local top = part(m, "Top", V(10.8, 0.5, 10.8), V(cx, 3.35, cz), C.walnut, Enum.Material.Wood)
	part(m, "Underglow", V(11.2, 0.15, 11.2), V(cx, 3.05, cz), C.teal, NEON, false)
	part(m, "BoardBase", V(8.8, 0.2, 8.8), V(cx, 3.7, cz), light_)
	-- a1 (file 0, rank 0) is dark and sits on White's side (+Z, White at the near edge)
	for f = 0, 7 do
		for r = 0, 7 do
			if (f + r) % 2 == 0 then
				part(m, "Sq", V(1.1, 0.1, 1.1), V(cx + (f - 3.5) * 1.1, 3.85, cz + (3.5 - r) * 1.1), dark, nil, false)
			end
		end
	end
	local function seat(name, zoff)
		local s = Instance.new("Seat")
		s.Name = name
		s.Anchored = true
		s.Size = V(2.4, 0.4, 2.4)
		s.CFrame = CFrame.lookAt(V(cx, 2.2, cz + zoff), V(cx, 2.2, cz))
		s.Color = C.red
		s.Material = Enum.Material.Fabric
		s.CastShadow = false
		s.Parent = m
		part(m, "StoolLeg", V(0.8, 2, 0.8), V(cx, 1, cz + zoff), C.ink)
		return s
	end
	local t = { model = m, id = i, busy = false }
	t.seatWhite = seat("SeatWhite", 6.8)
	t.seatBlack = seat("SeatBlack", -6.8)
	t.prompt = prompt(top, "Play here", "Table " .. i, nil)
	t.prompt.Triggered:Connect(function(player)
		local hum = player.Character and player.Character:FindFirstChildOfClass("Humanoid")
		if not hum or hum.Health <= 0 or hum.SeatPart then
			return
		end
		local s = (not t.seatWhite.Occupant and t.seatWhite) or (not t.seatBlack.Occupant and t.seatBlack) or nil
		if s then
			s:Sit(hum)
		end
	end)
	t.seatWhite:GetPropertyChangedSignal("Occupant"):Connect(function() check(t) end)
	t.seatBlack:GetPropertyChangedSignal("Occupant"):Connect(function() check(t) end)
	Lobby.tables[#Lobby.tables + 1] = t
end

local function buildZones(root)
	-- Ranked arena: raised red platform
	part(root, "RankedPlatform", V(30, 2, 30), V(58, 1, -45), hex("#3A0F10"))
	local edge
	for _, z in ipairs({ -59.75, -30.25 }) do
		edge = part(root, "RankedEdge", V(30, 0.25, 0.5), V(58, 2.1, z), C.neon, NEON, false)
	end
	for _, x in ipairs({ 43.25, 72.75 }) do
		part(root, "RankedEdge", V(0.5, 0.25, 30), V(x, 2.1, -45), C.neon, NEON, false)
	end
	light(edge, C.neon, 1.5, 30)
	kiosk(root, "Ranked", V(58, 2, -45), V(0, 0, 55), "RANKED ARENA", "Climb the ladder", C.neon, "ranked", "Queue ranked")

	-- Daily puzzle + training (west side), shop (south east)
	kiosk(root, "Puzzle", V(-55, 0, 25), V(0, 0, 25), "DAILY PUZZLE", "New one every day", C.gold, "puzzle", "Solve")
	local cf = kiosk(root, "Training", V(-55, 0, 50), V(0, 0, 50), "TRAINING", "Fight the bot", C.teal, "ai", "Play the bot")
	part(root, "DummyBase", V(2.4, 0.6, 2.4), cf * CFrame.new(8, 0.3, 0), C.walnut)
	part(root, "DummyBody", V(2, 3, 1), cf * CFrame.new(8, 2.1, 0), C.ink)
	part(root, "DummyHead", V(1.6, 1.6, 1.6), cf * CFrame.new(8, 4.4, 0), C.cream)
	for _, x in ipairs({ -0.4, 0.4 }) do
		part(root, "DummyEye", V(0.3, 0.3, 0.1), cf * CFrame.new(8 + x, 4.5, -0.85), C.neon, NEON, false)
	end
	local _, shop = kiosk(root, "Shop", V(50, 0, 55), V(0, 0, 55), "SHOP", "Cosmetics only", C.cream, "shop", "Browse")
	light(shop, C.cream, 0.8, 30)

	-- Leaderboard wall (west wall, faces +X)
	local lb = part(root, "LeaderboardWall", V(1, 24, 40), V(-78.5, 15, -35), C.ink)
	part(root, "LeaderboardTrim", V(1.2, 0.4, 40.6), V(-78.4, 27.2, -35), C.neon, NEON, false)
	part(root, "LeaderboardTrim", V(1.2, 0.4, 40.6), V(-78.4, 2.8, -35), C.neon, NEON, false)
	local g = surface(lb, Enum.NormalId.Right, 800, 480)
	text(g, "TOP 10", C.cream, DISPLAY, 0, 0.01, 1, 0.12)
	Lobby._lb = {}
	for i = 1, 10 do
		local y = 0.14 + (i - 1) * 0.085
		Lobby._lb[i] = {
			left = text(g, "", C.cream, BODY, 0.04, y, 0.56, 0.08, Enum.TextXAlignment.Left),
			right = text(g, "", C.cream, BODY, 0.62, y, 0.34, 0.08, Enum.TextXAlignment.Right),
		}
	end

	-- Spectator screen (east wall, faces -X) + two benches
	part(root, "ScreenGlow", V(0.5, 22, 38), V(78.6, 14, 10), C.red, NEON, false)
	local scr = part(root, "BigScreen", V(1, 20, 36), V(78.2, 14, 10), C.ink)
	local sg = surface(scr, Enum.NormalId.Left, 900, 500)
	text(sg, "LIVE MATCHES", C.cream, DISPLAY, 0, 0.1, 1, 0.4)
	text(sg, "Take a seat and press Spectate", C.gold, BODY, 0, 0.55, 1, 0.12)
	for n, x in ipairs({ 58, 66 }) do
		local seat = part(root, "Bench", V(2.4, 0.6, 18), V(x, 1.7, 10), C.walnut, Enum.Material.Wood)
		part(root, "BenchBack", V(0.5, 2.2, 18), V(x - 1.4, 2.9, 10), C.walnut, Enum.Material.Wood)
		part(root, "BenchLeg", V(2, 1.4, 0.6), V(x, 0.7, 2), C.ink)
		part(root, "BenchLeg", V(2, 1.4, 0.6), V(x, 0.7, 18), C.ink)
		if n == 2 then
			prompt(seat, "Spectate", "Live matches", "spectate")
		end
	end
end

local function buildLighting()
	local function ensure(class)
		local o = Lighting:FindFirstChildOfClass(class)
		if not o then
			o = Instance.new(class)
			o.Parent = Lighting
		end
		return o
	end
	Lighting.ClockTime = 0
	Lighting.Brightness = 1
	Lighting.Ambient = Color3.fromRGB(46, 38, 34)
	Lighting.OutdoorAmbient = Color3.fromRGB(46, 38, 34)
	Lighting.ExposureCompensation = 0.3
	local a = ensure("Atmosphere")
	a.Density = 0.3
	a.Offset = 0.1
	a.Color = hex("#3A2418")
	a.Decay = C.ink
	a.Glare = 0
	a.Haze = 1.5
	local cc = ensure("ColorCorrectionEffect")
	cc.Contrast = 0.1
	cc.Saturation = 0.05
	cc.TintColor = Color3.fromRGB(255, 240, 222)
	local b = ensure("BloomEffect")
	b.Intensity = 0.5
	b.Size = 20
	b.Threshold = 1.2
end

local function nametag(player)
	local function mk(char)
		local head = char:WaitForChild("Head", 10)
		if not head then
			return
		end
		local hum = char:FindFirstChildOfClass("Humanoid")
		if hum then
			hum.DisplayDistanceType = Enum.HumanoidDisplayDistanceType.None
		end
		local bb = Instance.new("BillboardGui")
		bb.Name = "Nametag"
		bb.Size = UDim2.fromOffset(180, 50)
		bb.StudsOffset = V(0, 2.6, 0)
		bb.MaxDistance = 70
		bb.Adornee = head
		local t1 = text(bb, "", C.gold, BODY, 0, 0, 1, 0.4)
		local t2 = text(bb, "", C.cream, DISPLAY, 0, 0.4, 1, 0.6)
		local function upd()
			t1.Text = tostring(player:GetAttribute("Title") or "")
			local rk, rt = player:GetAttribute("Rank"), player:GetAttribute("Rating")
			t2.Text = (rk and tostring(rk) or "") .. (rt and (" " .. tostring(rt)) or "")
			t2.TextColor3 = rankColor(rk)
		end
		upd()
		local conns = {}
		for _, k in ipairs({ "Title", "Rank", "Rating" }) do
			conns[#conns + 1] = player:GetAttributeChangedSignal(k):Connect(upd)
		end
		bb.Destroying:Connect(function()
			for _, c in ipairs(conns) do
				c:Disconnect()
			end
		end)
		bb.Parent = head
	end
	if player.Character then
		task.spawn(mk, player.Character)
	end
	player.CharacterAdded:Connect(mk)
end

local function refresh()
	if not Lobby._lb then
		return
	end
	for i = 1, 10 do
		local r = Lobby._rows and Lobby._rows[i]
		local row = Lobby._lb[i]
		row.left.Text = i .. ". " .. (r and tostring(r.name) or "---")
		row.right.Text = r and (tostring(r.rating) .. (type(r.rank) == "string" and ("  " .. r.rank) or "")) or ""
		row.right.TextColor3 = r and rankColor(r.rank) or C.cream
	end
end

function Lobby.setLeaderboard(rows)
	Lobby._rows = rows
	refresh()
end

function Lobby.build()
	if Lobby._built then
		return Lobby.root
	end
	Lobby._built = true
	local old = workspace:FindFirstChild("Lobby")
	if old then
		old:Destroy()
	end
	local root = Instance.new("Folder")
	root.Name = "Lobby"
	buildHall(root)
	local i = 0
	for _, z in ipairs({ -40, -10 }) do
		for _, x in ipairs({ -30, 0, 30 }) do
			i = i + 1
			buildTable(root, i, x, z)
		end
	end
	buildZones(root)
	root.Parent = workspace
	Lobby.root = root
	buildLighting()
	refresh()
	Players.PlayerAdded:Connect(nametag)
	for _, p in ipairs(Players:GetPlayers()) do
		nametag(p)
	end
	return root
end

return Lobby
