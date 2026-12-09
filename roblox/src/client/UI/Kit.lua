-- Small instance/style helpers shared by every screen. No state: everything here is pure.
local TweenService = game:GetService("TweenService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"))

local Kit = {}

function Kit.hex(s)
	return Color3.fromHex(s)
end

local function font(name, fallback)
	local ok, f = pcall(function()
		return Enum.Font[name]
	end)
	if ok and f then
		return f
	end
	return fallback
end

Kit.Display = font(Config.UI.fontDisplay, Enum.Font.LuckiestGuy)
Kit.Body = font(Config.UI.fontBody, Enum.Font.Gotham)
Kit.Bold = Enum.Font.GothamBold

Kit.C = {}
for k, v in pairs(Config.UI.colors) do
	Kit.C[k] = Kit.hex(v)
end
Kit.C.white = Color3.fromRGB(255, 248, 236)
Kit.C.inkDark = Kit.hex("#23110D")
Kit.C.gold = Kit.hex("#F7C631")
Kit.C.lastMove = Kit.hex("#F6F669")

-- Move-grade colours and glyphs, matching the web app (site/play/index.html).
Kit.Grades = {
	Brilliant = { color = Kit.hex("#1BA7A0"), glyph = "!!" },
	Great = { color = Kit.hex("#5B87B0"), glyph = "!" },
	Best = { color = Kit.hex("#5E9B45"), glyph = "*" },
	Excellent = { color = Kit.hex("#7DAF4E"), glyph = "+" },
	Good = { color = Kit.hex("#788F5C"), glyph = "+" },
	Book = { color = Kit.hex("#A8855F"), glyph = "📖" },
	Forced = { color = Kit.hex("#8EA98A"), glyph = ">" },
	Inaccuracy = { color = Kit.hex("#EDB83D"), glyph = "?!" },
	Mistake = { color = Kit.hex("#E8892B"), glyph = "?" },
	Blunder = { color = Kit.hex("#C9342F"), glyph = "??" },
}

-- new("Frame", {Size=...}, {children}) ; Parent goes last so properties apply before it shows.
function Kit.new(class, props, children)
	local inst = Instance.new(class)
	local parent = nil
	for k, v in pairs(props or {}) do
		if k == "Parent" then
			parent = v
		else
			inst[k] = v
		end
	end
	for _, c in ipairs(children or {}) do
		c.Parent = inst
	end
	inst.Parent = parent
	return inst
end

function Kit.corner(parent, px)
	return Kit.new("UICorner", { CornerRadius = UDim.new(0, px or 10), Parent = parent })
end

function Kit.stroke(parent, color, thickness, transparency)
	return Kit.new("UIStroke", {
		Color = color or Kit.C.accent,
		Thickness = thickness or 1,
		Transparency = transparency or 0,
		ApplyStrokeMode = Enum.ApplyStrokeMode.Border,
		Parent = parent,
	})
end

function Kit.pad(parent, px)
	local u = UDim.new(0, px)
	return Kit.new("UIPadding", { PaddingLeft = u, PaddingRight = u, PaddingTop = u, PaddingBottom = u, Parent = parent })
end

function Kit.list(parent, horizontal, gap, align)
	return Kit.new("UIListLayout", {
		FillDirection = horizontal and Enum.FillDirection.Horizontal or Enum.FillDirection.Vertical,
		Padding = UDim.new(0, gap or 8),
		SortOrder = Enum.SortOrder.LayoutOrder,
		HorizontalAlignment = align or Enum.HorizontalAlignment.Left,
		VerticalAlignment = horizontal and Enum.VerticalAlignment.Center or Enum.VerticalAlignment.Top,
		Parent = parent,
	})
end

function Kit.tween(obj, seconds, props, style, dir)
	local t = TweenService:Create(
		obj,
		TweenInfo.new(seconds, style or Enum.EasingStyle.Quad, dir or Enum.EasingDirection.Out),
		props
	)
	t:Play()
	return t
end

function Kit.frame(parent, props)
	props = props or {}
	props.Parent = parent
	if props.BackgroundColor3 == nil then
		props.BackgroundColor3 = Kit.C.panel
	end
	if props.BorderSizePixel == nil then
		props.BorderSizePixel = 0
	end
	return Kit.new("Frame", props)
end

-- Scaled text that never grows past maxSize (readability on big screens).
function Kit.text(parent, text, props, maxSize)
	props = props or {}
	props.Parent = parent
	props.Text = text
	props.BackgroundTransparency = 1
	if props.TextColor3 == nil then
		props.TextColor3 = Kit.C.ink
	end
	if props.Font == nil then
		props.Font = Kit.Body
	end
	props.TextScaled = true
	if props.TextWrapped == nil then
		props.TextWrapped = true
	end
	local l = Kit.new("TextLabel", props)
	Kit.new("UITextSizeConstraint", { MaxTextSize = maxSize or 22, MinTextSize = 8, Parent = l })
	return l
end

-- Styled button. style: "primary" | "ghost" | "danger" | "good". Height >= 44 px is the caller's job.
function Kit.button(parent, label, style, onClick, props)
	local bg = Kit.C.panel2
	local fg = Kit.C.ink
	if style == "primary" then
		bg = Kit.C.accent
	elseif style == "danger" then
		bg = Kit.C.red
		fg = Color3.new(1, 1, 1) -- white on #FF4545: readable PLAY button
	elseif style == "good" then
		bg = Kit.C.good
		fg = Kit.C.inkDark
	end
	props = props or {}
	props.Parent = parent
	props.Text = label
	props.AutoButtonColor = false
	props.BackgroundColor3 = bg
	props.BorderSizePixel = 0
	props.TextColor3 = fg
	if props.Font == nil then
		props.Font = Kit.Bold
	end
	props.TextScaled = true
	if props.Size == nil then
		props.Size = UDim2.new(1, 0, 0, 52)
	end
	local b = Kit.new("TextButton", props)
	Kit.corner(b, 10)
	Kit.new("UITextSizeConstraint", { MaxTextSize = 22, MinTextSize = 10, Parent = b })
	Kit.new("UIPadding", { PaddingLeft = UDim.new(0, 10), PaddingRight = UDim.new(0, 10), PaddingTop = UDim.new(0, 8), PaddingBottom = UDim.new(0, 8), Parent = b })
	if style == "ghost" then
		Kit.stroke(b, Kit.C.accent, 1.5)
	end
	local scale = Kit.new("UIScale", { Parent = b })
	b.MouseEnter:Connect(function()
		Kit.tween(scale, 0.1, { Scale = 1.03 })
	end)
	b.MouseLeave:Connect(function()
		Kit.tween(scale, 0.1, { Scale = 1 })
	end)
	b.MouseButton1Down:Connect(function()
		Kit.tween(scale, 0.06, { Scale = 0.96 })
	end)
	b.MouseButton1Up:Connect(function()
		Kit.tween(scale, 0.1, { Scale = 1 })
	end)
	if onClick then
		b.Activated:Connect(onClick)
	end
	return b
end

function Kit.scroll(parent, props)
	props = props or {}
	props.Parent = parent
	props.BackgroundTransparency = 1
	props.BorderSizePixel = 0
	props.ScrollBarThickness = 6
	props.ScrollBarImageColor3 = Kit.C.accent
	props.CanvasSize = UDim2.new()
	props.AutomaticCanvasSize = Enum.AutomaticSize.Y
	props.ScrollingDirection = Enum.ScrollingDirection.Y
	return Kit.new("ScrollingFrame", props)
end

-- Grade badge (coloured pill with the grade glyph). Returns nil for unknown labels.
function Kit.badge(parent, label, size)
	local g = Kit.Grades[label or ""]
	if not g then
		return nil
	end
	local b = Kit.frame(parent, { Size = UDim2.fromOffset(size or 22, size or 22), BackgroundColor3 = g.color })
	Kit.corner(b, 99)
	Kit.text(b, g.glyph, { Size = UDim2.fromScale(1, 1), Font = Kit.Bold, TextColor3 = Kit.C.white }, 14)
	return b
end

function Kit.rank(rating)
	local r = Config.Ranks[1]
	for _, e in ipairs(Config.Ranks) do
		if (rating or 0) >= e.min then
			r = e
		end
	end
	return r
end

function Kit.titleName(id)
	for _, t in ipairs(Config.Titles) do
		if t.id == id then
			return t.name
		end
	end
	return ""
end

function Kit.clock(seconds)
	seconds = math.max(0, seconds or 0)
	if seconds < 10 then
		return string.format("0:%04.1f", seconds)
	end
	local s = math.floor(seconds)
	return string.format("%d:%02d", math.floor(s / 60), s % 60)
end

-- Accept a player given as a table {name=, rating=, userId=, title=} or as a plain name string.
function Kit.who(p)
	if type(p) == "table" then
		return p
	end
	return { name = tostring(p or "?") }
end

function Kit.clear(frame)
	for _, c in ipairs(frame:GetChildren()) do
		if c:IsA("GuiObject") then
			c:Destroy()
		end
	end
end

return Kit
