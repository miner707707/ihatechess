"""Training exercises from the player's own games: the positions where they went wrong (no Qt, offline)."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

import chess

from chessvision.coach.insights import GameFacts

PROMPTS = {
    "hung_piece": "find the move that keeps all your pieces safe",
    "allowed_mate": "find the move that keeps your king safe",
    "missed_mate": "find the forced mate",
    "missed_material": "find the move that wins material",
    "positional": "find the best move",
}


@dataclass(frozen=True)
class Exercise:
    fen: str
    solution: str  # SAN, checked legal in fen
    prompt: str
    game_id: str
    kind: str


def plan(facts: list[GameFacts], limit: int = 10) -> list[Exercise]:
    """Up to ``limit`` exercises, the player's most frequent kind of mistake first, costliest first."""
    freq = Counter(m.kind for f in facts for m in f.moments)
    pool = sorted(((m, f.game_id) for f in facts for m in f.moments), key=lambda x: (-freq[x[0].kind], -x[0].cp_loss))
    out: list[Exercise] = []
    for m, game_id in pool:
        try:
            board = chess.Board(m.fen_before)
            board.parse_san(m.best_san)
        except ValueError:
            continue  # unknown position or a move that isn't legal there: never train on a wrong answer
        side = "White" if board.turn == chess.WHITE else "Black"
        out.append(Exercise(m.fen_before, m.best_san, f"{side} to move: {PROMPTS.get(m.kind, PROMPTS['positional'])}.",
                            game_id, m.kind))
        if len(out) == limit:
            break
    return out
