"""Smaller widgets: region selector, corner adjustment, position preview, review table."""

from __future__ import annotations

import chess
import numpy as np
from PyQt6.QtCore import QPoint, QPointF, QRect, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QFont, QGuiApplication, QImage, QMouseEvent, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (
    QAbstractItemView, QDialog, QDialogButtonBox, QHeaderView, QLabel, QMenu, QSizePolicy,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from chessvision.analysis.review import GameReview
from chessvision.chesslogic.placement import ALL_LABELS, EMPTY, label_to_piece
from chessvision.config import Region



def bgr_to_qimage(img: np.ndarray) -> QImage:
    rgb = np.ascontiguousarray(img[:, :, ::-1])
    h, w = rgb.shape[:2]
    return QImage(rgb.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()


# --- region selection -----------------------------------------------------------------------

class RegionSelector(QWidget):
    """Full-screen translucent layer on one screen; drag a rectangle over the board."""

    selected = pyqtSignal(object)  # Region in global logical coordinates
    cancelled = pyqtSignal()

    def __init__(self, screen) -> None:  # type: ignore[no-untyped-def]
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setGeometry(screen.geometry())
        self._origin: QPoint | None = None
        self._current: QPoint | None = None

    def paintEvent(self, _e: object) -> None:  # noqa: N802
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(0, 0, 0, 90))
        p.setPen(QColor(255, 255, 255))
        p.setFont(QFont("", 14))
        p.drawText(self.rect().adjusted(0, 30, 0, 0), Qt.AlignmentFlag.AlignHCenter,
                   "Drag a rectangle around the chessboard (include its edges). Esc cancels.")
        if self._origin and self._current:
            r = QRect(self._origin, self._current).normalized()
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
            p.fillRect(r, Qt.GlobalColor.transparent)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
            p.setPen(QPen(QColor(0, 255, 60), 2))
            p.drawRect(r)

    def mousePressEvent(self, e: QMouseEvent) -> None:  # noqa: N802
        self._origin = self._current = e.position().toPoint()
        self.update()

    def mouseMoveEvent(self, e: QMouseEvent) -> None:  # noqa: N802
        if self._origin is not None:
            self._current = e.position().toPoint()
            self.update()

    def mouseReleaseEvent(self, e: QMouseEvent) -> None:  # noqa: N802
        if self._origin is None:
            return
        r = QRect(self._origin, e.position().toPoint()).normalized()
        self._origin = self._current = None
        if r.width() < 64 or r.height() < 64:
            self.update()
            return
        top_left = self.mapToGlobal(r.topLeft())
        self.selected.emit(Region(top_left.x(), top_left.y(), r.width(), r.height()))
        self.close()

    def keyPressEvent(self, e) -> None:  # type: ignore[no-untyped-def]  # noqa: N802
        if e.key() == Qt.Key.Key_Escape:
            self.cancelled.emit()
            self.close()


class RegionSelection:
    """Shows a selector on every screen; the first completed drag wins."""

    def __init__(self, on_done, on_cancel) -> None:  # type: ignore[no-untyped-def]
        self.windows = [RegionSelector(s) for s in QGuiApplication.screens()]
        for w in self.windows:
            w.selected.connect(lambda region: self._finish(on_done, region))
            w.cancelled.connect(lambda: self._finish(on_cancel))
            w.show()
            w.raise_()
            w.activateWindow()

    def _finish(self, cb, *args) -> None:  # type: ignore[no-untyped-def]
        for w in self.windows:
            w.close()
        cb(*args)


# --- manual corner adjustment ----------------------------------------------------------------

class CornerCanvas(QWidget):
    def __init__(self, image: np.ndarray, quad: np.ndarray) -> None:
        super().__init__()
        self.pix = QPixmap.fromImage(bgr_to_qimage(image))
        self.points = [QPointF(float(x), float(y)) for x, y in quad]
        self._drag: int | None = None
        self.setMinimumSize(320, 320)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def _scale(self) -> float:
        return min(self.width() / self.pix.width(), self.height() / self.pix.height())

    def paintEvent(self, _e: object) -> None:  # noqa: N802
        p = QPainter(self)
        s = self._scale()
        p.scale(s, s)
        p.drawPixmap(0, 0, self.pix)
        pen = QPen(QColor(0, 255, 60), 2 / s)
        p.setPen(pen)
        for i in range(4):
            p.drawLine(self.points[i], self.points[(i + 1) % 4])
        # 8x8 grid preview (bilinear between corners)
        pen.setWidthF(1 / s)
        p.setPen(pen)
        tl, tr, br, bl = self.points
        for k in range(1, 8):
            t = k / 8
            p.drawLine(tl + (bl - tl) * t, tr + (br - tr) * t)
            p.drawLine(tl + (tr - tl) * t, bl + (br - bl) * t)
        p.setBrush(QColor(255, 60, 60))
        for pt in self.points:
            p.drawEllipse(pt, 6 / s, 6 / s)

    def mousePressEvent(self, e: QMouseEvent) -> None:  # noqa: N802
        pos = e.position() / self._scale()
        dists = [(pt - pos).manhattanLength() for pt in self.points]
        i = int(np.argmin(dists))
        self._drag = i if dists[i] < 30 / self._scale() else None

    def mouseMoveEvent(self, e: QMouseEvent) -> None:  # noqa: N802
        if self._drag is not None:
            self.points[self._drag] = e.position() / self._scale()
            self.update()

    def mouseReleaseEvent(self, _e: QMouseEvent) -> None:  # noqa: N802
        self._drag = None

    def quad(self) -> list[list[float]]:
        return [[p.x(), p.y()] for p in self.points]


class CornerDialog(QDialog):
    """Drag the four red handles onto the board corners (TL, TR, BR, BL)."""

    def __init__(self, image: np.ndarray, quad: np.ndarray, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Adjust board corners")
        self.canvas = CornerCanvas(image, quad)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Automatic detection failed or is off. Drag the red handles onto the "
                             "four outer corners of the board; the green grid should line up with "
                             "the squares."))
        lay.addWidget(self.canvas, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                                   | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)
        self.resize(640, 680)


# --- position preview with click-to-correct -------------------------------------------------

class BoardPreview(QWidget):
    corrected = pyqtSignal(int, str)  # square, label

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.labels: dict[int, str] = {}
        self.confidence: dict[int, float] = {}
        self.white_bottom = True
        self.threshold = 0.55
        self.setMinimumSize(200, 200)
        self.setToolTip("Detected position. Click a square to correct it; "
                        "red outlines mark low-confidence squares.")

    def set_position(self, labels: dict[int, str], confidence: dict[int, float],
                     white_bottom: bool) -> None:
        self.labels, self.confidence, self.white_bottom = labels, confidence, white_bottom
        self.update()

    def heightForWidth(self, w: int) -> int:  # noqa: N802
        return w

    def _geom(self) -> tuple[float, float, float]:
        side = min(self.width(), self.height())
        return (self.width() - side) / 2, (self.height() - side) / 2, side / 8

    def _square_at(self, x: float, y: float) -> int | None:
        ox, oy, s = self._geom()
        col, row = int((x - ox) // s), int((y - oy) // s)
        if not (0 <= col < 8 and 0 <= row < 8):
            return None
        return chess.square(col, 7 - row) if self.white_bottom else chess.square(7 - col, row)

    def paintEvent(self, _e: object) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        ox, oy, s = self._geom()
        from chessvision.ui.pieces import piece_pixmap

        for row in range(8):
            for col in range(8):
                sq = chess.square(col, 7 - row) if self.white_bottom else chess.square(7 - col, row)
                r = QRectF(ox + col * s, oy + row * s, s, s)
                p.fillRect(r, QColor("#F0D9B5") if (row + col) % 2 == 0 else QColor("#B58863"))
                label = self.labels.get(sq, EMPTY)
                piece = label_to_piece(label) if label != EMPTY else None
                if piece is not None:
                    p.drawPixmap(r.toRect(), piece_pixmap(piece, int(s), self.devicePixelRatioF()))
                if self.confidence.get(sq, 1.0) < self.threshold:
                    p.setPen(QPen(QColor(230, 30, 30), 2))
                    p.drawRect(r.adjusted(1, 1, -1, -1))

    def mousePressEvent(self, e: QMouseEvent) -> None:  # noqa: N802
        sq = self._square_at(e.position().x(), e.position().y())
        if sq is None:
            return
        menu = QMenu(self)
        names = {"empty": "Empty", "wP": "White pawn", "wN": "White knight", "wB": "White bishop",
                 "wR": "White rook", "wQ": "White queen", "wK": "White king", "bP": "Black pawn",
                 "bN": "Black knight", "bB": "Black bishop", "bR": "Black rook", "bQ": "Black queen",
                 "bK": "Black king"}
        for label in ALL_LABELS:
            act = QAction(f"{chess.square_name(sq)}: {names[label]}", menu)
            act.setCheckable(True)
            act.setChecked(self.labels.get(sq) == label)
            act.triggered.connect(lambda _=False, lb=label: self.corrected.emit(sq, lb))
            menu.addAction(act)
        menu.exec(e.globalPosition().toPoint())


# --- review table -----------------------------------------------------------------------------

class ReviewTable(QTableWidget):
    HEADERS = ["#", "Move", "Eval before", "Eval after", "CPL", "Category"]

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(0, len(self.HEADERS), parent)
        self.setHorizontalHeaderLabels(self.HEADERS)
        self.verticalHeader().setVisible(False)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.horizontalHeader().setStretchLastSection(True)

    def show_review(self, review: GameReview) -> None:
        from PyQt6.QtGui import QIcon

        from chessvision.ui.icons import category_icon, symbol_color
        from chessvision.ui.theme import CATEGORY_COLORS

        self.setAlternatingRowColors(True)
        self.setRowCount(len(review.rows))
        for i, row in enumerate(review.rows):
            cells = row.as_cells()
            for j, text in enumerate(cells):
                item = QTableWidgetItem(text)
                if 2 <= j <= 4:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if j == len(cells) - 1:
                    item.setIcon(QIcon(category_icon(row.category, 18)))
                    item.setBackground(QColor(CATEGORY_COLORS[row.category]))
                    item.setForeground(QColor(symbol_color(row.category)))
                self.setItem(i, j, item)

