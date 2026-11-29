from __future__ import annotations

from pathlib import Path

import chess
import numpy as np
import pytest

from chessvision.chesslogic.placement import piece_to_label
from chessvision.vision.classifier import MLClassifier, PieceSet, TemplateClassifier, piece_set_from_position
from chessvision.vision.grid import (
    detect_grid, image_cell_to_square, quad_from_rect, slice_squares, square_to_image_cell, warp_board)
from chessvision.vision.overlay_removal import unblend
from chessvision.vision.recognizer import Recognizer, load_classifier
from chessvision.vision.samples import SampleStore

pytest.importorskip("PIL")
from synth_board import RenderSpec, random_position, render  # noqa: E402


@pytest.fixture(scope="module")
def piece_set() -> PieceSet:
    img = render(chess.BaseBoard(), RenderSpec(margin=(17, 9, 30, 12)))
    grid = detect_grid(img)
    assert grid is not None
    return piece_set_from_position("synth", slice_squares(warp_board(img, grid.quad), True))


@pytest.mark.parametrize("square,margin", [(40, (0, 0, 0, 0)), (60, (25, 13, 4, 31)), (90, (3, 50, 3, 3))])
def test_detect_grid_finds_board(square: int, margin: tuple[int, int, int, int]) -> None:
    b = random_position(3)
    img = render(b, RenderSpec(square=square, margin=margin))
    g = detect_grid(img)
    assert g is not None
    x, y, w, h = g.rect
    assert abs(x - margin[0]) <= 1.0 and abs(y - margin[1]) <= 1.0
    assert abs(w - 8 * square) <= 2.0 and abs(h - 8 * square) <= 2.0
    assert g.pattern_score >= 0.9 and g.light_top_left


def test_detect_grid_rejects_non_boards() -> None:
    rng = np.random.default_rng(1)
    assert detect_grid(np.full((400, 400, 3), 128, np.uint8)) is None
    assert detect_grid(rng.integers(0, 255, (400, 400, 3), dtype=np.uint8)) is None
    stripes = np.zeros((400, 400, 3), np.uint8)
    stripes[:, ::50] = 255  # lines but no checker pattern
    assert detect_grid(stripes) is None


def test_orientation_mapping() -> None:
    assert image_cell_to_square(7, 0, True) == chess.A1
    assert image_cell_to_square(0, 0, True) == chess.A8
    assert image_cell_to_square(0, 0, False) == chess.H1
    assert image_cell_to_square(7, 7, False) == chess.A8
    for sq in chess.SQUARES:
        for wb in (True, False):
            assert image_cell_to_square(*square_to_image_cell(sq, wb), wb) == sq


@pytest.mark.parametrize("theme", ["brown", "green", "blue"])
@pytest.mark.parametrize("white_bottom", [True, False])
def test_recognition_accuracy(piece_set: PieceSet, theme: str, white_bottom: bool) -> None:
    rec = Recognizer(TemplateClassifier(piece_set))
    wrong = total = 0
    for seed in range(4):
        b = random_position(seed * 11 + len(theme))
        last = b.move_stack[-1]
        spec = RenderSpec(square=50 + seed * 6, theme=theme, white_bottom=white_bottom,
                          margin=(4 + seed, 6, 9, 2), coordinates=True, noise=2.0, seed=seed,
                          highlights={last.from_square: (255, 255, 0, 90),
                                      last.to_square: (255, 255, 0, 90)})
        rec.forget_grid()
        res = rec.recognize(render(b, spec), white_bottom)
        assert res.ok, res.error
        total += 64
        wrong += sum(res.squares[s].label != piece_to_label(b.piece_at(s)) for s in chess.SQUARES)
        if res.placement == b.board_fen():
            assert res.mean_confidence > 0.6
    assert wrong / total <= 0.005


def test_wrong_orientation_gives_wrong_placement(piece_set: PieceSet) -> None:
    b = random_position(5)
    img = render(b, RenderSpec(white_bottom=True))
    res = Recognizer(TemplateClassifier(piece_set)).recognize(img, white_bottom=False)
    assert res.placement == b.transform(chess.flip_vertical).transform(chess.flip_horizontal).board_fen()


def test_manual_quad_fallback(piece_set: PieceSet) -> None:
    b = random_position(9)
    img = render(b, RenderSpec(square=50, margin=(10, 10, 10, 10)))
    rec = Recognizer(TemplateClassifier(piece_set))
    res = rec.recognize(img, True, manual_quad=quad_from_rect(10, 10, 400, 400))
    assert res.placement == b.board_fen() and res.grid is None


def test_board_not_found() -> None:
    res = Recognizer(None).recognize(np.full((300, 300, 3), 90, np.uint8), True)
    assert not res.ok and res.error == "board not found"


def test_piece_set_save_load(piece_set: PieceSet, tmp_path: Path) -> None:
    path = piece_set.save(tmp_path / "piece_sets" / "synth.npz")
    loaded = PieceSet.load(path)
    assert loaded.complete and loaded.empty_threshold == pytest.approx(piece_set.empty_threshold)
    clf = load_classifier("template", tmp_path, "synth")
    assert isinstance(clf, TemplateClassifier)
    assert load_classifier("template", tmp_path, "missing") is None


def test_sample_store_and_ml_classifier(tmp_path: Path) -> None:
    store = SampleStore(tmp_path / "samples")
    for seed, theme in ((1, "brown"), (2, "green"), (3, "brown"), (4, "green"), (5, "brown")):
        b = random_position(seed, plies=(0, 30))
        for wb in (True, False):
            img = render(b, RenderSpec(square=56, theme=theme, white_bottom=wb, noise=1.5, seed=seed))
            crops = slice_squares(warp_board(img, quad_from_rect(0, 0, 448, 448)), wb)
            for sq, crop in crops.items():
                store.save(piece_to_label(b.piece_at(sq)), crop, tag=theme)
    counts = store.counts()
    assert counts["empty"] > 100 and all(v > 0 for v in counts.values())
    crops, labels = store.load_all()
    clf = MLClassifier().fit(crops, labels)
    model_path = clf.save(tmp_path / "models" / "synth.joblib")
    clf = load_classifier("ml", tmp_path, "synth")  # type: ignore[assignment]
    assert isinstance(clf, MLClassifier) and model_path.exists()
    # Evaluate on an unseen theme and position.
    rec = Recognizer(clf)
    wrong = 0
    for seed in (40, 41):
        b = random_position(seed)
        res = rec.recognize(render(b, RenderSpec(square=60, theme="blue")), True,
                            manual_quad=quad_from_rect(0, 0, 480, 480))
        wrong += sum(res.squares[s].label != piece_to_label(b.piece_at(s)) for s in chess.SQUARES)
    assert wrong <= 2


def test_sample_store_rejects_bad_label(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        SampleStore(tmp_path).save("xQ", np.zeros((8, 8, 3), np.uint8))


def test_unblend_restores_board_under_arrows() -> None:
    rng = np.random.default_rng(0)
    board = rng.integers(0, 255, (60, 80, 3), dtype=np.uint8)
    overlay = np.zeros((60, 80, 4), np.uint8)
    overlay[10:30, 10:50] = (60, 255, 0, int(0.75 * 255))  # green arrow, 75 % opacity
    overlay[:, :5] = (255, 255, 255, 255)  # opaque eval bar: left untouched
    a = overlay[..., 3:4] / 255.0
    captured = np.rint(a * overlay[..., :3] + (1 - a) * board).astype(np.uint8)
    restored = unblend(captured, overlay)
    err = np.abs(restored.astype(int) - board.astype(int))[10:30, 10:50]
    assert err.max() <= 4
    assert np.array_equal(restored[:, :5], captured[:, :5])
    assert unblend(captured, None) is captured


def test_recognition_through_overlay(piece_set: PieceSet) -> None:
    b = random_position(12)
    img = render(b, RenderSpec(square=60))
    overlay = np.zeros((*img.shape[:2], 4), np.uint8)
    overlay[200:222, 30:450] = (60, 255, 0, int(0.75 * 255))  # long horizontal arrow
    a = overlay[..., 3:4] / 255.0
    captured = np.rint(a * overlay[..., :3] + (1 - a) * img).astype(np.uint8)
    rec = Recognizer(TemplateClassifier(piece_set))
    assert rec.recognize(unblend(captured, overlay), True).placement == b.board_fen()
