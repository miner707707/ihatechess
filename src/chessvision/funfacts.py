"""Fun facts and tips shown on loading screens (no Qt).

Facts are kept to well-documented history; add your own to ``FACTS``.
"""

from __future__ import annotations

import random
from collections.abc import Sequence

FACTS: tuple[str, ...] = (
    "Magnus Carlsen became a grandmaster in 2004, at 13.",
    "Magnus Carlsen won the world title in 2013 by beating Viswanathan Anand in Chennai.",
    "Magnus Carlsen's peak classical rating of 2882 (2014) is the highest ever recorded.",
    "Hikaru Nakamura earned the grandmaster title in 2003 at 15, then the youngest American ever to do so.",
    "Hikaru Nakamura has won the US Championship five times.",
    "Bobby Fischer became a grandmaster in 1958, at 15.",
    "Bobby Fischer won the 1963/64 US Championship with a perfect 11 out of 11.",
    "Bobby Fischer beat Boris Spassky in Reykjavík in 1972 to become world champion.",
    "Bobby Fischer invented Chess960 (Fischer Random); the increment chess clock is named after him.",
    "Gukesh D became the youngest undisputed world champion in 2024, at 18.",
    "Judit Polgár became a grandmaster at 15 in 1991 and is the strongest woman player in history.",
    "Abhimanyu Mishra is the youngest grandmaster ever: 12 years and 4 months (2021).",
    "Wilhelm Steinitz became the first official world champion in 1886.",
    "IBM's Deep Blue beat world champion Garry Kasparov in a match in 1997.",
    "Claude Shannon estimated there are about 10^120 possible chess games.",
    "Under the 50-move rule, the longest possible chess game is 5,949 moves.",
    "Before about 1475 the queen could only move one square diagonally.",
    "'Checkmate' comes from the Persian 'shāh māt': the king is helpless.",
    "The fastest possible checkmate is Fool's Mate: 1.f3 e5 2.g4 Qh4#.",
    "Stockfish is free and open source; it grew out of the Glaurung engine in 2008.",
    "Stockfish's NNUE evaluation was invented by Yu Nasu, originally for shogi.",
    "A knight's tour visits all 64 squares exactly once, using only knight moves.",
)

TIPS: tuple[str, ...] = (
    "Tip: click any square in the position preview to correct it. ChessVision learns from it.",
    "Tip: 'Flip board' fixes arrows when the site shows Black at the bottom.",
    "Tip: hide the arrows any time; the analysis keeps running.",
    "Tip: rename a picture in the gallery folder to change its caption.",
    "Fair play: never use engine help in games against other people.",
)


class FactCycler:
    """Shuffled facts and tips without repeats until every item was shown."""

    def __init__(self, items: Sequence[str] | None = None, seed: int | None = None) -> None:
        self.items = list(items if items is not None else (*FACTS, *TIPS))
        if not self.items:
            raise ValueError("no facts")
        self._rng = random.Random(seed)
        self._queue: list[str] = []
        self._last: str | None = None

    def next(self) -> str:
        if not self._queue:
            self._queue = self.items[:]
            self._rng.shuffle(self._queue)
            if len(self._queue) > 1 and self._queue[-1] == self._last:
                self._queue.insert(0, self._queue.pop())  # no immediate repeat across rounds
        self._last = self._queue.pop()
        return self._last
