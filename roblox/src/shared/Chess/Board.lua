-- Chess rules: mailbox 0..63 (a1 = 0, h1 = 7, a8 = 56), pieces are strings "wP".."bK".
-- Public API per docs/CONTRACT.md. pos:make/unmake are the fast path used by Search
-- (no repetition bookkeeping); pos:play/undo wrap them for real games.
local Board = {}
local Pos = {}
Pos.__index = Pos

local FILES = "abcdefgh"
local OPP = { w = "b", b = "w" }
local COLOR, TYPE = {}, {}
local PIECE = { w = {}, b = {} } -- PIECE.w.N == "wN"
for _, c in ipairs({ "w", "b" }) do
	for _, t in ipairs({ "P", "N", "B", "R", "Q", "K" }) do
		local p = c .. t
		COLOR[p], TYPE[p], PIECE[c][t] = c, t, p
	end
end
local PROMO = { w = { q = "wQ", r = "wR", b = "wB", n = "wN" }, b = { q = "bQ", r = "bR", b = "bB", n = "bN" } }
local PROMOS = { "q", "r", "b", "n" }

-- Precomputed geometry (read-only after load).
local FILE, RANK = {}, {}
for sq = 0, 63 do
	FILE[sq] = sq % 8
	RANK[sq] = math.floor(sq / 8)
end
local function onBoard(f, r)
	return f >= 0 and f <= 7 and r >= 0 and r <= 7
end
local function jumps(deltas)
	local out = {}
	for sq = 0, 63 do
		local list = {}
		for _, d in ipairs(deltas) do
			local f, r = FILE[sq] + d[1], RANK[sq] + d[2]
			if onBoard(f, r) then
				list[#list + 1] = r * 8 + f
			end
		end
		out[sq] = list
	end
	return out
end
local KNIGHT = jumps({ { 1, 2 }, { 2, 1 }, { 2, -1 }, { 1, -2 }, { -1, -2 }, { -2, -1 }, { -2, 1 }, { -1, 2 } })
local KING = jumps({ { 1, 0 }, { 1, 1 }, { 0, 1 }, { -1, 1 }, { -1, 0 }, { -1, -1 }, { 0, -1 }, { 1, -1 } })
-- RAYS[sq][d]: squares outward from sq. d 1..4 diagonal, 5..8 orthogonal.
local DIRS = { { 1, 1 }, { -1, 1 }, { 1, -1 }, { -1, -1 }, { 1, 0 }, { -1, 0 }, { 0, 1 }, { 0, -1 } }
local RAYS = {}
for sq = 0, 63 do
	RAYS[sq] = {}
	for d, v in ipairs(DIRS) do
		local list, f, r = {}, FILE[sq] + v[1], RANK[sq] + v[2]
		while onBoard(f, r) do
			list[#list + 1] = r * 8 + f
			f, r = f + v[1], r + v[2]
		end
		RAYS[sq][d] = list
	end
end
-- PAWN_FROM[c][sq]: squares where a pawn of colour c would attack sq.
local PAWN_FROM = { w = jumps({ { -1, -1 }, { 1, -1 } }), b = jumps({ { -1, 1 }, { 1, 1 } }) }

-- Castling rights as a bitmask: K=1 Q=2 k=4 q=8 (arithmetic only, Lua 5.1 has no bit ops).
local CASTLE_BITS = { K = 1, Q = 2, k = 4, q = 8 }
local CLEAR = { [4] = { 1, 2 }, [7] = { 1 }, [0] = { 2 }, [60] = { 4, 8 }, [63] = { 4 }, [56] = { 8 } }
local function hasBit(x, bit)
	return x % (bit * 2) >= bit
end
-- Rook hop for castling, by colour and side: { from, to }.
local CASTLE_ROOK = { w = { K = { 7, 5 }, Q = { 0, 3 } }, b = { K = { 63, 61 }, Q = { 56, 59 } } }

function Board.sq(s)
	if type(s) ~= "string" or not s:match("^[a-h][1-8]$") then
		return nil
	end
	return (s:byte(1) - 97) + (s:byte(2) - 49) * 8
end

function Board.name(sq)
	local f = FILE[sq]
	return FILES:sub(f + 1, f + 1) .. tostring(RANK[sq] + 1)
end

function Board.new(fen)
	fen = fen or "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
	local parts = {}
	for w in fen:gmatch("%S+") do
		parts[#parts + 1] = w
	end
	local self = setmetatable({ b = {}, kings = {}, n = 0, hMove = {}, hCastle = {}, hEp = {}, hHalf = {}, hKey = {} }, Pos)
	local b = self.b
	for sq = 0, 63 do
		b[sq] = false
	end
	local r, f = 7, 0
	for ch in (parts[1] or ""):gmatch(".") do
		if ch == "/" then
			r, f = r - 1, 0
		elseif ch:match("%d") then
			f = f + tonumber(ch)
		else
			local up = ch:upper()
			local c = (ch == up) and "w" or "b"
			if not TYPE[c .. up] or r < 0 or f > 7 then
				error("bad FEN: " .. fen)
			end
			if up == "P" and (r == 0 or r == 7) then
				error("bad FEN, pawn on back rank: " .. fen)
			end
			b[r * 8 + f] = c .. up
			if up == "K" then
				if self.kings[c] then
					error("bad FEN, two kings: " .. fen)
				end
				self.kings[c] = r * 8 + f
			end
			f = f + 1
		end
	end
	if r ~= 0 or not self.kings.w or not self.kings.b then
		error("bad FEN: " .. fen)
	end
	self.turn = parts[2] == "b" and "b" or "w"
	local cr = 0
	for ch in (parts[3] or "-"):gmatch(".") do
		if CASTLE_BITS[ch] and not hasBit(cr, CASTLE_BITS[ch]) then
			cr = cr + CASTLE_BITS[ch]
		end
	end
	self.castling = cr
	-- Keep the en passant square only if the pawn that just double-stepped is really there.
	local ep = Board.sq(parts[4])
	if ep then
		local behind = self.turn == "w" and ep - 8 or ep + 8
		if RANK[ep] ~= (self.turn == "w" and 5 or 2) or b[behind] ~= PIECE[OPP[self.turn]].P or b[ep] then
			ep = nil
		end
	end
	self.ep = ep
	self.halfmove = tonumber(parts[5] or "") or 0
	self.fullmove = tonumber(parts[6] or "") or 1
	self.hKey[0] = self:_key()
	return self
end

function Pos:at(sq)
	return self.b[sq] or nil
end

function Pos:attacked(sq, by)
	local b = self.b
	local list = PAWN_FROM[by][sq]
	local p = PIECE[by].P
	for i = 1, #list do
		if b[list[i]] == p then
			return true
		end
	end
	list, p = KNIGHT[sq], PIECE[by].N
	for i = 1, #list do
		if b[list[i]] == p then
			return true
		end
	end
	list, p = KING[sq], PIECE[by].K
	for i = 1, #list do
		if b[list[i]] == p then
			return true
		end
	end
	local q, bishop, rook = PIECE[by].Q, PIECE[by].B, PIECE[by].R
	local rays = RAYS[sq]
	for d = 1, 8 do
		local slider = d <= 4 and bishop or rook
		local ray = rays[d]
		for i = 1, #ray do
			local x = b[ray[i]]
			if x then
				if x == slider or x == q then
					return true
				end
				break
			end
		end
	end
	return false
end

-- Squares the piece on sq attacks (for fork detection).
function Pos:attacksFrom(sq)
	local b, p, out = self.b, self.b[sq], {}
	if not p then
		return out
	end
	local t = TYPE[p]
	local list
	if t == "P" then
		list = PAWN_FROM[OPP[COLOR[p]]][sq] -- a pawn attacks where an enemy pawn would attack it from
	elseif t == "N" then
		list = KNIGHT[sq]
	elseif t == "K" then
		list = KING[sq]
	end
	if list then
		for i = 1, #list do
			out[#out + 1] = list[i]
		end
		return out
	end
	for d = (t == "R") and 5 or 1, (t == "B") and 4 or 8 do
		local ray = RAYS[sq][d]
		for i = 1, #ray do
			out[#out + 1] = ray[i]
			if b[ray[i]] then
				break
			end
		end
	end
	return out
end

local function add(list, from, to, piece, captured, promo, castle, ep)
	list[#list + 1] = { from = from, to = to, piece = piece, captured = captured or nil, promo = promo, castle = castle, ep = ep or false }
end

local function addPawn(list, from, to, piece, captured, promoting)
	if promoting then
		for i = 1, 4 do
			add(list, from, to, piece, captured, PROMOS[i])
		end
	else
		add(list, from, to, piece, captured)
	end
end

-- Pseudo-legal moves for the side to move. capsOnly: captures and promotions (quiescence).
function Board._gen(pos, list, capsOnly)
	local b, c = pos.b, pos.turn
	local o = OPP[c]
	for sq = 0, 63 do
		local p = b[sq]
		if p and COLOR[p] == c then
			local t = TYPE[p]
			if t == "P" then
				local dir, startR, lastR = 8, 1, 7
				if c == "b" then
					dir, startR, lastR = -8, 6, 0
				end
				local one = sq + dir
				local promoting = RANK[one] == lastR
				if not b[one] and (promoting or not capsOnly) then
					addPawn(list, sq, one, p, nil, promoting)
					if RANK[sq] == startR and not b[one + dir] and not capsOnly then
						add(list, sq, one + dir, p)
					end
				end
				local f = FILE[sq]
				for df = -1, 1, 2 do
					if f + df >= 0 and f + df <= 7 then
						local to = one + df
						local x = b[to]
						if x and COLOR[x] == o then
							addPawn(list, sq, to, p, x, promoting)
						elseif to == pos.ep and not x then
							add(list, sq, to, p, PIECE[o].P, nil, nil, true)
						end
					end
				end
			elseif t == "N" or t == "K" then
				local targets = t == "N" and KNIGHT[sq] or KING[sq]
				for i = 1, #targets do
					local to = targets[i]
					local x = b[to]
					if not x then
						if not capsOnly then
							add(list, sq, to, p)
						end
					elseif COLOR[x] == o then
						add(list, sq, to, p, x)
					end
				end
				if t == "K" and not capsOnly and pos.castling > 0 then
					local home = c == "w" and 4 or 60
					local kb, qb = c == "w" and 1 or 4, c == "w" and 2 or 8
					if sq == home and not pos:attacked(home, o) then
						local rook = PIECE[c].R
						if hasBit(pos.castling, kb) and b[home + 3] == rook and not b[home + 1] and not b[home + 2]
							and not pos:attacked(home + 1, o) and not pos:attacked(home + 2, o) then
							add(list, home, home + 2, p, nil, nil, "K")
						end
						if hasBit(pos.castling, qb) and b[home - 4] == rook and not b[home - 1] and not b[home - 2]
							and not b[home - 3] and not pos:attacked(home - 1, o) and not pos:attacked(home - 2, o) then
							add(list, home, home - 2, p, nil, nil, "Q")
						end
					end
				end
			else
				local rays = RAYS[sq]
				for d = (t == "R") and 5 or 1, (t == "B") and 4 or 8 do
					local ray = rays[d]
					for i = 1, #ray do
						local to = ray[i]
						local x = b[to]
						if not x then
							if not capsOnly then
								add(list, sq, to, p)
							end
						else
							if COLOR[x] == o then
								add(list, sq, to, p, x)
							end
							break
						end
					end
				end
			end
		end
	end
	return list
end

function Pos:make(m)
	local n = self.n + 1
	self.n = n
	self.hMove[n], self.hCastle[n], self.hEp[n], self.hHalf[n] = m, self.castling, self.ep, self.halfmove
	local b, c, p = self.b, self.turn, m.piece
	local t = TYPE[p]
	b[m.from] = false
	if m.ep then
		b[c == "w" and m.to - 8 or m.to + 8] = false
	end
	b[m.to] = m.promo and PROMO[c][m.promo] or p
	if m.castle then
		local hop = CASTLE_ROOK[c][m.castle]
		b[hop[1]] = false
		b[hop[2]] = PIECE[c].R
	end
	if t == "K" then
		self.kings[c] = m.to
	end
	local cr = self.castling
	if cr > 0 then
		local a, z = CLEAR[m.from], CLEAR[m.to]
		if a then
			for i = 1, #a do
				if hasBit(cr, a[i]) then
					cr = cr - a[i]
				end
			end
		end
		if z then
			for i = 1, #z do
				if hasBit(cr, z[i]) then
					cr = cr - z[i]
				end
			end
		end
		self.castling = cr
	end
	if t == "P" and (m.to - m.from == 16 or m.from - m.to == 16) then
		self.ep = (m.from + m.to) / 2
	else
		self.ep = nil
	end
	if t == "P" or m.captured then
		self.halfmove = 0
	else
		self.halfmove = self.halfmove + 1
	end
	if c == "b" then
		self.fullmove = self.fullmove + 1
	end
	self.turn = OPP[c]
end

function Pos:unmake()
	local n = self.n
	local m = self.hMove[n]
	self.n = n - 1
	local c = OPP[self.turn]
	self.turn = c
	local b = self.b
	b[m.from] = m.piece
	if m.ep then
		b[m.to] = false
		b[c == "w" and m.to - 8 or m.to + 8] = m.captured
	else
		b[m.to] = m.captured or false
	end
	if m.castle then
		local hop = CASTLE_ROOK[c][m.castle]
		b[hop[2]] = false
		b[hop[1]] = PIECE[c].R
	end
	if TYPE[m.piece] == "K" then
		self.kings[c] = m.from
	end
	self.castling, self.ep, self.halfmove = self.hCastle[n], self.hEp[n], self.hHalf[n]
	if c == "b" then
		self.fullmove = self.fullmove - 1
	end
end

function Pos:legalMoves()
	local list, out = Board._gen(self, {}, false), {}
	local c = self.turn
	local o = OPP[c]
	for i = 1, #list do
		local m = list[i]
		self:make(m)
		if not self:attacked(self.kings[c], o) then
			out[#out + 1] = m
		end
		self:unmake()
	end
	return out
end

function Pos:inCheck()
	return self:attacked(self.kings[self.turn], OPP[self.turn])
end

function Pos:find(from, to, promo)
	local moves = self:legalMoves()
	for i = 1, #moves do
		local m = moves[i]
		if m.from == from and m.to == to and (m.promo == promo or m.promo == nil) then
			return m
		end
	end
	return nil
end

function Pos:_placement()
	local rows = {}
	for r = 7, 0, -1 do
		local row, empty = "", 0
		for f = 0, 7 do
			local p = self.b[r * 8 + f]
			if p then
				if empty > 0 then
					row = row .. empty
					empty = 0
				end
				row = row .. (COLOR[p] == "w" and TYPE[p] or TYPE[p]:lower())
			else
				empty = empty + 1
			end
		end
		if empty > 0 then
			row = row .. empty
		end
		rows[#rows + 1] = row
	end
	return table.concat(rows, "/")
end

function Pos:_castleString()
	local s = ""
	for _, ch in ipairs({ "K", "Q", "k", "q" }) do
		if hasBit(self.castling, CASTLE_BITS[ch]) then
			s = s .. ch
		end
	end
	return s == "" and "-" or s
end

function Pos:fen()
	return table.concat({
		self:_placement(),
		self.turn,
		self:_castleString(),
		self.ep and Board.name(self.ep) or "-",
		tostring(self.halfmove),
		tostring(self.fullmove),
	}, " ")
end

-- Repetition key: placement + turn + castling + en passant only if a legal capture uses it.
function Pos:_key()
	local ep = "-"
	if self.ep then
		local moves = self:legalMoves()
		for i = 1, #moves do
			if moves[i].ep then
				ep = Board.name(self.ep)
				break
			end
		end
	end
	return self:_placement() .. " " .. self.turn .. " " .. self:_castleString() .. " " .. ep
end

function Pos:play(m)
	self:make(m)
	self.hKey[self.n] = self:_key()
end

function Pos:undo()
	if self.n > 0 then
		self:unmake()
	end
end

-- Only positions since the last capture or pawn move can repeat; same side to move = every 2nd ply.
function Pos:_repetitions()
	local key, count = self.hKey[self.n] or self:_key(), 1
	for i = self.n - 2, math.max(0, self.n - self.halfmove), -2 do
		if self.hKey[i] == key then
			count = count + 1
		end
	end
	return count
end

function Pos:_insufficient()
	local minors, bishops, light, dark = 0, 0, 0, 0
	for sq = 0, 63 do
		local p = self.b[sq]
		if p then
			local t = TYPE[p]
			if t == "P" or t == "R" or t == "Q" then
				return false
			elseif t == "N" or t == "B" then
				minors = minors + 1
				if t == "B" then
					bishops = bishops + 1
					if (FILE[sq] + RANK[sq]) % 2 == 0 then
						dark = dark + 1
					else
						light = light + 1
					end
				end
			end
		end
	end
	if minors <= 1 then
		return true -- K v K, K+N v K, K+B v K
	end
	-- Only bishops, all on one square colour: nobody can ever mate.
	return bishops == minors and (light == 0 or dark == 0)
end

function Pos:status()
	if #self:legalMoves() == 0 then
		return self:inCheck() and "checkmate" or "stalemate"
	end
	if self:_insufficient() then
		return "insufficient"
	end
	if self.halfmove >= 100 then
		return "fifty"
	end
	if self:_repetitions() >= 3 then
		return "repetition"
	end
	return "ongoing"
end

function Pos:san(m)
	local s
	if m.castle then
		s = m.castle == "K" and "O-O" or "O-O-O"
	else
		local t = TYPE[m.piece]
		if t == "P" then
			s = ""
			if m.captured then
				local f = FILE[m.from]
				s = FILES:sub(f + 1, f + 1) .. "x"
			end
			s = s .. Board.name(m.to)
			if m.promo then
				s = s .. "=" .. m.promo:upper()
			end
		else
			local amb, sameFile, sameRank = false, false, false
			local moves = self:legalMoves()
			for i = 1, #moves do
				local o = moves[i]
				if o.piece == m.piece and o.to == m.to and o.from ~= m.from then
					amb = true
					if FILE[o.from] == FILE[m.from] then
						sameFile = true
					end
					if RANK[o.from] == RANK[m.from] then
						sameRank = true
					end
				end
			end
			local dis = ""
			if amb then
				local name = Board.name(m.from)
				if not sameFile then
					dis = name:sub(1, 1)
				elseif not sameRank then
					dis = name:sub(2, 2)
				else
					dis = name
				end
			end
			s = t .. dis .. (m.captured and "x" or "") .. Board.name(m.to)
		end
	end
	self:make(m)
	if self:inCheck() then
		s = s .. (#self:legalMoves() == 0 and "#" or "+")
	end
	self:unmake()
	return s
end

function Pos:uci(m)
	return Board.name(m.from) .. Board.name(m.to) .. (m.promo or "")
end

function Pos:clone()
	local c = setmetatable({}, Pos)
	for k, v in pairs(self) do
		c[k] = v
	end
	c.b, c.kings = {}, { w = self.kings.w, b = self.kings.b }
	for sq = 0, 63 do
		c.b[sq] = self.b[sq]
	end
	c.hMove, c.hCastle, c.hEp, c.hHalf, c.hKey = {}, {}, {}, {}, { [0] = self.hKey[0] }
	for i = 1, self.n do
		c.hMove[i], c.hCastle[i], c.hEp[i], c.hHalf[i], c.hKey[i] = self.hMove[i], self.hCastle[i], self.hEp[i], self.hHalf[i], self.hKey[i]
	end
	return c
end

Board.PIECE, Board.TYPE, Board.COLOR, Board.OPP = PIECE, TYPE, COLOR, OPP
return Board
