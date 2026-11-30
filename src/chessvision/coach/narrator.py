"""Offline explanations: the moment's facts (from the engine and the board) in a coach's voice."""

from __future__ import annotations

import chess

from chessvision.coach.moments import Moment
from chessvision.coach.personas import Persona


def _move(m: Moment) -> str:
    return f"{m.move_number}{'.' if m.mover == chess.WHITE else '...'}{m.san}"


def facts(m: Moment) -> str:
    """What happened, in plain words. Only states what the analysis found."""
    if m.kind == "hung_piece":
        return f"{_move(m)} left your {m.piece} on {m.square} where it can be won; {m.best_san} was the move."
    if m.kind == "allowed_mate":
        return f"{_move(m)} allows a forced mate. {m.best_san} kept your king safe."
    if m.kind == "missed_mate":
        return f"You had a forced mate starting with {m.best_san}; {_move(m)} let it slip."
    if m.kind == "missed_material":
        return f"{m.best_san} won material here; {_move(m)} let the chance pass."
    return f"{_move(m)} gave away about {m.cp_loss / 100:.1f} pawns of advantage; {m.best_san} kept control."


def explain(m: Moment, p: Persona) -> str:
    opener = p.openers[m.ply % len(p.openers)]  # varies by moment, never by run: the same game reads the same
    return f"{opener} {facts(m)} {p.tips.get(m.kind, p.tips['default'])}"


def prioritise(moments: list[Moment], p: Persona) -> list[Moment]:
    """Moments in the order this coach raises them: its focus first, then the costliest."""
    def rank(m: Moment) -> tuple[int, int, int]:
        hits = [p.focus.index(k) for k in (m.kind, m.phase) if k in p.focus]
        return (min(hits) if hits else len(p.focus), -m.cp_loss, m.ply)
    return sorted(moments, key=rank)
