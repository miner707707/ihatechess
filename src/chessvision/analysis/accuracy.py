"""Accuracy from win-percentage loss.

Per move (Lichess formula, mover's point of view)::

    drop     = max(0, win%_before − win%_after)
    accuracy = clamp(103.1668 · exp(−0.04354 · drop) − 3.1669 + 1, 0, 100)

(the ``+ 1`` is Lichess's "uncertainty bonus"). A perfect move scores 100; a
drop of 10 win-percentage points scores about 64.6; 30 points about 25.8.

Per player: the **plain average** of that player's counted moves (moves in
already-decided positions are excluded, see ``move_classifier``). Lichess's own
game accuracy also blends in a volatility-weighted mean and a harmonic mean,
so numbers here can differ from Lichess by a few points.
"""

from __future__ import annotations

import math
from collections.abc import Iterable

A, B, C = 103.1668100711649, -0.04354415386753951, -3.166924740191411


def move_accuracy(win_before: float, win_after: float) -> float:
    drop = max(0.0, win_before - win_after)
    raw = A * math.exp(B * drop) + C + 1.0
    return max(0.0, min(100.0, raw))


def average(values: Iterable[float]) -> float | None:
    vals = list(values)
    return sum(vals) / len(vals) if vals else None


def game_accuracy(per_move: Iterable[float]) -> float | None:
    return average(per_move)


def average_cpl(cpls: Iterable[int]) -> float | None:
    return average(float(c) for c in cpls)
