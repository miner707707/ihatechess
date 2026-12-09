-- "Watch highlights": replays a finished game, quick through quiet moves, slow with banners and
-- emoji at the big moments. "Hide UI" leaves only the board + effects for screen recording.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"))
local Kit = require(script.Parent.Kit)
local BoardView = require(script.Parent.BoardView)
local Fx = require(script.Parent.Parent:WaitForChild("Fx"):WaitForChild("Fx"))

local Replay = {}

local QUIET = 0.38 -- seconds per ordinary move
local LEAD_IN = 0.6 -- pause before a highlight
local HOLD = 2.3 -- pause after a highlight
local SLOW_GLIDE = 0.45

local function isMoment(m)
	if m.label == "Brilliant" or m.label == "Blunder" or string.sub(m.san or "", -1) == "#" then
		return true
	end
	for _, e in ipairs(m.events or {}) do
		if Config.Events[e] and e ~= "KING_ATTACK" then
			return true
		end
	end
	return false
end

-- data: { hist = { {fen}, {fen, uci, san, label, events, threats}, ... }, review = {...}|nil,
--         flipped = bool, startPly = number, players = {w=, b=} }
function Replay.play(app, data)
	local hist = data.hist or {}
	local review = (data.startPly == 0 and type(data.review) == "table") and data.review or {}
	local moves = {}
	for j = 2, #hist do
		local h, r = hist[j], review[j - 1] or {}
		table.insert(moves, {
			fen = h.fen, uci = h.uci, san = h.san,
			label = r.label or h.label, events = r.events or h.events, threats = r.threats or h.threats,
			ply = data.startPly + j - 2,
		})
	end

	local ov = Kit.frame(app.modals, { Name = "Replay", Size = UDim2.fromScale(1, 1), BackgroundColor3 = Kit.C.bg, ZIndex = 10, Active = true })
	local host = Kit.new("Frame", { BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Parent = ov })
	local view = BoardView.new(host, {})
	local eq = app.equipped()
	local b = Config.Boards[eq.board] or Config.Boards[Config.DefaultEquip.board]
	view:setColors(Kit.hex(b.light), Kit.hex(b.dark))
	view:setPieceSet((string.gsub(eq.pieces or "", "^pieces_", "")))
	view:setFlipped(data.flipped)

	local chrome = Kit.frame(ov, { Size = UDim2.new(1, 0, 0, 64), BackgroundColor3 = Kit.C.panel })
	Kit.new("UIPadding", { PaddingLeft = UDim.new(0, 12), PaddingRight = UDim.new(0, 12), Parent = chrome })
	Kit.list(chrome, true, 8)
	Kit.text(chrome, "🎬 HIGHLIGHTS", { Size = UDim2.new(1, -400, 0, 40), Font = Kit.Display, TextXAlignment = Enum.TextXAlignment.Left }, 34)
	local caption = Kit.text(ov, "", { Size = UDim2.new(1, -24, 0, 44), AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 1, -12), Font = Kit.Display, RichText = true }, 40)

	local run = 0
	local clean = false
	local function place()
		chrome.Visible = not clean
		caption.Visible = not clean
		host.Position = clean and UDim2.fromScale(0.5, 0.5) or UDim2.new(0.5, 0, 0.5, 6)
		host.Size = clean and UDim2.new(1, -16, 1, -16) or UDim2.new(1, -24, 1, -64 - 68 - 12)
	end
	local function close()
		run = run + 1
		app.fx.stage = nil
		view:destroy()
		ov:Destroy()
	end
	local function play()
		run = run + 1
		local me = run
		task.spawn(function()
			view:setPosition(hist[1] and hist[1].fen or "", nil, false)
			caption.Text = ""
			task.wait(0.8)
			for _, m in ipairs(moves) do
				if run ~= me then
					return
				end
				local big = isMoment(m)
				if big then
					task.wait(LEAD_IN)
					if run ~= me then
						return
					end
				end
				local num = tostring(math.floor(m.ply / 2) + 1) .. ((m.ply % 2 == 0) and ". " or "... ")
				local g = Kit.Grades[m.label or ""]
				caption.Text = num .. tostring(m.san or "") .. (g and ('  <font color="#' .. g.color:ToHex() .. '">' .. g.glyph .. " " .. m.label .. "</font>") or "")
				view:setPosition(m.fen, Fx.squares(m.uci), big and SLOW_GLIDE or true)
				app.fx:move(view, m, big)
				if string.sub(m.san or "", -1) == "#" then
					app.fx:mate(view)
				end
				task.wait(big and HOLD or QUIET)
			end
			if run == me then
				caption.Text = "GG"
			end
		end)
	end

	Kit.button(chrome, "Hide UI", nil, function()
		clean = true
		place()
	end, { Size = UDim2.fromOffset(120, 48), LayoutOrder = 2 })
	Kit.button(chrome, "<< Again", "primary", play, { Size = UDim2.fromOffset(120, 48), LayoutOrder = 3 })
	Kit.button(chrome, "X", "ghost", close, { Size = UDim2.fromOffset(52, 48), LayoutOrder = 4 })
	-- Faint corner button brings the UI back after "Hide UI".
	local show = Kit.button(ov, "👁", nil, function()
		clean = false
		place()
	end, { Size = UDim2.fromOffset(44, 44), AnchorPoint = Vector2.new(1, 1), Position = UDim2.new(1, -6, 1, -6), BackgroundTransparency = 0.85, TextTransparency = 0.6, ZIndex = 3 })
	show.Name = "ShowUI"

	app.fx.stage = ov
	place()
	play()
end

return Replay
