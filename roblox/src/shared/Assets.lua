-- Roblox asset ids. Empty string = not uploaded yet; code falls back (glyph pieces, no sound).
-- Upload the files in roblox/assets/ (see docs/SETUP.md) and paste "rbxassetid://<id>" here.
return {
	Pieces = { -- assets/pieces/<set>/wK.png (papercut: CC BY 4.0, credit in game; cburnett: GPL-2.0+)
		papercut = { wK = "", wQ = "", wR = "", wB = "", wN = "", wP = "", bK = "", bQ = "", bR = "", bB = "", bN = "", bP = "" },
		cburnett = { wK = "", wQ = "", wR = "", wB = "", wN = "", wP = "", bK = "", bQ = "", bR = "", bB = "", bN = "", bP = "" },
	},
	Sounds = { -- assets/sounds/<key>.ogg
		move = "", capture = "", check = "", brilliant = "", blunder = "", fork = "", sac = "",
		miss = "", cooked = "", mate = "", tick = "", win = "", lose = "", click = "",
	},
	Images = { logo = "" }, -- assets/logo.png
}
