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
		-- avatar/bio/talk: personality shown in the AI menu and as speech bubbles in the game.
		{ name = "Pawn Pusher", depth = 1, maxNodes = 3000, randomCp = 120, maxSeconds = 0.6,
			avatar = "🐣", bio = "Just learned how the horse moves. Mostly.", talk = {
				start = { "hi :) is the horse the one that jumps?", "my mom says I'm good at chess" },
				capture = { "yoink", "can I keep this?" },
				check = { "check! I think?", "is that check? cool" },
				win = { "WAIT I WON??", "gg I'm telling my mom" },
				lose = { "gg you're so good", "rematch pls" },
			} },
		{ name = "Club Player", depth = 2, maxNodes = 15000, randomCp = 40, maxSeconds = 1.2,
			avatar = "🧢", bio = "Plays every Tuesday. Never prepared.", talk = {
				start = { "I read half a book on openings.", "let's keep it friendly" },
				capture = { "that one was free.", "thanks for the donation" },
				check = { "check. classic.", "your king looks nervous" },
				win = { "same time next Tuesday?", "the book paid off" },
				lose = { "I was distracted.", "my coffee was cold" },
			} },
		{ name = "Tactician", depth = 4, maxNodes = 120000, randomCp = 10, maxSeconds = 2,
			avatar = "🦊", bio = "Sees forks in his sleep.", talk = {
				start = { "count your pieces. now.", "I already see three tactics." },
				capture = { "calculated.", "you left that hanging." },
				check = { "your king is lonely.", "check. and it gets worse." },
				win = { "it was forced since move 12.", "tactics never sleep." },
				lose = { "...recalculating.", "impressive. annoyingly." },
			} },
		{ name = "Menace", depth = 6, maxNodes = 400000, randomCp = 0, maxSeconds = 3,
			avatar = "😈", bio = "Has never said 'good game' and meant it.", talk = {
				start = { "welcome to your villain arc.", "you're not ready." },
				capture = { "mine now.", "that piece belonged to me anyway." },
				check = { "run.", "your king is in danger. as usual." },
				win = { "sit down.", "emotional damage." },
				lose = { "...lag.", "I let you win. obviously." },
			} },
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
-- lines: { text, rarity } pools; Reactions.pick chooses one (legendary 5%, rare 25%, common 70%).
local function pool(t)
	local out = {}
	for rarity, list in pairs(t) do
		for _, text in ipairs(list) do
			table.insert(out, { text, rarity })
		end
	end
	return out
end
Config.Events = {
	BRILLIANT = { text = "BRILLIANT MOVE!!", color = "#1BACA6", sound = "brilliant", shake = 0.4, lines = pool({
		common = { "BRILLIANT MOVE!!", "LET HIM COOK.", "200 IQ MOMENT." },
		rare = { "ABSOLUTE CINEMA.", "HE'S HIM." },
		legendary = { "+1000 AURA." },
	}) },
	BLUNDER = { text = "BLUNDER 💀", color = "#CA3431", sound = "blunder", shake = 0.6, lines = pool({
		common = { "BLUNDER 💀", "BRO WHAT WAS THAT?!", "YOU'RE COOKED." },
		rare = { "NEVER COOK AGAIN.", "THE ENGINE IS CRYING." },
		legendary = { "-1000 AURA." },
	}) },
	DOUBLE_FORK = { text = "DOUBLE FORK!", color = "#F7C631", sound = "fork", shake = 0.3, lines = pool({
		common = { "DOUBLE FORK!", "FORKED." },
		rare = { "PICK ONE. YOU LOSE THE OTHER." },
		legendary = { "THE FORK IS MIGHTIER THAN THE SWORD." },
	}) },
	TRIPLE_FORK = { text = "TRIPLE FORK!", color = "#F7C631", sound = "fork", shake = 0.5, lines = pool({
		common = { "TRIPLE FORK!", "THREE FOR ONE." },
		rare = { "THAT'S NOT A FORK, THAT'S A RAKE." },
		legendary = { "KNIGHT SAID: ALL OF YOU." },
	}) },
	QUEEN_SAC = { text = "QUEEN SACRIFICE!", color = "#FF4545", sound = "sac", shake = 0.5, lines = pool({
		common = { "QUEEN SACRIFICE!", "BYE BYE QUEEN." },
		rare = { "HE SACRIFICED EVERYTHING." },
		legendary = { "SHE DIED FOR THE CAUSE." },
	}) },
	MISSED_MATE = { text = "MISSED CHECKMATE!", color = "#E58F2A", sound = "miss", shake = 0.2, lines = pool({
		common = { "MISSED CHECKMATE!", "IT WAS RIGHT THERE." },
		rare = { "MATE IN ONE. MISSED IN ONE." },
		legendary = { "THE KING SURVIVES BY YOUR MERCY." },
	}) },
	COOKED = { text = "YOU GOT COOKED!", color = "#FF6A00", sound = "cooked", shake = 0.6, lines = pool({
		common = { "YOU GOT COOKED!", "WELL DONE. LIKE A STEAK." },
		rare = { "EMOTIONAL DAMAGE." },
		legendary = { "CHEF'S KISS." },
	}) },
	KING_ATTACK = { text = "KING UNDER ATTACK!", color = "#E0A030", sound = "check", shake = 0.15, lines = pool({
		common = { "KING UNDER ATTACK!", "CHECK!" },
		rare = { "RUN FOR YOUR LIFE.", "YOUR KING IS IN DANGER." },
		legendary = { "THE KING IS SWEATING." },
	}) },
	ONE_JOB = { text = "BRO HAD ONE JOB.", color = "#CA3431", sound = "blunder", shake = 0.3, lines = pool({
		common = { "BRO HAD ONE JOB.", "FREE QUEEN?!" },
		rare = { "HE LEFT IT HANGING." },
		legendary = { "UNINSTALL SPEEDRUN." },
	}) },
	CHECKMATE = { text = "CHECKMATE!", color = "#F5EFDF", sound = "mate", shake = 0.8, lines = pool({
		common = { "CHECKMATE!", "GAME OVER, BUDDY.", "SIT DOWN." },
		rare = { "KING DELETED.", "EMOTIONAL DAMAGE." },
		legendary = { "GG GO NEXT." },
	}) },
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
	{ name = "Bronze", min = 0, color = "#B4733C", badge = "B" },
	{ name = "Silver", min = 900, color = "#B8C0C8", badge = "S" },
	{ name = "Gold", min = 1200, color = "#F7C631", badge = "G" },
	{ name = "Platinum", min = 1500, color = "#5FD1C9", badge = "P" },
	{ name = "Diamond", min = 1800, color = "#8FB8FF", badge = "D" },
	{ name = "Master", min = 2000, color = "#C77DFF", badge = "M" },
	{ name = "Grandmaster", min = 2200, color = "#FF4545", badge = "GM" },
	{ name = "Chess Demon", min = 2400, color = "#BC8B52", badge = "666" },
}

-- Titles: unlocked by achievements (id -> rule checked in Progression).
Config.Titles = {
	{ id = "blunderer", name = "Certified Blunderer", rule = { stat = "blunders", atLeast = 25 } },
	{ id = "pawn", name = "Professional Pawn", rule = { stat = "games", atLeast = 10 } },
	{ id = "queenenjoyer", name = "Queen Enjoyer", rule = { stat = "promotions", atLeast = 5 } },
	{ id = "grandblunderer", name = "The Grandblunderer", rule = { stat = "blunders", atLeast = 100 } },
	{ id = "demon", name = "Chess Demon", rule = { stat = "rating", atLeast = 2400 } },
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
	{ id = "board_tournament", kind = "board", name = "Classic Tournament", price = 150 },
	{ id = "board_cyber", kind = "board", name = "Neon Cyberpunk", price = 450 },
	{ id = "board_medieval", kind = "board", name = "Medieval Kingdom", price = 350 },
	{ id = "board_lava", kind = "board", name = "Lava", price = 500 },
	{ id = "board_void", kind = "board", name = "Void", price = 400 },
	{ id = "board_gold", kind = "board", name = "Luxury Gold", price = 600 },
	{ id = "board_arcade", kind = "board", name = "Retro Arcade", price = 300 },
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
	-- Themes keep a clear light/dark step so both piece colours stay readable.
	board_tournament = { light = "#F0D9B5", dark = "#B58863" },
	board_cyber = { light = "#8C7AE6", dark = "#3C2A78" },
	board_medieval = { light = "#D8C9A3", dark = "#7A6A4F" },
	board_lava = { light = "#F2B880", dark = "#B33A1A" },
	board_void = { light = "#9A9AA6", dark = "#3A3A44" },
	board_gold = { light = "#F5EFDF", dark = "#BC8B52" },
	board_arcade = { light = "#F4D35E", dark = "#2E86AB" },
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
