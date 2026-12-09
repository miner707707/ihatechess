-- Match screen (players and spectators): board, player cards + clocks, move list, actions,
-- draw prompt, game-over modal with review, reactions. Server is authoritative; clocks here
-- only count down locally between server updates.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"))
local Kit = require(script.Parent.Kit)
local BoardView = require(script.Parent.BoardView)
local Menu = require(script.Parent.Menu)
local Replay = require(script.Parent.Replay)
local Fx = require(script.Parent.Parent:WaitForChild("Fx"):WaitForChild("Fx"))

local Match = {}
Match.__index = Match

local LOW_TIME = 20
local CARD_H = 56
local REASONS = {
	checkmate = "by checkmate", resign = "by resignation", resignation = "by resignation", timeout = "on time",
	stalemate = "by stalemate", repetition = "by repetition", fifty = "by the 50-move rule",
	insufficient = "by insufficient material", agreement = "by agreement", abandon = "by abandonment", abort = "game aborted",
}

local function other(c)
	return c == "w" and "b" or "w"
end

local function playerCard(parent)
	local f = Kit.frame(parent, { Size = UDim2.new(0, 300, 0, CARD_H) })
	Kit.corner(f, 12)
	local name = Kit.text(f, "", { Size = UDim2.new(1, -150, 0, 24), Position = UDim2.fromOffset(14, 6), Font = Kit.Bold, TextXAlignment = Enum.TextXAlignment.Left }, 20)
	local sub = Kit.text(f, "", { Size = UDim2.new(1, -150, 0, 18), Position = UDim2.fromOffset(14, 31), RichText = true, TextColor3 = Kit.C.muted, TextXAlignment = Enum.TextXAlignment.Left }, 15)
	local box = Kit.frame(f, { Size = UDim2.new(0, 124, 1, -12), AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -6, 0.5, 0), BackgroundColor3 = Kit.C.panel2 })
	Kit.corner(box, 8)
	local clock = Kit.text(box, "0:00", { Size = UDim2.fromScale(1, 1), Font = Enum.Font.RobotoMono, TextColor3 = Kit.C.muted }, 30)
	return { frame = f, name = name, sub = sub, box = box, clock = clock }
end

function Match.new(app)
	local self = setmetatable({ app = app, cells = {}, rows = {}, hist = {}, clocks = { w = 0, b = 0 }, stamp = os.clock(), ply = 0, startPly = 0, over = true }, Match)
	local f = Kit.new("Frame", { Name = "Match", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), Visible = false, Parent = app.stage })
	self.frame = f
	self.cards = { top = playerCard(f), bottom = playerCard(f) }
	self.boardHost = Kit.new("Frame", { BackgroundTransparency = 1, Parent = f })
	self.view = BoardView.new(self.boardHost, {
		onMove = function(from, to, promo)
			app.send("move", { id = self.id, from = from, to = to, promo = promo })
		end,
	})

	local side = Kit.frame(f, {})
	Kit.corner(side, 14)
	Kit.pad(side, 10)
	self.side = side
	self.status = Kit.text(side, "", { Size = UDim2.new(1, 0, 0, 26), Font = Kit.Bold, TextColor3 = Kit.C.muted, TextXAlignment = Enum.TextXAlignment.Left }, 18)
	self.moves = Kit.scroll(side, { Position = UDim2.fromOffset(0, 32) })
	Kit.list(self.moves, false, 2)

	self.actions = Kit.new("Frame", { BackgroundTransparency = 1, Size = UDim2.new(1, 0, 0, 52), Parent = side })
	Kit.list(self.actions, true, 8)
	self.drawBtn = Kit.button(self.actions, "½ Draw", nil, function()
		app.send("offerDraw", { id = self.id })
		app.toast("Draw offered")
	end, { Size = UDim2.new(0.5, -4, 1, 0), LayoutOrder = 1 })
	self.resignBtn = Kit.button(self.actions, "🏳 Resign", "danger", function()
		app.modal("RESIGN?", "This counts as a loss.", {
			{ "Keep playing", "ghost" },
			{ "Resign", "danger", function()
				app.send("resign", { id = self.id })
			end },
		})
	end, { Size = UDim2.new(0.5, -4, 1, 0), LayoutOrder = 2 })
	self.leaveBtn = Kit.button(self.actions, "< Leave", "ghost", function()
		app.send("leaveMatch")
		app.show("home")
	end, { Size = UDim2.new(1, 0, 1, 0), LayoutOrder = 3 })

	self.reactBar = Kit.new("Frame", { BackgroundTransparency = 1, Size = UDim2.new(1, 0, 0, 48), Parent = side })
	Kit.list(self.reactBar, true, 4, Enum.HorizontalAlignment.Center)
	local lastReact = 0
	for i, e in ipairs(Config.ReactionEmoji) do
		local b = Kit.button(self.reactBar, e, nil, function()
			if os.clock() - lastReact < 1 / Config.Net.maxActionsPerSecond * 3 then
				return
			end
			lastReact = os.clock()
			app.send("react", { id = self.id, emoji = e })
		end, { Size = UDim2.new(1 / #Config.ReactionEmoji, -4, 1, 0), LayoutOrder = i })
		b.UIPadding.PaddingLeft = UDim.new(0, 2)
		b.UIPadding.PaddingRight = UDim.new(0, 2)
	end

	self.react = Kit.new("Frame", { BackgroundTransparency = 1, Size = UDim2.new(0, 70, 1, 0), AnchorPoint = Vector2.new(1, 0), Position = UDim2.fromScale(1, 0), ZIndex = 5, Parent = f })

	f:GetPropertyChangedSignal("AbsoluteSize"):Connect(function()
		self:layout()
	end)
	RunService.Heartbeat:Connect(function()
		if f.Visible then
			self:tickClocks()
		end
	end)
	return self
end

function Match:layout()
	local s = self.app.scale()
	local W, H = self.frame.AbsoluteSize.X / s, self.frame.AbsoluteSize.Y / s
	if W <= 0 or H <= 0 then
		return
	end
	local pad, gap = 12, 8
	local col = CARD_H + gap
	local b, x, y, sx, sy, sw, sh
	if W >= H * 1.15 then -- landscape: board column left, panel right
		-- Board is the focus: as big as the height allows, centred, compact 260px side panel.
		local side = 260
		b = math.min(H - 2 * pad - 2 * col, W - 3 * pad - side - 60)
		x = pad + math.max(0, (W - 3 * pad - side - 60 - b) / 2)
		y = math.max(pad, (H - b - 2 * col) / 2)
		sx, sy = x + b + pad, y
		sw, sh = side, b + 2 * col
	else -- portrait: stacked, panel below
		b = math.min(W - 2 * pad, H - 2 * pad - 2 * col - 170)
		x, y = (W - b) / 2, pad
		sx, sy = pad, y + 2 * col + b + gap
		sw, sh = W - 2 * pad, H - sy - pad
	end
	b = math.max(b, 120)
	self.cards.top.frame.Position = UDim2.fromOffset(x, y)
	self.cards.top.frame.Size = UDim2.fromOffset(b, CARD_H)
	self.boardHost.Position = UDim2.fromOffset(x, y + col)
	self.boardHost.Size = UDim2.fromOffset(b, b)
	self.cards.bottom.frame.Position = UDim2.fromOffset(x, y + col + b + gap)
	self.cards.bottom.frame.Size = UDim2.fromOffset(b, CARD_H)
	self.side.Position = UDim2.fromOffset(sx, sy)
	self.side.Size = UDim2.fromOffset(math.max(sw, 160), math.max(sh, 120))
	local bottom = 52 + 8
	if self.reactBar.Visible then
		self.reactBar.Position = UDim2.new(0, 0, 1, -48)
		self.actions.Position = UDim2.new(0, 0, 1, -48 - 8 - 52)
		bottom = bottom + 56
	else
		self.actions.Position = UDim2.new(0, 0, 1, -52)
	end
	self.moves.Size = UDim2.new(1, 0, 1, -32 - bottom)
end

function Match:refreshCosmetics()
	local eq = self.app.equipped()
	local b = Config.Boards[eq.board] or Config.Boards[Config.DefaultEquip.board]
	self.view:setColors(Kit.hex(b.light), Kit.hex(b.dark))
	self.view:setPieceSet((string.gsub(eq.pieces or "", "^pieces_", "")))
end

function Match:cardFor(color)
	if color == self.bottomColor then
		return self.cards.bottom
	end
	return self.cards.top
end

-- Same rule as the server: clocks start after both first moves.
function Match:running()
	if self.over or self.ply - self.startPly < 2 then
		return nil
	end
	return self.view:turn()
end

function Match:clockNow(c)
	local t = self.clocks[c] or 0
	if self:running() == c then
		t = t - (os.clock() - self.stamp)
	end
	return math.max(0, t)
end

function Match:tickClocks()
	local run = self:running()
	for _, c in ipairs({ "w", "b" }) do
		local card = self:cardFor(c)
		local t = self:clockNow(c)
		card.clock.Text = Kit.clock(t)
		if run == c then
			if t < LOW_TIME then
				local pulse = (math.sin(os.clock() * 8) + 1) / 2
				card.box.BackgroundColor3 = Kit.C.red:Lerp(Kit.hex("#E2675C"), pulse)
				card.clock.TextColor3 = Kit.C.white
				local sec = math.ceil(t)
				if c == self.color and t < 10 and sec ~= self.lastTick then
					self.lastTick = sec
					self.app.fx:sound("tick")
				end
			else
				card.box.BackgroundColor3 = Kit.C.ink
				card.clock.TextColor3 = Kit.C.inkDark
			end
		else
			card.box.BackgroundColor3 = Kit.C.panel2
			card.clock.TextColor3 = Kit.C.muted
		end
	end
end

function Match:freezeClocks()
	self.clocks = { w = self:clockNow("w"), b = self:clockNow("b") }
	self.stamp = os.clock()
end

function Match:clearMoves()
	for _, r in pairs(self.rows) do
		r:Destroy()
	end
	self.rows, self.cells = {}, {}
end

-- ply 0 = White's first move of the game.
function Match:addMove(ply, san, label)
	local n = math.floor(ply / 2) + 1
	local r = self.rows[n]
	if not r then
		r = Kit.frame(self.moves, { Size = UDim2.new(1, -8, 0, 32), LayoutOrder = n, BackgroundColor3 = (n % 2 == 0) and Kit.C.panel or Kit.C.panel2, BackgroundTransparency = 0.3 })
		Kit.corner(r, 6)
		Kit.text(r, tostring(n) .. ".", { Size = UDim2.new(0, 36, 1, -8), Position = UDim2.fromOffset(4, 4), TextColor3 = Kit.C.muted, TextXAlignment = Enum.TextXAlignment.Left }, 16)
		self.rows[n] = r
	end
	local white = ply % 2 == 0
	local cell = Kit.new("Frame", { BackgroundTransparency = 1, Size = UDim2.new(0.5, -22, 1, 0), Position = white and UDim2.fromOffset(40, 0) or UDim2.new(0.5, 20, 0, 0), Parent = r })
	Kit.text(cell, san or "?", { Name = "San", Size = UDim2.new(1, -28, 1, -8), Position = UDim2.fromOffset(0, 4), Font = Kit.Bold, TextXAlignment = Enum.TextXAlignment.Left }, 17)
	self.cells[ply] = cell
	self:setBadge(ply, label)
	task.defer(function()
		self.moves.CanvasPosition = Vector2.new(0, math.max(0, self.moves.AbsoluteCanvasSize.Y))
	end)
end

function Match:setBadge(ply, label)
	local cell = self.cells[ply]
	if not cell then
		return
	end
	local old = cell:FindFirstChild("Badge")
	if old then
		old:Destroy()
	end
	local b = Kit.badge(cell, label, 22)
	if b then
		b.Name = "Badge"
		b.AnchorPoint = Vector2.new(1, 0.5)
		b.Position = UDim2.fromScale(1, 0.5)
	end
end

local function startPly(fen)
	local turn, full = string.match(fen or "", "^%S+%s+(%a)%s+%S+%s+%S+%s+%d+%s+(%d+)")
	return (math.max(1, tonumber(full) or 1) - 1) * 2 + ((turn == "b") and 1 or 0)
end

-- p: matchStart {id, white, black, fen, tc, color, ranked, mode, spectator, clocks?}
function Match:start(p)
	local app = self.app
	local last = self.hist and self.hist[#self.hist]
	if self.id and p.id == self.id and not self.over and p.fen and last and last.fen == p.fen then
		-- Resync of the game we are in: reset board and clocks only.
		if p.clocks then
			self.clocks = { w = tonumber(p.clocks.w) or self.clocks.w, b = tonumber(p.clocks.b) or self.clocks.b }
			self.stamp = os.clock()
		end
		self.view:setPosition(p.fen, nil, false)
		self.view:setInteractive(self.color)
		return
	end
	self.id = p.id
	self.spectator = p.spectator and true or false
	self.color = (not self.spectator) and p.color or nil
	self.bottomColor = (self.color == "b") and "b" or "w"
	self.ranked = p.ranked and true or false
	app.rankedLive = self.ranked
	self.players = { w = Kit.who(p.white), b = Kit.who(p.black) }
	local tc = Config.TimeControls[p.tc] or (type(p.tc) == "table" and p.tc) or Config.TimeControls[Config.DefaultTimeControl]
	self.tcName = Config.TimeControls[p.tc] and Menu.tcLabel(p.tc) or ""
	self.clocks = p.clocks or { w = tc.base, b = tc.base }
	self.stamp = os.clock()
	self.startPly = startPly(p.fen)
	self.ply = self.startPly
	self.hist = { { fen = p.fen } }
	self.over, self.mating, self.pendingEnd = false, false, nil
	if self.endClose then
		self.endClose()
		self.endClose = nil
	end
	self:clearMoves()
	self:refreshCosmetics()
	self.view:setFlipped(self.color == "b")
	self.view:setPosition(p.fen, nil, false)
	self.view:setInteractive(self.color)
	for _, c in ipairs({ "w", "b" }) do
		local who = self.players[c]
		local card = self:cardFor(c)
		local rank = Kit.rank(who.rating or 0)
		card.name.Text = tostring(who.name)
		local sub = who.rating and ('<font color="' .. rank.color .. '">' .. tostring(who.rating) .. "</font>") or ""
		if who.title and who.title ~= "" then
			sub = sub .. "  " .. Kit.titleName(who.title)
		end
		card.sub.Text = sub
	end
	local mode = self.spectator and "👀 Spectating" or (self.ranked and "🏆 Ranked" or "Casual")
	self.status.Text = mode .. (self.tcName ~= "" and (" · " .. self.tcName) or "")
	self.drawBtn.Visible = not self.spectator
	self.resignBtn.Visible = not self.spectator
	self.leaveBtn.Visible = self.spectator
	self.reactBar.Visible = self.spectator
	self:layout()
end

-- p: move {id, uci, san, fen, clocks={w,b}, events, threats, label}
function Match:onMove(p)
	if p.id and self.id and p.id ~= self.id then
		return
	end
	local sq = Fx.squares(p.uci)
	self:freezeClocks()
	self.view:setPosition(p.fen, sq, true)
	self:addMove(self.ply, p.san, p.label)
	self.ply = self.ply + 1
	table.insert(self.hist, { fen = p.fen, uci = p.uci, san = p.san, label = p.label, events = p.events, threats = p.threats })
	if p.clocks then
		self.clocks = { w = tonumber(p.clocks.w) or self.clocks.w, b = tonumber(p.clocks.b) or self.clocks.b }
		self.stamp = os.clock()
	end
	local fx = self.app.fx
	fx:move(self.view, p)
	local mate = string.sub(p.san or "", -1) == "#"
	for _, e in ipairs(p.events or {}) do
		if e == "CHECKMATE" then
			mate = true
		end
	end
	if mate then
		self.mating = true
		fx:mate(self.view, function()
			self.mating = false
			if self.pendingEnd then
				local e = self.pendingEnd
				self.pendingEnd = nil
				self:showEnd(e)
			end
		end)
	end
end

function Match:onDrawOffer(p)
	if self.spectator or self.over or (p.id and p.id ~= self.id) then
		return
	end
	local app = self.app
	app.modal("½ DRAW OFFERED", "Your opponent offers a draw.", {
		{ "Decline", "ghost", function()
			app.send("answerDraw", { id = self.id, yes = false })
		end },
		{ "Accept", "good", function()
			app.send("answerDraw", { id = self.id, yes = true })
		end },
	})
end

function Match:onReaction(p)
	if not self.frame.Visible or (p.id and p.id ~= self.id) then
		return
	end
	local l = Kit.text(self.react, tostring(p.emoji or ""), { Size = UDim2.fromOffset(52, 52), AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, math.random(-12, 12), 1, -10), ZIndex = 6 }, 44)
	Kit.tween(l, 2.4, { Position = UDim2.new(0.5, math.random(-20, 20), 0.25, 0), TextTransparency = 1 }, Enum.EasingStyle.Sine)
	task.delay(2.5, function()
		l:Destroy()
	end)
end

-- p: matchEnd {id, result, reason, ratings, review}
function Match:onEnd(p)
	if p.id and self.id and p.id ~= self.id then
		return
	end
	self:freezeClocks()
	self.over = true
	self.app.rankedLive = false
	self.view:setInteractive(nil)
	for i, r in ipairs(type(p.review) == "table" and p.review or {}) do
		self:setBadge(i - 1, r.label)
	end
	if self.mating then
		self.pendingEnd = p
	else
		self:showEnd(p)
	end
end

local function winner(result)
	local r = string.lower(tostring(result or ""))
	if r == "1-0" or r == "white" or r == "w" then
		return "w"
	elseif r == "0-1" or r == "black" or r == "b" then
		return "b"
	end
	return nil
end

-- ratings[color] may be a number (delta) or {old=, new=, delta=} / {rating=, delta=}.
local function ratingLine(r)
	if type(r) == "number" then
		r = { delta = r }
	end
	if type(r) ~= "table" then
		return nil
	end
	local new = r.new or r.rating
	local delta = r.delta or (r.new and r.old and r.new - r.old)
	if not delta then
		return nil
	end
	local color = delta >= 0 and "#81B64C" or "#E2675C"
	local txt = '<font color="' .. color .. '">' .. (delta >= 0 and "+" or "") .. tostring(delta) .. "</font>"
	if new then
		txt = "Rating " .. tostring(new) .. "  " .. txt
	end
	return txt
end

function Match:showEnd(p)
	local app = self.app
	local w = winner(p.result)
	local title = "DRAW"
	if self.spectator then
		if w then
			title = (w == "w") and "WHITE WINS" or "BLACK WINS"
		end
	elseif w then
		title = (w == self.color) and "YOU WON!" or "YOU LOST"
		app.fx:sound(w == self.color and "win" or "lose")
	end
	local reason = REASONS[tostring(p.reason or "")] or tostring(p.reason or "")
	local buttons
	local function highlights()
		Replay.play(app, { hist = self.hist, review = p.review, flipped = self.color == "b", startPly = self.startPly, players = self.players })
		return true
	end
	if self.spectator then
		buttons = {
			{ "Leave", "ghost", function()
				app.send("leaveMatch")
				app.show("home")
			end },
			{ "🎬 Highlights", "primary", highlights },
		}
	else
		buttons = {
			{ "Rematch", "good", function()
				app.send("rematch", { id = self.id })
				app.toast("Rematch requested")
				return true
			end },
			{ "New game", "ghost", function()
				app.send("leaveMatch")
				app.show("home")
			end },
			{ "🎬 Highlights", "primary", highlights },
		}
	end
	local _, card, close = app.modal(title, reason, buttons)
	self.endClose = close
	local rl = ratingLine(self.color and type(p.ratings) == "table" and p.ratings[self.color])
	if rl then
		Kit.text(card, rl, { Size = UDim2.new(1, 0, 0, 30), Font = Kit.Bold, RichText = true, LayoutOrder = 3 }, 26)
	end
	local review = type(p.review) == "table" and p.review or {}
	if #review > 0 then
		local list = Kit.scroll(card, { Size = UDim2.new(1, 0, 0, 190), LayoutOrder = 4 })
		Kit.list(list, false, 4)
		for i, r in ipairs(review) do
			local h = self.hist[i + 1 - self.startPly]
			local san = r.san or (h and h.san) or "?"
			local ply = i - 1
			local line = Kit.frame(list, { Size = UDim2.new(1, -10, 0, 30), BackgroundColor3 = Kit.C.panel2, LayoutOrder = i })
			Kit.corner(line, 6)
			local num = tostring(math.floor(ply / 2) + 1) .. ((ply % 2 == 0) and ". " or "... ")
			local evs = {}
			for _, e in ipairs(r.events or {}) do
				if Config.Events[e] then
					table.insert(evs, Config.Events[e].text)
				end
			end
			local b = Kit.badge(line, r.label, 22)
			if b then
				b.Position = UDim2.fromOffset(4, 4)
			end
			local g = Kit.Grades[r.label or ""]
			local labelTxt = r.label and ('<font color="#' .. (g and g.color:ToHex() or "A89A85") .. '">' .. r.label .. "</font>") or ""
			Kit.text(line, num .. san .. "  " .. labelTxt .. (#evs > 0 and ("  · " .. table.concat(evs, " · ")) or ""), {
				Size = UDim2.new(1, -36, 1, -8), Position = UDim2.fromOffset(32, 4), RichText = true, TextXAlignment = Enum.TextXAlignment.Left,
			}, 16)
		end
	end
end

return Match
