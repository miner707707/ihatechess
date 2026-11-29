"""Coordinate conversions between Qt logical pixels, mss and captured images.

* The calibrated region is stored in Qt **logical** global coordinates (what
  the region selector and the overlay window use).
* mss works in physical pixels on Windows/X11 (Qt 6 makes the process
  per-monitor DPI aware) and in points on macOS.
* Per screen we know both rectangles (Qt ``QScreen.geometry()`` and the mss
  monitor), so the scale is simply their width ratio. This also handles mixed
  DPI multi-monitor setups on Windows, where logical and physical origins
  differ per screen.
* Captured images can be larger than the mss rectangle (Retina: 2x), so the
  image → logical mapping uses the image size, not the rectangle size.
"""

from __future__ import annotations

from dataclasses import dataclass

from chessvision.capture.screen import PhysRect
from chessvision.config import Region


@dataclass(frozen=True)
class ScreenMap:
    logical: Region  # QScreen.geometry() in logical pixels
    physical: PhysRect  # matching mss monitor

    @property
    def scale_x(self) -> float:
        return self.physical.width / self.logical.width

    @property
    def scale_y(self) -> float:
        return self.physical.height / self.logical.height

    def contains(self, x: float, y: float) -> bool:
        g = self.logical
        return g.left <= x < g.left + g.width and g.top <= y < g.top + g.height


def screen_for(region: Region, maps: list[ScreenMap]) -> ScreenMap:
    if not maps:
        raise ValueError("no screens")
    cx, cy = region.left + region.width / 2, region.top + region.height / 2
    for m in maps:
        if m.contains(cx, cy):
            return m
    return maps[0]


def logical_to_physical(region: Region, maps: list[ScreenMap]) -> PhysRect:
    m = screen_for(region, maps)
    left = m.physical.left + (region.left - m.logical.left) * m.scale_x
    top = m.physical.top + (region.top - m.logical.top) * m.scale_y
    return PhysRect(int(round(left)), int(round(top)),
                    max(1, int(round(region.width * m.scale_x))),
                    max(1, int(round(region.height * m.scale_y))))


def image_to_logical(x: float, y: float, region: Region, image_w: int, image_h: int) -> tuple[float, float]:
    return (region.left + x * region.width / image_w, region.top + y * region.height / image_h)


def logical_to_image(x: float, y: float, region: Region, image_w: int, image_h: int) -> tuple[float, float]:
    return ((x - region.left) * image_w / region.width, (y - region.top) * image_h / region.height)


def match_screens(logical: list[Region], physical: list[PhysRect]) -> list[ScreenMap]:
    """Pair Qt screens with mss monitors.

    Both lists are sorted by position; on every supported platform the
    relative layout is the same in both coordinate systems.
    """
    lsorted = sorted(logical, key=lambda r: (r.left, r.top))
    psorted = sorted(physical, key=lambda r: (r.left, r.top))
    return [ScreenMap(lg, ph) for lg, ph in zip(lsorted, psorted)]
