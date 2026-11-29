"""The capture → recognition → tracking loop (runs on its own thread, no GUI).

Per tick (every ``interval_s``):
 1. grab the calibrated region;
 2. skip the frame if our overlay repainted within ``overlay_settle_s``
    (the compositor may still show the old overlay);
 3. remove our own overlay from the pixels (see ``overlay_removal``);
 4. skip if the downscaled hash says nothing changed (a forced re-check
    happens every ``max_skip_s`` as a safety net);
 5. recognise; require ``stable_frames`` identical placements in a row so
    piece drags and move animations are ignored;
 6. hand stable placements to the :class:`GameTracker`, which accepts only
    positions reachable by legal moves.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

import chess
import numpy as np

from chessvision.capture.change_detector import ChangeDetector
from chessvision.capture.screen import looks_blank
from chessvision.chesslogic.placement import Placement
from chessvision.chesslogic.tracker import GameTracker, TrackEvent
from chessvision.vision.grid import Quad
from chessvision.vision.overlay_removal import unblend
from chessvision.vision.recognizer import RecognitionResult, Recognizer

log = logging.getLogger(__name__)

Grab = Callable[[], np.ndarray | None]
OverlayProvider = Callable[[tuple[int, int]], tuple[np.ndarray | None, float]]


@dataclass
class LoopSettings:
    interval_s: float = 0.4
    hash_size: int = 32
    change_threshold: int = 2
    stable_frames: int = 2
    overlay_settle_s: float = 0.12
    board_lost_frames: int = 5
    min_square_confidence: float = 0.55
    max_skip_s: float = 2.0


@dataclass
class FrameReport:
    """Status of one tick, for the UI's indicators."""

    timestamp: float
    processed: bool
    skipped: str = ""  # "unchanged", "overlay", "capture failed", ...
    board_found: bool = False
    board_lost: bool = False
    recognition: RecognitionResult | None = None
    stable: bool = False
    low_confidence: bool = False
    captures_per_s: float = 0.0
    image: np.ndarray | None = None


@dataclass
class LoopCallbacks:
    on_frame: Callable[[FrameReport], None] = lambda r: None
    on_event: Callable[[TrackEvent, RecognitionResult], None] = lambda e, r: None


class SyncLoop:
    def __init__(
        self,
        grab: Grab,
        recognizer: Recognizer,
        tracker: GameTracker,
        white_bottom: Callable[[], bool],
        manual_quad: Callable[[], Quad | None] = lambda: None,
        overlay: OverlayProvider | None = None,
        settings: LoopSettings | None = None,
        callbacks: LoopCallbacks | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.grab = grab
        self.recognizer = recognizer
        self.tracker = tracker
        self.white_bottom = white_bottom
        self.manual_quad = manual_quad
        self.overlay = overlay
        self.settings = settings or LoopSettings()
        self.callbacks = callbacks or LoopCallbacks()
        self.clock = clock
        self.lock = threading.RLock()  # guards tracker/recognizer against UI-thread edits
        self._detector = ChangeDetector(self.settings.hash_size, self.settings.change_threshold)
        self._candidate: Placement | None = None
        self._candidate_count = 0
        self._misses = 0
        self._last_processed = -1e9
        self._last_shape: tuple[int, ...] | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._tick_times: list[float] = []

    # -- lifecycle -------------------------------------------------------------------------
    def start(self) -> None:
        if self.running:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="sync-loop", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 3.0) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout)
        self._thread = None

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def invalidate(self) -> None:
        """Force full re-detection on the next tick (orientation/region/classifier changed)."""
        with self.lock:
            self._detector.reset()
            self.recognizer.forget_grid()
            self._candidate, self._candidate_count = None, 0

    def _run(self) -> None:
        while not self._stop.is_set():
            started = self.clock()
            try:
                self.tick()
            except Exception:  # noqa: BLE001 - keep the loop alive, report and continue
                log.exception("sync loop tick failed")
            elapsed = self.clock() - started
            self._stop.wait(max(0.0, self.settings.interval_s - elapsed))

    # -- one iteration (also called directly by tests) --------------------------------------
    def tick(self) -> FrameReport:
        now = self.clock()
        self._tick_times = [t for t in self._tick_times if now - t < 5.0] + [now]
        rate = (len(self._tick_times) - 1) / max(1e-6, now - self._tick_times[0]) \
            if len(self._tick_times) > 1 else 0.0

        def report(**kw: object) -> FrameReport:
            r = FrameReport(timestamp=now, captures_per_s=rate, **kw)  # type: ignore[arg-type]
            self.callbacks.on_frame(r)
            return r

        try:
            img = self.grab()
        except Exception as exc:  # noqa: BLE001
            log.warning("capture failed: %s", exc)
            return report(processed=False, skipped=f"capture failed: {exc}")
        if img is None:
            return report(processed=False, skipped="capture failed")
        if looks_blank(img):
            return report(processed=False, skipped="blank capture (screen permission?)")

        if self.overlay is not None:
            overlay_img, changed_at = self.overlay(img.shape[:2])
            if now - changed_at < self.settings.overlay_settle_s:
                return report(processed=False, skipped="overlay")
            try:
                img = unblend(img, overlay_img)
            except ValueError:
                pass  # size mismatch during a resize; use the raw capture this time

        with self.lock:
            if img.shape != self._last_shape:
                self._last_shape = img.shape
                self.recognizer.forget_grid()
            forced = now - self._last_processed >= self.settings.max_skip_s
            if not forced and not self._detector.changed(img):
                return report(processed=False, skipped="unchanged", board_found=self._misses == 0)
            self._last_processed = now
            self._detector.commit(img)
            return self._process(img, report)

    def _process(self, img: np.ndarray, report: Callable[..., FrameReport]) -> FrameReport:
        res = self.recognizer.recognize(img, self.white_bottom(), self.manual_quad())
        if not res.ok:
            self._misses += 1
            if res.error == "board not found":
                self.recognizer.forget_grid()
                self._detector.reset()  # retry detection next tick even if unchanged
            return report(processed=True, recognition=res, image=img,
                          board_lost=self._misses >= self.settings.board_lost_frames)
        self._misses = 0
        low = res.min_confidence < self.settings.min_square_confidence
        if res.placement == self._candidate:
            self._candidate_count += 1
        else:
            self._candidate, self._candidate_count = res.placement, 1
            self._detector.reset()  # make sure the next tick re-checks stability
        stable = self._candidate_count >= self.settings.stable_frames
        frame = report(processed=True, recognition=res, image=img, board_found=True,
                       stable=stable, low_confidence=low)
        if stable and not low and self._candidate_count == self.settings.stable_frames:
            assert res.placement is not None
            event = self.tracker.update(res.placement)
            self.callbacks.on_event(event, res)
        return frame

    # -- manual corrections from the validation preview ------------------------------------
    def apply_correction(self, placement: Placement) -> TrackEvent:
        with self.lock:
            self._candidate, self._candidate_count = placement, self.settings.stable_frames
            return self.tracker.update(placement)

    def set_turn(self, color: chess.Color) -> bool:
        with self.lock:
            return self.tracker.set_turn(color)
