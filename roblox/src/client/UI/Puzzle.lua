-- Puzzle view: Daily Puzzle and Puzzle Rush (timer + strikes). The server checks every move.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"))
local Kit = require(script.Parent.Kit)
local BoardView = require(script.Parent.BoardView)
local Fx = require(script.Parent.Parent:WaitForChild("Fx"):WaitForChild("Fx"))

local Puzzle = {}
Puzzle.__index = Puzzle

local HEAD_H = 64
local INFO_H = 110

function Puzzle.new(app)
	local self = setmetatable({ app = app, kind = "daily", strikes = 0, maxStrikes = 3, score = 0 }, Puzzle)
	local f = Kit.new("Frame", { Name = "Puzzle", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), Visible = false, Parent = app.stage })
	self.frame = f

	local head = Kit.frame(f, { Size = UDim2.new(1, 0, 0, HEAD_H) })
	Kit.new("UIPadding", { PaddingLeft = UDim.new(0, 12), PaddingRight = UDim.new(0, 12), Parent = head })
	Kit.list(head, true, 12)
	Kit.button(head, "<  Exit", "ghost", function()
		app.show("home")
	end, { Size = UDim2.fromOffset(110, 48), LayoutOrder = 1 })
	self.title = Kit.text(head, "", { Size = UDim2.new(0.5, -60, 0, 40), Font = Kit.Display, TextXAlignment = Enum.TextXAlignment.Left, LayoutOrder = 2 }, 36)
	self.rating = Kit.text(head, "", { Size = UDim2.new(0.5, -80, 0, 30), Font = Kit.Bold, TextColor3 = Kit.C.muted, TextXAlignment = Enum.TextXAlignment.Right, LayoutOrder = 3 }, 20)

	self.host = Kit.new("Frame", { BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0), Parent = f })
	self.view = BoardView.new(self.host, {
		onMove = function(from, to, promo)
			app.send("puzzleMove", { from = from, to = to, promo = promo })
			self.view:setInteractive(nil)
			self.status.Text = "…"
		end,
	})

	local info = Kit.frame(f, { AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 1, -12), Size = UDim2.new(1, -24, 0, INFO_H) })
	Kit.new("UISizeConstraint", { MaxSize = Vector2.new(720, INFO_H), Parent = info })
	Kit.corner(info, 14)
	Kit.pad(info, 10)
	self.goal = Kit.text(info, "", { Size = UDim2.new(1, 0, 0, 30), Font = Kit.Display, TextXAlignment = Enum.TextXAlignment.Left }, 30)
	self.status = Kit.text(info, "", { Size = UDim2.new(1, 0, 0, 22), Position = UDim2.fromOffset(0, 34), Font = Kit.Bold, TextColor3 = Kit.C.muted, TextXAlignment = Enum.TextXAlignment.Left, RichText = true }, 20)
	self.rush = Kit.new("Frame", { BackgroundTransparency = 1, Size = UDim2.new(1, 0, 0, 30), Position = UDim2.fromOffset(0, 60), Parent = info })
	self.timer = Kit.text(self.rush, "", { Size = UDim2.new(0.33, 0, 1, 0), Font = Enum.Font.RobotoMono, TextXAlignment = Enum.TextXAlignment.Left }, 26)
	self.strikeText = Kit.text(self.rush, "", { Size = UDim2.new(0.33, 0, 1, 0), Position = UDim2.fromScale(0.33, 0) }, 24)
	self.scoreText = Kit.text(self.rush, "", { Size = UDim2.new(0.34, 0, 1, 0), Position = UDim2.fromScale(0.66, 0), Font = Kit.Bold, TextXAlignment = Enum.TextXAlignment.Right }, 24)

	f:GetPropertyChangedSignal("AbsoluteSize"):Connect(function()
		self:layout()
	end)
	RunService.Heartbeat:Connect(function()
		if f.Visible and self.deadline then
			local t = math.max(0, self.deadline - os.clock())
			self.timer.Text = "⏱ " .. Kit.clock(t)
			self.timer.TextColor3 = t < 15 and Kit.hex("#E2675C") or Kit.C.ink
		end
	end)
	return self
end

function Puzzle:layout()
	local s = self.app.scale()
	local W, H = self.frame.AbsoluteSize.X / s, self.frame.AbsoluteSize.Y / s
	local b = math.max(120, math.min(W - 24, H - HEAD_H - INFO_H - 36))
	self.host.Position = UDim2.new(0.5, 0, 0, HEAD_H + 12)
	self.host.Size = UDim2.fromOffset(b, b)
end

function Puzzle:refreshCosmetics()
	local eq = self.app.equipped()
	local b = Config.Boards[eq.board] or Config.Boards[Config.DefaultEquip.board]
	self.view:setColors(Kit.hex(b.light), Kit.hex(b.dark))
	self.view:setPieceSet((string.gsub(eq.pieces or "", "^pieces_", "")))
end

function Puzzle:paintRush()
	self.rush.Visible = self.kind == "rush"
	self.strikeText.Text = string.rep("❌", self.strikes) .. string.rep("⬜", math.max(0, self.maxStrikes - self.strikes))
	self.scoreText.Text = "Score " .. tostring(self.score)
end

function Puzzle:flash(color)
	local fl = Kit.frame(self.view.overlay, { Size = UDim2.fromScale(1, 1), BackgroundColor3 = color, BackgroundTransparency = 0.45, ZIndex = 8 })
	Kit.tween(fl, 0.5, { BackgroundTransparency = 1 })
	task.delay(0.55, function()
		fl:Destroy()
	end)
end

-- p: puzzle {fen, goal, rating, kind?, timeLeft?, strikes?, maxStrikes?, score?}
function Puzzle:show(p)
	if self.doneClose then
		self.doneClose()
		self.doneClose = nil
	end
	self.kind = p.kind or self.kind
	self.fen = p.fen
	self.solver = string.match(p.fen or "", "^%S+%s+(%a)") or "w"
	self.strikes = tonumber(p.strikes) or (self.kind == "rush" and self.strikes or 0)
	self.maxStrikes = tonumber(p.maxStrikes) or self.maxStrikes
	self.score = tonumber(p.score) or self.score
	if p.timeLeft then
		self.deadline = os.clock() + p.timeLeft
	elseif self.kind ~= "rush" then
		self.deadline = nil
	end
	self.title.Text = self.kind == "rush" and "⚡ PUZZLE RUSH" or "🧩 DAILY PUZZLE"
	self.rating.Text = p.rating and ("Rating " .. tostring(p.rating)) or ""
	self.goal.Text = tostring(p.goal or "Find the best move")
	self.status.Text = (self.solver == "w" and "White" or "Black") .. " to move"
	self:refreshCosmetics()
	self.view:setFlipped(self.solver == "b")
	self.view:setPosition(p.fen, nil, false)
	self.view:setInteractive(self.solver)
	self:paintRush()
	self:layout()
end

-- p: puzzleResult {correct, fen?, uci?, finished?, solved?, strikes?, score?, timeLeft?, text?}
function Puzzle:result(p)
	local app = self.app
	self.strikes = tonumber(p.strikes) or self.strikes
	self.score = tonumber(p.score) or self.score
	if p.timeLeft then
		self.deadline = os.clock() + p.timeLeft
	end
	if p.correct then
		self:flash(Kit.C.good)
		app.fx:sound("move")
		self.status.Text = '<font color="#81B64C">+ Correct</font>' .. (p.finished and "" or " · keep going")
	else
		self:flash(Kit.C.red)
		app.fx:sound("blunder")
		app.fx:shake(0.3)
		self.status.Text = '<font color="#E2675C">X Not the move</font>'
	end
	self.fen = p.fen or self.fen
	self.view:setPosition(self.fen, Fx.squares(p.uci), true)
	if p.text then
		self.status.Text = self.status.Text .. " · " .. tostring(p.text)
	end
	self:paintRush()
	if not p.finished then
		self.view:setInteractive(self.solver)
		return
	end
	self.deadline = nil
	local solved = p.solved
	if solved == nil then
		solved = p.correct
	end
	if solved and self.kind ~= "rush" then
		app.fx:bannerText("SOLVED!", Kit.C.good)
	end
	local title = self.kind == "rush" and ("RUSH OVER · " .. tostring(self.score)) or (solved and "SOLVED! 🧠" or "FAILED 💀")
	local _, _, close = app.modal(title, self.kind == "rush" and "Puzzles solved before the clock or strikes ran out." or "Come back tomorrow for a new one.", {
		{ "Home", "ghost", function()
			app.show("home")
		end },
		{ self.kind == "rush" and "Go again" or "Puzzle Rush", "primary", function()
			self.kind = "rush"
			self.strikes, self.score = 0, 0
			app.send("puzzleStart", { kind = "rush" })
		end },
	})
	self.doneClose = close
end

return Puzzle
