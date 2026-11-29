"""Material counting and a simple static exchange evaluation (SEE)."""

from __future__ import annotations

import chess

VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9,
          chess.KING: 100}


def _value(piece: chess.Piece | None) -> int:
    return 0 if piece is None else VALUES[piece.piece_type]


def see(board: chess.Board, move: chess.Move) -> int:
    """Net material (pawn units) the mover gains on the destination square.

    Positive: wins material; negative: the piece can be won back for less, i.e.
    material is given up. Uses legal recaptures only (pins respected) and the
    least valuable attacker each time; promotions count the new piece.
    """
    if board.is_en_passant(move):
        gained = 1
    else:
        gained = _value(board.piece_at(move.to_square))
    work = board.copy(stack=False)
    work.push(move)
    if move.promotion:
        gained += VALUES[move.promotion] - 1
    return gained - _swap(work, move.to_square)


def _swap(board: chess.Board, square: chess.Square) -> int:
    """Best the side to move can gain by capturing on ``square`` (>= 0, may stand pat)."""
    target = board.piece_at(square)
    if target is None:
        return 0
    captures = [m for m in board.legal_moves if m.to_square == square]
    if not captures:
        return 0
    best = min(captures, key=lambda m: (_value(board.piece_at(m.from_square)), m.promotion or 0))
    board.push(best)
    try:
        gain = _value(target) - _swap(board, square)
    finally:
        board.pop()
    return max(0, gain)


def material_given_up(board: chess.Board, move: chess.Move) -> int:
    """Pawn units the mover loses by exchange on the destination square (>= 0)."""
    return max(0, -see(board, move))


def balance(board: chess.Board, color: chess.Color, pieces_only: bool = False) -> int:
    """Material of ``color`` minus the opponent's (pawn units, kings excluded)."""
    total = 0
    for pt, v in VALUES.items():
        if pt == chess.KING or (pieces_only and pt == chess.PAWN):
            continue
        total += v * (len(board.pieces(pt, color)) - len(board.pieces(pt, not color)))
    return total


def sacrifice_along_line(board: chess.Board, move: chess.Move, pv_after: list[chess.Move],
                         plies: int = 4, max_plies: int = 8, pieces_only: bool = False) -> int:
    """Material the mover is down after ``move`` plus the engine's best reply line.

    Follows ``plies`` moves of the line (longer while captures continue, up
    to ``max_plies``) so a piece that is taken a few moves later, not only on
    the destination square, still counts as sacrificed.
    """
    mover = board.turn
    before = balance(board, mover, pieces_only)
    work = board.copy(stack=False)
    work.push(move)
    for i, m in enumerate(pv_after[:max_plies]):
        if m not in work.legal_moves:
            break
        capture = work.is_capture(m)
        work.push(m)
        # Stop once the line is quiet again, so ordinary trades cancel out.
        if i + 1 >= plies and not capture:
            break
    return max(0, before - balance(work, mover, pieces_only))


def pieces_given_up(board: chess.Board, move: chess.Move, pv_after: list[chess.Move] | None = None) -> int:
    """Value of *pieces* (knight or more) lost without getting a piece back, along the line.

    Catches sacrifices such as a knight for two pawns, where the total material
    loss is only one pawn but a piece was clearly given up.
    """
    moved = board.piece_at(move.from_square)
    # Offered: the moved piece can be won by exchange on its new square, even if the
    # engine's best line declines to take it (declined sacrifices are still sacrifices).
    offered = VALUES[moved.piece_type] if (moved is not None and moved.piece_type != chess.PAWN
                                          and see(board, move) < 0) else 0
    along = sacrifice_along_line(board, move, pv_after, pieces_only=True) if pv_after else 0
    return max(offered, along)


def given_up(board: chess.Board, move: chess.Move, pv_after: list[chess.Move] | None = None) -> int:
    """Best estimate of the material deliberately given up by ``move``."""
    see_loss = material_given_up(board, move)
    if not pv_after:
        return see_loss
    return max(see_loss, sacrifice_along_line(board, move, pv_after))
