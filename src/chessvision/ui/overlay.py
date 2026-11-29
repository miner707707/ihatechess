"""Transparent, click-through, always-on-top overlay with arrows and an eval bar.

The window covers the calibrated region (plus the eval bar beside it). Mouse
input passes through to the chess site underneath
(``WindowTransparentForInput``). The overlay is an ordinary visible window: it
shows up in screenshots, recordings and screen sharing.

For the capture loop the overlay also renders the same arrows into an image
at capture resolution (:meth:`capture_overlay`), so they can be subtracted
from the captured pixels before recognition.
"""

from __future__ import annotations

import sys
import time

import numpy as np
from PyQt6.QtCore import QPointF, QRect, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QFont, QImage, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import QWidget

from chessvision.config import OverlayConfig, Region
from chessvision.engine.score import Score, format_score
from chessvision.engine.service import PVLine
from chessvision.ui.geometry import Rect, arrow_shape, eval_fraction


class OverlayWindow(QWidget):
    def __init__(self, cfg: OverlayConfig) -> None:
        flags = (Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                 | Qt.WindowType.Tool | Qt.WindowType.WindowTransparentForInput
                 | Qt.WindowType.WindowDoesNotAcceptFocus)
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        if sys.platform == "darwin":
            self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
        self.setWindowTitle("ChessVision overlay")
        self.cfg = cfg
        self.region = Region()
        self.board_rect: Rect | None = None  # inside the region, logical px
        self.white_bottom = True
        self.lines: list[PVLine] = []
        self.score: Score | None = None
        self.changed_at = 0.0
        self._capture_cache: np.ndarray | None = None
        self._capture_size: tuple[int, int] | None = None  # (h, w)

    # -- state ----------------------------------------------------------------------------
    def set_region(self, region: Region) -> None:
        self.region = region
        # eval bar sits outside the region, so the window is widened by it
        offset = self._bar_px() if self.cfg.eval_bar_side == "left" else 0.0
        self.setGeometry(QRect(int(region.left - offset), int(region.top),
                               int(region.width + self._bar_px()), int(region.height)))
        self._changed()

    def set_board_rect(self, rect: Rect | None) -> None:
        if rect != self.board_rect:
            self.board_rect = rect
            self._changed()

    def set_orientation(self, white_bottom: bool) -> None:
        if white_bottom != self.white_bottom:
            self.white_bottom = white_bottom
            self._changed()

    def set_analysis(self, lines: list[PVLine], score: Score | None) -> None:
        self.lines = lines
        self.score = score
        self._changed()

    def clear_analysis(self) -> None:
        self.set_analysis([], self.score)

    def set_config(self, cfg: OverlayConfig) -> None:
        self.cfg = cfg
        if self.region.is_set:
            self.set_region(self.region)
        self._changed()

    def _bar_px(self) -> float:
        return float(self.cfg.eval_bar_width_px) if self.cfg.show_eval_bar else 0.0

    def _changed(self) -> None:
        self.changed_at = time.monotonic()
        self._render_capture_cache()
        self.update()

    # -- capture-side rendering (for overlay removal) -------------------------------------
    def set_capture_size(self, h: int, w: int) -> None:
        if self._capture_size != (h, w):
            self._capture_size = (h, w)
            self._render_capture_cache()

    def capture_overlay(self, shape: tuple[int, int]) -> tuple[np.ndarray | None, float]:
        """Called from the sync thread: (BGRA overlay at capture size or None, changed_at)."""
        cache = self._capture_cache
        if cache is None or cache.shape[:2] != tuple(shape):
            return None, self.changed_at
        return cache, self.changed_at

    def _render_capture_cache(self) -> None:
        if self._capture_size is None or not self.region.is_set or not self._arrows_visible():
            self._capture_cache = None
            return
        h, w = self._capture_size
        img = QImage(w, h, QImage.Format.Format_ARGB32)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.scale(w / self.region.width, h / self.region.height)
        self._paint_arrows(p)
        p.end()
        ptr = img.constBits()
        ptr.setsize(img.sizeInBytes())
        arr = np.frombuffer(ptr, np.uint8).reshape(h, img.bytesPerLine() // 4, 4)[:, :w].copy()
        self._capture_cache = arr  # ARGB32 little-endian = B, G, R, A bytes

    # -- painting -----------------------------------------------------------------------------
    def _arrows_visible(self) -> bool:
        return self.cfg.show_arrows and bool(self.lines) and self.board_rect is not None

    def paintEvent(self, _event: object) -> None:  # noqa: N802 - Qt API
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        offset = self._bar_px() if self.cfg.eval_bar_side == "left" else 0.0
        p.translate(offset, 0)
        if self._arrows_visible():
            self._paint_arrows(p)
        if self.cfg.show_eval_bar and self.board_rect is not None:
            self._paint_eval_bar(p)
        p.end()

    def _paint_arrows(self, p: QPainter) -> None:
        if not self._arrows_visible():
            return
        assert self.board_rect is not None
        # Source mode: overlapping arrows replace each other instead of stacking alpha,
        # which keeps every pixel's alpha <= arrow_opacity (needed for overlay removal).
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        p.setPen(Qt.PenStyle.NoPen)
        alpha = int(255 * max(0.05, min(0.85, self.cfg.arrow_opacity)))
        for line in reversed(self.lines[:3]):
            color = QColor(self.cfg.arrow_colors[min(line.rank, len(self.cfg.arrow_colors)) - 1])
            color.setAlpha(alpha)
            shape = arrow_shape(line.move, self.board_rect, self.white_bottom, self.cfg.arrow_width)
            p.setBrush(QBrush(color))
            p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in shape.polygon]))
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)

    def _paint_eval_bar(self, p: QPainter) -> None:
        assert self.board_rect is not None
        bx, by, bw, bh = self.board_rect
        bar = self._bar_px()
        x = -bar if self.cfg.eval_bar_side == "left" else self.region.width
        rect = QRectF(x, by, bar, bh)
        frac = eval_fraction(self.score)
        white_h = bh * frac
        p.setPen(Qt.PenStyle.NoPen)
        p.fillRect(rect, QColor(40, 40, 40, 235))
        if self.white_bottom:
            white_rect = QRectF(x, by + bh - white_h, bar, white_h)
        else:
            white_rect = QRectF(x, by, bar, white_h)
        p.fillRect(white_rect, QColor(240, 240, 240, 245))
        p.setPen(QPen(QColor(128, 128, 128, 255), 1))
        p.drawLine(QPointF(x, by + bh / 2), QPointF(x + bar, by + bh / 2))
        text = format_score(self.score) if self.score is not None else ""
        if text:
            font = QFont()
            font.setPixelSize(max(8, int(bar * 0.42)))
            font.setBold(True)
            p.setFont(font)
            white_ahead = frac >= 0.5
            # Label sits in the leading side's colour block, at that side's end.
            at_bottom = white_ahead == self.white_bottom
            ty = by + bh - bar if at_bottom else by
            p.setPen(QColor(30, 30, 30) if white_ahead else QColor(235, 235, 235))
            # Like most sites: magnitude only; the colour block shows who is ahead.
            p.drawText(QRectF(x, ty, bar, bar), Qt.AlignmentFlag.AlignCenter, text.lstrip("+-"))

    # Exposed for tests: paint the full window into an image.
    def grab_image(self) -> QImage:
        img = QImage(self.width(), self.height(), QImage.Format.Format_ARGB32)
        img.fill(Qt.GlobalColor.transparent)
        self.render(img)
        return img

