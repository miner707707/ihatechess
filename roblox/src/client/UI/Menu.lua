-- Home / Play menu and its pages: AI, puzzles, friends, spectate, leaderboard, profile, shop,
-- settings; plus the queue screen and incoming-challenge prompt.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local SocialService = game:GetService("SocialService")

local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"))
local Kit = require(script.Parent.Kit)

local Menu = {}
Menu.__index = Menu

local TC_ORDER = { "bullet", "blitz", "rapid" }
local KIND_NAMES = { board = "Boards", pieces = "Pieces", mateFx = "Checkmate Effects", frame = "Avatar Frames", sounds = "Sound Packs" }
local KIND_ORDER = { "board", "pieces", "mateFx", "frame", "sounds" }
local KIND_ICON = { pieces = "N", mateFx = "🎉", frame = "🖼️", sounds = "🔊" }
local SETTING_ROWS = {
	{ "banners", "Event banners + particles" },
	{ "emoji", "Emoji over pieces" },
	{ "shake", "Screen shake" },
	{ "zoom", "Board zoom on big moments" },
	{ "sounds", "Sounds" },
	{ "competitive", "Competitive mode (no effects in ranked)" },
}

local function tcLabel(id)
	local tc = Config.TimeControls[id]
	if not tc then
		return tostring(id or "")
	end
	return tc.name .. " " .. tostring(math.floor(tc.base / 60)) .. "+" .. tostring(tc.inc)
end
Menu.tcLabel = tcLabel

local function column(parent, maxW)
	local s = Kit.scroll(parent, { Size = UDim2.fromScale(1, 1) })
	local inner = Kit.new("Frame", { BackgroundTransparency = 1, Size = UDim2.new(1, 0, 0, 0), AutomaticSize = Enum.AutomaticSize.Y, Parent = s })
	Kit.new("UIPadding", { PaddingTop = UDim.new(0, 16), PaddingBottom = UDim.new(0, 24), PaddingLeft = UDim.new(0, 16), PaddingRight = UDim.new(0, 16), Parent = s })
	Kit.list(s, false, 0, Enum.HorizontalAlignment.Center)
	Kit.new("UISizeConstraint", { MaxSize = Vector2.new(maxW or 620, math.huge), Parent = inner })
	Kit.list(inner, false, 12, Enum.HorizontalAlignment.Center)
	return inner, s
end

local function card(parent, order, h)
	local c = Kit.frame(parent, { Size = UDim2.new(1, 0, 0, h or 0), AutomaticSize = h and Enum.AutomaticSize.None or Enum.AutomaticSize.Y, LayoutOrder = order or 0 })
	Kit.corner(c, 14)
	Kit.stroke(c, Kit.C.accent, 1, 0.55)
	Kit.pad(c, 14)
	return c
end

local function heading(parent, text, order)
	return Kit.text(parent, text, { Size = UDim2.new(1, 0, 0, 30), Font = Kit.Display, TextXAlignment = Enum.TextXAlignment.Left, LayoutOrder = order or 0 }, 30)
end

-- Segmented pill row. items = { {id, label} }; returns a refresh function.
local function segmented(parent, items, get, set, order)
	local row = Kit.new("Frame", { BackgroundTransparency = 1, Size = UDim2.new(1, 0, 0, 48), LayoutOrder = order or 0, Parent = parent })
	Kit.list(row, true, 8)
	local btns = {}
	local function paint()
		for id, b in pairs(btns) do
			local on = get() == id
			b.BackgroundColor3 = on and Kit.C.ink or Kit.C.panel2
			b.TextColor3 = on and Kit.C.inkDark or Kit.C.ink
		end
	end
	for i, it in ipairs(items) do
		btns[it[1]] = Kit.button(row, it[2], nil, function()
			set(it[1])
			paint()
		end, { Size = UDim2.new(1 / #items, -8, 1, 0), LayoutOrder = i })
	end
	paint()
	return paint
end

function Menu.new(app)
	local self = setmetatable({ app = app, mode = "casual", tc = Config.DefaultTimeControl, page = nil }, Menu)
	self.frame = Kit.new("Frame", { Name = "Menu", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), Parent = app.stage })
	self.home = Kit.new("Frame", { BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), Parent = self.frame })
	self.pageHost = Kit.frame(self.frame, { Size = UDim2.fromScale(1, 1), BackgroundColor3 = Kit.C.bg, Visible = false, ZIndex = 2 })
	self:buildHome()
	return self
end

function Menu:buildHome()
	local app = self.app
	local col = column(self.home, 620)

	-- Brand header: big logo text + a rotating tagline.
	local brand = Kit.new("Frame", { BackgroundTransparency = 1, Size = UDim2.new(1, 0, 0, 104), LayoutOrder = 0, Parent = col })
	Kit.text(brand, "IHATECHESS", { Size = UDim2.new(1, 0, 0, 70), Font = Kit.Display, TextColor3 = Kit.C.red }, 68)
	local tag = Kit.text(brand, "", { Size = UDim2.new(1, 0, 0, 26), Position = UDim2.fromOffset(0, 72), TextColor3 = Kit.C.muted }, 18)
	local lines = {
		"Chess. But emotionally damaging.", "Your opponent isn't ready. Neither are you.",
		"Make moves. Make mistakes. Make enemies.", "One bad move away from uninstalling.", "Welcome to your villain arc.",
	}
	task.spawn(function()
		local i = math.random(#lines)
		while tag.Parent do
			tag.Text = lines[i]
			i = i % #lines + 1
			task.wait(6)
		end
	end)

	local play = card(col, 1)
	Kit.list(play, false, 10)
	heading(play, "PLAY", 1)
	self.paintMode = segmented(play, { { "casual", "Casual" }, { "ranked", "Ranked 🏆" } }, function()
		return self.mode
	end, function(v)
		self.mode = v
	end, 2)
	local tcs = {}
	for _, id in ipairs(TC_ORDER) do
		table.insert(tcs, { id, tcLabel(id) })
	end
	self.paintTc = segmented(play, tcs, function()
		return self.tc
	end, function(v)
		self.tc = v
	end, 3)
	local big = Kit.button(play, "PLAY", "danger", function()
		app.send("queue", { mode = self.mode, tc = self.tc })
		self:queue({ searching = true, mode = self.mode, tc = self.tc })
	end, { Size = UDim2.new(1, 0, 0, 76), Font = Kit.Display, LayoutOrder = 4 })
	big:FindFirstChildOfClass("UITextSizeConstraint").MaxTextSize = 48
	big.BackgroundColor3 = Color3.new(1, 1, 1) -- the gradient carries the colour
	Kit.new("UIGradient", { Rotation = 90, Color = ColorSequence.new(Kit.hex("#C4262A"), Kit.C.red), Parent = big })

	local grid = Kit.new("Frame", { BackgroundTransparency = 1, Size = UDim2.new(1, 0, 0, 0), AutomaticSize = Enum.AutomaticSize.Y, LayoutOrder = 2, Parent = col })
	Kit.new("UIGridLayout", { CellSize = UDim2.new(0.5, -6, 0, 72), CellPadding = UDim2.fromOffset(12, 12), SortOrder = Enum.SortOrder.LayoutOrder, Parent = grid })
	local tiles = {
		{ "🤖  Play vs AI", function() self:open("ai") end },
		{ "🧩  Daily Puzzle", function() self:startPuzzle("daily") end },
		{ "⚡  Puzzle Rush", function() self:startPuzzle("rush") end },
		{ "⚔️  Challenge a Friend", function() self:open("friends") end },
		{ "📨  Invite Friends", function() self:invite() end },
		{ "👀  Spectate", function() self:open("spectate") end },
		{ "🏆  Leaderboard", function() self:open("leaderboard") end },
		{ "👤  Profile", function() self:open("profile") end },
		{ "🛒  Shop", function() self:open("shop") end },
		{ "⚙️  Settings", function() self:open("settings") end },
	}
	for i, t in ipairs(tiles) do
		local b = Kit.button(grid, t[1], "ghost", t[2], { LayoutOrder = i })
		b.BackgroundColor3 = Kit.C.panel
	end
	Kit.text(col, "Fair play: Roblox matches only. Don't use this or any engine in games elsewhere.", { Size = UDim2.new(1, 0, 0, 32), TextColor3 = Kit.C.muted, LayoutOrder = 3 }, 14)
end

function Menu:startPuzzle(kind)
	self.app.puzzle.kind = kind
	self.app.send("puzzleStart", { kind = kind })
end

function Menu:invite()
	local app = self.app
	task.spawn(function()
		local ok, can = pcall(function()
			return SocialService:CanSendGameInviteAsync(app.player)
		end)
		if ok and can then
			pcall(function()
				SocialService:PromptGameInvite(app.player)
			end)
		else
			app.toast("Invites aren't available right now")
		end
	end)
end

-- Pages -------------------------------------------------------------------------------------
-- name: "ai" | "puzzle" | "friends" | "spectate" | "leaderboard" | "profile" | "shop" | "settings" | "ranked"
function Menu:open(name)
	if name == "ranked" then
		self:close()
		self.mode = "ranked"
		self.paintMode()
		return
	end
	local builder = self["page_" .. tostring(name)]
	if not builder then
		return
	end
	self.page = name
	Kit.clear(self.pageHost)
	self.pageHost.Visible = true
	local head = Kit.frame(self.pageHost, { Size = UDim2.new(1, 0, 0, 64), BackgroundColor3 = Kit.C.panel })
	Kit.new("UIPadding", { PaddingLeft = UDim.new(0, 12), PaddingRight = UDim.new(0, 12), Parent = head })
	Kit.list(head, true, 12)
	Kit.button(head, "<  Back", "ghost", function()
		self:close()
	end, { Size = UDim2.fromOffset(120, 48) })
	self.pageTitle = Kit.text(head, "", { Size = UDim2.new(1, -140, 0, 40), Font = Kit.Display, TextXAlignment = Enum.TextXAlignment.Left }, 36)
	local body = Kit.new("Frame", { BackgroundTransparency = 1, Position = UDim2.fromOffset(0, 64), Size = UDim2.new(1, 0, 1, -64), Parent = self.pageHost })
	local col = column(body, 620)
	builder(self, col)
end

function Menu:close()
	self.page = nil
	self.pageHost.Visible = false
	Kit.clear(self.pageHost)
end

function Menu:refresh()
	if self.page == "profile" or self.page == "shop" or self.page == "settings" then
		self:open(self.page)
	end
end

local function row(parent, order, h)
	local r = Kit.frame(parent, { Size = UDim2.new(1, 0, 0, h or 60), LayoutOrder = order or 0 })
	Kit.corner(r, 12)
	Kit.new("UIPadding", { PaddingLeft = UDim.new(0, 14), PaddingRight = UDim.new(0, 10), Parent = r })
	return r
end

local function rowText(r, text, color, w)
	return Kit.text(r, text, { Size = UDim2.new(w or 0.62, 0, 1, -12), Position = UDim2.fromOffset(0, 6), Font = Kit.Bold, TextColor3 = color or Kit.C.ink, TextXAlignment = Enum.TextXAlignment.Left, RichText = true }, 20)
end

local function rowButton(r, label, style, fn, w)
	return Kit.button(r, label, style, fn, { Size = UDim2.new(0, w or 130, 0, 46), AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.fromScale(1, 0.5) })
end

local function loading(parent)
	return Kit.text(parent, "Loading…", { Size = UDim2.new(1, 0, 0, 40), TextColor3 = Kit.C.muted, LayoutOrder = 999 }, 20)
end

function Menu:page_ai(col)
	self.pageTitle.Text = "PLAY VS AI"
	Kit.text(col, "Time control: " .. tcLabel(self.tc), { Size = UDim2.new(1, 0, 0, 28), TextColor3 = Kit.C.muted }, 18)
	for i, lv in ipairs(Config.Engine.levels) do
		local r = row(col, i, 72)
		rowText(r, lv.avatar .. " " .. lv.name .. '\n<font color="#8E8C88" size="14">Level ' .. i .. " · " .. lv.bio .. "</font>")
		rowButton(r, "Play", "primary", function()
			self.app.send("playAI", { level = i, tc = self.tc })
			self:close()
		end)
	end
end

function Menu:page_puzzle(col)
	self.pageTitle.Text = "PUZZLES"
	Kit.button(col, "🧩  Daily Puzzle", "primary", function()
		self:startPuzzle("daily")
	end, { Size = UDim2.new(1, 0, 0, 64), LayoutOrder = 1 })
	Kit.button(col, "⚡  Puzzle Rush", "danger", function()
		self:startPuzzle("rush")
	end, { Size = UDim2.new(1, 0, 0, 64), LayoutOrder = 2 })
end

function Menu:page_friends(col)
	self.pageTitle.Text = "CHALLENGE"
	Kit.text(col, "Players in this server · " .. tcLabel(self.tc), { Size = UDim2.new(1, 0, 0, 28), TextColor3 = Kit.C.muted }, 18)
	local any = false
	for i, p in ipairs(Players:GetPlayers()) do
		if p ~= self.app.player then
			any = true
			local r = row(col, i)
			rowText(r, p.DisplayName .. ' <font color="#A89A85" size="14">@' .. p.Name .. "</font>")
			rowButton(r, "Challenge", "primary", function()
				self.app.send("challenge", { userId = p.UserId, tc = self.tc })
				self.app.toast("Challenge sent to " .. p.DisplayName)
			end, 150)
		end
	end
	if not any then
		Kit.text(col, "Nobody else here yet. Invite a friend!", { Size = UDim2.new(1, 0, 0, 40), TextColor3 = Kit.C.muted, LayoutOrder = 50 }, 20)
		Kit.button(col, "📨  Invite Friends", "primary", function()
			self:invite()
		end, { LayoutOrder = 51 })
	end
end

function Menu:page_spectate(col)
	self.pageTitle.Text = "LIVE GAMES"
	local wait = loading(col)
	task.spawn(function()
		local list = self.app.query("matches")
		if self.page ~= "spectate" or not wait.Parent then
			return
		end
		wait:Destroy()
		if type(list) ~= "table" or #list == 0 then
			Kit.text(col, "No live games right now.", { Size = UDim2.new(1, 0, 0, 40), TextColor3 = Kit.C.muted }, 20)
			return
		end
		for i, m in ipairs(list) do
			local w, b = Kit.who(m.white), Kit.who(m.black)
			local r = row(col, i, 68)
			rowText(r, w.name .. " (" .. tostring(w.rating or "?") .. ")  vs  " .. b.name .. " (" .. tostring(b.rating or "?") .. ")" .. '\n<font color="#A89A85" size="14">' .. tcLabel(m.tc) .. (m.ranked and " · Ranked" or "") .. "</font>")
			rowButton(r, "Watch", "primary", function()
				self.app.send("spectate", { id = m.id })
				self:close()
			end, 110)
		end
	end)
end

function Menu:page_leaderboard(col)
	self.pageTitle.Text = "LEADERBOARD"
	local wait = loading(col)
	task.spawn(function()
		local list = self.app.query("leaderboard")
		if self.page ~= "leaderboard" or not wait.Parent then
			return
		end
		wait:Destroy()
		for i, e in ipairs(type(list) == "table" and list or {}) do
			local rank = Kit.rank(e.rating)
			local r = row(col, i, 56)
			if i <= 3 then
				Kit.stroke(r, Kit.C.gold, 1.5, 0.3)
			end
			rowText(r, "#" .. i .. "  " .. tostring(e.name or "?"), nil, 0.6)
			Kit.text(r, '<font color="' .. rank.color .. '">' .. rank.name .. "</font>  " .. tostring(e.rating or ""), {
				Size = UDim2.new(0.38, 0, 1, -16), AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.fromScale(1, 0.5), Font = Kit.Bold, RichText = true, TextXAlignment = Enum.TextXAlignment.Right,
			}, 18)
		end
	end)
end

function Menu:page_profile(col)
	local app = self.app
	local p = app.profile
	local rank = Kit.rank(p.rating)
	self.pageTitle.Text = "PROFILE"
	local top = card(col, 1, 110)
	Kit.text(top, p.name, { Size = UDim2.new(1, 0, 0, 34), Font = Kit.Display, TextXAlignment = Enum.TextXAlignment.Left }, 34)
	Kit.text(top, '<font color="' .. rank.color .. '">' .. rank.name .. "</font> · " .. tostring(p.rating) .. (p.level and (" · Level " .. tostring(p.level)) or ""), { Size = UDim2.new(1, 0, 0, 24), Position = UDim2.fromOffset(0, 38), Font = Kit.Bold, RichText = true, TextXAlignment = Enum.TextXAlignment.Left }, 20)
	Kit.text(top, Kit.titleName(p.title), { Size = UDim2.new(1, 0, 0, 20), Position = UDim2.fromOffset(0, 64), TextColor3 = Kit.C.muted, TextXAlignment = Enum.TextXAlignment.Left }, 18)

	heading(col, "STATS", 2)
	local stats = Kit.new("Frame", { BackgroundTransparency = 1, Size = UDim2.new(1, 0, 0, 0), AutomaticSize = Enum.AutomaticSize.Y, LayoutOrder = 3, Parent = col })
	Kit.new("UIGridLayout", { CellSize = UDim2.new(1 / 3, -8, 0, 64), CellPadding = UDim2.fromOffset(8, 8), SortOrder = Enum.SortOrder.Name, Parent = stats })
	for k, v in pairs(p.stats) do
		if type(v) == "number" then
			local s = Kit.frame(stats, { Name = k })
			Kit.corner(s, 10)
			Kit.text(s, tostring(v), { Size = UDim2.new(1, 0, 0.6, 0), Font = Kit.Display }, 28)
			Kit.text(s, k, { Size = UDim2.new(1, 0, 0.35, 0), Position = UDim2.fromScale(0, 0.62), TextColor3 = Kit.C.muted }, 14)
		end
	end

	heading(col, "TITLES", 4)
	for i, t in ipairs(Config.Titles) do
		local r = row(col, 100 + i, 56)
		local has = p.titles[t.id]
		rowText(r, t.name, has and Kit.C.ink or Kit.C.muted)
		if p.title == t.id then
			rowButton(r, "Equipped", "good", nil)
		elseif has then
			rowButton(r, "Equip", "primary", function()
				app.send("equip", { itemId = t.id })
			end)
		else
			rowButton(r, "🔒 " .. tostring(t.rule.atLeast) .. " " .. t.rule.stat, "ghost", nil, 170)
		end
	end

	heading(col, "RECENT MATCHES", 200)
	if #p.history == 0 then
		Kit.text(col, "No games yet.", { Size = UDim2.new(1, 0, 0, 32), TextColor3 = Kit.C.muted, LayoutOrder = 201 }, 18)
	end
	for i, h in ipairs(p.history) do
		local r = row(col, 300 + i, 52)
		local res = tostring(h.result or "")
		local color = Kit.C.muted
		if res == "win" then
			color = Kit.C.good
		elseif res == "loss" then
			color = Kit.hex("#E2675C")
		end
		rowText(r, string.upper(res) .. "  vs " .. tostring(Kit.who(h.opponent).name), color, 0.7)
		local d = tonumber(h.delta or h.ratingDelta)
		if d then
			Kit.text(r, (d >= 0 and "+" or "") .. tostring(d), { Size = UDim2.new(0.25, 0, 1, -14), AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.fromScale(1, 0.5), Font = Kit.Bold, TextColor3 = color, TextXAlignment = Enum.TextXAlignment.Right }, 18)
		end
	end
end

local function preview(parent, item)
	local box = Kit.frame(parent, { Size = UDim2.fromOffset(52, 52), Position = UDim2.new(0, -4, 0.5, -26), BackgroundColor3 = Kit.C.panel2 })
	Kit.corner(box, 8)
	local b = Config.Boards[item.id]
	if b then
		box.ClipsDescendants = true
		for i = 0, 3 do
			local light = (i == 0 or i == 3)
			Kit.frame(box, { Size = UDim2.fromScale(0.5, 0.5), Position = UDim2.fromScale((i % 2) * 0.5, math.floor(i / 2) * 0.5), BackgroundColor3 = Kit.hex(light and b.light or b.dark) })
		end
	else
		local icon = KIND_ICON[item.kind] or "*"
		if item.id == "mate_fire" then
			icon = "🔥"
		end
		Kit.text(box, icon, { Size = UDim2.fromScale(1, 1) }, 30)
	end
end

function Menu:page_shop(col)
	local app = self.app
	local p = app.profile
	self.pageTitle.Text = "SHOP · 🪙 " .. tostring(p.coins)
	local order = 0
	for _, kind in ipairs(KIND_ORDER) do
		order = order + 1
		heading(col, string.upper(KIND_NAMES[kind]), order)
		for _, item in ipairs(Config.Cosmetics) do
			if item.kind == kind then
				order = order + 1
				local r = row(col, order, 72)
				r.UIPadding.PaddingLeft = UDim.new(0, 70)
				preview(r, item)
				local price = item.price == 0 and "Free" or ("🪙 " .. tostring(item.price))
				rowText(r, item.name .. '\n<font color="#A89A85" size="14">' .. price .. "</font>", nil, 0.55)
				if p.equipped[kind] == item.id then
					rowButton(r, "Equipped", "good", nil)
				elseif p.owned[item.id] then
					rowButton(r, "Equip", "primary", function()
						app.send("equip", { itemId = item.id })
					end)
				else
					local afford = (p.coins or 0) >= item.price
					rowButton(r, "Buy " .. price, afford and "danger" or "ghost", function()
						if not afford then
							app.toast("Not enough coins. Win games and solve puzzles to earn more!")
							return
						end
						app.modal("BUY " .. string.upper(item.name) .. "?", price .. " · cosmetic only", {
							{ "Cancel", "ghost" },
							{ "Buy", "danger", function()
								app.send("buy", { itemId = item.id })
							end },
						})
					end, 150)
				end
			end
		end
	end
end

function Menu:page_settings(col)
	local app = self.app
	self.pageTitle.Text = "SETTINGS"
	for i, s in ipairs(SETTING_ROWS) do
		local key = s[1]
		local r = row(col, i, 64)
		rowText(r, s[2], nil, 0.7)
		local on = app.settings()[key] and true or false
		local sw = Kit.new("TextButton", { Text = "", AutoButtonColor = false, Size = UDim2.fromOffset(72, 40), AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.fromScale(1, 0.5), BackgroundColor3 = on and Kit.C.good or Kit.C.panel2, Parent = r })
		Kit.corner(sw, 20)
		Kit.stroke(sw, Kit.C.accent, 1, 0.4)
		local knob = Kit.frame(sw, { Size = UDim2.fromOffset(32, 32), AnchorPoint = Vector2.new(0, 0.5), Position = on and UDim2.new(1, -36, 0.5, 0) or UDim2.new(0, 4, 0.5, 0), BackgroundColor3 = Kit.C.white })
		Kit.corner(knob, 16)
		sw.Activated:Connect(function()
			local st = app.settings()
			st[key] = not st[key]
			local v = st[key]
			Kit.tween(sw, 0.15, { BackgroundColor3 = v and Kit.C.good or Kit.C.panel2 })
			Kit.tween(knob, 0.15, { Position = v and UDim2.new(1, -36, 0.5, 0) or UDim2.new(0, 4, 0.5, 0) })
			app.send("settings", st)
		end)
	end
end

-- Queue screen ------------------------------------------------------------------------------
-- p: { searching = bool, mode =, tc = }  (or { state = "searching" | "idle" })
function Menu:queue(p)
	local app = self.app
	local searching = p.searching
	if searching == nil then
		searching = p.state == nil or p.state == "searching"
	end
	if not searching then
		if self.q then
			self.q:Destroy()
			self.q = nil
		end
		return
	end
	if self.q then
		return
	end
	local q = Kit.frame(app.modals, { Size = UDim2.fromScale(1, 1), BackgroundColor3 = Kit.C.bg, BackgroundTransparency = 0.05, Active = true })
	self.q = q
	local ring = Kit.frame(q, { Size = UDim2.fromOffset(150, 150), AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.38), BackgroundTransparency = 1 })
	Kit.corner(ring, 75)
	local st = Kit.stroke(ring, Kit.C.red, 8)
	local grad = Kit.new("UIGradient", { Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0), NumberSequenceKeypoint.new(0.5, 0.2), NumberSequenceKeypoint.new(1, 1) }), Parent = st })
	Kit.text(ring, "K", { Size = UDim2.fromScale(0.6, 0.6), AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Font = Enum.Font.SourceSans }, 80)
	local title = Kit.text(q, "SEARCHING", { Size = UDim2.new(0.9, 0, 0, 56), AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0.38, 96), Font = Kit.Display }, 52)
	local mode = p.mode or self.mode
	local sub = Kit.text(q, (mode == "ranked" and "Ranked" or "Casual") .. " · " .. tcLabel(p.tc or self.tc), { Size = UDim2.new(0.9, 0, 0, 28), AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0.38, 156), TextColor3 = Kit.C.muted }, 22)
	Kit.button(q, "Cancel", "ghost", function()
		app.send("cancelQueue")
		self:queue({ searching = false })
	end, { Size = UDim2.fromOffset(200, 52), AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0.38, 200) })
	local t0 = os.clock()
	task.spawn(function()
		while q.Parent do
			local e = os.clock() - t0
			grad.Rotation = (e * 240) % 360
			title.Text = "SEARCHING" .. string.rep(".", math.floor(e * 2) % 4)
			sub.Text = (mode == "ranked" and "Ranked" or "Casual") .. " · " .. tcLabel(p.tc or self.tc) .. " · " .. tostring(math.floor(e)) .. "s"
			task.wait(0.03)
		end
	end)
end

-- Incoming challenge: p = { from = {userId,name} | userId, tc = }
function Menu:challenge(p)
	local app = self.app
	local fromId = type(p.from) == "table" and p.from.userId or p.from
	local name = type(p.from) == "table" and p.from.name or nil
	local plr = fromId and Players:GetPlayerByUserId(fromId)
	name = name or (plr and plr.DisplayName) or "Someone"
	local answered = false
	local function answer(yes)
		answered = true
		app.send("answerChallenge", { fromId = fromId, yes = yes })
	end
	local dim, _, close = app.modal("⚔️ CHALLENGE!", name .. " wants to play " .. tcLabel(p.tc), {
		{ "Decline", "ghost", function()
			answer(false)
		end },
		{ "Accept", "good", function()
			answer(true)
		end },
	})
	task.delay(Config.Match.rematchWindowSeconds, function()
		if not answered and dim.Parent then
			close()
		end
	end)
end

return Menu
