"""Captured image → board placement with per-square confidence."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

import chess
import numpy as np

from chessvision.chesslogic.placement import Placement, labels_to_placement
from chessvision.vision.classifier import MLClassifier, PieceSet, SquareClassifier, TemplateClassifier
from chessvision.vision.grid import (
    GridResult, Quad, detect_grid, pattern_check, slice_squares, warp_board)

log = logging.getLogger(__name__)


@dataclass
class SquareResult:
    label: str
    confidence: float


@dataclass
class RecognitionResult:
    placement: Placement | None
    squares: dict[chess.Square, SquareResult] = field(default_factory=dict)
    crops: dict[chess.Square, np.ndarray] = field(default_factory=dict)
    quad: Quad | None = None
    grid: GridResult | None = None
    error: str = ""

    @property
    def ok(self) -> bool:
        return self.placement is not None

    @property
    def min_confidence(self) -> float:
        return min((s.confidence for s in self.squares.values()), default=0.0)

    @property
    def mean_confidence(self) -> float:
        if not self.squares:
            return 0.0
        return float(np.mean([s.confidence for s in self.squares.values()]))

class Recognizer:
    def __init__(self, classifier: SquareClassifier | None = None) -> None:
        self.classifier = classifier
        self._cached_grid: GridResult | None = None

    @property
    def ready(self) -> bool:
        return self.classifier is not None

    def locate(self, image: np.ndarray, manual_quad: Quad | None = None,
               use_cache: bool = True) -> tuple[Quad | None, GridResult | None]:
        if manual_quad is not None:
            return np.asarray(manual_quad, dtype=np.float32), None
        if use_cache and self._cached_grid is not None:
            return self._cached_grid.quad, self._cached_grid
        grid = detect_grid(image)
        self._cached_grid = grid
        return (grid.quad if grid else None), grid

    def forget_grid(self) -> None:
        self._cached_grid = None

    def recognize(self, image: np.ndarray, white_bottom: bool,
                  manual_quad: Quad | None = None) -> RecognitionResult:
        cached = manual_quad is None and self._cached_grid is not None
        quad, grid = self.locate(image, manual_quad)
        if quad is None:
            return RecognitionResult(None, error="board not found")
        warped = warp_board(image, quad)
        if cached and pattern_check(warped)[0] < 0.8:
            # Board moved or was resized inside the region: find it again.
            log.info("cached grid no longer matches; re-detecting")
            self.forget_grid()
            quad, grid = self.locate(image, None)
            if quad is None:
                return RecognitionResult(None, error="board not found")
            warped = warp_board(image, quad)
        crops = slice_squares(warped, white_bottom)
        if self.classifier is None:
            return RecognitionResult(None, crops=crops, quad=quad, grid=grid,
                                     error="no piece set calibrated")
        squares = {sq: SquareResult(*self.classifier.classify(crop)) for sq, crop in crops.items()}
        placement = labels_to_placement({sq: s.label for sq, s in squares.items()})
        return RecognitionResult(placement, squares, crops, quad, grid)


def load_classifier(method: str, data_dir: Path, piece_set: str) -> SquareClassifier | None:
    """Load the configured classifier, or None if it has not been created yet."""
    try:
        if method == "ml":
            path = data_dir / "models" / f"{piece_set}.joblib"
            return MLClassifier.load(path) if path.exists() else None
        path = data_dir / "piece_sets" / f"{piece_set}.npz"
        return TemplateClassifier(PieceSet.load(path)) if path.exists() else None
    except (OSError, ValueError, KeyError) as exc:
        log.error("could not load %s classifier %r: %s", method, piece_set, exc)
        return None
