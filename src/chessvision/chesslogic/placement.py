"""Piece placements as recognised from the screen.

A *placement* is the first field of a FEN (``board_fen``), e.g.
``rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR``. Recognition produces only a
placement; side to move, castling rights, en passant and move counters come
from the game history (see :mod:`chessvision.chesslogic.tracker`).
"""

from __future__ import annotations

import chess

Placement = str

# Square labels used by recognition and training data.
EMPTY = "empty"
PIECE_LABELS: tuple[str, ...] = (
    "wP", "wN", "wB", "wR", "wQ", "wK",
    "bP", "bN", "bB", "bR", "bQ", "bK",
)
ALL_LABELS: tuple[str, ...] = (EMPTY, *PIECE_LABELS)


def label_to_piece(label: str) -> chess.Piece | None:
    if label == EMPTY:
        return None
    if label not in PIECE_LABELS:
        raise ValueError(f"unknown square label {label!r}")
    color = chess.WHITE if label[0] == "w" else chess.BLACK
    return chess.Piece(chess.PIECE_SYMBOLS.index(label[1].lower()), color)


def piece_to_label(piece: chess.Piece | None) -> str:
    if piece is None:
        return EMPTY
    return ("w" if piece.color == chess.WHITE else "b") + piece.symbol().upper()


def labels_to_placement(labels: dict[chess.Square, str]) -> Placement:
    """Convert ``{square: label}`` (missing squares = empty) to a board FEN."""
    board = chess.BaseBoard.empty()
    for square, label in labels.items():
        piece = label_to_piece(label)
        if piece is not None:
            board.set_piece_at(square, piece)
    return board.board_fen()


def placement_to_labels(placement: Placement) -> dict[chess.Square, str]:
    board = chess.BaseBoard(placement)
    return {sq: piece_to_label(board.piece_at(sq)) for sq in chess.SQUARES}


def sanity_problems(placement: Placement) -> list[str]:
    """Return reasons why a placement cannot occur in a real game (empty = plausible).

    Checks only what does not depend on side to move: king counts, pawns on
    the back ranks and impossible piece counts.
    """
    try:
        board = chess.BaseBoard(placement)
    except ValueError as exc:
        return [f"unparseable placement: {exc}"]
    problems: list[str] = []
    for color, name in ((chess.WHITE, "white"), (chess.BLACK, "black")):
        kings = len(board.pieces(chess.KING, color))
        if kings != 1:
            problems.append(f"{name} has {kings} kings")
        pawns = len(board.pieces(chess.PAWN, color))
        if pawns > 8:
            problems.append(f"{name} has {pawns} pawns")
        total = sum(len(board.pieces(pt, color)) for pt in chess.PIECE_TYPES)
        if total > 16:
            problems.append(f"{name} has {total} pieces")
        # Every piece beyond the starting count must be a promoted pawn.
        extra = (
            max(0, len(board.pieces(chess.QUEEN, color)) - 1)
            + max(0, len(board.pieces(chess.ROOK, color)) - 2)
            + max(0, len(board.pieces(chess.BISHOP, color)) - 2)
            + max(0, len(board.pieces(chess.KNIGHT, color)) - 2)
        )
        if extra > 8 - pawns:
            problems.append(f"{name} has more promoted pieces than missing pawns")
    if board.pieces(chess.PAWN, chess.WHITE) & (chess.BB_RANK_1 | chess.BB_RANK_8):
        problems.append("white pawn on first or last rank")
    if board.pieces(chess.PAWN, chess.BLACK) & (chess.BB_RANK_1 | chess.BB_RANK_8):
        problems.append("black pawn on first or last rank")
    return problems


def board_from_placement(
    placement: Placement, turn: chess.Color = chess.WHITE, assume_castling: bool = True
) -> chess.Board:
    """Build a full board when no history exists (first frame or resync).

    Castling rights cannot be read from a picture. With ``assume_castling`` the
    rights are granted wherever king and rook stand on their home squares,
    which is the usual case; after this point rights come from move history.
    """
    board = chess.Board(None)
    board.set_board_fen(placement)
    board.turn = turn
    if assume_castling:
        board.set_castling_fen("KQkq")
        board.castling_rights = board.clean_castling_rights()  # drops rights without king+rook home
    return board
