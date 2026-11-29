"""Move-category badges, drawn with QPainter (our own artwork).

Every badge is a coloured circle with a symbol; the symbol colour is chosen
for contrast. Badges are always shown together with the category's text
label, so meaning never depends on colour alone.
"""

from __future__ import annotations

import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

from chessvision.analysis.move_classifier import Category
from chessvision.ui.theme import BODY_BOLD_FAMILY, CATEGORY_COLORS, PALETTE, contrast_ratio

_CACHE: dict[tuple[Category, int], QPixmap] = {}


def symbol_color(cat: Category) -> str:
    bg = CATEGORY_COLORS[cat]
    return PALETTE.on_dark if contrast_ratio(PALETTE.on_dark, bg) >= 3.0 else PALETTE.espresso


def category_icon(cat: Category, size: int, dpr: float = 1.0) -> QPixmap:
    key = (cat, int(size * dpr * 100))
    if key in _CACHE:
        return _CACHE[key]
    px = int(round(size * dpr))
    pm = QPixmap(px, px)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    paint_badge(p, QRectF(0, 0, px, px), cat)
    p.end()
    pm.setDevicePixelRatio(dpr)
    _CACHE[key] = pm
    return pm


def paint_badge(p: QPainter, r: QRectF, cat: Category) -> None:
    s = r.width()
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    base = QColor(CATEGORY_COLORS[cat])
    p.setBrush(base.darker(125))
    p.drawEllipse(r.adjusted(0, s * 0.04, 0, 0))  # flat "shadow" rim, no blur
    p.setBrush(base)
    p.drawEllipse(r.adjusted(0, 0, 0, -s * 0.04))
    fg = QColor(symbol_color(cat))
    c = QPointF(r.center().x(), r.center().y() - s * 0.02)
    p.setBrush(fg)
    pen = QPen(fg, s * 0.11, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    if cat in (Category.BRILLIANT, Category.GREAT, Category.INACCURACY, Category.MISTAKE, Category.BLUNDER):
        text = {Category.BRILLIANT: "!!", Category.GREAT: "!", Category.INACCURACY: "?!",
                Category.MISTAKE: "?", Category.BLUNDER: "??"}[cat]
        f = QFont(BODY_BOLD_FAMILY)
        f.setPixelSize(int(s * (0.62 if len(text) == 1 else 0.52)))
        f.setBold(True)
        p.setFont(f)
        p.setPen(fg)
        p.drawText(r.adjusted(0, -s * 0.03, 0, -s * 0.03), Qt.AlignmentFlag.AlignCenter, text)
    elif cat == Category.BEST:
        p.setPen(Qt.PenStyle.NoPen)
        pts = []
        for i in range(10):
            ang = -math.pi / 2 + i * math.pi / 5
            rad = s * (0.30 if i % 2 == 0 else 0.13)
            pts.append(QPointF(c.x() + rad * math.cos(ang), c.y() + rad * math.sin(ang) + s * 0.02))
        p.drawPolygon(QPolygonF(pts))
    elif cat in (Category.GOOD, Category.EXCELLENT):
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        dx = s * 0.08 if cat == Category.EXCELLENT else 0
        for off in ((-dx, 0), (dx, 0)) if dx else ((0, 0),):
            path = QPainterPath(QPointF(c.x() - s * 0.20 + off[0], c.y()))
            path.lineTo(c.x() - s * 0.06 + off[0], c.y() + s * 0.14)
            path.lineTo(c.x() + s * 0.20 + off[0], c.y() - s * 0.14)
            p.drawPath(path)
    elif cat == Category.BOOK:
        p.setPen(QPen(fg, s * 0.05, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        w, h = s * 0.22, s * 0.30
        for side in (-1, 1):
            page = QPolygonF([QPointF(c.x(), c.y() - h / 2 + s * 0.03), QPointF(c.x() + side * w, c.y() - h / 2),
                              QPointF(c.x() + side * w, c.y() + h / 2), QPointF(c.x(), c.y() + h / 2 + s * 0.03)])
            p.drawPolygon(page)
    elif cat == Category.FORCED:
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(QPolygonF([
            QPointF(c.x() - s * 0.22, c.y() - s * 0.07), QPointF(c.x() + s * 0.02, c.y() - s * 0.07),
            QPointF(c.x() + s * 0.02, c.y() - s * 0.18), QPointF(c.x() + s * 0.24, c.y()),
            QPointF(c.x() + s * 0.02, c.y() + s * 0.18), QPointF(c.x() + s * 0.02, c.y() + s * 0.07),
            QPointF(c.x() - s * 0.22, c.y() + s * 0.07)]))
    elif cat == Category.MISS:
        p.setPen(pen)
        d = s * 0.16
        p.drawLine(QPointF(c.x() - d, c.y() - d), QPointF(c.x() + d, c.y() + d))
        p.drawLine(QPointF(c.x() - d, c.y() + d), QPointF(c.x() + d, c.y() - d))
    elif cat == Category.MISSED_WIN:
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(c.x() - s * 0.24, c.y() - s * 0.06, s * 0.48, s * 0.12), s * 0.04, s * 0.04)
    p.restore()
