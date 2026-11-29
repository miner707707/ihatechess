"""Background Stockfish service.

One worker thread owns one engine process. The UI submits positions with
:meth:`EngineService.submit`; only the most recent request matters, so a new
submission cancels the running search. Results stream back through the
``on_update`` callback (called on the worker thread; the GUI layer re-posts
them to the Qt main thread with a queued signal).

If the engine process dies, the service restarts it up to ``max_restarts``
times in a row and re-runs the interrupted request.
"""

from __future__ import annotations

import enum
import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field

import chess
import chess.engine

from chessvision.engine.discovery import popen_engine
from chessvision.engine.score import Score, terminal_score

log = logging.getLogger(__name__)


class EngineStatus(enum.Enum):
    STOPPED = "stopped"
    STARTING = "starting"
    READY = "ready"
    ANALYSING = "analysing"
    CRASHED = "crashed"
    MISSING = "missing"


@dataclass
class PVLine:
    rank: int  # 1 = best
    move: chess.Move
    san: str
    score: Score  # White's point of view
    pv: list[chess.Move] = field(default_factory=list)
    depth: int = 0


@dataclass
class AnalysisUpdate:
    request_id: int
    fen: str
    depth: int
    lines: list[PVLine]
    final: bool


@dataclass
class _Request:
    request_id: int
    board: chess.Board
    limit: chess.engine.Limit
    multipv: int


UpdateCallback = Callable[[AnalysisUpdate], None]
StatusCallback = Callable[[EngineStatus, str], None]


def lines_from_infos(board: chess.Board, infos: list[chess.engine.InfoDict]) -> list[PVLine]:
    lines: list[PVLine] = []
    for rank, info in enumerate(infos, start=1):
        pv = info.get("pv") or []
        score = info.get("score")
        if not pv or score is None:
            continue
        lines.append(PVLine(rank=rank, move=pv[0], san=board.san(pv[0]), score=score.white(),
                            pv=list(pv), depth=int(info.get("depth", 0))))
    return lines


def analyse_lines(
    engine: chess.engine.SimpleEngine, board: chess.Board, limit: chess.engine.Limit, multipv: int
) -> list[PVLine]:
    """Blocking multi-PV analysis (used by post-game review)."""
    if board.is_game_over(claim_draw=False):
        return []
    infos = engine.analyse(board, limit, multipv=multipv)
    return lines_from_infos(board, infos)


class EngineService:
    def __init__(
        self,
        path: str,
        on_update: UpdateCallback,
        on_status: StatusCallback | None = None,
        options: dict[str, object] | None = None,
        max_restarts: int = 3,
        emit_interval_s: float = 0.2,
    ) -> None:
        self.path = path
        self._on_update = on_update
        self._on_status = on_status or (lambda s, m: None)
        self._options = dict(options or {})
        self._options_dirty = True
        self.max_restarts = max_restarts
        self.emit_interval_s = emit_interval_s
        self.status = EngineStatus.STOPPED

        self._cv = threading.Condition()
        self._pending: _Request | None = None
        self._stopping = False
        self._next_id = 0
        self._thread: threading.Thread | None = None
        self._engine: chess.engine.SimpleEngine | None = None
        self._consecutive_failures = 0

    # -- public API (any thread) --------------------------------------------------------
    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stopping = False
        self._thread = threading.Thread(target=self._run, name="engine-service", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        with self._cv:
            self._stopping = True
            self._pending = None
            self._cv.notify_all()
        if self._thread:
            self._thread.join(timeout)
        self._close_engine()
        self._set_status(EngineStatus.STOPPED, "")

    def set_options(self, options: dict[str, object]) -> None:
        with self._cv:
            self._options.update(options)
            self._options_dirty = True

    def set_path(self, path: str) -> None:
        with self._cv:
            self.path = path
            self._consecutive_failures = 0
        self._close_engine()

    def submit(self, board: chess.Board, limit: chess.engine.Limit, multipv: int = 3) -> int:
        with self._cv:
            self._next_id += 1
            self._pending = _Request(self._next_id, board.copy(), limit, max(1, multipv))
            self._cv.notify_all()
            return self._next_id

    def cancel(self) -> None:
        with self._cv:
            self._next_id += 1
            self._pending = None
            self._cv.notify_all()

    # -- worker ---------------------------------------------------------------------------
    def _run(self) -> None:
        while True:
            with self._cv:
                while self._pending is None and not self._stopping:
                    self._cv.wait()
                if self._stopping:
                    return
                req, self._pending = self._pending, None
            assert req is not None
            self._handle(req)

    def _handle(self, req: _Request) -> None:
        done = terminal_score(req.board)
        if done is not None:
            self._on_update(AnalysisUpdate(req.request_id, req.board.fen(), 0, [], True))
            return
        engine = self._ensure_engine()
        if engine is None:
            return
        self._set_status(EngineStatus.ANALYSING, "")
        try:
            self._search(engine, req)
            self._consecutive_failures = 0
            self._set_status(EngineStatus.READY, "")
        except (chess.engine.EngineTerminatedError, chess.engine.EngineError, OSError) as exc:
            self._consecutive_failures += 1
            log.error("engine failure (%d/%d): %s", self._consecutive_failures,
                      self.max_restarts, exc)
            self._close_engine()
            if self._consecutive_failures <= self.max_restarts:
                self._set_status(EngineStatus.STARTING, "restarting after crash")
                with self._cv:
                    if self._pending is None:
                        self._pending = req
            else:
                self._set_status(EngineStatus.CRASHED, f"engine keeps crashing: {exc}")

    def _search(self, engine: chess.engine.SimpleEngine, req: _Request) -> None:
        latest: dict[int, chess.engine.InfoDict] = {}
        last_emit = 0.0
        with engine.analysis(req.board, req.limit, multipv=req.multipv) as analysis:
            for info in analysis:
                if self._superseded(req):
                    analysis.stop()
                    return
                if "pv" in info and "score" in info:
                    latest[int(info.get("multipv", 1))] = info
                now = time.monotonic()
                if latest and now - last_emit >= self.emit_interval_s:
                    last_emit = now
                    self._emit(req, latest, final=False)
        if not self._superseded(req) and latest:
            self._emit(req, latest, final=True)

    def _emit(self, req: _Request, latest: dict[int, chess.engine.InfoDict], final: bool) -> None:
        infos = [latest[k] for k in sorted(latest)]
        lines = lines_from_infos(req.board, infos)
        depth = max((ln.depth for ln in lines), default=0)
        self._on_update(AnalysisUpdate(req.request_id, req.board.fen(), depth, lines, final))

    def _superseded(self, req: _Request) -> bool:
        with self._cv:
            return self._stopping or self._next_id != req.request_id

    def _ensure_engine(self) -> chess.engine.SimpleEngine | None:
        if self._engine is None:
            if self._consecutive_failures > self.max_restarts:
                return None
            self._set_status(EngineStatus.STARTING, "")
            try:
                self._engine = popen_engine(self.path)
                self._options_dirty = True
            except (OSError, chess.engine.EngineError, TimeoutError) as exc:
                log.error("cannot start engine %r: %s", self.path, exc)
                self._engine = None
                self._consecutive_failures = self.max_restarts + 1
                self._set_status(EngineStatus.MISSING, f"cannot start {self.path}: {exc}")
                return None
        if self._options_dirty:
            with self._cv:
                opts, self._options_dirty = dict(self._options), False
            known = {k: v for k, v in opts.items() if k in self._engine.options}
            if known:
                self._engine.configure(known)
        return self._engine

    def _close_engine(self) -> None:
        engine, self._engine = self._engine, None
        if engine is not None:
            try:
                engine.quit()
            except (chess.engine.EngineError, OSError, TimeoutError):
                try:
                    engine.close()
                except Exception:  # noqa: BLE001 - best effort cleanup
                    pass

    def _set_status(self, status: EngineStatus, message: str) -> None:
        self.status = status
        self._on_status(status, message)

    # For tests: kill the process to simulate a crash.
    def _kill_engine_process_for_test(self) -> None:
        if self._engine is not None:
            self._engine.transport.kill()  # type: ignore[attr-defined]
