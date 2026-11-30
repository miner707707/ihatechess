"""Across many games: recurring mistakes, opening results and accuracy over time (no Qt, offline)."""

from __future__ import annotations

import time
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field

import chess

from chessvision.analysis.move_classifier import Category
from chessvision.coach.moments import Moment


@dataclass(frozen=True)
class GameFacts:
    """What the coach keeps from one analysed game, from the player's side (cached in the library)."""
    game_id: str
    end_time: int
    colour: chess.Color
    result: str  # win | loss | draw
    eco: str
    time_class: str
    accuracy: float | None
    moments: list[Moment] = field(default_factory=list)  # the player's own mistakes only

    def to_json(self) -> dict:
        d = asdict(self)
        d["moments"] = [{**asdict(m), "category": m.category.value} for m in self.moments]
        return d

    @staticmethod
    def from_json(d: dict) -> GameFacts:
        moments = [Moment(**{**m, "category": Category(m["category"])}) for m in d.get("moments", [])]
        return GameFacts(**{**d, "moments": moments})


@dataclass(frozen=True)
class OpeningStat:
    eco: str
    colour: str  # White | Black
    games: int
    score: float  # percent: win 1, draw 0.5


@dataclass(frozen=True)
class PlayerProfile:
    games: int
    weaknesses: list[tuple[str, int]]  # (moment kind, count), most common first
    by_phase: Counter[str]
    openings: list[OpeningStat]  # worst first
    trend: list[tuple[str, float]]  # (YYYY-MM, average accuracy), oldest first


def profile(facts: list[GameFacts]) -> PlayerProfile:
    kinds: Counter[str] = Counter()
    phases: Counter[str] = Counter()
    for f in facts:
        for m in f.moments:
            kinds[m.kind] += 1
            phases[m.phase] += 1
    groups: dict[tuple[str, str], list[float]] = defaultdict(list)
    for f in facts:
        points = {"win": 1.0, "draw": 0.5}.get(f.result, 0.0)
        groups[(f.eco or "?", "White" if f.colour == chess.WHITE else "Black")].append(points)
    openings = sorted((OpeningStat(eco, colour, len(p), round(100 * sum(p) / len(p), 1))
                       for (eco, colour), p in groups.items()), key=lambda o: (o.score, -o.games, o.eco))
    months: dict[str, list[float]] = defaultdict(list)
    for f in facts:
        if f.accuracy is not None:
            months[time.strftime("%Y-%m", time.gmtime(f.end_time))].append(f.accuracy)
    trend = [(m, round(sum(a) / len(a), 1)) for m, a in sorted(months.items())]
    return PlayerProfile(len(facts), kinds.most_common(), phases, openings, trend)
