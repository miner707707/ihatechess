"""Find the 8x8 grid inside a captured region and cut it into squares.

Detection (axis-aligned digital boards)
---------------------------------------
Every internal file boundary has a colour change on every rank (light/dark
alternate), so the column-wise sum of horizontal colour gradients shows seven
equally spaced peaks; the same holds for rows. We search the square size ``p``
(board must fill at least ``min_fill`` of the region) and offset ``o`` that
maximise the mean gradient on the 7 internal lines, separately for x and y.

The result is accepted only if
  * the x and y square sizes agree (squares are square), and
  * the light/dark pattern checks out: each square's background colour (border
    median) must fall into the parity group it belongs to for most squares.

When detection fails, the caller falls back to manual corners (any quad;
perspective is supported by the warp).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import chess
import cv2
import numpy as np

log = logging.getLogger(__name__)

Quad = np.ndarray  # shape (4, 2) float32: TL, TR, BR, BL in image pixels
WARP_SQUARE = 64


@dataclass
class GridResult:
    quad: Quad
    square_px: float
    line_score: float  # gradient strength on grid lines relative to the mean
    pattern_score: float  # fraction of squares matching the checker pattern
    light_top_left: bool

    @property
    def rect(self) -> tuple[float, float, float, float]:
        x0, y0 = self.quad[0]
        x1, y1 = self.quad[2]
        return float(x0), float(y0), float(x1 - x0), float(y1 - y0)


def quad_from_rect(x: float, y: float, w: float, h: float) -> Quad:
    return np.array([[x, y], [x + w, y], [x + w, y + h], [x, y + h]], dtype=np.float32)


def _gradient_profiles(img: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.float32)
    dx = np.abs(np.diff(lab, axis=1)).max(axis=2)  # (H, W-1)
    dy = np.abs(np.diff(lab, axis=0)).max(axis=2)  # (H-1, W)
    # Boundary between column c and c+1 sits at x = c + 1.
    px = np.concatenate([[0.0], dx.sum(axis=0)])
    py = np.concatenate([[0.0], dy.sum(axis=1)])
    return px, py


def _best_lines(profile: np.ndarray, min_fill: float) -> tuple[float, float, float]:
    """Return (square_size, offset, score) maximising mean internal-line strength."""
    n = len(profile)
    prof = profile / (profile.mean() + 1e-6)
    # Tolerate ±1 px of misalignment.
    dil = np.maximum(prof, np.maximum(np.roll(prof, 1), np.roll(prof, -1)))
    best = (0.0, 0.0, -1.0)
    ks = np.arange(1, 8, dtype=np.float32)
    for p in np.arange(n * min_fill / 8.0, n / 8.0 + 0.01, 0.25):
        max_off = n - 8 * p
        if max_off < 0:
            continue
        offs = np.arange(0, max_off + 1, 1.0, dtype=np.float32)
        idx = np.rint(offs[:, None] + ks[None, :] * p).astype(int)
        idx = np.clip(idx, 0, n - 1)
        scores = dil[idx]
        # Mean, but penalise lines that are much weaker than the rest (pieces
        # can make a single false peak; a real grid is uniformly strong).
        s = scores.mean(axis=1) * 0.5 + scores.min(axis=1) * 0.5
        i = int(np.argmax(s))
        if s[i] > best[2] + 1e-6:
            best = (float(p), float(offs[i]), float(s[i]))
    if best[0] <= 0:
        return best
    return (*_refine(prof, best[0], best[1]), best[2])


def _refine(prof: np.ndarray, p0: float, o0: float) -> tuple[float, float]:
    """Sub-pixel refinement on the undilated profile with linear interpolation."""
    n = len(prof)
    xs = np.arange(n, dtype=np.float32)
    best_p, best_o, best_s = p0, o0, -1.0
    ks = np.arange(1, 8, dtype=np.float32)
    for p in np.arange(p0 - 0.6, p0 + 0.61, 0.05):
        for o in np.arange(o0 - 2.0, o0 + 2.01, 0.1):
            pos = o + ks * p
            if pos[-1] > n - 1 or pos[0] < 0:
                continue
            s = float(np.interp(pos, xs, prof).sum())
            if s > best_s:
                best_p, best_o, best_s = float(p), float(o), s
    return best_p, best_o


def square_backgrounds(warped: np.ndarray, square: int = WARP_SQUARE) -> np.ndarray:
    """Median border colour of each of the 64 squares: array (8, 8, 3) in image order."""
    out = np.zeros((8, 8, 3), dtype=np.float32)
    b = max(2, square // 16)
    for r in range(8):
        for c in range(8):
            cell = warped[r * square:(r + 1) * square, c * square:(c + 1) * square]
            ring = np.concatenate([cell[:b].reshape(-1, 3), cell[-b:].reshape(-1, 3),
                                   cell[:, :b].reshape(-1, 3), cell[:, -b:].reshape(-1, 3)])
            out[r, c] = np.median(ring, axis=0)
    return out


def pattern_check(warped: np.ndarray, square: int = WARP_SQUARE) -> tuple[float, bool, float]:
    """(fraction of squares consistent with a checkerboard, top-left is light, contrast)."""
    bgs = square_backgrounds(warped, square)
    lum = bgs @ np.array([0.114, 0.587, 0.299], dtype=np.float32)
    parity = (np.add.outer(np.arange(8), np.arange(8)) % 2).astype(bool)
    m0 = float(np.median(lum[~parity]))  # group containing top-left
    m1 = float(np.median(lum[parity]))
    contrast = abs(m0 - m1)
    if contrast < 8:
        return 0.0, True, contrast
    nearest_is_0 = np.abs(lum - m0) <= np.abs(lum - m1)
    ok = np.where(parity, ~nearest_is_0, nearest_is_0)
    return float(ok.mean()), m0 > m1, contrast


def detect_grid(img: np.ndarray, min_fill: float = 0.55, min_line_score: float = 1.6,
                min_pattern: float = 0.8, max_aspect_error: float = 0.04) -> GridResult | None:
    if img.ndim != 3 or min(img.shape[:2]) < 64:
        return None
    px, py = _gradient_profiles(img)
    sx, ox, scx = _best_lines(px, min_fill)
    sy, oy, scy = _best_lines(py, min_fill)
    if sx <= 0 or sy <= 0:
        return None
    if abs(sx - sy) / max(sx, sy) > max_aspect_error:
        log.debug("grid rejected: square sizes differ (%.1f vs %.1f)", sx, sy)
        return None
    line_score = min(scx, scy)
    if line_score < min_line_score:
        log.debug("grid rejected: weak lines (%.2f)", line_score)
        return None
    quad = quad_from_rect(ox, oy, 8 * sx, 8 * sy)
    warped = warp_board(img, quad)
    pattern, light_tl, contrast = pattern_check(warped)
    if pattern < min_pattern:
        log.debug("grid rejected: checker pattern %.2f (contrast %.1f)", pattern, contrast)
        return None
    return GridResult(quad, (sx + sy) / 2, line_score, pattern, light_tl)


def warp_board(img: np.ndarray, quad: Quad, square: int = WARP_SQUARE) -> np.ndarray:
    size = 8 * square
    dst = np.array([[0, 0], [size, 0], [size, size], [0, size]], dtype=np.float32)
    m = cv2.getPerspectiveTransform(np.asarray(quad, dtype=np.float32), dst)
    return cv2.warpPerspective(img, m, (size, size), flags=cv2.INTER_AREA,
                               borderMode=cv2.BORDER_REPLICATE)


def image_cell_to_square(row: int, col: int, white_bottom: bool) -> chess.Square:
    """Map image cell (row 0 = top) to a chess square for the given orientation."""
    if white_bottom:
        return chess.square(col, 7 - row)
    return chess.square(7 - col, row)


def square_to_image_cell(square: chess.Square, white_bottom: bool) -> tuple[int, int]:
    f, r = chess.square_file(square), chess.square_rank(square)
    return (7 - r, f) if white_bottom else (r, 7 - f)


def slice_squares(warped: np.ndarray, white_bottom: bool,
                  square: int = WARP_SQUARE) -> dict[chess.Square, np.ndarray]:
    crops: dict[chess.Square, np.ndarray] = {}
    for r in range(8):
        for c in range(8):
            cell = warped[r * square:(r + 1) * square, c * square:(c + 1) * square]
            crops[image_cell_to_square(r, c, white_bottom)] = cell
    return crops
