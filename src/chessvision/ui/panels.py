"""Right-column widgets: section headings, top moves, move list, summary cards, piece palette."""

from __future__ import annotations

import chess
from PyQt6.QtCore import QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QIcon, QMouseEvent, QPainter, QPen
from PyQt6.QtWidgets import (
    QButtonGroup, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QWidget)

from chessvision.analysis.move_classifier import DISPLAY_ORDER, Category
from chessvision.analysis.review import GameReview
from chessvision.engine.score import format_score
from chessvision.engine.service import PVLine
from chessvision.ui.board_view import palette_pieces
from chessvision.ui.pieces import piece_pixmap
from chessvision.ui.icons import category_icon
from chessvision.ui.theme import (
    ARROWS, BODY_BOLD_FAMILY, BODY_FAMILY, DISPLAY_FAMILY, PALETTE, SPACE, TYPE)


def heading(text: str, number: str | None = None) -> QWidget:
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, SPACE(1), 0, 0)
    lay.setSpacing(SPACE(1))
    if number:
        n = QLabel(number)
        n.setObjectName("caption")
        lay.addWidget(n, 0, Qt.AlignmentFlag.AlignBottom)
    t = QLabel(text.upper())
    t.setObjectName("h2")
    lay.addWidget(t)
    lay.addStretch(1)
    return w


def hrule() -> QFrame:
    f = QFrame()
    f.setObjectName("hrule")
    return f


def _font(family: str, px: int) -> QFont:
    f = QFont(family)
    f.setPixelSize(px)
    return f


class TopMovesView(QWidget):
    """Rows '01 ● Nf3  +0.35  Nf3 Nc6 Bb5…' for the engine's best lines."""

    clicked = pyqtSignal(int)  # rank (1-based)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.lines: list[tuple[str, str, str]] = []  # (san, eval, pv)
        self.depth = 0
        self.message = "Make a move or load a position."
        self.setFixedHeight(self._row_h() * 3)
        self.setMouseTracking(True)

    def count(self) -> int:
        return len(self.lines)

    def set_lines(self, board: chess.Board, lines: list[PVLine], depth: int) -> None:
        self.lines = []
        for ln in lines[:3]:
            pv = board.copy().variation_san(ln.pv[:7]) if ln.pv else ln.san
            self.lines.append((ln.san, format_score(ln.score), pv))
        self.depth = depth
        self.update()

    def set_message(self, text: str) -> None:
        self.lines = []
        self.message = text
        self.update()

    def _row_h(self) -> int:
        return SPACE(5)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(SPACE(40), self._row_h() * 3 + SPACE(3))

    def paintEvent(self, _e: object) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width()
        rh = self._row_h()
        if not self.lines:
            p.setFont(_font(BODY_FAMILY, TYPE.body))
            p.setPen(QColor(PALETTE.muted))
            p.drawText(QRectF(0, 0, w, rh), Qt.AlignmentFlag.AlignVCenter, self.message)
            return
        for i, (san, ev, pv) in enumerate(self.lines):
            y = i * rh
            r = QRectF(0, y, w, rh)
            if i:
                p.setPen(QPen(QColor(PALETTE.cream_deep), 1))
                p.drawLine(r.topLeft(), r.topRight())
            p.setFont(_font(DISPLAY_FAMILY, TYPE.title))
            p.setPen(QColor(PALETTE.espresso))
            p.drawText(QRectF(0, y, SPACE(4), rh), Qt.AlignmentFlag.AlignVCenter, f"{i + 1:02d}")
            p.setPen(QPen(QColor(PALETTE.espresso), 1))
            p.setBrush(QColor(ARROWS.colors[i]))
            p.drawEllipse(QRectF(SPACE(4.5), y + rh / 2 - 6, 12, 12))
            p.setFont(_font(BODY_BOLD_FAMILY, TYPE.body + 2))
            p.drawText(QRectF(SPACE(7), y, SPACE(9), rh), Qt.AlignmentFlag.AlignVCenter, san)
            # eval pill
            pill = QRectF(SPACE(16), y + rh / 2 - 11, SPACE(8), 22)
            positive = not ev.startswith("-") and ev != "0-1"
            p.setPen(QPen(QColor(PALETTE.espresso), 1))
            p.setBrush(QColor("#FFFDF7") if positive else QColor(PALETTE.espresso))
            p.drawRoundedRect(pill, 11, 11)
            p.setPen(QColor(PALETTE.espresso) if positive else QColor(PALETTE.cream))
            p.setFont(_font(BODY_BOLD_FAMILY, TYPE.caption + 1))
            p.drawText(pill, Qt.AlignmentFlag.AlignCenter, ev)
            p.setFont(_font(BODY_FAMILY, TYPE.caption + 1))
            p.setPen(QColor(PALETTE.muted))
            rest = QRectF(SPACE(25), y, w - SPACE(25), rh)
            p.drawText(rest, Qt.AlignmentFlag.AlignVCenter,
                       p.fontMetrics().elidedText(pv, Qt.TextElideMode.ElideRight, int(rest.width())))

    def mousePressEvent(self, e: QMouseEvent) -> None:  # noqa: N802
        i = int(e.position().y() // self._row_h())
        if 0 <= i < len(self.lines):
            self.clicked.emit(i + 1)


class MoveListView(QWidget):
    """Move pairs in a grid; review badges after analysis; click to jump."""

    jump = pyqtSignal(int)  # cursor (number of moves applied)

    COLS = 2

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.sans: list[str] = []
        self.first_move_number = 1
        self.black_first = False
        self.cursor = 0
        self.categories: list[Category | None] = []
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

    def set_moves(self, sans: list[str], start: chess.Board, cursor: int,
                  categories: list[Category] | None = None) -> None:
        self.sans = sans
        self.first_move_number = start.fullmove_number
        self.black_first = start.turn == chess.BLACK
        self.cursor = cursor
        self.categories = list(categories or [])
        self.updateGeometry()
        self.update()

    def _cells(self) -> list[tuple[int, int, int]]:
        """(ply index, row, col) for each move."""
        out = []
        offset = 1 if self.black_first else 0
        for i in range(len(self.sans)):
            k = i + offset
            out.append((i, k // 2, k % 2))
        return out

    def _row_h(self) -> int:
        return SPACE(3.5)

    def sizeHint(self) -> QSize:  # noqa: N802
        rows = (len(self.sans) + (1 if self.black_first else 0) + 1) // 2
        return QSize(SPACE(40), max(1, rows) * self._row_h() + SPACE(1))

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return self.sizeHint()

    def _cell_rect(self, row: int, col: int) -> QRectF:
        num_w = SPACE(5)
        cw = (self.width() - num_w) / 2
        return QRectF(num_w + col * cw, row * self._row_h(), cw, self._row_h())

    def paintEvent(self, _e: object) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.sans:
            p.setFont(_font(BODY_FAMILY, TYPE.body))
            p.setPen(QColor(PALETTE.muted))
            p.drawText(QRectF(0, 0, self.width(), self._row_h()), Qt.AlignmentFlag.AlignVCenter,
                       "No moves yet: drag a piece on the board.")
            return
        rows = (len(self.sans) + (1 if self.black_first else 0) + 1) // 2
        for row in range(rows):
            y = row * self._row_h()
            if row % 2:
                p.fillRect(QRectF(0, y, self.width(), self._row_h()), QColor(PALETTE.cream_deep))
            p.setFont(_font(BODY_FAMILY, TYPE.caption))
            p.setPen(QColor(PALETTE.muted))
            p.drawText(QRectF(SPACE(0.5), y, SPACE(4), self._row_h()), Qt.AlignmentFlag.AlignVCenter,
                       f"{self.first_move_number + row}.")
        dpr = self.devicePixelRatioF()
        for i, row, col in self._cells():
            r = self._cell_rect(row, col)
            current = i == self.cursor - 1
            if current:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(PALETTE.accent))
                p.drawRoundedRect(r.adjusted(2, 2, -2, -2), SPACE.radius - 2, SPACE.radius - 2)
            x = r.left() + SPACE(1)
            cat = self.categories[i] if i < len(self.categories) else None
            if cat is not None:
                size = int(self._row_h() * 0.62)
                p.drawPixmap(int(x), int(r.center().y() - size / 2), category_icon(cat, size, dpr))
                x += size + SPACE(0.75)
            p.setFont(_font(BODY_BOLD_FAMILY if current else BODY_FAMILY, TYPE.body))
            p.setPen(QColor(PALETTE.cream if current else PALETTE.espresso))
            p.drawText(QRectF(x, r.top(), r.right() - x, r.height()), Qt.AlignmentFlag.AlignVCenter, self.sans[i])

    def mousePressEvent(self, e: QMouseEvent) -> None:  # noqa: N802
        for i, row, col in self._cells():
            if self._cell_rect(row, col).contains(e.position()):
                self.jump.emit(i + 1)
                return


class SummaryCards(QWidget):
    """Accuracy per side in display numerals + per-category counts with badges."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.review: GameReview | None = None
        self.setMinimumHeight(SPACE(12))

    def set_review(self, review: GameReview | None) -> None:
        self.review = review
        self.updateGeometry()
        self.update()

    def _cats(self) -> list[Category]:
        if self.review is None:
            return []
        return [c for c in DISPLAY_ORDER if self.review.white.counts[c] or self.review.black.counts[c]]

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(SPACE(40), SPACE(13) + len(self._cats()) * SPACE(4))

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return self.sizeHint()

    def paintEvent(self, _e: object) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width()
        if self.review is None:
            p.setFont(_font(BODY_FAMILY, TYPE.body))
            p.setPen(QColor(PALETTE.muted))
            p.drawText(QRectF(0, 0, w, SPACE(6)), Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextWordWrap,
                       "Play or load a game, then press Review game to grade every move from Blunder to Brilliant.")
            return
        rv = self.review
        col_w = (w - SPACE(18)) / 2
        cols = (SPACE(18), SPACE(18) + col_w)
        # accuracy row
        for (name, side), x in zip((("WHITE", rv.white), ("BLACK", rv.black)), cols):
            p.setFont(_font(BODY_BOLD_FAMILY, TYPE.caption))
            p.setPen(QColor(PALETTE.muted))
            p.drawText(QRectF(x, 0, col_w, SPACE(2.5)), Qt.AlignmentFlag.AlignLeft, name)
            p.setFont(_font(DISPLAY_FAMILY, TYPE.display))
            p.setPen(QColor(PALETTE.espresso))
            acc = f"{side.accuracy:.1f}" if side.accuracy is not None else "–"
            p.drawText(QRectF(x, SPACE(2), col_w, SPACE(7)), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, acc)
            p.setFont(_font(BODY_FAMILY, TYPE.caption))
            p.setPen(QColor(PALETTE.muted))
            est = f"≈{side.estimated_rating} est." if side.estimated_rating else ""
            p.drawText(QRectF(x, SPACE(9), col_w, SPACE(2.5)), Qt.AlignmentFlag.AlignLeft, f"accuracy  {est}")
        p.setFont(_font(DISPLAY_FAMILY, TYPE.title))
        p.setPen(QColor(PALETTE.espresso))
        p.drawText(QRectF(0, SPACE(2), SPACE(17), SPACE(7)), Qt.AlignmentFlag.AlignVCenter, "ACCURACY")
        # category rows
        dpr = self.devicePixelRatioF()
        y = SPACE(13)
        for i, cat in enumerate(self._cats()):
            r = QRectF(0, y, w, SPACE(4))
            if i % 2 == 0:
                p.fillRect(r, QColor(PALETTE.cream_deep))
            size = SPACE(3)
            p.drawPixmap(SPACE(0.75), int(y + SPACE(0.5)), category_icon(cat, size, dpr))
            p.setFont(_font(BODY_BOLD_FAMILY, TYPE.body))
            p.setPen(QColor(PALETTE.espresso))
            p.drawText(QRectF(SPACE(5), y, SPACE(13), SPACE(4)), Qt.AlignmentFlag.AlignVCenter, cat.value)
            for side, x in zip((rv.white, rv.black), cols):
                p.setFont(_font(DISPLAY_FAMILY, TYPE.title - 2))
                p.drawText(QRectF(x, y, col_w, SPACE(4)), Qt.AlignmentFlag.AlignVCenter, str(side.counts[cat]))
            y += SPACE(4)


class PiecePalette(QWidget):
    """Edit mode: choose a piece (or the eraser) to place by clicking squares."""

    chosen = pyqtSignal(object)  # chess.Piece | None

    def __init__(self, parent: QWidget | None = None, piece_set: str = "celtic") -> None:
        super().__init__(parent)
        self.piece_set = piece_set
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(SPACE(0.5))
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self._buttons: list[tuple[QPushButton, chess.Piece | None]] = []
        for i, piece in enumerate(palette_pieces()):
            b = QPushButton()
            b.setObjectName("icon")
            b.setCheckable(True)
            b.setFixedSize(SPACE(5), SPACE(5))
            if piece is None:
                b.setText("⌫")
                b.setToolTip("Eraser (right-click a square also erases)")
            else:
                b.setIcon(QIcon(piece_pixmap(piece, SPACE(4), 1.0, self.piece_set)))
                b.setIconSize(QSize(SPACE(4), SPACE(4)))
                b.setToolTip(chess.piece_name(piece.piece_type).title())
            b.clicked.connect(lambda _=False, pc=piece: self.chosen.emit(pc))
            self.group.addButton(b)
            grid.addWidget(b, i // 6 if piece is not None else 0, i % 6 if piece is not None else 6,
                           1 if piece is not None else 2, 1)
            if i == 0:
                b.setChecked(True)
            self._buttons.append((b, piece))

    def set_piece_set(self, folder: str) -> None:
        self.piece_set = folder
        for b, piece in self._buttons:
            if piece is not None:
                b.setIcon(QIcon(piece_pixmap(piece, SPACE(4), 1.0, folder)))


__all__ = ["heading", "hrule", "TopMovesView", "MoveListView", "SummaryCards", "PiecePalette",
           "BODY_BOLD_FAMILY"]
