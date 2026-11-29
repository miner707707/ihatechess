"""Animated loading screens: photo slideshow, hopping knight, fun facts, name ticker.

Used for the start-up splash (:class:`SplashScreen`) and while a game is being
analysed (:class:`LoadingDialog`). Everything is painted with QPainter from a
single ~30 fps timer, so there are no extra dependencies.
"""

from __future__ import annotations

import math
import random
import time
from collections.abc import Callable
from dataclasses import dataclass

from PyQt6.QtCore import QElapsedTimer, QPointF, QPropertyAnimation, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QMouseEvent, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import QDialog, QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from chessvision.funfacts import FactCycler
from chessvision.gallery import Picture
from chessvision.ui.theme import (
    BODY_BOLD_FAMILY, BODY_FAMILY, DISPLAY_FAMILY, PALETTE, PIECE_FAMILY, SPACE, TYPE, brand_file)

FPS_MS = 33
GLYPHS_BLACK = "♚♛♜♝♞♟"
GLYPHS_WHITE = "♔♕♖♗♘♙"


def _font(family: str, px: int, bold: bool = False) -> QFont:
    f = QFont(family)
    f.setPixelSize(px)
    f.setBold(bold)
    return f


def _c(hex_color: str, alpha: float = 1.0) -> QColor:
    c = QColor(hex_color)
    c.setAlphaF(max(0.0, min(1.0, alpha)))
    return c


def ease_in_out(u: float) -> float:
    return 0.5 - 0.5 * math.cos(math.pi * max(0.0, min(1.0, u)))


class Animated(QWidget):
    """Base: repaints from a timer and exposes elapsed seconds (``self.t``)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._clock = QElapsedTimer()
        self._clock.start()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.update)
        self._timer.start(FPS_MS)
        self._time_override: float | None = None

    @property
    def t(self) -> float:
        if self._time_override is not None:
            return self._time_override
        return self._clock.elapsed() / 1000.0

    def set_time(self, t: float | None) -> None:
        """Freeze the animation at ``t`` seconds (screenshots, tests)."""
        self._time_override = t
        self.update()

    def stop(self) -> None:
        self._timer.stop()


# ----------------------------------------------------------------- slideshow
@dataclass
class _Slide:
    pixmap: QPixmap
    caption: str
    credit: str = ""


class SlideshowView(Animated):
    """Photos with a slow 'Ken Burns' zoom/pan and crossfades; falling pieces if empty."""

    SLIDE_S = 5.5
    FADE_S = 1.1
    ZOOM = 0.14

    def __init__(self, pictures: list[Picture], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.slides = []
        for pic in pictures:
            pm = QPixmap(str(pic.path))
            if not pm.isNull():
                self.slides.append(_Slide(pm, pic.caption, pic.credit))
        rng = random.Random(7)
        self._particles = [(rng.random(), rng.uniform(0.5, 1.0), rng.uniform(-1, 1), rng.random(),
                            rng.choice(GLYPHS_BLACK + GLYPHS_WHITE)) for _ in range(26)]
        self.setMinimumSize(200, 200)

    def current_index(self) -> int:
        return int(self.t // self.SLIDE_S) % len(self.slides) if self.slides else -1

    def paintEvent(self, _e: object) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        rect = QRectF(self.rect())
        clip = QPainterPath()
        clip.addRoundedRect(rect, SPACE.radius, SPACE.radius)
        p.setClipPath(clip)
        p.fillRect(rect, _c(PALETTE.espresso))
        if self.slides:
            self._paint_slides(p, rect)
        else:
            self._paint_falling_pieces(p, rect)
        p.setClipping(False)
        p.setPen(QPen(_c(PALETTE.espresso), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), SPACE.radius, SPACE.radius)

    def _paint_slides(self, p: QPainter, rect: QRectF) -> None:
        n = len(self.slides)
        t = self.t
        idx = int(t // self.SLIDE_S)
        local = t - idx * self.SLIDE_S
        cur = idx % n
        if n > 1 and local < self.FADE_S:
            prev = (idx - 1) % n
            self._draw_kenburns(p, rect, prev, idx - 1, local + self.SLIDE_S, 1.0)
            self._draw_kenburns(p, rect, cur, idx, local, ease_in_out(local / self.FADE_S))
        else:
            self._draw_kenburns(p, rect, cur, idx, local, 1.0)
        alpha = min(1.0, local / 0.6) if n > 1 else 1.0
        caption = self.slides[cur].caption
        if caption:
            self._draw_caption(p, rect, caption, alpha)
        # Photo credits are listed in Settings → About instead of over the picture.

    def _draw_kenburns(self, p: QPainter, rect: QRectF, i: int, seq: int, local: float,
                       opacity: float) -> None:
        pm = self.slides[i].pixmap
        u = local / (self.SLIDE_S + self.FADE_S)
        zoom = 1.0 + self.ZOOM * u if seq % 2 == 0 else 1.0 + self.ZOOM * (1 - u)
        # Source rectangle that "covers" the target, shrunk by zoom, panned diagonally.
        scale = max(rect.width() / pm.width(), rect.height() / pm.height())
        sw, sh = rect.width() / scale / zoom, rect.height() / scale / zoom
        slack_x, slack_y = pm.width() - sw, pm.height() - sh
        direction = 1 if (seq // 2) % 2 == 0 else -1
        fx = 0.5 + direction * 0.35 * (u - 0.5)
        fy = 0.35 + 0.2 * u  # drift down slightly: faces tend to be near the top
        src = QRectF(slack_x * fx, slack_y * fy, sw, sh)
        p.setOpacity(opacity)
        p.drawPixmap(rect, pm, src)
        p.setOpacity(1.0)

    def _draw_caption(self, p: QPainter, rect: QRectF, text: str, alpha: float) -> None:
        font = _font(BODY_BOLD_FAMILY, TYPE.body)
        fm = QFontMetricsF(font)
        pad = SPACE(1)
        w = fm.horizontalAdvance(text) + 2 * pad + SPACE(1.5)
        h = fm.height() + pad
        box = QRectF(rect.left() + SPACE(2), rect.bottom() - SPACE(2) - h, w, h)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c(PALETTE.espresso, 0.85 * alpha))
        p.drawRoundedRect(box, h / 2, h / 2)
        p.setBrush(_c(PALETTE.highlight, alpha))
        p.drawEllipse(QPointF(box.left() + pad + 3, box.center().y()), 3, 3)
        p.setFont(font)
        p.setPen(_c(PALETTE.cream, alpha))
        p.drawText(box.adjusted(pad + SPACE(1.2), 0, 0, 0), Qt.AlignmentFlag.AlignVCenter, text)

    def _paint_falling_pieces(self, p: QPainter, rect: QRectF) -> None:
        t = self.t
        size = rect.width() / 7
        for x0, speed, spin, phase, glyph in self._particles:
            y = ((phase + t * speed * 0.12) % 1.25) - 0.15
            x = x0 + 0.04 * math.sin(t * 0.8 + phase * 6)
            p.save()
            p.translate(rect.left() + x * rect.width(), rect.top() + y * rect.height())
            p.rotate(spin * 60 * t + phase * 360)
            p.setFont(_font(PIECE_FAMILY, int(size * (0.6 + speed * 0.5))))
            p.setPen(_c(PALETTE.cream, 0.25 + 0.55 * speed))
            p.drawText(QRectF(-size, -size, 2 * size, 2 * size), Qt.AlignmentFlag.AlignCenter, glyph)
            p.restore()


# ----------------------------------------------------------------- knight loader
class KnightLoader(Animated):
    """A knight hopping around a 4x4 mini board in L-shapes."""

    CYCLE = [(0, 0), (1, 2), (3, 3), (2, 1)]  # closed knight cycle on 4x4
    HOP_S = 0.62

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(SPACE(11), SPACE(11))

    def paintEvent(self, _e: object) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = self.width() / 4
        n = len(self.CYCLE)
        step = int(self.t // self.HOP_S)
        u = (self.t % self.HOP_S) / self.HOP_S
        a, b = self.CYCLE[step % n], self.CYCLE[(step + 1) % n]
        for r in range(4):
            for c in range(4):
                col = PALETTE.board_light if (r + c) % 2 == 0 else PALETTE.board_dark
                p.fillRect(QRectF(c * s, r * s, s, s), _c(col))
        for sq, alpha in ((a, 0.55 * (1 - u)), (b, 0.55 * u)):
            p.fillRect(QRectF(sq[0] * s, sq[1] * s, s, s), _c(PALETTE.highlight, alpha))
        e = ease_in_out(u)
        x = (a[0] + (b[0] - a[0]) * e + 0.5) * s
        y = (a[1] + (b[1] - a[1]) * e + 0.5) * s - math.sin(math.pi * u) * s * 0.7
        shadow_y = (a[1] + (b[1] - a[1]) * e + 0.85) * s
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c(PALETTE.espresso, 0.25 * (1 - 0.5 * math.sin(math.pi * u))))
        p.drawEllipse(QPointF(x, shadow_y), s * 0.3, s * 0.09)
        font = _font(PIECE_FAMILY, int(s * 1.35))
        p.setFont(font)
        box = QRectF(x - s, y - s * 0.78, 2 * s, s * 1.5)
        p.setPen(_c(PALETTE.cream))
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            p.drawText(box.translated(dx, dy), Qt.AlignmentFlag.AlignCenter, "♞")
        p.setPen(_c(PALETTE.espresso))
        p.drawText(box, Qt.AlignmentFlag.AlignCenter, "♞")
        p.setPen(QPen(_c(PALETTE.espresso), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1))


# ----------------------------------------------------------------- progress
class ProgressLine(Animated):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.fraction: float | None = None
        self._shown = 0.0
        self.setFixedHeight(SPACE(0.75))

    def set_fraction(self, value: float | None) -> None:
        self.fraction = None if value is None else max(0.0, min(1.0, value))

    def paintEvent(self, _e: object) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c(PALETTE.cream_deep))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        p.setBrush(_c(PALETTE.accent))
        if self.fraction is None:
            w = r.width() * 0.28
            x = (self.t * 0.6 % 1.4 - 0.2) * r.width()
            p.drawRoundedRect(QRectF(x, 0, w, r.height()).intersected(r), r.height() / 2, r.height() / 2)
        else:
            self._shown += (self.fraction - self._shown) * 0.2  # glide towards the target
            p.drawRoundedRect(QRectF(0, 0, r.width() * self._shown, r.height()),
                              r.height() / 2, r.height() / 2)


# ----------------------------------------------------------------- facts
class FactCard(Animated):
    SHOW_S = 6.5
    FADE_S = 0.5

    def __init__(self, cycler: FactCycler | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.cycler = cycler or FactCycler()
        self._index = -1
        self.text = ""
        self.setMinimumHeight(SPACE(12))

    def _sync(self) -> float:
        idx = int(self.t // self.SHOW_S)
        while self._index < idx:
            self._index += 1
            self.text = self.cycler.next()
        local = self.t - idx * self.SHOW_S
        fade_in = min(1.0, local / self.FADE_S)
        fade_out = min(1.0, (self.SHOW_S - local) / self.FADE_S)
        return ease_in_out(min(fade_in, fade_out))

    def paintEvent(self, _e: object) -> None:  # noqa: N802
        alpha = self._sync()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(_c(PALETTE.espresso, 0.25), 1))
        p.setBrush(_c(PALETTE.cream_deep))
        p.drawRoundedRect(r, SPACE.radius, SPACE.radius)
        is_tip = self.text.startswith(("Tip:", "Fair play:"))
        label = "TIP" if is_tip else "DID YOU KNOW?"
        body = self.text.split(":", 1)[1].strip() if is_tip else self.text
        p.setFont(_font(DISPLAY_FAMILY, TYPE.title - 4))
        p.setPen(_c(PALETTE.accent, alpha))
        inner = r.adjusted(SPACE(2), SPACE(1.5), -SPACE(2), -SPACE(1.5))
        p.drawText(inner, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft, label)
        p.setFont(_font(BODY_FAMILY, TYPE.title - 2))
        p.setPen(_c(PALETTE.espresso, alpha))
        p.drawText(inner.adjusted(0, SPACE(4), 0, -SPACE(2)),
                   Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap, body)
        # countdown to the next fact
        frac = (self.t % self.SHOW_S) / self.SHOW_S
        track = QRectF(inner.left(), inner.bottom() - 3, inner.width(), 3)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c(PALETTE.espresso, 0.12))
        p.drawRoundedRect(track, 1.5, 1.5)
        p.setBrush(_c(PALETTE.accent, 0.8))
        p.drawRoundedRect(QRectF(track.left(), track.top(), track.width() * frac, 3), 1.5, 1.5)


# ----------------------------------------------------------------- ticker
class NameTicker(Animated):
    SPEED = 55.0  # px per second

    def __init__(self, names: list[str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.names = names
        self.setFixedHeight(SPACE(5))

    def paintEvent(self, _e: object) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        p.fillRect(r, _c(PALETTE.espresso))
        font = _font(DISPLAY_FAMILY, TYPE.title)
        p.setFont(font)
        fm = QFontMetricsF(font)
        sep = "     ♟     "
        text = sep.join(n.upper() for n in self.names) + sep
        width = fm.horizontalAdvance(text)
        if width <= 0:
            return
        x = -((self.t * self.SPEED) % width)
        p.setPen(_c(PALETTE.cream))
        while x < r.width():
            p.drawText(QRectF(x, 0, width + 2, r.height()), Qt.AlignmentFlag.AlignVCenter, text)
            x += width


# ----------------------------------------------------------------- composed panel
class LoadingPanel(QWidget):
    cancel_requested = pyqtSignal()

    def __init__(self, pictures: list[Picture], banner: list[str], title: str = "IHATECHESS",
                 subtitle: str = "CHESS ANALYSIS", cancellable: bool = False,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAutoFillBackground(True)
        pal = self.palette()
        pal.setColor(self.backgroundRole(), _c(PALETTE.cream))
        self.setPalette(pal)
        self.slideshow = SlideshowView(pictures)
        self.knight = KnightLoader()
        self.progress = ProgressLine()
        self.facts = FactCard()
        self.ticker = NameTicker(banner)
        self.title = title
        self.subtitle = subtitle
        self.status = "Loading…"

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(SPACE(2))
        right.addSpacing(SPACE(12))  # room for the painted title
        row = QHBoxLayout()
        row.setSpacing(SPACE(2))
        row.addWidget(self.knight)
        self._status_host = QWidget()
        self._status_host.setMinimumHeight(SPACE(11))
        row.addWidget(self._status_host, 1)
        right.addLayout(row)
        right.addWidget(self.progress)
        right.addWidget(self.facts, 1)
        self.cancel_button: QPushButton | None = None
        if cancellable:
            self.cancel_button = QPushButton("Cancel")
            self.cancel_button.setCursor(Qt.CursorShape.PointingHandCursor)
            self.cancel_button.setStyleSheet(
                f"QPushButton{{background:{PALETTE.cream};color:{PALETTE.espresso};"
                f"border:1px solid {PALETTE.espresso};border-radius:{SPACE.radius}px;"
                f"padding:{SPACE(1)}px {SPACE(3)}px;font-family:'{BODY_BOLD_FAMILY}';"
                f"font-size:{TYPE.body}px;}}"
                f"QPushButton:hover{{background:{PALETTE.cream_deep};}}")
            self.cancel_button.clicked.connect(self.cancel_requested.emit)
            right.addWidget(self.cancel_button, 0, Qt.AlignmentFlag.AlignRight)

        body = QHBoxLayout()
        body.setContentsMargins(SPACE(3), SPACE(3), SPACE(3), SPACE(2))
        body.setSpacing(SPACE(4))
        body.addWidget(self.slideshow, 5)
        body.addLayout(right, 6)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addLayout(body, 1)
        outer.addWidget(self.ticker)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.update)
        self._timer.start(FPS_MS * 3)

    def set_status(self, text: str, fraction: float | None = None) -> None:
        self.status = text
        self.progress.set_fraction(fraction)
        self.update()

    def set_time(self, t: float | None) -> None:
        for w in (self.slideshow, self.knight, self.progress, self.facts, self.ticker):
            w.set_time(t)

    def stop(self) -> None:
        for w in (self.slideshow, self.knight, self.progress, self.facts, self.ticker):
            w.stop()
        self._timer.stop()

    def paintEvent(self, _e: object) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        x0 = self.facts.geometry().left()
        top = SPACE(3)
        p.setFont(_font(DISPLAY_FAMILY, TYPE.display))
        fm = QFontMetricsF(p.font())
        logo = _logo(int(fm.height()))
        if logo is not None:
            p.drawPixmap(int(x0), int(top), logo)
            x_text = x0 + logo.width() + SPACE(1.5)
        else:
            x_text = x0
        draw_wordmark(p, QPointF(x_text, top + fm.ascent()), self.title)
        p.setFont(_font(DISPLAY_FAMILY, TYPE.title))
        p.setPen(_c(PALETTE.accent))
        p.drawText(QPointF(x_text + 2, top + fm.height() + SPACE(2.5)), self.subtitle)
        # divider between the photo and the text column
        div_x = self.slideshow.geometry().right() + SPACE(2)
        p.setPen(QPen(_c(PALETTE.espresso), 1))
        p.drawLine(QPointF(div_x, SPACE(3)), QPointF(div_x, self.ticker.geometry().top() - SPACE(2)))
        # status text next to the knight
        sr = QRectF(self._status_host.geometry())
        p.setFont(_font(BODY_BOLD_FAMILY, TYPE.body + 1))
        p.setPen(_c(PALETTE.espresso))
        p.drawText(sr.adjusted(0, 0, 0, -sr.height() / 2), Qt.AlignmentFlag.AlignBottom, self.status)
        p.setFont(_font(BODY_FAMILY, TYPE.caption))
        p.setPen(_c(PALETTE.muted))
        p.drawText(sr.adjusted(0, sr.height() / 2 + 2, 0, 0), Qt.AlignmentFlag.AlignTop,
                   "Fan tribute: not affiliated with the people pictured.")


_LOGO_CACHE: dict[int, QPixmap] = {}


def _logo(size: int) -> QPixmap | None:
    if size not in _LOGO_CACHE:
        pm = QPixmap(str(brand_file("logo.png")))
        if pm.isNull():
            return None
        _LOGO_CACHE[size] = pm.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio,
                                      Qt.TransformationMode.SmoothTransformation)
    return _LOGO_CACHE[size]


def draw_wordmark(p: QPainter, baseline: QPointF, text: str = "IHATECHESS") -> float:
    """Draw the wordmark with "HATE" in red; returns the width drawn."""
    fm = QFontMetricsF(p.font())
    parts = [(text, PALETTE.espresso)]
    i = text.upper().find("HATE")
    if i >= 0:
        parts = [(text[:i], PALETTE.espresso), (text[i:i + 4], PALETTE.danger), (text[i + 4:], PALETTE.espresso)]
    x = baseline.x()
    for chunk, color in parts:
        p.setPen(_c(color))
        p.drawText(QPointF(x, baseline.y()), chunk)
        x += fm.horizontalAdvance(chunk)
    return x - baseline.x()


# ----------------------------------------------------------------- windows
class SplashScreen(QWidget):
    """Frameless start-up window. Click it to skip the minimum display time."""

    clicked = pyqtSignal()

    def __init__(self, pictures: list[Picture], banner: list[str]) -> None:
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.SplashScreen)
        self.setWindowTitle("Ihatechess")
        self.panel = LoadingPanel(pictures, banner)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(1, 1, 1, 1)
        lay.addWidget(self.panel)
        self.setStyleSheet(f"SplashScreen{{background:{PALETTE.espresso};}}")
        self.resize(SPACE(108), SPACE(64))
        self._fade: QPropertyAnimation | None = None

    def center_on_screen(self) -> None:
        screen = self.screen()
        if screen is not None:
            g = screen.availableGeometry()
            self.move(g.center().x() - self.width() // 2, g.center().y() - self.height() // 2)

    def set_status(self, text: str, fraction: float | None = None) -> None:
        self.panel.set_status(text, fraction)

    def mousePressEvent(self, _e: QMouseEvent) -> None:  # noqa: N802
        self.clicked.emit()

    def fade_out(self, done: Callable[[], None], ms: int = 350) -> None:
        anim = QPropertyAnimation(self, b"windowOpacity", self)
        anim.setDuration(ms)
        anim.setStartValue(1.0)
        anim.setEndValue(0.0)

        def finished() -> None:
            self.panel.stop()
            self.close()
            done()

        anim.finished.connect(finished)
        anim.start()
        self._fade = anim


class LoadingDialog(QDialog):
    """Non-blocking 'analysing your game' window with progress and Cancel."""

    def __init__(self, pictures: list[Picture], banner: list[str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Analysing your game…")
        self.panel = LoadingPanel(pictures, banner, title="ANALYSING", subtitle="YOUR GAME",
                                  cancellable=True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.panel)
        self.resize(SPACE(108), SPACE(64))

    def set_progress(self, done: int, total: int) -> None:
        frac = done / total if total else None
        self.panel.set_status(f"Position {done} of {total}", frac)

    def closeEvent(self, e) -> None:  # type: ignore[no-untyped-def]  # noqa: N802
        self.panel.stop()
        super().closeEvent(e)


def pump_until(app, condition: Callable[[], bool], timeout: float = 60.0) -> bool:  # type: ignore[no-untyped-def]
    """Keep animations running while waiting for ``condition`` (GUI thread)."""
    end = time.monotonic() + timeout
    while not condition():
        if time.monotonic() > end:
            return False
        app.processEvents()
        time.sleep(0.01)
    return True
