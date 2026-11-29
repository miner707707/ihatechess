"""Interactive chessboard: drag-and-drop or click-click moves, arrows, eval bar.

* Pieces are drawn from the bundled ChessGlyphs font and cached as pixmaps
  per size, so the board scales cleanly.
* Moves animate through a queue, so two animations never overlap: pieces
  slide, captured pieces fade and shrink, castling slides king and rook,
  promotions pop. Illegal drops slide back and flash the target square red.
  ``reduce_motion`` drops the slides and keeps fades short. Arrows fade in,
  the eval bar glides.
* Edit mode: left-click places the selected palette piece (or erases),
  right-click always erases.
* Flipping only changes the square mapping; nothing is rebuilt.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import chess
from PyQt6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QVariantAnimation, pyqtSignal
from PyQt6.QtGui import (
    QAction, QBrush, QColor, QFont, QIcon, QMouseEvent, QPainter, QPen, QPolygonF, QRadialGradient)
from PyQt6.QtWidgets import QMenu, QSizePolicy, QWidget

from chessvision.engine.score import Score, format_score
from chessvision.ui.geometry import arrow_shape, eval_fraction
from chessvision.ui.theme import ARROWS, BODY_BOLD_FAMILY, BODY_FAMILY, PALETTE, SPACE, TYPE

from chessvision.ui.pieces import DEFAULT_PIECE_SET, board_theme
from chessvision.ui.pieces import piece_pixmap


@dataclass
class _Drag:
    square: chess.Square
    pos: QPointF


@dataclass
class _Sprite:
    """One animated thing. Times in ms from the start of the step."""
    kind: str  # "slide" | "fade" (captured piece) | "pop" (promotion) | "flash" (illegal target)
    square: chess.Square  # where it ends; slides and pops hide this square's static piece
    piece: chess.Piece | None = None
    start: QRectF | None = None  # slide: where the piece starts
    delay: int = 0
    ms: int = 0
    ease: QEasingCurve.Type = QEasingCurve.Type.OutCubic


class BoardView(QWidget):
    move_made = pyqtSignal(object)  # chess.Move
    square_edited = pyqtSignal(int, object)  # square, chess.Piece | None
    idle = pyqtSignal()  # the last queued animation finished

    MOVE_MS = 350  # a move (click-to-move; a dropped piece is already in place)
    BOT_MS = 350  # the bot's move
    ILLEGAL_MS = 200  # illegal drop slides back
    FLASH_MS = 400  # red flash on an illegal target square
    CAPTURE_MS = 250  # captured piece fades and shrinks to 60 %
    POP_MS = 180  # promoted piece pops in after the pawn's slide
    REDUCED_MS = 150  # reduce motion: no slides, fades at most this long

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.board = chess.Board()
        self.white_bottom = True
        self.last_move: chess.Move | None = None
        self.arrows: list[chess.Move] = []
        self.show_arrows = True
        self.interactive = True
        self.edit_mode = False
        self.edit_piece: chess.Piece | None = None
        self.score: Score | None = None
        self.move_badge = None  # Category shown on the last move's target square
        self.show_eval_bar = True
        self.piece_set = DEFAULT_PIECE_SET
        self.theme = board_theme("green")
        self.show_coordinates = True
        self.reduce_motion = False
        self.selected: chess.Square | None = None
        self._drag: _Drag | None = None
        self._press_square: chess.Square | None = None
        # animations: one clock for the running step; the queue holds the steps after it
        self._sprites: list[_Sprite] = []
        self._queue: list[Callable[[], list[_Sprite]]] = []
        self._dropped: chess.Move | None = None
        self._anim = QVariantAnimation(self)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.valueChanged.connect(lambda _v: self.update())
        self._anim.finished.connect(self._next)
        self._arrow_alpha = 1.0
        self._arrow_anim = QVariantAnimation(self)
        self._arrow_anim.setDuration(220)
        self._arrow_anim.valueChanged.connect(lambda v: self._set_attr("_arrow_alpha", float(v)))
        self._bar = 0.5
        self._bar_anim = QVariantAnimation(self)
        self._bar_anim.setDuration(350)
        self._bar_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._bar_anim.valueChanged.connect(lambda v: self._set_attr("_bar", float(v)))
        self.setMouseTracking(True)
        self.setMinimumSize(SPACE(40), SPACE(36))
        sp = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setSizePolicy(sp)

    def _set_attr(self, name: str, value: float) -> None:
        setattr(self, name, value)
        self.update()

    # ----------------------------------------------------------- state
    @property
    def busy(self) -> bool:
        return bool(self._sprites)

    def set_board(self, board: chess.Board, last_move: chess.Move | None = None,
                  animate: chess.Move | None = None, reverse: bool = False, bot: bool = False) -> None:
        """Show ``board``. ``animate``: the move that led here (``reverse``: the move being stepped
        back over), queued behind any running animation. Without it, show ``board`` now."""
        board = board.copy(stack=False)
        self.move_badge = None
        self.selected = None
        self._drag = None
        if animate is None:
            self._anim.stop()
            self._queue.clear()
            self._sprites = []
            self.board, self.last_move = board, last_move
            self.update()
            return

        def step() -> list[_Sprite]:
            prev, self.board, self.last_move = self.board, board, last_move
            return self._move_sprites(board if reverse else prev, animate, reverse, bot)

        self._enqueue(step)

    def _fade_ms(self, ms: int) -> int:
        return min(ms, self.REDUCED_MS) if self.reduce_motion else ms

    def _move_sprites(self, before: chess.Board, move: chess.Move, reverse: bool, bot: bool) -> list[_Sprite]:
        """Sprites for ``move`` played from ``before`` (backwards if ``reverse``)."""
        if not before.is_legal(move):
            return []
        dropped, self._dropped = self._dropped == move and not reverse, None
        ms = self.BOT_MS if bot else self.MOVE_MS
        ease = QEasingCurve.Type.InOutCubic
        mover = before.piece_at(move.from_square)
        assert mover is not None
        slides: list[tuple[chess.Square, chess.Square, chess.Piece]] = []
        out: list[_Sprite] = []
        if before.is_castling(move):
            # ponytail: standard chess only (no Chess960 rook squares)
            rank, king_side = chess.square_rank(move.from_square), before.is_kingside_castling(move)
            rook = before.piece_at(chess.square(7 if king_side else 0, rank))
            assert rook is not None
            slides += [(move.from_square, chess.square(6 if king_side else 2, rank), mover),
                       (chess.square(7 if king_side else 0, rank), chess.square(5 if king_side else 3, rank), rook)]
        else:
            if not dropped:
                slides.append((move.from_square, move.to_square, mover))
            taken_sq = (chess.square(chess.square_file(move.to_square), chess.square_rank(move.from_square))
                        if before.is_en_passant(move) else move.to_square)
            taken = before.piece_at(taken_sq)
            if taken is not None and not reverse:
                out.append(_Sprite("fade", taken_sq, taken, ms=self._fade_ms(self.CAPTURE_MS),
                                   ease=QEasingCurve.Type.InCubic))
        if not self.reduce_motion:
            for frm, to, piece in slides:
                if reverse:
                    frm, to = to, frm
                out.append(_Sprite("slide", to, piece, self.square_rect(frm), ms=ms, ease=ease))
            if move.promotion and not reverse:
                out.append(_Sprite("pop", move.to_square, chess.Piece(move.promotion, mover.color),
                                   delay=0 if dropped else ms, ms=self.POP_MS, ease=QEasingCurve.Type.OutBack))
        return out

    def _enqueue(self, step: Callable[[], list[_Sprite]]) -> None:
        self._queue.append(step)
        if not self.busy:
            self._next()

    def _next(self) -> None:
        """Run queued steps until one animates; emit ``idle`` when an animation ends the queue."""
        was_busy, self._sprites = self.busy, []
        while self._queue and not self._sprites:
            self._sprites = self._queue.pop(0)()
        if self._sprites:
            self._anim.setDuration(max(s.delay + s.ms for s in self._sprites))
            self._anim.start()
        self.update()
        if was_busy and not self._sprites:
            self.idle.emit()

    def _reject(self, frm: chess.Square, to: chess.Square | None, drop: QPointF | None) -> None:
        """Illegal move: nothing changes. A dropped piece slides back; the target flashes red."""
        def step() -> list[_Sprite]:
            out = []
            piece = self.board.piece_at(frm)
            if drop is not None and piece is not None and not self.reduce_motion:
                s = self.square_rect(frm).width()
                out.append(_Sprite("slide", frm, piece, QRectF(drop.x() - s / 2, drop.y() - s / 2, s, s),
                                   ms=self.ILLEGAL_MS))
            if to is not None:
                out.append(_Sprite("flash", to, ms=self._fade_ms(self.FLASH_MS), ease=QEasingCurve.Type.InQuad))
            return out

        self._enqueue(step)

    def set_arrows(self, moves: list[chess.Move]) -> None:
        if moves != self.arrows:
            self.arrows = list(moves)
            self._arrow_anim.stop()
            self._arrow_anim.setDuration(self._fade_ms(220))
            self._arrow_anim.setStartValue(0.0)
            self._arrow_anim.setEndValue(1.0)
            self._arrow_anim.start()
        self.update()

    def set_score(self, score: Score | None) -> None:
        self.score = score
        target = eval_fraction(score)
        self._bar_anim.stop()
        self._bar_anim.setDuration(0 if self.reduce_motion else 350)
        self._bar_anim.setStartValue(self._bar)
        self._bar_anim.setEndValue(target)
        self._bar_anim.start()

    def set_white_bottom(self, white_bottom: bool) -> None:
        self.white_bottom = white_bottom
        self.update()

    # ----------------------------------------------------------- geometry
    def _bar_width(self) -> float:
        return SPACE(3) if self.show_eval_bar else 0.0

    def board_rect(self) -> QRectF:
        gap = SPACE(1)
        bar = self._bar_width()
        side = min(self.width() - bar - gap * (2 if bar else 1), self.height())
        side = max(8 * 8, int(side // 8) * 8)
        x = bar + (gap if bar else 0) + (self.width() - bar - gap - side) / 2
        y = (self.height() - side) / 2
        return QRectF(x, y, side, side)

    def square_rect(self, sq: chess.Square) -> QRectF:
        b = self.board_rect()
        s = b.width() / 8
        f, r = chess.square_file(sq), chess.square_rank(sq)
        col = f if self.white_bottom else 7 - f
        row = 7 - r if self.white_bottom else r
        return QRectF(b.left() + col * s, b.top() + row * s, s, s)

    def square_at(self, pos: QPointF) -> chess.Square | None:
        b = self.board_rect()
        if not b.contains(pos):
            return None
        s = b.width() / 8
        col, row = int((pos.x() - b.left()) // s), int((pos.y() - b.top()) // s)
        col, row = min(col, 7), min(row, 7)
        return chess.square(col, 7 - row) if self.white_bottom else chess.square(7 - col, row)

    def coordinate_labels(self) -> list[tuple[str, chess.Square, str]]:
        """(text, square, corner) for edge labels; corner is 'bottom-right' or 'top-left'."""
        out = []
        bottom_rank = 0 if self.white_bottom else 7
        left_file = 0 if self.white_bottom else 7
        for f in range(8):
            out.append((chess.FILE_NAMES[f], chess.square(f, bottom_rank), "bottom-right"))
        for r in range(8):
            out.append((chess.RANK_NAMES[r], chess.square(left_file, r), "top-left"))
        return out

    # ----------------------------------------------------------- painting
    def paintEvent(self, _e: object) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        b = self.board_rect()
        s = b.width() / 8
        dpr = self.devicePixelRatioF()
        from PyQt6.QtGui import QPainterPath

        clip = QPainterPath()
        clip.addRoundedRect(b, SPACE.radius, SPACE.radius)
        p.save()
        p.setClipPath(clip)
        self._paint_squares(p, s)
        now = {id(sp): self._progress(sp) for sp in self._sprites}
        for sp in self._sprites:
            if sp.kind == "flash" and now[id(sp)] is not None:
                red = QColor(PALETTE.danger)
                red.setAlphaF(0.85 * (1 - now[id(sp)]))
                p.fillRect(self.square_rect(sp.square), red)
        if self.show_coordinates:
            self._paint_coordinates(p, s)
        hide = {sp.square for sp in self._sprites if sp.kind in ("slide", "pop")}
        if self._drag is not None:
            hide.add(self._drag.square)
        for sq, piece in self.board.piece_map().items():
            if sq in hide:
                continue
            p.drawPixmap(self.square_rect(sq).toRect(), piece_pixmap(piece, int(s), dpr, self.piece_set))
        for sp in self._sprites:  # captured pieces: fade out and shrink to 60 % (opacity + scale only)
            t = now[id(sp)] or 0.0
            if sp.kind == "fade" and sp.piece is not None:
                p.setOpacity(1 - t)
                p.drawPixmap(_scaled(self.square_rect(sp.square), 1 - 0.4 * t).toRect(),
                             piece_pixmap(sp.piece, int(s), dpr, self.piece_set))
                p.setOpacity(1.0)
        p.restore()
        self._paint_hints(p, s)
        if self.show_arrows and self.arrows and not self.edit_mode:
            self._paint_arrows(p, b)
        popping = {sp.square for sp in self._sprites if sp.kind == "pop" and now[id(sp)] is not None}
        for sp in self._sprites:
            t = now[id(sp)]
            if sp.kind == "slide" and sp.start is not None and sp.piece and sp.square not in popping:
                a, c, t = sp.start, self.square_rect(sp.square), t or 0.0
                pos = QRectF(a.left() + (c.left() - a.left()) * t, a.top() + (c.top() - a.top()) * t, s, s)
                p.drawPixmap(pos.toRect(), piece_pixmap(sp.piece, int(s), dpr, self.piece_set))
            elif sp.kind == "pop" and sp.piece and t is not None:
                p.drawPixmap(_scaled(self.square_rect(sp.square), 0.8 + 0.2 * t).toRect(),
                             piece_pixmap(sp.piece, int(s), dpr, self.piece_set))
        if self.move_badge is not None and self.last_move is not None and not self.busy:
            from chessvision.ui.icons import category_icon

            r = self.square_rect(self.last_move.to_square)
            size = int(s * 0.38)
            p.drawPixmap(int(r.right() - size * 0.8), int(r.top() - size * 0.2),
                         category_icon(self.move_badge, size, dpr))
        if self._drag is not None:
            piece = self.board.piece_at(self._drag.square)
            if piece is not None:
                big = s * 1.1
                p.drawPixmap(QRectF(self._drag.pos.x() - big / 2, self._drag.pos.y() - big / 2, big, big).toRect(),
                             piece_pixmap(piece, int(big), dpr, self.piece_set))
        if self.show_eval_bar:
            self._paint_eval_bar(p, b)

    def _progress(self, sp: _Sprite) -> float | None:
        """Eased 0..1 progress of ``sp`` now; None before its delay."""
        elapsed = self._anim.currentTime() - sp.delay
        if elapsed < 0:
            return None
        return QEasingCurve(sp.ease).valueForProgress(min(1.0, elapsed / sp.ms) if sp.ms else 1.0)

    def _paint_squares(self, p: QPainter, s: float) -> None:
        light, dark = QColor(self.theme.light), QColor(self.theme.dark)
        hl = QColor(self.theme.highlight)
        hl.setAlphaF(0.5)
        sel = QColor(self.theme.highlight)
        sel.setAlphaF(0.75)
        for sq in chess.SQUARES:
            r = self.square_rect(sq)
            is_light = (chess.square_file(sq) + chess.square_rank(sq)) % 2 == 1
            p.fillRect(r, light if is_light else dark)
            if self.last_move and sq in (self.last_move.from_square, self.last_move.to_square):
                p.fillRect(r, hl)
            if sq == self.selected or (self._drag and sq == self._drag.square):
                p.fillRect(r, sel)
        if self.board.is_check():
            king = self.board.king(self.board.turn)
            if king is not None:
                r = self.square_rect(king)
                g = QRadialGradient(r.center(), s * 0.62)
                g.setColorAt(0.0, QColor(214, 36, 36, 230))
                g.setColorAt(0.55, QColor(214, 36, 36, 120))
                g.setColorAt(1.0, QColor(214, 36, 36, 0))
                p.fillRect(r, QBrush(g))

    def _paint_coordinates(self, p: QPainter, s: float) -> None:
        f = QFont(BODY_BOLD_FAMILY)
        f.setPixelSize(max(9, min(TYPE.caption, int(s * 0.2))))
        p.setFont(f)
        pad = max(2.0, s * 0.05)
        for text, sq, corner in self.coordinate_labels():
            r = self.square_rect(sq).adjusted(pad, pad * 0.5, -pad, -pad * 0.5)
            is_light = (chess.square_file(sq) + chess.square_rank(sq)) % 2 == 1
            p.setPen(QColor(self.theme.dark if is_light else self.theme.light))
            align = (Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom) if corner == "bottom-right" \
                else (Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
            p.drawText(r, align, text)

    def _targets(self) -> set[chess.Square]:
        src = self._drag.square if self._drag else self.selected
        if src is None or self.edit_mode:
            return set()
        return {m.to_square for m in self.board.legal_moves if m.from_square == src}

    def _paint_hints(self, p: QPainter, s: float) -> None:
        dot = QColor(PALETTE.espresso)
        dot.setAlphaF(0.28)
        p.setPen(Qt.PenStyle.NoPen)
        for sq in self._targets():
            r = self.square_rect(sq)
            if self.board.piece_at(sq) is not None:
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(dot, s * 0.08))
                p.drawEllipse(r.center(), s * 0.44, s * 0.44)
                p.setPen(Qt.PenStyle.NoPen)
            else:
                p.setBrush(dot)
                p.drawEllipse(r.center(), s * 0.15, s * 0.15)

    def _paint_arrows(self, p: QPainter, b: QRectF) -> None:
        rect = (b.left(), b.top(), b.width(), b.height())
        outline = QColor(ARROWS.outline)
        outline.setAlphaF(0.75 * self._arrow_alpha)
        for rank in reversed(range(min(3, len(self.arrows)))):
            shape = arrow_shape(self.arrows[rank], rect, self.white_bottom, 0.17)
            color = QColor(ARROWS.colors[rank])
            color.setAlphaF(0.82 * self._arrow_alpha)
            p.setPen(QPen(outline, max(1.0, b.width() / 400), Qt.PenStyle.SolidLine,
                          Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.setBrush(color)
            p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in shape.polygon]))

    def _paint_eval_bar(self, p: QPainter, b: QRectF) -> None:
        w = self._bar_width()
        from PyQt6.QtGui import QPainterPath

        r = QRectF(0, b.top(), w, b.height())
        clip = QPainterPath()
        clip.addRoundedRect(r, SPACE.radius, SPACE.radius)
        p.save()
        p.setClipPath(clip)
        p.setPen(Qt.PenStyle.NoPen)
        p.fillRect(r, QColor("#403D39"))
        white_h = b.height() * self._bar
        wr = QRectF(0, b.bottom() - white_h, w, white_h) if self.white_bottom else QRectF(0, b.top(), w, white_h)
        p.fillRect(wr, QColor("#FFFFFF"))
        p.restore()
        if self.score is None:
            return
        text = format_score(self.score).lstrip("+-")
        f = QFont(BODY_BOLD_FAMILY)
        f.setPixelSize(max(9, int(w * 0.42)))
        p.setFont(f)
        white_ahead = self._bar >= 0.5
        at_bottom = white_ahead == self.white_bottom
        pill = QRectF(1, (b.bottom() - w * 0.9 - 2) if at_bottom else (b.top() + 2), w - 2, w * 0.9)
        p.setPen(QColor("#403D39") if white_ahead else QColor("#FFFFFF"))
        p.drawText(pill, Qt.AlignmentFlag.AlignCenter, text)

    # ----------------------------------------------------------- mouse
    def _own_piece(self, sq: chess.Square) -> bool:
        piece = self.board.piece_at(sq)
        return piece is not None and piece.color == self.board.turn

    def mousePressEvent(self, e: QMouseEvent) -> None:  # noqa: N802
        sq = self.square_at(e.position())
        if sq is None:
            return
        if self.edit_mode:
            if e.button() == Qt.MouseButton.RightButton:
                self.square_edited.emit(sq, None)
            else:
                self.square_edited.emit(sq, self.edit_piece)
            return
        if not self.interactive or e.button() != Qt.MouseButton.LeftButton:
            return
        if self.selected is not None and sq != self.selected and not self._own_piece(sq):
            self._try_move(self.selected, sq)
            return
        if self._own_piece(sq):
            self._drag = _Drag(sq, e.position())
            self._press_square = sq
            self.update()

    def mouseMoveEvent(self, e: QMouseEvent) -> None:  # noqa: N802
        if self._drag is not None:
            self._drag.pos = e.position()
            self.update()
        sq = self.square_at(e.position())
        hover = sq is not None and (self.edit_mode or (self.interactive and self._own_piece(sq)))
        self.setCursor(Qt.CursorShape.PointingHandCursor if hover else Qt.CursorShape.ArrowCursor)

    def mouseReleaseEvent(self, e: QMouseEvent) -> None:  # noqa: N802
        if self._drag is None:
            return
        origin = self._drag.square
        self._drag = None
        target = self.square_at(e.position())
        if target == origin:
            # A click without dragging: select (or unselect) the piece.
            self.selected = None if self.selected == origin else origin
            self.update()
            return
        if target is None:  # dropped off the board
            self.selected = None
            self._reject(origin, None, e.position())
            return
        self._try_move(origin, target, e.position())

    def _try_move(self, frm: chess.Square, to: chess.Square, drop: QPointF | None = None) -> None:
        candidates = [m for m in self.board.legal_moves if m.from_square == frm and m.to_square == to]
        self.selected = None
        if not candidates:
            self._reject(frm, to, drop)
            return
        move = candidates[0]
        if len(candidates) > 1:  # promotion
            move = self._ask_promotion(candidates, to)
            if move is None:
                self.update()
                return
        self._dropped = move if drop is not None else None
        self.move_made.emit(move)

    def _ask_promotion(self, moves: list[chess.Move], to: chess.Square) -> chess.Move | None:
        menu = QMenu(self)
        color = self.board.turn
        chosen: dict[str, chess.Move] = {}
        names = {chess.QUEEN: "Queen", chess.ROOK: "Rook", chess.BISHOP: "Bishop", chess.KNIGHT: "Knight"}
        for pt in (chess.QUEEN, chess.KNIGHT, chess.ROOK, chess.BISHOP):
            mv = next(m for m in moves if m.promotion == pt)
            act = QAction(names[pt], menu)
            act.setIcon(QIcon(piece_pixmap(chess.Piece(pt, color), SPACE(4), 1.0, self.piece_set)))
            act.triggered.connect(lambda _=False, m=mv: chosen.setdefault("m", m))
            menu.addAction(act)
        r = self.square_rect(to)
        menu.exec(self.mapToGlobal(r.bottomLeft().toPoint()))
        return chosen.get("m")


def _scaled(r: QRectF, k: float) -> QRectF:
    """``r`` scaled by ``k`` around its centre."""
    w, h = r.width() * k, r.height() * k
    return QRectF(r.center().x() - w / 2, r.center().y() - h / 2, w, h)


def palette_pieces() -> list[chess.Piece | None]:
    """Pieces offered in edit mode, then None (= eraser)."""
    out: list[chess.Piece | None] = []
    for color in (chess.WHITE, chess.BLACK):
        for pt in (chess.KING, chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN):
            out.append(chess.Piece(pt, color))
    out.append(None)
    return out


__all__ = ["BoardView", "piece_pixmap", "palette_pieces", "BODY_FAMILY"]
