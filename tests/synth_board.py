"""Render synthetic chessboard screenshots for vision tests (needs Pillow).

Pieces are drawn with the chess glyphs of a free font (DejaVu Sans), filled
the way typical piece sets are: white pieces = white fill + black outline,
black pieces = dark fill + black outline.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from pathlib import Path

import chess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/Library/Fonts/DejaVuSans.ttf",
    "C:/Windows/Fonts/seguisym.ttf",
]

THEMES = {
    "brown": ((240, 217, 181), (181, 136, 99)),
    "green": ((238, 238, 210), (118, 150, 86)),
    "blue": ((222, 227, 230), (140, 162, 173)),
}

OUTLINE = {chess.KING: "♔", chess.QUEEN: "♕", chess.ROOK: "♖", chess.BISHOP: "♗",
           chess.KNIGHT: "♘", chess.PAWN: "♙"}
FILLED = {chess.KING: "♚", chess.QUEEN: "♛", chess.ROOK: "♜", chess.BISHOP: "♝",
          chess.KNIGHT: "♞", chess.PAWN: "♟"}


def font_path() -> str:
    for p in FONT_CANDIDATES:
        if Path(p).exists():
            return p
    raise FileNotFoundError("no font with chess glyphs found")


@dataclass
class RenderSpec:
    square: int = 60
    theme: str = "brown"
    white_bottom: bool = True
    margin: tuple[int, int, int, int] = (0, 0, 0, 0)  # left, top, right, bottom
    page_color: tuple[int, int, int] = (48, 46, 43)
    highlights: dict[chess.Square, tuple[int, int, int, int]] = field(default_factory=dict)
    coordinates: bool = False
    blur: float = 0.0
    noise: float = 0.0
    seed: int = 0


def render(board: chess.BaseBoard, spec: RenderSpec | None = None) -> np.ndarray:
    """Return a BGR uint8 image."""
    spec = spec or RenderSpec()
    s = spec.square
    ml, mt, mr, mb = spec.margin
    img = Image.new("RGB", (8 * s + ml + mr, 8 * s + mt + mb), spec.page_color)
    draw = ImageDraw.Draw(img, "RGBA")
    light, dark = THEMES[spec.theme]
    font = ImageFont.truetype(font_path(), int(s * 0.82))
    small = ImageFont.truetype(font_path(), max(8, int(s * 0.18)))
    for row in range(8):
        for col in range(8):
            if spec.white_bottom:
                sq = chess.square(col, 7 - row)
            else:
                sq = chess.square(7 - col, row)
            x0, y0 = ml + col * s, mt + row * s
            base = light if (row + col) % 2 == 0 else dark
            draw.rectangle([x0, y0, x0 + s - 1, y0 + s - 1], fill=base)
            if sq in spec.highlights:
                draw.rectangle([x0, y0, x0 + s - 1, y0 + s - 1], fill=spec.highlights[sq])
            if spec.coordinates:
                other = dark if base == light else light
                if col == 0:
                    draw.text((x0 + 2, y0 + 1), str(chess.square_rank(sq) + 1), fill=other, font=small)
                if row == 7:
                    draw.text((x0 + s - s * 0.2, y0 + s - s * 0.24),
                              chess.FILE_NAMES[chess.square_file(sq)], fill=other, font=small)
            piece = board.piece_at(sq)
            if piece is None:
                continue
            cx, cy = x0 + s / 2, y0 + s / 2 + s * 0.02
            fill = (255, 255, 255) if piece.color == chess.WHITE else (40, 40, 40)
            draw.text((cx, cy), FILLED[piece.piece_type], fill=fill, font=font, anchor="mm")
            draw.text((cx, cy), OUTLINE[piece.piece_type], fill=(0, 0, 0), font=font, anchor="mm")
    if spec.blur:
        img = img.filter(ImageFilter.GaussianBlur(spec.blur))
    arr = np.asarray(img).astype(np.float32)
    if spec.noise:
        rng = np.random.default_rng(spec.seed)
        arr += rng.normal(0, spec.noise, arr.shape)
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    return arr[:, :, ::-1].copy()  # RGB -> BGR


def random_position(seed: int, plies: tuple[int, int] = (10, 70)) -> chess.Board:
    rng = random.Random(seed)
    b = chess.Board()
    for _ in range(rng.randint(*plies)):
        moves = list(b.legal_moves)
        if not moves:
            break
        b.push(rng.choice(moves))
    return b
