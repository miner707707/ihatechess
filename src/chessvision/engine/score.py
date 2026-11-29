"""Evaluation scores, always from White's point of view.

Internally scores are :class:`chess.engine.Score` objects (``Cp``, ``Mate``,
``MateGiven``) already converted to White's perspective, so positive means
White is better. Formatting: ``+0.35``, ``-1.20``, ``M3`` (White mates in 3),
``-M2`` (Black mates in 2), ``1-0``/``0-1`` for a finished checkmate.
"""

from __future__ import annotations

import chess
import chess.engine

Score = chess.engine.Score


def terminal_score(board: chess.Board) -> Score | None:
    """Score for a game-over position (no engine needed), or None if not over."""
    if board.is_checkmate():
        # Side to move is mated.
        return chess.engine.PovScore(chess.engine.Mate(-0), board.turn).white()
    if board.is_stalemate() or board.is_insufficient_material():
        return chess.engine.Cp(0)
    return None


def to_cp(score: Score, mate_score: int = 10000) -> int:
    """Centipawns, with mate in N mapped to ``±(mate_score - N)``."""
    value = score.score(mate_score=mate_score)
    assert value is not None
    return value


def mover_cp(score: Score, mover: chess.Color, mate_score: int = 10000) -> int:
    cp = to_cp(score, mate_score)
    return cp if mover == chess.WHITE else -cp


def mate_for(score: Score, color: chess.Color) -> int | None:
    """Moves to mate for ``color`` (positive) if ``color`` is mating, else None."""
    m = score.mate()
    if m is None:
        return None
    if color == chess.BLACK:
        m = -m
    # Mate(0)/MateGiven after the mating move: score() sign tells who won.
    if m == 0:
        winning = to_cp(score) > 0 if color == chess.WHITE else to_cp(score) < 0
        return 0 if winning else None
    return m if m > 0 else None


def format_score(score: Score | None) -> str:
    if score is None:
        return "?"
    m = score.mate()
    if m is not None:
        if m == 0:
            return "1-0" if to_cp(score) > 0 else "0-1"
        return f"M{m}" if m > 0 else f"-M{-m}"
    cp = score.score()
    assert cp is not None
    return f"{cp / 100:+.2f}"
