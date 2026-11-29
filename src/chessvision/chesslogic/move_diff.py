"""Infer the move(s) played between two recognised placements.

Instead of pattern-matching changed squares (fragile for castling, en passant
and promotion), every legal move from the known position is tried and the one
whose resulting placement equals the observed placement wins. Because the
search runs on a full :class:`chess.Board`, castling, en passant (the captured
pawn disappears from a third square) and promotion (the pawn becomes the piece
seen on the last rank) fall out naturally, and the move is legal by
construction.

If the capture loop missed a frame, two plies may have happened between
observations; :func:`find_move_sequence` searches up to ``max_plies`` deep.
"""

from __future__ import annotations

import logging

import chess

from chessvision.chesslogic.placement import Placement

log = logging.getLogger(__name__)


def changed_squares(before: Placement, after: Placement) -> set[chess.Square]:
    a = chess.BaseBoard(before)
    b = chess.BaseBoard(after)
    return {sq for sq in chess.SQUARES if a.piece_at(sq) != b.piece_at(sq)}


def find_move(board: chess.Board, target: Placement) -> chess.Move | None:
    """Return the single legal move that turns ``board`` into ``target``, if any."""
    for move in board.legal_moves:
        board.push(move)
        try:
            if board.board_fen() == target:
                return move
        finally:
            board.pop()
    return None


def find_move_sequence(
    board: chess.Board, target: Placement, max_plies: int = 2
) -> list[chess.Move] | None:
    """Shortest legal move sequence (<= ``max_plies``) from ``board`` to ``target``.

    Returns ``[]`` if the placement is unchanged and ``None`` if no sequence
    exists. When several sequences of the same length fit (rare), the first in
    move-generation order is returned and the ambiguity is logged.
    """
    if board.board_fen() == target:
        return []
    work = board.copy(stack=False)
    target_pieces = chess.BaseBoard(target)
    for depth in range(1, max_plies + 1):
        found = _search(work, target, target_pieces, depth)
        if found:
            if len(found) > 1:
                log.debug("ambiguous %d-ply sequence to %s; using first", depth, target)
            return found[0]
    return None


def _search(
    board: chess.Board, target: Placement, target_pieces: chess.BaseBoard, depth: int
) -> list[list[chess.Move]]:
    results: list[list[chess.Move]] = []
    for move in board.legal_moves:
        board.push(move)
        try:
            if depth == 1:
                if board.board_fen() == target:
                    results.append([move])
            elif _could_reach(board, target_pieces, depth - 1):
                for tail in _search(board, target, target_pieces, depth - 1):
                    results.append([move, *tail])
        finally:
            board.pop()
        if len(results) > 1:
            break
    return results


def _could_reach(board: chess.Board, target: chess.BaseBoard, plies: int) -> bool:
    """Cheap pruning: one ply changes at most 4 squares (castling)."""
    diff = sum(1 for sq in chess.SQUARES if board.piece_at(sq) != target.piece_at(sq))
    return diff <= 4 * plies
