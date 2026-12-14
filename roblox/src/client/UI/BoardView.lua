-- Interactive 2D board. Renders a FEN, animates the diff, offers tap-to-move and drag-to-move.
-- Legality hints come from Shared.Chess.Board; the server still decides every move.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Assets = require(Shared:WaitForChild("Assets"))
local Kit = require(script.Parent.Kit)

local okBoard, Board = pcall(function()
	return require(Shared:WaitForChild("Chess"):WaitForChild("Board", 10))
end)
if not okBoard then
	Board = nil -- ponytail: no hints without the engine module; the server still validates moves
end

-- Filled glyphs for both colours; white ones get a cream fill + ink stroke. U+FE0E keeps the
-- pawn from turning into an emoji on some platforms.
local GLIDE = 0.12
local DRAG_PX = 6

local BoardView = {}
BoardView.__index = BoardView

local function placement(fen)
	local map = {}
	local rank, file = 7, 0
	for ch in string.gmatch(string.match(fen or "", "^(%S+)") or "", ".") do
		if ch == "/" then
			rank = rank - 1
			file = 0
		elseif tonumber(ch) then
			file = file + tonumber(ch)
		else
			local color = "b"
			if ch == string.upper(ch) then
				color = "w"
			end
			map[rank * 8 + file] = color .. string.upper(ch)
			file = file + 1
		end
	end
	return map
end
BoardView.placement = placement

-- opts: { onMove = function(from, to, promo) end, light = Color3, dark = Color3, pieceSet = "papercut"|nil }
function BoardView.new(parent, opts)
	local self = setmetatable({}, BoardView)
	opts = opts or {}
	self.onMove = opts.onMove
	self.flipped = false
	self.myColor = nil
	self.pieceSet = opts.pieceSet
	self.light = opts.light or Kit.hex("#EEEED2")
	self.dark = opts.dark or Kit.hex("#769656")
	self.labels = {} -- sq -> { code=, gui= }
	self.squares = {}
	self.last = nil
	self.selected = nil

	self.frame = Kit.frame(parent, { Name = "Board", Size = UDim2.fromScale(1, 1), AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), BackgroundColor3 = Kit.C.panel2 })
	Kit.new("UIAspectRatioConstraint", { AspectRatio = 1, Parent = self.frame })
	Kit.corner(self.frame, 6)
	self.scale = Kit.new("UIScale", { Parent = self.frame })
	local function layer(name, z)
		return Kit.new("Frame", { Name = name, Size = UDim2.fromScale(1, 1), BackgroundTransparency = 1, ZIndex = z, Parent = self.frame })
	end
	self.sqLayer = layer("Squares", 1)
	self.pieceLayer = layer("Pieces", 2)
	self.hit = Kit.new("TextButton", { Name = "Hit", Text = "", Size = UDim2.fromScale(1, 1), BackgroundTransparency = 1, ZIndex = 3, Parent = self.frame })
	self.overlay = layer("Overlay", 4) -- Fx draws here (emoji, particles); promotion picker too

	for sq = 0, 63 do
		local s = Kit.frame(self.sqLayer, { Size = UDim2.fromScale(0.125, 0.125) })
		Kit.frame(s, { Name = "Tint", Size = UDim2.fromScale(1, 1), BackgroundTransparency = 1 })
		local dot = Kit.frame(s, { Name = "Dot", Size = UDim2.fromScale(0.3, 0.3), AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), BackgroundColor3 = Kit.C.inkDark, BackgroundTransparency = 0.6, Visible = false })
		Kit.corner(dot, 99)
		local ring = Kit.frame(s, { Name = "Ring", Size = UDim2.fromScale(0.92, 0.92), AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), BackgroundTransparency = 1, Visible = false })
		Kit.corner(ring, 99)
		Kit.stroke(ring, Kit.C.inkDark, 4, 0.5)
		Kit.text(s, "", { Name = "File", Size = UDim2.fromScale(0.3, 0.3), Position = UDim2.fromScale(0.68, 0.68), Font = Kit.Bold, TextXAlignment = Enum.TextXAlignment.Right }, 16)
		Kit.text(s, "", { Name = "Rank", Size = UDim2.fromScale(0.3, 0.3), Position = UDim2.fromScale(0.04, 0.02), Font = Kit.Bold, TextXAlignment = Enum.TextXAlignment.Left }, 16)
		self.squares[sq] = s
	end
	self:layout()
	self:bindInput()
	return self
end

function BoardView:xy(sq)
	local f, r = sq % 8, math.floor(sq / 8)
	if self.flipped then
		return 7 - f, r
	end
	return f, 7 - r
end

function BoardView:pos(sq)
	local x, y = self:xy(sq)
	return UDim2.fromScale(x / 8, y / 8)
end

-- Centre of a square in board scale (for Fx placed in self.overlay).
function BoardView:center(sq)
	local x, y = self:xy(sq)
	return UDim2.fromScale((x + 0.5) / 8, (y + 0.5) / 8)
end

function BoardView:sqAt(p)
	local a, s = self.frame.AbsolutePosition, self.frame.AbsoluteSize
	if s.X <= 0 then
		return nil
	end
	local x = math.floor((p.X - a.X) / s.X * 8)
	local y = math.floor((p.Y - a.Y) / s.Y * 8)
	if x < 0 or x > 7 or y < 0 or y > 7 then
		return nil
	end
	if self.flipped then
		return y * 8 + (7 - x)
	end
	return (7 - y) * 8 + x
end

function BoardView:layout()
	for sq = 0, 63 do
		local s = self.squares[sq]
		local f, r = sq % 8, math.floor(sq / 8)
		local x, y = self:xy(sq)
		local isLight = (f + r) % 2 == 1
		s.Position = self:pos(sq)
		s.BackgroundColor3 = isLight and self.light or self.dark
		local other = isLight and self.dark or self.light
		s.File.TextColor3 = other
		s.Rank.TextColor3 = other
		s.File.Text = (y == 7) and string.sub("abcdefgh", f + 1, f + 1) or ""
		s.Rank.Text = (x == 0) and tostring(r + 1) or ""
	end
	for sq, l in pairs(self.labels) do
		l.gui.Position = self:pos(sq)
	end
end

function BoardView:setColors(light, dark)
	self.light, self.dark = light, dark
	self:layout()
end

function BoardView:setFlipped(flipped)
	self.flipped = flipped and true or false
	self:layout()
end

function BoardView:setPieceSet(set)
	if set == self.pieceSet then
		return
	end
	self.pieceSet = set
	for _, l in pairs(self.labels) do
		l.gui:Destroy()
	end
	self.labels = {}
	if self.fen then
		self:setPosition(self.fen, self.last, false)
	end
end

-- Pieces drawn from GUI frames: no uploaded images and no font glyphs (Roblox fonts show chess
-- glyphs as crossed boxes). Each shape is {x, y, w, h, corner (0..0.5 of width), rotation}.
local BASE = { 0.2, 0.8, 0.6, 0.12, 0.25 }
local SHAPES = {
	P = { BASE, { 0.36, 0.5, 0.28, 0.32, 0.15 }, { 0.32, 0.2, 0.36, 0.36, 0.5 } },
	R = { BASE, { 0.29, 0.38, 0.42, 0.44, 0.05 }, { 0.22, 0.24, 0.56, 0.16, 0.08 },
		{ 0.22, 0.12, 0.14, 0.14, 0.1 }, { 0.43, 0.12, 0.14, 0.14, 0.1 }, { 0.64, 0.12, 0.14, 0.14, 0.1 } },
	B = { BASE, { 0.34, 0.66, 0.32, 0.16, 0.1 }, { 0.32, 0.24, 0.36, 0.46, 0.5 }, { 0.44, 0.1, 0.12, 0.12, 0.5 },
		{ 0.47, 0.32, 0.06, 0.2, 0.5, 35 } },
	N = { BASE, { 0.36, 0.42, 0.32, 0.4, 0.1 }, { 0.2, 0.26, 0.5, 0.22, 0.4, -25 }, { 0.5, 0.14, 0.12, 0.18, 0.3, 15 },
		{ 0.52, 0.22, 0.22, 0.28, 0.2 } },
	Q = { BASE, { 0.3, 0.42, 0.4, 0.4, 0.1 }, { 0.2, 0.3, 0.6, 0.14, 0.1 }, { 0.18, 0.16, 0.12, 0.12, 0.5 },
		{ 0.34, 0.1, 0.12, 0.12, 0.5 }, { 0.5, 0.08, 0.12, 0.12, 0.5 }, { 0.66, 0.1, 0.12, 0.12, 0.5 },
		{ 0.78, 0.16, 0.12, 0.12, 0.5 } },
	K = { BASE, { 0.3, 0.4, 0.4, 0.42, 0.1 }, { 0.24, 0.3, 0.52, 0.12, 0.2 }, { 0.46, 0.04, 0.08, 0.26, 0.1 },
		{ 0.37, 0.1, 0.26, 0.07, 0.1 } },
}

local function drawPiece(code)
	local white = string.sub(code, 1, 1) == "w"
	local fill = white and Color3.fromRGB(245, 239, 223) or Color3.fromRGB(34, 32, 36)
	local line = white and Color3.fromRGB(30, 28, 30) or Color3.fromRGB(200, 196, 186)
	local g = Kit.new("Frame", { BackgroundTransparency = 1 })
	local function layer(dx, dy, color, z, stroke)
		for _, r in ipairs(SHAPES[string.sub(code, 2, 2)] or SHAPES.P) do
			local f = Kit.new("Frame", {
				BackgroundColor3 = color, BorderSizePixel = 0, ZIndex = z, Rotation = r[6] or 0,
				Position = UDim2.fromScale(r[1] + dx, r[2] + dy), Size = UDim2.fromScale(r[3], r[4]), Parent = g,
			})
			Kit.new("UICorner", { CornerRadius = UDim.new(r[5], 0), Parent = f })
			if stroke then
				Kit.new("UIStroke", { Color = line, Thickness = 1.5, Parent = f })
			end
		end
	end
	layer(0.03, 0.04, Color3.new(0, 0, 0), 1, false) -- soft shadow
	for _, f in ipairs(g:GetChildren()) do
		f.BackgroundTransparency = 0.7
	end
	layer(0, 0, fill, 2, true)
	return g
end

function BoardView:makePiece(code)
	local set = self.pieceSet and Assets.Pieces[self.pieceSet]
	local id = set and set[code] or ""
	local g
	if id ~= "" then
		g = Kit.new("ImageLabel", { Image = id, BackgroundTransparency = 1, ScaleType = Enum.ScaleType.Fit })
	else
		g = drawPiece(code)
	end
	g.Name = code
	g.Size = UDim2.fromScale(0.125, 0.125)
	g.Parent = self.pieceLayer
	return g
end

local function fadeOut(g, pop)
	local props = { Size = UDim2.fromScale(pop and 0.16 or 0.1, pop and 0.16 or 0.1) }
	if g:IsA("Frame") then
		for _, d in ipairs(g:GetDescendants()) do
			if d:IsA("Frame") then
				Kit.tween(d, 0.18, { BackgroundTransparency = 1 })
			elseif d:IsA("UIStroke") then
				Kit.tween(d, 0.18, { Transparency = 1 })
			end
		end
	else
		props.ImageTransparency = 1
	end
	Kit.tween(g, 0.18, props)
	task.delay(0.2, function()
		g:Destroy()
	end)
end

-- Show fen. last = {from=, to=} for the highlight; animate (true or glide seconds) glides moved
-- pieces and fades captures.
function BoardView:setPosition(fen, last, animate)
	local glide = type(animate) == "number" and animate or GLIDE
	self.fen = fen
	self.last = last
	self.selected = nil
	self.posObj = nil
	if Board then
		local ok, p = pcall(Board.new, fen)
		if ok then
			self.posObj = p
		end
	end
	local want = placement(fen)
	local keep, strays, missing = {}, {}, {}
	for sq, l in pairs(self.labels) do
		if want[sq] == l.code then
			keep[sq] = l
			if not animate then
				l.gui.Rotation = 0 -- undo a checkmate topple
				l.gui.Position = self:pos(sq)
			elseif l.gui.Position ~= self:pos(sq) then -- a dropped piece the server put back
				Kit.tween(l.gui, glide, { Position = self:pos(sq) })
			end
		else
			table.insert(strays, { sq = sq, l = l })
		end
	end
	for sq, code in pairs(want) do
		if not keep[sq] then
			table.insert(missing, sq)
		end
	end
	-- Destination of the real move first, so the piece that moved is the one that glides.
	if last and last.to then
		table.sort(missing, function(a, b)
			return a == last.to and b ~= last.to
		end)
	end
	for _, sq in ipairs(missing) do
		local code = want[sq]
		local best, bestD = nil, 99
		for i, s in ipairs(strays) do
			if s.l.code == code then
				local d = math.abs(s.sq % 8 - sq % 8) + math.abs(math.floor(s.sq / 8) - math.floor(sq / 8))
				if last and s.sq == last.from and sq == last.to then
					d = -1
				end
				if d < bestD then
					best, bestD = i, d
				end
			end
		end
		local l
		if best then
			l = table.remove(strays, best).l
			l.gui.ZIndex = 2
			if animate then
				Kit.tween(l.gui, glide, { Position = self:pos(sq) })
			else
				l.gui.Position = self:pos(sq)
			end
		else
			l = { code = code, gui = self:makePiece(code) }
			l.gui.Position = self:pos(sq)
			if animate then -- promotion or new piece: pop in
				l.gui.Size = UDim2.fromScale(0.04, 0.04)
				Kit.tween(l.gui, 0.18, { Size = UDim2.fromScale(0.125, 0.125) }, Enum.EasingStyle.Back)
			end
		end
		keep[sq] = l
	end
	for _, s in ipairs(strays) do
		if animate then
			fadeOut(s.l.gui, true)
		else
			s.l.gui:Destroy()
		end
	end
	self.labels = keep
	self:marks()
end

function BoardView:pieceAt(sq)
	local l = self.labels[sq]
	return l and l.code, l and l.gui
end

function BoardView:kingSquare(color)
	for sq, l in pairs(self.labels) do
		if l.code == color .. "K" then
			return sq
		end
	end
	return nil
end

function BoardView:turn()
	if self.posObj then
		return self.posObj.turn
	end
	return string.match(self.fen or "", "^%S+%s+(%a)")
end

function BoardView:targets(from)
	local list = {}
	if self.posObj then
		for _, m in ipairs(self.posObj:legalMoves()) do
			if m.from == from then
				list[m.to] = list[m.to] or {}
				table.insert(list[m.to], m)
			end
		end
	end
	return list
end

function BoardView:marks()
	local check = nil
	if self.posObj and self.posObj:inCheck() then
		check = self:kingSquare(self.posObj.turn)
	end
	local targets = self.selected and self:targets(self.selected) or {}
	for sq = 0, 63 do
		local s = self.squares[sq]
		local tint, alpha = nil, 1
		if self.last and (sq == self.last.from or sq == self.last.to) then
			tint, alpha = Kit.C.lastMove, 0.55
		end
		if sq == self.selected then
			tint, alpha = Kit.C.lastMove, 0.35
		end
		if sq == check then
			tint, alpha = Kit.C.red, 0.2
		end
		if tint then
			s.Tint.BackgroundColor3 = tint
		end
		s.Tint.BackgroundTransparency = alpha
		local t = targets[sq] ~= nil
		s.Dot.Visible = t and self.labels[sq] == nil
		s.Ring.Visible = t and self.labels[sq] ~= nil
	end
end

function BoardView:setInteractive(color)
	self.myColor = color
	self.selected = nil
	self:marks()
end

function BoardView:canPick(sq)
	local code = self:pieceAt(sq)
	if not code or not self.myColor or string.sub(code, 1, 1) ~= self.myColor then
		return false
	end
	return self:turn() == self.myColor
end

function BoardView:promoPicker(from, to)
	local o = self.overlay
	local box = Kit.frame(o, { Name = "Promo", Size = UDim2.fromScale(0.8, 0.24), AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), BackgroundColor3 = Kit.C.panel, ZIndex = 10 })
	Kit.corner(box, 12)
	Kit.stroke(box, Kit.C.accent, 2)
	Kit.pad(box, 8)
	Kit.list(box, true, 8, Enum.HorizontalAlignment.Center)
	for _, p in ipairs({ "q", "r", "b", "n" }) do
		local b = Kit.button(box, "", "ghost", function()
			box:Destroy()
			self:send(from, to, p)
		end, { Size = UDim2.new(0.22, 0, 1, 0), ZIndex = 11 })
		local icon = drawPiece(((self.myColor or "w") == "b" and "b" or "w") .. string.upper(p))
		icon.Size = UDim2.fromScale(1, 1)
		icon.Parent = b
		b.TextColor3 = self.myColor == "w" and Kit.C.white or Kit.C.ink
	end
end

function BoardView:send(from, to, promo)
	self.selected = nil
	self:marks()
	local l = self.labels[from]
	if l then -- keep the piece where it was dropped; snap back if the server never confirms
		l.gui.ZIndex = 3
		Kit.tween(l.gui, GLIDE, { Position = self:pos(to) })
		local fenAtSend = self.fen
		task.delay(1.5, function()
			if self.fen == fenAtSend and self.labels[from] == l then
				l.gui.Position = self:pos(from)
			end
		end)
	end
	if self.onMove then
		self.onMove(from, to, promo)
	end
end

function BoardView:tryMove(from, to)
	local moves = self:targets(from)[to]
	if self.posObj and not moves then
		return false
	end
	local code = self:pieceAt(from)
	local promoRank = math.floor(to / 8) == 7 or math.floor(to / 8) == 0
	if (moves and #moves > 1) or (not moves and code and string.sub(code, 2, 2) == "P" and promoRank) then
		self:promoPicker(from, to)
	else
		self:send(from, to, nil)
	end
	return true
end

function BoardView:bindInput()
	local drag = nil
	self.conns = {}
	local function isPress(input)
		return input.UserInputType == Enum.UserInputType.MouseButton1 or input.UserInputType == Enum.UserInputType.Touch
	end
	self.hit.InputBegan:Connect(function(input)
		if not isPress(input) or self.overlay:FindFirstChild("Promo") then
			return
		end
		local sq = self:sqAt(input.Position)
		if sq == nil then
			return
		end
		if self.selected and sq ~= self.selected and not self:canPick(sq) then
			if not self:tryMove(self.selected, sq) then
				self.selected = nil
				self:marks()
			end
			return
		end
		if self:canPick(sq) then
			self.selected = sq
			self:marks()
			local _, g = self:pieceAt(sq)
			drag = { sq = sq, gui = g, start = input.Position, moving = false }
		else
			self.selected = nil
			self:marks()
		end
	end)
	self.conns[1] = UserInputService.InputChanged:Connect(function(input)
		if not drag then
			return
		end
		local t = input.UserInputType
		if t ~= Enum.UserInputType.MouseMovement and t ~= Enum.UserInputType.Touch then
			return
		end
		local p = input.Position
		if not drag.moving and (Vector2.new(p.X, p.Y) - Vector2.new(drag.start.X, drag.start.Y)).Magnitude < DRAG_PX then
			return
		end
		drag.moving = true
		local a, s = self.frame.AbsolutePosition, self.frame.AbsoluteSize
		drag.gui.ZIndex = 5
		drag.gui.Position = UDim2.fromScale((p.X - a.X) / s.X - 0.0625, (p.Y - a.Y) / s.Y - 0.0625)
	end)
	self.conns[2] = UserInputService.InputEnded:Connect(function(input)
		if not drag or not isPress(input) then
			return
		end
		local d = drag
		drag = nil
		if not d.moving then
			return -- a tap: the selection stays for tap-to-move
		end
		d.gui.ZIndex = 2
		local to = self:sqAt(input.Position)
		if to and to ~= d.sq and self:tryMove(d.sq, to) then
			return
		end
		Kit.tween(d.gui, GLIDE, { Position = self:pos(d.sq) })
	end)
end

function BoardView:destroy()
	for _, c in ipairs(self.conns) do
		c:Disconnect()
	end
	self.frame:Destroy()
end

BoardView.drawPiece = drawPiece -- mini pieces (captured rows, promotion picker)

return BoardView
