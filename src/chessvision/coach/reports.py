"""Improvement reports and cached per-game facts, kept in the local library (offline)."""

from __future__ import annotations

import json
import time

from chessvision.coach.insights import GameFacts, PlayerProfile
from chessvision.coach.personas import Persona
from chessvision.coach.training import Exercise
from chessvision.library.store import Library

LABELS = {"hung_piece": "Pieces left hanging", "allowed_mate": "Allowing mate", "missed_mate": "Missing a mate",
          "missed_material": "Missing free material", "positional": "Positional slips"}


def build_report(username: str, prof: PlayerProfile, coach: Persona, exercises: list[Exercise]) -> str:
    lines = [f"Improvement report for {username}, by coach {coach.name}", f"Games analysed: {prof.games}", ""]
    if prof.weaknesses:
        lines.append("Your most common mistakes:")
        for i, (kind, n) in enumerate(prof.weaknesses[:3], 1):
            lines.append(f"  {i}. {LABELS.get(kind, kind)} ({n}x). {coach.tips.get(kind, coach.tips['default'])}")
        phase, n = prof.by_phase.most_common(1)[0]
        lines.append(f"  Most of them happen in the {phase} ({n}x).")
    else:
        lines.append("No mistakes found in these games. Keep it up!")
    weak = [o for o in prof.openings if o.games >= 2 and o.score < 50]
    if weak:
        lines += ["", "Openings to work on:"]
        lines += [f"  {o.eco} as {o.colour}: {o.games} games, {o.score:.0f}% score" for o in weak[:3]]
    if prof.trend:
        lines += ["", "Accuracy by month: " + " · ".join(f"{m} {a:.1f}%" for m, a in prof.trend)]
    if exercises:
        lines += ["", f"Training: {len(exercises)} positions from your own games."]
        lines += [f"  {i}. {e.prompt}" for i, e in enumerate(exercises, 1)]
    return "\n".join(lines)


def save_report(lib: Library, username: str, persona_id: str, text: str, created: int | None = None) -> None:
    lib.save_report(username.lower(), persona_id, text, int(time.time()) if created is None else created)


def load_reports(lib: Library, username: str) -> list[tuple[int, str, str]]:
    return lib.reports(username.lower())


def save_facts(lib: Library, f: GameFacts) -> None:
    lib.save_facts(f.game_id, json.dumps(f.to_json()))


def load_facts(lib: Library, game_ids: list[str]) -> dict[str, GameFacts]:
    return {gid: GameFacts.from_json(json.loads(raw)) for gid, raw in lib.load_facts(game_ids).items()}
