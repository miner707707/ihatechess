"""Remove our own overlay from a screen capture.

The overlay (arrows, eval bar) is drawn on top of the board, so screen
captures contain it. The UI renders the exact overlay image it is showing
(RGBA, straight alpha, already scaled to capture pixels) and the capture loop
inverts the compositor's "over" blend::

    captured = a * overlay + (1 - a) * board   =>   board = (captured - a * overlay) / (1 - a)

Pixels with alpha above ``max_alpha`` cannot be recovered reliably and are
left untouched (the eval bar is opaque but sits outside the board).
This deliberately does *not* hide the overlay from other screen-capture
software: the overlay stays visible to screenshots, recordings and screen
sharing.
"""

from __future__ import annotations

import numpy as np


def unblend(captured_bgr: np.ndarray, overlay_bgra: np.ndarray | None,
            max_alpha: float = 0.9) -> np.ndarray:
    if overlay_bgra is None:
        return captured_bgr
    if overlay_bgra.shape[:2] != captured_bgr.shape[:2]:
        raise ValueError("overlay and capture sizes differ")
    a = overlay_bgra[..., 3:4].astype(np.float32) / 255.0
    if not np.any(a > 0):
        return captured_bgr
    color = overlay_bgra[..., :3].astype(np.float32)
    cap = captured_bgr.astype(np.float32)
    usable = (a > 0) & (a <= max_alpha)
    restored = (cap - a * color) / np.maximum(1.0 - a, 1e-3)
    out = np.where(usable, restored, cap)
    return np.clip(np.rint(out), 0, 255).astype(np.uint8)
