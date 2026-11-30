"""Moments: the mistakes in a reviewed game, each with a concrete reason read off the board (no Qt).

The engine says *how much* a move cost; this module says *why* in terms a player can use: a piece left
hanging, a mate allowed or missed, material missed, or (when none of those) a positional slip.
"""

from __future__ import annotations

from dataclasses import dataclass

import chess

from chessvision.analysis.move_classifier import Category
from chessvision.analysis.review import MoveRow

MISTAKES = {Category.BLUNDER, Category.MISTAKE, Category.MISS, Category.MISSED_WIN}  # inaccuracies are noise
VALUE = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}
OPENING_PLIES = 20  # a move in the first 10 moves counts as an opening moment
ENDGAME_PIECES = 6  # at most this many non-pawn, non-king pieces left = endgame


@dataclass(frozen=True)
class Moment:
    ply: int
    move_number: int
    mover: chess.Color
    san: str
    best_san: str
    category: Category
    kind: str  # hung_piece | allowed_mate | missed_mate | missed_material | positional
    phase: str  # opening | middlegame | endgame
    cp_loss: int
    piece: str = ""  # hung piece's name, for hung_piece
    square: str = ""
    fen_before: str = ""  # the position to train on: find best_san here


def _phase(board: chess.Board, ply: int) -> str:
    if ply < OPENING_PLIES:
        return "opening"
    officers = sum(len(board.pieces(t, c)) for t in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN)
                   for c in chess.COLORS)
    return "endgame" if officers <= ENDGAME_PIECES else "middlegame"


def _hung(board: chess.Board, mover: chess.Color, move: chess.Move, captured: int | None, reply_san: str
          ) -> tuple[str, str] | None:
    """The mover's piece the opponent can now win: attacked and undefended, or attacked by something cheaper.

    Confirmed by the engine when its best reply is known (``reply_san`` must capture that piece), and never
    reported for an even trade (the move itself captured something worth at least as much on that square).
    """
    loose: dict[chess.Square, int] = {}
    for sq, piece in board.piece_map().items():
        if piece.color != mover or piece.piece_type == chess.KING:
            continue
        attackers = board.attackers(not mover, sq)
        if not attackers:
            continue
        cheapest = min(VALUE[board.piece_type_at(a)] for a in attackers)  # type: ignore[index]
        if not board.attackers(mover, sq) or cheapest < VALUE[piece.piece_type]:
            if not (sq == move.to_square and captured is not None and VALUE[captured] >= VALUE[piece.piece_type]):
                loose[sq] = VALUE[piece.piece_type]
    if reply_san:
        try:
            reply = board.parse_san(reply_san)
        except ValueError:
            return None
        target = reply.to_square if board.is_capture(reply) else None
        if target not in loose:
            return None  # the engine would not take it: something else was wrong with the move
    elif loose:
        target = max(loose, key=loose.__getitem__)
    else:
        return None
    return chess.piece_name(board.piece_type_at(target)), chess.square_name(target)  # type: ignore[arg-type]


def _wins_material(board: chess.Board, move: chess.Move) -> bool:
    """A capture that wins something: the victim is undefended, or worth more than the capturing piece."""
    if not board.is_capture(move):
        return False
    victim = chess.PAWN if board.is_en_passant(move) else board.piece_type_at(move.to_square)
    attacker = board.piece_type_at(move.from_square)
    if victim is None or attacker is None:
        return False
    after = board.copy()
    after.push(move)
    return not after.attackers(after.turn, move.to_square) or VALUE[victim] > VALUE[attacker]


def _mate_for(score: chess.engine.Score, color: chess.Color) -> int | None:
    return (score if color == chess.WHITE else -score).mate()  # scores are White POV


def find_moments(board: chess.Board, rows: list[MoveRow], only: chess.Color | None = None) -> list[Moment]:
    """Mistakes in the game played on ``board`` (its move stack), in order. ``only``: one side's mistakes."""
    replay = board.root()
    moments = []
    for i, (row, move) in enumerate(zip(rows, board.move_stack)):
        before_fen = replay.fen()
        san_board = replay.copy()
        captured = chess.PAWN if replay.is_en_passant(move) else replay.piece_type_at(move.to_square)
        replay.push(move)
        if row.category not in MISTAKES or (only is not None and row.mover != only):
            continue
        mate_before, mate_after = _mate_for(row.eval_before, row.mover), _mate_for(row.eval_after, row.mover)
        piece = square = ""
        if mate_after is not None and mate_after < 0 and not (mate_before is not None and mate_before < 0):
            kind = "allowed_mate"
        elif mate_before is not None and mate_before > 0 and not (mate_after is not None and mate_after > 0):
            kind = "missed_mate"
        elif (h := _hung(replay, row.mover, move, captured,
                         rows[i + 1].best_san if i + 1 < len(rows) else "")) is not None:
            kind, (piece, square) = "hung_piece", h
        elif _wins_material(san_board, san_board.parse_san(row.best_san)):
            kind = "missed_material"
        else:
            kind = "positional"
        moments.append(Moment(row.ply, row.move_number, row.mover, row.san, row.best_san, row.category, kind,
                              _phase(replay, row.ply), row.cpl, piece, square, before_fen))
    return moments
