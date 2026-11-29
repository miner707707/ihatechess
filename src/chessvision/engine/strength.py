"""Engine strength and search limits.

The app always runs Stockfish at full strength: ``Skill Level`` 20 and no
``UCI_LimitStrength``, for live analysis, post-game review and the bot. There
is no difficulty setting, no randomness and no deliberate blunders. "Best move"
means Stockfish's top line within the configured time or depth limit.
"""

from __future__ import annotations

FULL_STRENGTH: dict[str, object] = {"UCI_LimitStrength": False, "Skill Level": 20}


def make_limit(depth: int | None, time_s: float | None):  # -> chess.engine.Limit
    """Search limit from config. Both set: whichever is reached first stops the search."""
    import chess.engine

    if depth is None and time_s is None:
        depth = 18
    return chess.engine.Limit(depth=depth, time=time_s)
