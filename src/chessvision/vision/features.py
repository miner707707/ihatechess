"""Turn a square crop into a background-independent piece representation.

Steps:
1. Resize to ``CROP`` px.
2. Background colour = median of a thin border ring. This follows the actual
   square colour, including last-move highlights that tint the whole square.
3. Foreground = pixels whose colour differs from the background by more than
   ``fg_threshold``, inside a central window. Square corners are ignored
   because many sites print coordinate letters there.
4. Representation = grayscale where foreground, constant 0.5 elsewhere. The
   board colour drops out, so one template works on light and dark squares and
   across board themes that keep the same piece set.
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

CROP = 48
RING = 3
MARGIN = 3
CORNER = 9


@dataclass
class CropFeatures:
    rep: np.ndarray  # float32 (CROP, CROP), 0..1, background = 0.5
    mask: np.ndarray  # bool (CROP, CROP)
    fg_fraction: float
    background: np.ndarray  # BGR float32 (3,)


def _analysis_window() -> np.ndarray:
    win = np.zeros((CROP, CROP), dtype=bool)
    win[MARGIN:CROP - MARGIN, MARGIN:CROP - MARGIN] = True
    for ys in (slice(0, CORNER), slice(CROP - CORNER, CROP)):
        for xs in (slice(0, CORNER), slice(CROP - CORNER, CROP)):
            win[ys, xs] = False
    return win


WINDOW = _analysis_window()


def _fill_holes(mask_u8: np.ndarray) -> np.ndarray:
    """Silhouette = outline plus everything it encloses.

    White pieces on light squares often have a fill colour close to the
    square; their outline still encloses the body, so filling holes recovers it.
    """
    h, w = mask_u8.shape
    flood = mask_u8.copy() * 255
    ff_mask = np.zeros((h + 2, w + 2), np.uint8)
    cv2.floodFill(flood, ff_mask, (0, 0), 128)
    enclosed = flood == 0
    return (mask_u8 > 0) | enclosed


def crop_features(crop_bgr: np.ndarray, fg_threshold: float = 28.0) -> CropFeatures:
    img = cv2.resize(crop_bgr, (CROP, CROP), interpolation=cv2.INTER_AREA).astype(np.float32)
    ring = np.concatenate([img[:RING].reshape(-1, 3), img[-RING:].reshape(-1, 3),
                           img[:, :RING].reshape(-1, 3), img[:, -RING:].reshape(-1, 3)])
    bg = np.median(ring, axis=0)
    diff = np.abs(img - bg[None, None, :]).max(axis=2)
    raw = ((diff > fg_threshold) & WINDOW).astype(np.uint8)
    raw = cv2.morphologyEx(raw, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    mask = _fill_holes(cv2.morphologyEx(raw, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)))
    mask &= WINDOW
    gray = cv2.cvtColor(img.astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    rep = np.where(mask, gray, 0.5).astype(np.float32)
    frac = float(mask.sum()) / float(WINDOW.sum())
    return CropFeatures(rep, mask, frac, bg)


def feature_vector(f: CropFeatures, size: int = 24) -> np.ndarray:
    """Compact vector for the ML classifier."""
    small = cv2.resize(f.rep, (size, size), interpolation=cv2.INTER_AREA).ravel()
    msmall = cv2.resize(f.mask.astype(np.float32), (size, size), interpolation=cv2.INTER_AREA).ravel()
    fg = f.rep[f.mask]
    stats = np.array([f.fg_fraction, float(fg.mean()) if fg.size else 0.5,
                      float(fg.std()) if fg.size else 0.0], dtype=np.float32)
    return np.concatenate([small, msmall, stats]).astype(np.float32)
