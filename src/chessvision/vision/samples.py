"""Labelled square crops on disk: ``<root>/<label>/<id>.png``.

Corrections made in the validation preview, and crops produced by
``tools/generate_training_data.py``, land here and feed both piece-set
refinement and ML training.
"""

from __future__ import annotations

import time
import uuid
from collections.abc import Iterator
from pathlib import Path

import cv2
import numpy as np

from chessvision.chesslogic.placement import ALL_LABELS


class SampleStore:
    def __init__(self, root: Path) -> None:
        self.root = root

    def save(self, label: str, crop: np.ndarray, tag: str = "") -> Path:
        if label not in ALL_LABELS:
            raise ValueError(f"unknown label {label!r}")
        folder = self.root / label
        folder.mkdir(parents=True, exist_ok=True)
        name = f"{int(time.time())}_{tag + '_' if tag else ''}{uuid.uuid4().hex[:8]}.png"
        path = folder / name
        if not cv2.imwrite(str(path), crop):
            raise OSError(f"could not write {path}")
        return path

    def relabel(self, path: Path, new_label: str) -> Path:
        if new_label not in ALL_LABELS:
            raise ValueError(f"unknown label {new_label!r}")
        dest = self.root / new_label / path.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        path.replace(dest)
        return dest

    def iter_samples(self) -> Iterator[tuple[str, Path]]:
        for label in ALL_LABELS:
            folder = self.root / label
            if folder.is_dir():
                for p in sorted(folder.glob("*.png")):
                    yield label, p

    def load_all(self) -> tuple[list[np.ndarray], list[str]]:
        crops, labels = [], []
        for label, path in self.iter_samples():
            img = cv2.imread(str(path), cv2.IMREAD_COLOR)
            if img is not None:
                crops.append(img)
                labels.append(label)
        return crops, labels

    def counts(self) -> dict[str, int]:
        out = {lbl: 0 for lbl in ALL_LABELS}
        for label, _ in self.iter_samples():
            out[label] += 1
        return out
