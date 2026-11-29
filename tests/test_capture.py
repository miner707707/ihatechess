from __future__ import annotations

import chess
import numpy as np
import pytest

from chessvision.capture.change_detector import ChangeDetector
from chessvision.capture.coords import (
    ScreenMap, image_to_logical, logical_to_image, logical_to_physical, match_screens)
from chessvision.capture.screen import PhysRect, looks_blank
from chessvision.capture.sync_loop import LoopCallbacks, LoopSettings, SyncLoop
from chessvision.chesslogic.tracker import GameTracker
from chessvision.config import Region
from chessvision.vision.classifier import TemplateClassifier, piece_set_from_position
from chessvision.vision.grid import detect_grid, slice_squares, warp_board
from chessvision.vision.recognizer import Recognizer

pytest.importorskip("PIL")
from synth_board import RenderSpec, random_position, render  # noqa: E402

def game_boards(seed: int = 7, plies: int = 90) -> list[chess.Board]:
    """A long random legal game (captures, checks, castling, promotions all occur)."""
    import random

    rng = random.Random(seed)
    b = chess.Board()
    out = [b.copy()]
    for _ in range(plies):
        moves = list(b.legal_moves)
        if not moves:
            break
        # Prefer captures/castling/promotions a bit so special moves show up.
        special = [m for m in moves if b.is_capture(m) or b.is_castling(m) or m.promotion]
        b.push(rng.choice(special if special and rng.random() < 0.4 else moves))
        out.append(b.copy())
    return out


@pytest.fixture(scope="module")
def recognizer_factory():
    img = render(chess.BaseBoard(), RenderSpec(square=56, margin=(9, 14, 22, 5)))
    grid = detect_grid(img)
    assert grid is not None
    ps = piece_set_from_position("synth", slice_squares(warp_board(img, grid.quad), True))
    return lambda: Recognizer(TemplateClassifier(ps))


# --- coordinates --------------------------------------------------------------------------

def test_logical_to_physical_mixed_dpi() -> None:
    # Windows: primary 1920x1080 at 150 % (logical 1280x720), secondary 1920x1080 at 100 %.
    maps = match_screens([Region(0, 0, 1280, 720), Region(1280, 0, 1920, 1080)],
                         [PhysRect(0, 0, 1920, 1080), PhysRect(1920, 0, 1920, 1080)])
    assert logical_to_physical(Region(100, 50, 400, 400), maps) == PhysRect(150, 75, 600, 600)
    assert logical_to_physical(Region(1380, 50, 400, 400), maps) == PhysRect(2020, 50, 400, 400)


def test_macos_points_identity() -> None:
    maps = [ScreenMap(Region(0, 0, 1440, 900), PhysRect(0, 0, 1440, 900))]
    assert logical_to_physical(Region(10, 20, 300, 300), maps) == PhysRect(10, 20, 300, 300)
    # Retina capture is 600x600 for a 300x300 point region.
    assert image_to_logical(600, 300, Region(10, 20, 300, 300), 600, 600) == (310, 170)
    assert logical_to_image(310, 170, Region(10, 20, 300, 300), 600, 600) == (600, 300)


def test_looks_blank() -> None:
    assert looks_blank(np.zeros((10, 10, 3), np.uint8))
    assert not looks_blank(np.random.default_rng(0).integers(0, 255, (10, 10, 3), dtype=np.uint8))


# --- change detection ---------------------------------------------------------------------

def test_change_detector_sees_every_move() -> None:
    det = ChangeDetector(size=32, threshold=2)
    boards = game_boards()
    prev = render(boards[0], RenderSpec(square=56))
    det.commit(prev)
    assert not det.changed(prev.copy())
    missed = 0
    for b in boards[1:]:
        img = render(b, RenderSpec(square=56))
        missed += not det.changed(img)
        det.commit(img)
    assert missed == 0


# --- loop ---------------------------------------------------------------------------------

class FakeClock:
    def __init__(self) -> None:
        self.t = 100.0

    def __call__(self) -> float:
        return self.t


def test_loop_replays_full_game(recognizer_factory) -> None:
    boards = game_boards()
    assert len(boards) > 60
    frames = []
    for i, b in enumerate(boards):
        last = b.move_stack[-1] if b.move_stack else None
        hl = {last.from_square: (255, 255, 0, 90), last.to_square: (255, 255, 0, 90)} if last else {}
        img = render(b, RenderSpec(square=56, margin=(9, 14, 22, 5), highlights=hl, noise=1.5, seed=i))
        frames += [img, img, img]  # each position is visible for three ticks
    it = iter(frames)
    events = []
    clock = FakeClock()
    tracker = GameTracker()
    loop = SyncLoop(lambda: next(it, None), recognizer_factory(), tracker, lambda: True,
                    settings=LoopSettings(stable_frames=2), clock=clock,
                    callbacks=LoopCallbacks(on_event=lambda e, r: events.append(e)))
    for _ in frames:
        clock.t += 0.4
        loop.tick()
    assert tracker.board is not None
    assert tracker.board.move_stack == boards[-1].move_stack
    assert tracker.fen == boards[-1].fen()
    assert sum(e.kind == "move" for e in events) == len(boards) - 1


def test_loop_ignores_transient_frames(recognizer_factory) -> None:
    start = chess.Board()
    e4 = chess.Board()
    e4.push_uci("e2e4")
    drag = e4.copy()
    drag.remove_piece_at(chess.E4)  # piece "in the air" for one frame
    seq = [render(start), render(start), render(drag), render(e4), render(e4)]
    it = iter(seq)
    clock = FakeClock()
    tracker = GameTracker()
    kinds = []
    loop = SyncLoop(lambda: next(it, None), recognizer_factory(), tracker, lambda: True,
                    clock=clock, callbacks=LoopCallbacks(on_event=lambda e, r: kinds.append(e.kind)))
    for _ in seq:
        clock.t += 0.4
        loop.tick()
    assert kinds == ["new_game", "move"] and tracker.board is not None
    assert [m.uci() for m in tracker.board.move_stack] == ["e2e4"]


def test_loop_skips_unchanged_and_overlay_frames(recognizer_factory) -> None:
    img = render(chess.Board())
    clock = FakeClock()
    overlay_changed = {"t": 0.0}
    loop = SyncLoop(lambda: img, recognizer_factory(), GameTracker(), lambda: True, clock=clock,
                    overlay=lambda shape: (None, overlay_changed["t"]))
    reports = []
    for _ in range(4):
        clock.t += 0.4
        reports.append(loop.tick())
    assert [r.processed for r in reports] == [True, True, False, False]
    assert reports[-1].skipped == "unchanged"
    overlay_changed["t"] = clock.t + 0.35
    clock.t += 0.4
    assert loop.tick().skipped == "overlay"
    clock.t += 5.0  # forced re-check after max_skip_s
    assert loop.tick().processed


def test_loop_reports_board_lost_and_recovers(recognizer_factory) -> None:
    good = render(chess.Board())
    rng = np.random.default_rng(3)
    # Busy page content without a board (not a "blank capture").
    no_board = [rng.integers(0, 255, good.shape, dtype=np.uint8) for _ in range(6)]
    seq = [good] * 2 + no_board + [good] * 2
    it = iter(seq)
    clock = FakeClock()
    loop = SyncLoop(lambda: next(it, None), recognizer_factory(), GameTracker(), lambda: True,
                    settings=LoopSettings(board_lost_frames=5), clock=clock)
    reports = []
    for _ in seq:
        clock.t += 0.4
        reports.append(loop.tick())
    assert any(r.board_lost for r in reports)
    assert reports[-1].board_found


def test_loop_handles_moved_board(recognizer_factory) -> None:
    b = chess.Board()
    first = render(b, RenderSpec(square=56, margin=(9, 14, 22, 5)))
    b.push_uci("d2d4")
    moved = render(b, RenderSpec(square=56, margin=(25, 3, 6, 16)))  # same size, shifted
    seq = [first, first, moved, moved]
    it = iter(seq)
    clock = FakeClock()
    tracker = GameTracker()
    loop = SyncLoop(lambda: next(it, None), recognizer_factory(), tracker, lambda: True, clock=clock)
    for _ in seq:
        clock.t += 0.4
        loop.tick()
    assert tracker.board is not None and [m.uci() for m in tracker.board.move_stack] == ["d2d4"]


def test_threaded_loop_runs_at_target_rate(recognizer_factory) -> None:
    import time
    img = render(chess.Board())
    rates = []
    loop = SyncLoop(lambda: img, recognizer_factory(), GameTracker(), lambda: True,
                    settings=LoopSettings(interval_s=0.25),
                    callbacks=LoopCallbacks(on_frame=lambda r: rates.append(r.captures_per_s)))
    loop.start()
    time.sleep(2.2)
    loop.stop()
    assert len(rates) >= 7 and rates[-1] >= 2.0
