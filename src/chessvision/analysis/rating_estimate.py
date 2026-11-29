"""Estimated performance rating from average centipawn loss (ACPL).

This is a rough rule of thumb, not a real rating: ACPL depends heavily on the
kind of game (sharp vs quiet), time control, game length and engine depth.
The UI always labels the number "estimated". Values between table rows are
interpolated linearly; outside the table they are clamped.

=====  ======
ACPL   Rating
=====  ======
   10    2700
   15    2500
   20    2300
   25    2150
   30    2000
   40    1800
   50    1600
   60    1450
   75    1250
   90    1050
  110     850
  140     650
  180     400
=====  ======
"""

from __future__ import annotations

ACPL_TABLE: tuple[tuple[float, int], ...] = (
    (10, 2700), (15, 2500), (20, 2300), (25, 2150), (30, 2000), (40, 1800), (50, 1600),
    (60, 1450), (75, 1250), (90, 1050), (110, 850), (140, 650), (180, 400),
)


def estimate_rating(acpl: float | None) -> int | None:
    if acpl is None:
        return None
    table = ACPL_TABLE
    if acpl <= table[0][0]:
        return table[0][1]
    if acpl >= table[-1][0]:
        return table[-1][1]
    for (x0, y0), (x1, y1) in zip(table, table[1:]):
        if x0 <= acpl <= x1:
            return int(round(y0 + (y1 - y0) * (acpl - x0) / (x1 - x0)))
    return None  # unreachable
