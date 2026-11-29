"""Cheap "did the board change?" test using a difference hash (dHash)."""

from __future__ import annotations

import cv2
import numpy as np


def dhash(img_bgr: np.ndarray, size: int = 16) -> np.ndarray:
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    small = cv2.resize(gray, (size + 1, size), interpolation=cv2.INTER_AREA).astype(np.int16)
    return (small[:, 1:] > small[:, :-1]).ravel()


def hamming(a: np.ndarray, b: np.ndarray) -> int:
    return int(np.count_nonzero(a != b))


class ChangeDetector:
    def __init__(self, size: int = 16, threshold: int = 3) -> None:
        self.size = size
        self.threshold = threshold
        self._last: np.ndarray | None = None
        self._last_shape: tuple[int, ...] | None = None

    def reset(self) -> None:
        self._last = None
        self._last_shape = None

    def changed(self, img_bgr: np.ndarray) -> bool:
        """True if ``img`` differs from the last image passed to :meth:`commit`."""
        if self._last is None or img_bgr.shape != self._last_shape:
            return True
        return hamming(dhash(img_bgr, self.size), self._last) >= self.threshold

    def commit(self, img_bgr: np.ndarray) -> None:
        self._last = dhash(img_bgr, self.size)
        self._last_shape = img_bgr.shape
