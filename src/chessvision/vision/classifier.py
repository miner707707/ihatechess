"""Square classifiers: template matching (default) and a scikit-learn model.

Both implement :class:`SquareClassifier`: ``classify(crop) -> (label, confidence)``
with labels from :data:`chessvision.chesslogic.placement.ALL_LABELS`.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

import chess
import cv2
import numpy as np

from chessvision.chesslogic.placement import EMPTY, PIECE_LABELS, piece_to_label
from chessvision.vision.features import CROP, CropFeatures, crop_features, feature_vector

log = logging.getLogger(__name__)

SHIFT = 3  # template matching tolerance in px


class SquareClassifier(Protocol):
    def classify(self, crop: np.ndarray) -> tuple[str, float]: ...


# --- template matching ---------------------------------------------------------------

@dataclass
class PieceSet:
    """Averaged piece templates for one on-screen piece style."""

    name: str
    templates: dict[str, np.ndarray] = field(default_factory=dict)  # label -> rep (CROP, CROP)
    counts: dict[str, int] = field(default_factory=dict)
    empty_threshold: float = 0.04

    def add_example(self, label: str, feats: CropFeatures) -> None:
        if label == EMPTY:
            return
        n = self.counts.get(label, 0)
        if n == 0:
            self.templates[label] = feats.rep.copy()
        else:
            self.templates[label] = (self.templates[label] * n + feats.rep) / (n + 1)
        self.counts[label] = n + 1

    @property
    def complete(self) -> bool:
        return all(lbl in self.templates for lbl in PIECE_LABELS)

    def save(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(path, **{f"t_{k}": v for k, v in self.templates.items()})
        path.with_suffix(".json").write_text(json.dumps(
            {"name": self.name, "counts": self.counts, "empty_threshold": self.empty_threshold}))
        return path

    @classmethod
    def load(cls, path: Path) -> PieceSet:
        meta = json.loads(path.with_suffix(".json").read_text())
        with np.load(path) as data:
            templates = {k[2:]: data[k].astype(np.float32) for k in data.files}
        return cls(meta["name"], templates, meta.get("counts", {}),
                   meta.get("empty_threshold", 0.04))


def piece_set_from_position(name: str, crops: dict[chess.Square, np.ndarray],
                            board: chess.BaseBoard | None = None) -> PieceSet:
    """Learn templates from a screenshot of a known position (default: start)."""
    board = board or chess.BaseBoard()
    ps = PieceSet(name)
    empties: list[float] = []
    pieces: list[float] = []
    for sq, crop in crops.items():
        feats = crop_features(crop)
        label = piece_to_label(board.piece_at(sq))
        if label == EMPTY:
            empties.append(feats.fg_fraction)
        else:
            pieces.append(feats.fg_fraction)
            ps.add_example(label, feats)
    if empties and pieces:
        # A quarter of the way from the noisiest empty square to the smallest piece:
        # empty squares are very clean once corners are masked, while pieces can lose
        # fill pixels on low-contrast squares.
        lo, hi = max(empties), min(pieces)
        ps.empty_threshold = float(max(0.015, lo + 0.25 * (hi - lo)))
    if not ps.complete:
        missing = [lbl for lbl in PIECE_LABELS if lbl not in ps.templates]
        raise ValueError(f"position lacks pieces needed for a full set: {missing}")
    return ps


class TemplateClassifier:
    def __init__(self, piece_set: PieceSet) -> None:
        self.piece_set = piece_set
        self._labels = list(piece_set.templates)
        self._templates = [piece_set.templates[k] for k in self._labels]

    def classify(self, crop: np.ndarray) -> tuple[str, float]:
        return self.classify_features(crop_features(crop))

    def classify_features(self, feats: CropFeatures) -> tuple[str, float]:
        thr = self.piece_set.empty_threshold
        if feats.fg_fraction < thr:
            conf = min(1.0, 0.5 + (thr - feats.fg_fraction) / max(thr, 1e-6))
            return EMPTY, conf
        padded = cv2.copyMakeBorder(feats.rep, SHIFT, SHIFT, SHIFT, SHIFT,
                                    cv2.BORDER_CONSTANT, value=0.5)
        scores = np.array([float(cv2.matchTemplate(padded, t, cv2.TM_CCOEFF_NORMED).max())
                           for t in self._templates])
        order = np.argsort(scores)[::-1]
        s1 = scores[order[0]]
        s2 = scores[order[1]] if len(order) > 1 else 0.0
        margin = s1 - s2
        conf = float(np.clip(s1, 0, 1) * np.clip(margin / 0.08, 0, 1) ** 0.5)
        # Very faint foreground right at the threshold: blend in "maybe empty".
        if feats.fg_fraction < thr * 1.5:
            conf *= 0.7
        return self._labels[int(order[0])], conf


# --- machine learning -------------------------------------------------------------------

class MLClassifier:
    """scikit-learn extra-trees model on :func:`feature_vector` features."""

    def __init__(self, model: object | None = None) -> None:
        self.model = model

    @staticmethod
    def build() -> object:
        """Extra-trees ensemble: robust to class imbalance (two queens vs dozens of
        empty squares) and to themes not seen in training; native probabilities."""
        from sklearn.ensemble import ExtraTreesClassifier

        return ExtraTreesClassifier(n_estimators=300, class_weight="balanced",
                                    random_state=0, n_jobs=-1)

    def fit(self, crops: Iterable[np.ndarray], labels: Iterable[str]) -> MLClassifier:
        X = np.stack([feature_vector(crop_features(c)) for c in crops])
        y = np.array(list(labels))
        if len(set(y)) < 2:
            raise ValueError("need at least two classes to train")
        self.model = self.build()
        self.model.fit(X, y)  # type: ignore[attr-defined]
        return self

    def classify(self, crop: np.ndarray) -> tuple[str, float]:
        if self.model is None:
            raise RuntimeError("model not trained or loaded")
        x = feature_vector(crop_features(crop))[None, :]
        proba = self.model.predict_proba(x)[0]  # type: ignore[attr-defined]
        i = int(np.argmax(proba))
        return str(self.model.classes_[i]), float(proba[i])  # type: ignore[attr-defined]

    def save(self, path: Path) -> Path:
        import joblib

        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump({"model": self.model, "crop": CROP, "version": 1}, path)
        return path

    @classmethod
    def load(cls, path: Path) -> MLClassifier:
        """Load a model file. Only load files you trained yourself (pickle format)."""
        import joblib

        data = joblib.load(path)
        return cls(data["model"])
