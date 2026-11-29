"""Piece sets, board themes and line icons (all rendered from bundled SVGs).

Piece sets live in ``assets/pieces/<folder>/`` as wK.svg … bP.svg (PNG also
works). Missing sets or files fall back to the built-in glyph pieces with a
warning. Pixmaps are cached per (set, piece, pixel size).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from functools import lru_cache

import chess
from PyQt6.QtCore import QByteArray, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PyQt6.QtSvg import QSvgRenderer

from chessvision.ui.theme import PALETTE, PIECE_FAMILY, assets_dir

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class PieceSet:
    folder: str
    label: str


PIECE_SETS: tuple[PieceSet, ...] = (
    PieceSet("celtic", "Celtic"),
    PieceSet("cburnett", "Classic"),
    PieceSet("merida", "Merida"),
    PieceSet("papercut", "Papercut"),
    PieceSet("chessnut", "Chessnut"),
    PieceSet("fantasy", "Fantasy"),
    PieceSet("spatial", "Spatial"),
    PieceSet("rhosgfx", "Wood"),
    PieceSet("mpchess", "Modern"),
    PieceSet("totoy", "Totoy"),
    PieceSet("glyph", "Simple (built-in)"),
)
DEFAULT_PIECE_SET = "celtic"


@dataclass(frozen=True)
class BoardTheme:
    key: str
    label: str
    light: str
    dark: str
    highlight: str  # last-move tint (drawn at ~55 % opacity)


BOARD_THEMES: tuple[BoardTheme, ...] = (
    BoardTheme("green", "Green", "#EEEED2", "#769656", "#F6F669"),
    BoardTheme("blue", "Blue", PALETTE.board_light, PALETTE.board_dark, PALETTE.highlight),
    BoardTheme("brown", "Brown", "#F0D9B5", "#B58863", "#CDD26A"),
    BoardTheme("slate", "Slate", "#DEE3E6", "#8CA2AD", "#9BC700"),
)
DEFAULT_BOARD_THEME = "green"


def board_theme(key: str) -> BoardTheme:
    return next((t for t in BOARD_THEMES if t.key == key), BOARD_THEMES[0])


def piece_code(piece: chess.Piece) -> str:
    return ("w" if piece.color == chess.WHITE else "b") + piece.symbol().upper()


_warned: set[str] = set()


@lru_cache(maxsize=64)
def _renderer(folder: str, code: str) -> QSvgRenderer | QPixmap | None:
    base = assets_dir() / "pieces" / folder
    svg, png = base / f"{code}.svg", base / f"{code}.png"
    if svg.exists():
        r = QSvgRenderer(str(svg))
        if r.isValid():
            return r
    if png.exists():
        pm = QPixmap(str(png))
        if not pm.isNull():
            return pm
    return None


_CACHE: dict[tuple[str, str, int], QPixmap] = {}


def set_available(folder: str) -> bool:
    if folder == "glyph":
        return True
    return all(_renderer(folder, c) is not None for c in
               ("wK", "wQ", "wR", "wB", "wN", "wP", "bK", "bQ", "bR", "bB", "bN", "bP"))


def piece_pixmap(piece: chess.Piece, size: int, dpr: float = 1.0, folder: str = DEFAULT_PIECE_SET) -> QPixmap:
    px = max(8, int(round(size * dpr)))
    code = piece_code(piece)
    key = (folder, code, px)
    if key in _CACHE:
        return _CACHE[key]
    src = None if folder == "glyph" else _renderer(folder, code)
    if src is None and folder != "glyph" and folder not in _warned:
        _warned.add(folder)
        log.warning("piece set %r is missing %s; using the built-in pieces", folder, code)
    pm = QPixmap(px, px)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    if isinstance(src, QSvgRenderer):
        src.render(p, QRectF(0, 0, px, px))
    elif isinstance(src, QPixmap):
        p.drawPixmap(0, 0, src.scaled(px, px, Qt.AspectRatioMode.KeepAspectRatio,
                                      Qt.TransformationMode.SmoothTransformation))
    else:
        _paint_glyph(p, piece, px)
    p.end()
    pm.setDevicePixelRatio(dpr)
    _CACHE[key] = pm
    return pm


FILLED = {chess.KING: "♚", chess.QUEEN: "♛", chess.ROOK: "♜", chess.BISHOP: "♝", chess.KNIGHT: "♞",
          chess.PAWN: "♟"}
OUTLINE = {chess.KING: "♔", chess.QUEEN: "♕", chess.ROOK: "♖", chess.BISHOP: "♗", chess.KNIGHT: "♘",
           chess.PAWN: "♙"}


def _paint_glyph(p: QPainter, piece: chess.Piece, px: int) -> None:
    f = QFont(PIECE_FAMILY)
    f.setPixelSize(int(px * 0.86))
    p.setFont(f)
    r = QRectF(0, px * 0.02, px, px)
    if piece.color == chess.WHITE:
        p.setPen(QColor("#FFFFFF"))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, FILLED[piece.piece_type])
        p.setPen(QColor(PALETTE.espresso))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, OUTLINE[piece.piece_type])
    else:
        p.setPen(QColor(255, 255, 255, 110))
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            p.drawText(r.translated(dx * px / 90, dy * px / 90), Qt.AlignmentFlag.AlignCenter,
                       FILLED[piece.piece_type])
        p.setPen(QColor("#1E1712"))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, FILLED[piece.piece_type])


# ------------------------------------------------------------------ line icons
_ICON_CACHE: dict[tuple[str, str, int], QIcon] = {}


def icon(name: str, color: str = PALETTE.espresso, size: int = 24) -> QIcon:
    """A Lucide line icon recoloured to ``color`` (assets/icons/<name>.svg)."""
    key = (name, color, size)
    if key in _ICON_CACHE:
        return _ICON_CACHE[key]
    path = assets_dir() / "icons" / f"{name}.svg"
    ic = QIcon()
    if path.exists():
        data = path.read_text(encoding="utf-8").replace("currentColor", color)
        r = QSvgRenderer(QByteArray(data.encode()))
        for scale in (1, 2):
            pm = QPixmap(size * scale, size * scale)
            pm.fill(Qt.GlobalColor.transparent)
            p = QPainter(pm)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            r.render(p, QRectF(0, 0, size * scale, size * scale))
            p.end()
            pm.setDevicePixelRatio(scale)
            ic.addPixmap(pm)
    else:
        log.warning("icon %s missing", path)
    _ICON_CACHE[key] = ic
    return ic
