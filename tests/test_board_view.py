from __future__ import annotations

import chess
import pytest

pytest.importorskip("PyQt6")
pytestmark = pytest.mark.gui

from PyQt6.QtCore import QPointF, Qt  # noqa: E402


@pytest.fixture
def view(qtbot):
    from chessvision.ui.board_view import BoardView
    from chessvision.ui.theme import load_fonts

    load_fonts()
    v = BoardView()
    v.resize(520, 480)
    v.show()
    qtbot.addWidget(v)
    return v


def test_coordinate_labels_on_edges(view) -> None:
    labels = {(t, chess.square_name(sq), c) for t, sq, c in view.coordinate_labels()}
    assert ("a", "a1", "bottom-right") in labels and ("8", "a8", "top-left") in labels
    view.set_white_bottom(False)
    labels = {(t, chess.square_name(sq), c) for t, sq, c in view.coordinate_labels()}
    assert ("a", "a8", "bottom-right") in labels and ("1", "h1", "top-left") in labels
    # label squares really are on the bottom edge / left edge on screen
    b = view.board_rect()
    for t, sq, corner in view.coordinate_labels():
        r = view.square_rect(sq)
        if corner == "bottom-right":
            assert abs(r.bottom() - b.bottom()) < 1
        else:
            assert abs(r.left() - b.left()) < 1


def test_square_mapping_round_trip(view) -> None:
    for flip in (True, False):
        view.set_white_bottom(flip)
        for sq in chess.SQUARES:
            assert view.square_at(view.square_rect(sq).center()) == sq


def _drag(qtbot, view, frm: int, to: int) -> None:
    from PyQt6.QtTest import QTest

    a = view.square_rect(frm).center().toPoint()
    b = view.square_rect(to).center().toPoint()
    QTest.mousePress(view, Qt.MouseButton.LeftButton, pos=a)
    QTest.mouseMove(view, b)
    QTest.mouseRelease(view, Qt.MouseButton.LeftButton, pos=b)


def test_drag_makes_legal_move_only(qtbot, view) -> None:
    moves = []
    view.move_made.connect(moves.append)
    _drag(qtbot, view, chess.E2, chess.E4)
    _drag(qtbot, view, chess.E2, chess.E5)  # illegal
    _drag(qtbot, view, chess.E7, chess.E5)  # not White's piece
    assert moves == [chess.Move.from_uci("e2e4")]


def test_click_click_move(qtbot, view) -> None:
    from PyQt6.QtTest import QTest

    moves = []
    view.move_made.connect(moves.append)
    QTest.mouseClick(view, Qt.MouseButton.LeftButton, pos=view.square_rect(chess.G1).center().toPoint())
    assert view.selected == chess.G1
    QTest.mouseClick(view, Qt.MouseButton.LeftButton, pos=view.square_rect(chess.F3).center().toPoint())
    assert moves == [chess.Move.from_uci("g1f3")]


def test_promotion_choice(qtbot, view, monkeypatch) -> None:
    view.set_board(chess.Board("8/P6k/8/8/8/8/8/K7 w - - 0 1"))
    monkeypatch.setattr(view, "_ask_promotion",
                        lambda ms, to: next(m for m in ms if m.promotion == chess.KNIGHT))
    moves = []
    view.move_made.connect(moves.append)
    _drag(qtbot, view, chess.A7, chess.A8)
    assert moves == [chess.Move.from_uci("a7a8n")]


def test_edit_mode_emits_edits(qtbot, view) -> None:
    from PyQt6.QtTest import QTest

    edits = []
    view.square_edited.connect(lambda sq, pc: edits.append((sq, pc)))
    view.edit_mode = True
    view.edit_piece = chess.Piece(chess.QUEEN, chess.BLACK)
    QTest.mouseClick(view, Qt.MouseButton.LeftButton, pos=view.square_rect(chess.D4).center().toPoint())
    QTest.mouseClick(view, Qt.MouseButton.RightButton, pos=view.square_rect(chess.E2).center().toPoint())
    assert edits == [(chess.D4, chess.Piece(chess.QUEEN, chess.BLACK)), (chess.E2, None)]


def test_move_animation_and_arrows_render(qtbot, view) -> None:
    b = chess.Board()
    b.push_uci("e2e4")
    view.set_board(b, last_move=b.peek(), animate=b.peek())
    assert view.busy and view._sprites[0].ms == view.MOVE_MS
    qtbot.waitUntil(lambda: not view.busy, timeout=2000)
    view.set_arrows([chess.Move.from_uci("e7e5")])
    img = view.grab().toImage()
    assert not img.isNull()


# --- move animations ------------------------------------------------------------------------

def _play(view, fen: str, uci: str, bot: bool = False) -> chess.Board:
    before = chess.Board(fen)
    view.set_board(before)
    move = chess.Move.from_uci(uci)
    after = before.copy()
    after.push(move)
    view.set_board(after, last_move=move, animate=move, bot=bot)
    return after


def _kinds(view) -> set[tuple[str, int]]:
    return {(s.kind, s.square) for s in view._sprites}


def test_bot_capture_slides_and_fades_taken_piece(view) -> None:
    _play(view, "4k3/8/8/3p4/4P3/8/8/4K3 w - - 0 1", "e4d5", bot=True)
    slide = next(s for s in view._sprites if s.kind == "slide")
    fade = next(s for s in view._sprites if s.kind == "fade")
    assert slide.piece == chess.Piece(chess.PAWN, chess.WHITE) and slide.ms == view.BOT_MS
    assert fade.piece == chess.Piece(chess.PAWN, chess.BLACK) and fade.square == chess.D5
    assert fade.ms == view.CAPTURE_MS


def test_castling_slides_king_and_rook(view) -> None:
    _play(view, "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "e1g1")
    slides = {(s.piece.piece_type, s.square) for s in view._sprites if s.kind == "slide"}
    assert slides == {(chess.KING, chess.G1), (chess.ROOK, chess.F1)}


def test_en_passant_fades_the_passed_pawn(view) -> None:
    _play(view, "4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1", "e5d6")
    assert ("fade", chess.D5) in _kinds(view) and ("slide", chess.D6) in _kinds(view)


def test_promotion_slides_pawn_then_pops_new_piece(view) -> None:
    _play(view, "8/P6k/8/8/8/8/8/K7 w - - 0 1", "a7a8q")
    slide = next(s for s in view._sprites if s.kind == "slide")
    pop = next(s for s in view._sprites if s.kind == "pop")
    assert slide.piece.piece_type == chess.PAWN and pop.piece.piece_type == chess.QUEEN
    assert pop.delay == slide.ms and pop.ms == view.POP_MS


def test_dropped_piece_does_not_slide_again(qtbot, view) -> None:
    moves = []
    view.move_made.connect(moves.append)
    _drag(qtbot, view, chess.E2, chess.E4)
    after = chess.Board()
    after.push(moves[0])
    view.set_board(after, last_move=moves[0], animate=moves[0])
    assert not view.busy  # it is already where it was dropped


def test_animation_queue_never_overlaps(qtbot, view) -> None:
    idle = []
    view.idle.connect(lambda: idle.append(1))
    b1 = _play(view, chess.STARTING_FEN, "e2e4")
    b2 = b1.copy()
    b2.push_uci("e7e5")
    view.set_board(b2, last_move=b2.peek(), animate=b2.peek(), bot=True)
    assert view.board.fen() == b1.fen()  # the bot's move waits for the first animation
    qtbot.waitUntil(lambda: view.board.fen() == b2.fen(), timeout=2000)
    assert view._sprites[0].ms == view.BOT_MS
    qtbot.waitUntil(lambda: not view.busy, timeout=2000)
    assert idle == [1]


def test_plain_set_board_cancels_queued_animations(view) -> None:
    b1 = _play(view, chess.STARTING_FEN, "e2e4")
    assert view.busy
    view.set_board(b1)
    assert not view.busy and view.board.fen() == b1.fen()


def test_reduce_motion_skips_slides_and_shortens_fades(qtbot, view) -> None:
    view.reduce_motion = True
    _play(view, "4k3/8/8/3p4/4P3/8/8/4K3 w - - 0 1", "e4d5", bot=True)
    assert {s.kind for s in view._sprites} == {"fade"}
    assert all(s.ms <= view.REDUCED_MS for s in view._sprites)
    view.set_board(chess.Board())
    _drag(qtbot, view, chess.E2, chess.E5)
    assert [(s.kind, s.ms <= view.REDUCED_MS) for s in view._sprites] == [("flash", True)]


# --- illegal moves ---------------------------------------------------------------------------

def test_illegal_drop_slides_back_and_flashes_target(qtbot, view) -> None:
    moves = []
    view.move_made.connect(moves.append)
    before = view.board.fen()
    _drag(qtbot, view, chess.E2, chess.E5)
    assert moves == [] and view.board.fen() == before
    assert _kinds(view) == {("slide", chess.E2), ("flash", chess.E5)}
    slide = next(s for s in view._sprites if s.kind == "slide")
    flash = next(s for s in view._sprites if s.kind == "flash")
    assert slide.ms == view.ILLEGAL_MS and flash.ms == view.FLASH_MS
    assert slide.start.center() == view.square_rect(chess.E5).center()  # from where it was dropped
    qtbot.waitUntil(lambda: not view.busy, timeout=2000)
    assert view.board.fen() == before


def test_illegal_click_move_flashes_target_only(qtbot, view) -> None:
    from PyQt6.QtTest import QTest

    moves = []
    view.move_made.connect(moves.append)
    QTest.mouseClick(view, Qt.MouseButton.LeftButton, pos=view.square_rect(chess.G1).center().toPoint())
    QTest.mouseClick(view, Qt.MouseButton.LeftButton, pos=view.square_rect(chess.G4).center().toPoint())
    assert moves == [] and _kinds(view) == {("flash", chess.G4)}
    assert view.board.fen() == chess.STARTING_FEN


def test_drop_off_the_board_slides_back(qtbot, view) -> None:
    from PyQt6.QtCore import QPoint
    from PyQt6.QtTest import QTest

    a = view.square_rect(chess.E2).center().toPoint()
    QTest.mousePress(view, Qt.MouseButton.LeftButton, pos=a)
    QTest.mouseMove(view, QPoint(2, 2))
    QTest.mouseRelease(view, Qt.MouseButton.LeftButton, pos=QPoint(2, 2))
    assert _kinds(view) == {("slide", chess.E2)} and view.selected is None


def test_piece_pixmaps_cached(view) -> None:
    from chessvision.ui.pieces import piece_pixmap

    a = piece_pixmap(chess.Piece(chess.KING, chess.WHITE), 60)
    assert a is piece_pixmap(chess.Piece(chess.KING, chess.WHITE), 60)
    assert not a.isNull()
