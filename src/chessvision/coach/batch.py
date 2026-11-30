"""Analyse stored games with the engine and keep the coach's facts (runs on a worker thread; no Qt)."""

from __future__ import annotations

import io
import threading
from collections.abc import Callable

import chess
import chess.pgn

from chessvision.analysis.review import Analyser, GameReview, GameReviewer
from chessvision.coach.insights import GameFacts
from chessvision.coach.moments import find_moments
from chessvision.coach.reports import load_facts, save_facts
from chessvision.config import AnalysisConfig
from chessvision.library.store import Library, StoredGame
from chessvision.pro.entitlement import Entitlements, Feature


def facts_for(g: StoredGame, board: chess.Board, review: GameReview) -> GameFacts:
    colour = chess.WHITE if g.white.lower() == g.username else chess.BLACK
    mine = "1-0" if colour == chess.WHITE else "0-1"
    result = "draw" if g.result == "1/2-1/2" else "win" if g.result == mine else "loss"
    side = review.white if colour == chess.WHITE else review.black
    return GameFacts(g.id, g.end_time, colour, result, g.eco, g.time_class, side.accuracy,
                     find_moments(board, review.rows, only=colour))


def analyse_games(lib: Library, games: list[StoredGame], analyse: Analyser, cfg: AnalysisConfig | None = None,
                  progress: Callable[[int, int], None] | None = None,
                  cancel: threading.Event | None = None, ent: Entitlements | None = None) -> list[GameFacts]:
    """Facts for ``games``: cached ones from the library, the rest analysed now and cached."""
    if ent is not None:
        ent.require(Feature.LONG_TERM_INSIGHTS)
    cached = load_facts(lib, [g.id for g in games])
    reviewer = GameReviewer(analyse, cfg or AnalysisConfig())
    out: list[GameFacts] = []
    for i, g in enumerate(games, 1):
        if cancel is not None and cancel.is_set():
            break
        if g.id not in cached:
            game = chess.pgn.read_game(io.StringIO(g.pgn))
            if game is None:
                continue
            board = game.end().board()
            review = reviewer.review(board, cancel=cancel)
            if review.cancelled:
                break
            cached[g.id] = facts_for(g, board, review)
            save_facts(lib, cached[g.id])
        out.append(cached[g.id])
        if progress:
            progress(i, len(games))
    return out
