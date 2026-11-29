"""Overlay geometry with no Qt dependency (unit-testable).

All coordinates are in the overlay's own pixel space; ``board`` is the board
rectangle (x, y, w, h) inside it.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import chess

from chessvision.analysis.win_prob import lichess_win_pct
from chessvision.engine.score import Score, to_cp

Point = tuple[float, float]
Rect = tuple[float, float, float, float]


def square_center(square: chess.Square, board: Rect, white_bottom: bool) -> Point:
    x, y, w, h = board
    f, r = chess.square_file(square), chess.square_rank(square)
    col = f if white_bottom else 7 - f
    row = 7 - r if white_bottom else r
    return (x + (col + 0.5) * w / 8, y + (row + 0.5) * h / 8)


@dataclass
class ArrowShape:
    polygon: list[Point]  # closed outline: shaft + head
    start: Point
    end: Point


def arrow_shape(move: chess.Move, board: Rect, white_bottom: bool, width_frac: float = 0.16) -> ArrowShape:
    """Arrow from the centre of the from-square to the centre of the to-square.

    ``width_frac`` is the shaft width as a fraction of a square; the head is
    2.6x wider and ~0.45 square long. Knight moves are drawn straight.
    """
    sq = board[2] / 8
    sx, sy = square_center(move.from_square, board, white_bottom)
    ex, ey = square_center(move.to_square, board, white_bottom)
    dx, dy = ex - sx, ey - sy
    length = math.hypot(dx, dy) or 1.0
    ux, uy = dx / length, dy / length
    px, py = -uy, ux  # perpendicular
    shaft = width_frac * sq / 2
    head_w = shaft * 2.6
    head_len = min(0.45 * sq, length * 0.6)
    # Start a little off-centre so the arrow does not hide the moving piece.
    sx2, sy2 = sx + ux * sq * 0.18, sy + uy * sq * 0.18
    bx, by = ex - ux * head_len, ey - uy * head_len
    poly = [
        (sx2 + px * shaft, sy2 + py * shaft),
        (bx + px * shaft, by + py * shaft),
        (bx + px * head_w, by + py * head_w),
        (ex, ey),
        (bx - px * head_w, by - py * head_w),
        (bx - px * shaft, by - py * shaft),
        (sx2 - px * shaft, sy2 - py * shaft),
    ]
    return ArrowShape(poly, (sx, sy), (ex, ey))


def eval_fraction(score: Score | None) -> float:
    """Share of the eval bar that is White's (0..1), from the win-% model."""
    if score is None:
        return 0.5
    m = score.mate()
    if m is not None:
        if m == 0:
            return 1.0 if to_cp(score) > 0 else 0.0
        return 1.0 if m > 0 else 0.0
    return lichess_win_pct(to_cp(score)) / 100.0

