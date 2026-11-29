"""Centipawn → win-percentage conversions (swappable).

The default is Lichess's model, fitted on rated games::

    win% = 50 + 50 * (2 / (1 + exp(-0.00368208 * cp)) - 1)

Register another model with :func:`register_model` and select it by name in
``AnalysisConfig.win_prob_model``.
"""

from __future__ import annotations

import math
from collections.abc import Callable

WinModel = Callable[[int], float]

LICHESS_K = 0.00368208


def lichess_win_pct(cp: int) -> float:
    cp = max(-1000, min(1000, cp))  # Lichess clamps before converting
    return 50.0 + 50.0 * (2.0 / (1.0 + math.exp(-LICHESS_K * cp)) - 1.0)


def logistic_400(cp: int) -> float:
    """Classic Elo-style logistic: 400 cp ≈ 10:1 odds."""
    return 100.0 / (1.0 + 10.0 ** (-cp / 400.0))


_MODELS: dict[str, WinModel] = {"lichess": lichess_win_pct, "logistic400": logistic_400}


def register_model(name: str, model: WinModel) -> None:
    _MODELS[name] = model


def get_model(name: str) -> WinModel:
    try:
        return _MODELS[name]
    except KeyError as exc:
        raise ValueError(f"unknown win-probability model {name!r}; have {sorted(_MODELS)}") from exc
