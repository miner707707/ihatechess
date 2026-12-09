-- All tunables for iHateChess on Roblox. Code reads numbers from here, never literals.
local Config = {}

Config.Version = "0.1.0"

-- Time controls: base seconds, increment seconds.
Config.TimeControls = {
	bullet = { id = "bullet", name = "Bullet", base = 60, inc = 0 },
	blitz = { id = "blitz", name = "Blitz", base = 180, inc = 2 },
	rapid = { id = "rapid", name = "Rapid", base = 600, inc = 5 },
}
Config.DefaultTimeControl = "blitz"

-- Modes. ranked = rating changes and hidden live analysis.
Config.Modes = {
	ranked = { ranked = true, liveAnalysis = false },
	casual = { ranked = false, liveAnalysis = true },
	ai = { ranked = false, liveAnalysis = true },
	friend = { ranked = false, liveAnalysis = true },
}

Config.Engine = {
	mateScore = 100000,
	yieldEveryNodes = 2000,
	-- AI levels: search depth and node cap. Level 4 is the strongest the server can afford.
	levels = {
		-- maxSeconds: think-time cap per move; the bot also spends at most clock/25 + increment.
		{ name = "Pawn Pusher", depth = 1, maxNodes = 3000, randomCp = 120, maxSeconds = 0.6 },
		{ name = "Club Player", depth = 2, maxNodes = 15000, randomCp = 40, maxSeconds = 1.2 },
		{ name = "Tactician", depth = 4, maxNodes = 120000, randomCp = 10, maxSeconds = 2 },
		{ name = "Menace", depth = 6, maxNodes = 400000, randomCp = 0, maxSeconds = 3 },
	},
	reviewDepth = 3, -- depth used to grade moves on the server
	reviewMaxNodes = 80000,
}

-- Same scale as the desktop app (analysis/move_classifier.py): drop in expected points.
Config.Analysis = {
	winProbK = 0.00368208, -- Lichess logistic constant: win% = 50 + 50*(2/(1+exp(-k*cp))-1)
	excellent = 0.02,
	good = 0.05,
	inaccuracy = 0.10,
	mistake = 0.20, -- above this = blunder
	brilliantMinSacrifice = 200, -- centipawns given up by static exchange
	brilliantMinEval = 100, -- mover must be at least +1.00 after
	decided = 600, -- already completely winning: no brilliant/great
	greatGap = 200, -- top move vs second best
	cookedSwing = 400, -- eval swing against the mover that triggers "YOU GOT COOKED"
	bookMaxPly = 16,
}

-- Piece values for material, static exchange and fork detection.
Config.PieceValue = { P = 100, N = 320, B = 330, R = 500, Q = 900, K = 20000 }

-- Reaction events. text is what the banner says; sound is a key in Assets.Sounds.
Config.Events = {
	BRILLIANT = { text = "BRILLIANT MOVE!!", color = "#1BACA6", sound = "brilliant", shake = 0.4 },
	BLUNDER = { text = "BLUNDER 💀", color = "#CA3431", sound = "blunder", shake = 0.6 },
	DOUBLE_FORK = { text = "DOUBLE FORK!", color = "#F7C631", sound = "fork", shake = 0.3 },
	TRIPLE_FORK = { text = "TRIPLE FORK!", color = "#F7C631", sound = "fork", shake = 0.5 },
	QUEEN_SAC = { text = "QUEEN SACRIFICE!", color = "#A4161A", sound = "sac", shake = 0.5 },
	MISSED_MATE = { text = "MISSED CHECKMATE!", color = "#E58F2A", sound = "miss", shake = 0.2 },
	COOKED = { text = "YOU GOT COOKED!", color = "#FF6A00", sound = "cooked", shake = 0.6 },
	KING_ATTACK = { text = "KING UNDER ATTACK!", color = "#E0A030", sound = "check", shake = 0.15 },
	ONE_JOB = { text = "BRO HAD ONE JOB.", color = "#CA3431", sound = "blunder", shake = 0.3 },
	CHECKMATE = { text = "CHECKMATE!", color = "#F3E3BF", sound = "mate", shake = 0.8 },
}

-- Emoji shown above pieces. Keys are what Analysis returns in `threats`.
Config.Emoji = {
	scared = "😰", -- threatened queen
	dead = "💀", -- trapped / mated king
	sweat = "😅", -- forked piece
	cold = "🥶", -- brilliant sacrifice
	cry = "😭", -- blundered queen
}
Config.ReactionEmoji = { "💀", "😂", "🔥", "🥶", "😭", "👏", "🤡", "🧠" }

Config.Rating = {
	start = 800,
	floor = 100,
	kNew = 40, -- first kNewGames games
	kNewGames = 20,
	k = 24,
	matchWindowStart = 100, -- matchmaking rating window, grows each second of waiting
	matchWindowGrowth = 15,
	matchWindowMax = 800,
}

-- Ranks by rating (lowest first).
Config.Ranks = {
	{ name = "Wood", min = 0, color = "#8A5A2B" },
	{ name = "Bronze", min = 700, color = "#B4733C" },
	{ name = "Silver", min = 1000, color = "#B8C0C8" },
	{ name = "Gold", min = 1300, color = "#F7C631" },
	{ name = "Platinum", min = 1600, color = "#5FD1C9" },
	{ name = "Diamond", min = 1900, color = "#8FB8FF" },
	{ name = "Grandmaster of Throwing", min = 2200, color = "#A4161A" },
}

-- Titles: unlocked by achievements (id -> rule checked in Progression).
Config.Titles = {
	{ id = "blunderer", name = "Professional Blunderer", rule = { stat = "blunders", atLeast = 25 } },
	{ id = "pawn", name = "Certified Pawn Enjoyer", rule = { stat = "promotions", atLeast = 5 } },
	{ id = "fork", name = "Fork Merchant", rule = { stat = "forks", atLeast = 10 } },
	{ id = "queensac", name = "Queen Sacrificer", rule = { stat = "queenSacs", atLeast = 3 } },
	{ id = "menace", name = "Chess Menace", rule = { stat = "wins", atLeast = 50 } },
	{ id = "kingslayer", name = "King Slayer", rule = { stat = "checkmates", atLeast = 25 } },
	{ id = "throwing", name = "Grandmaster of Throwing", rule = { stat = "lostWinning", atLeast = 10 } },
	{ id = "therapist", name = "Unpaid Chess Therapist", rule = { stat = "games", atLeast = 200 } },
	{ id = "ihatechess", name = "iHateChess", rule = { stat = "rating", atLeast = 1600 } },
}

Config.Progression = {
	xpWin = 30,
	xpDraw = 15,
	xpLoss = 10,
	xpPuzzle = 8,
	rushPaidPerDay = 60, -- rush solves that pay xp/stats per day; rush answers are public, so cap bot farming
	xpBrilliant = 10,
	xpPerLevel = 150,
	coinsWin = 10,
	coinsLoss = 3,
	coinsDailyPuzzle = 15,
	seasonLengthDays = 42,
	seasonEpoch = 1765152000, -- 2025-12-08 00:00 UTC, season 1 start
}

-- Cosmetics only. price in coins (earned by playing). robuxProductId 0 = not sold for Robux.
Config.Cosmetics = {
	{ id = "board_classic", kind = "board", name = "Classic Green", price = 0 },
	{ id = "board_walnut", kind = "board", name = "Walnut", price = 150 },
	{ id = "board_midnight", kind = "board", name = "Midnight", price = 300 },
	{ id = "board_cream", kind = "board", name = "iHateChess Cream", price = 250 },
	{ id = "pieces_glyph", kind = "pieces", name = "Classic", price = 0 },
	{ id = "pieces_papercut", kind = "pieces", name = "Papercut", price = 400 },
	{ id = "mate_fire", kind = "mateFx", name = "Burning Board", price = 500 },
	{ id = "mate_confetti", kind = "mateFx", name = "Confetti", price = 200 },
	{ id = "frame_gold", kind = "frame", name = "Gold Frame", price = 350 },
	{ id = "sounds_meme", kind = "sounds", name = "Meme Sound Pack", price = 300 },
}
Config.DefaultEquip = { board = "board_classic", pieces = "pieces_glyph", mateFx = "mate_confetti", frame = "", sounds = "" }

Config.Boards = {
	board_classic = { light = "#EEEED2", dark = "#769656" },
	board_walnut = { light = "#E9C99A", dark = "#8A5A2B" },
	board_midnight = { light = "#5A6478", dark = "#2A3142" },
	board_cream = { light = "#F3E3BF", dark = "#A4161A" },
}

Config.Net = {
	maxActionsPerSecond = 8,
	burst = 16,
	maxPayloadString = 64,
}

Config.Match = {
	disconnectGraceSeconds = 60,
	abortIfNoFirstMoveSeconds = 30,
	rematchWindowSeconds = 20,
	drawOfferCooldownMoves = 3,
	minRewardPly = 6, -- games shorter than this (resign/draw/disconnect) pay no Elo, XP or coins: stops alt-account farming
}

Config.Data = {
	storeName = "iHateChess_Player_v1",
	leaderboardStore = "iHateChess_Rating_v1",
	autosaveSeconds = 120,
	retries = 3,
}

Config.UI = {
	fontDisplay = "Bangers", -- Enum.Font name; Anton is not a Roblox font
	fontBody = "GothamMedium",
	colors = {
		bg = "#101011",
		panel = "#19191C",
		panel2 = "#232327",
		ink = "#F5EFDF",
		muted = "#8E8C88",
		accent = "#BC8B52", -- premium accent
		red = "#FF4545", -- primary accent (PLAY, danger)
		good = "#86BB59",
	},
}

-- Effects the player can switch off in settings (all on by default, off in ranked if competitive mode).
Config.DefaultSettings = { banners = true, emoji = true, shake = true, sounds = true, zoom = true, competitive = false }

return Config
