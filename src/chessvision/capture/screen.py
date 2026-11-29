"""Screen grabbing with ``mss`` (Windows, macOS, X11; not Wayland).

``mss`` objects are not thread-safe, so each thread gets its own instance.
On macOS the process needs the Screen Recording permission (System Settings →
Privacy & Security → Screen Recording); without it captures come back blank,
which :func:`looks_blank` detects so the UI can explain the problem.
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass

import numpy as np

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class PhysRect:
    """Rectangle in mss coordinates (physical pixels on Windows/X11, points on macOS)."""

    left: int
    top: int
    width: int
    height: int

    def as_mss(self) -> dict[str, int]:
        return {"left": self.left, "top": self.top, "width": self.width, "height": self.height}


@dataclass(frozen=True)
class Monitor:
    index: int  # mss index (1-based; 0 is the virtual all-monitors rectangle)
    rect: PhysRect


class ScreenGrabber:
    def __init__(self) -> None:
        self._local = threading.local()

    def _mss(self):  # type: ignore[no-untyped-def]
        inst = getattr(self._local, "sct", None)
        if inst is None:
            import mss

            factory = getattr(mss, "MSS", None) or mss.mss  # mss >= 10 renamed the class
            inst = factory()
            self._local.sct = inst
        return inst

    def monitors(self) -> list[Monitor]:
        mons = self._mss().monitors
        return [Monitor(i, PhysRect(m["left"], m["top"], m["width"], m["height"]))
                for i, m in enumerate(mons) if i > 0]

    def grab(self, rect: PhysRect) -> np.ndarray:
        """Return the region as a BGR uint8 array."""
        shot = self._mss().grab(rect.as_mss())
        arr = np.asarray(shot, dtype=np.uint8)  # BGRA
        return np.ascontiguousarray(arr[:, :, :3])

    def close(self) -> None:
        inst = getattr(self._local, "sct", None)
        if inst is not None:
            inst.close()
            self._local.sct = None


def looks_blank(img: np.ndarray) -> bool:
    """True for a uniform image (typical of a denied screen-recording permission)."""
    return img.size == 0 or float(img.std()) < 1.0
