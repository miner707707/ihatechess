"""Follow a game across recognised frames and keep a legal move history.

The tracker owns the authoritative :class:`chess.Board`. Side to move,
castling rights, en passant square and move counters are therefore derived
from the moves actually played, never guessed from a picture (except for the
very first frame of a game that did not start from the initial position, see
:func:`board_from_placement`).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Literal

import chess

from chessvision.chesslogic.move_diff import find_move_sequence
from chessvision.chesslogic.placement import Placement, board_from_placement, sanity_problems

log = logging.getLogger(__name__)

EventKind = Literal["unchanged", "move", "new_game", "takeback", "resync", "rejected"]


@dataclass
class TrackEvent:
    kind: EventKind
    moves: list[chess.Move] = field(default_factory=list)
    san: list[str] = field(default_factory=list)
    reason: str = ""
    fen: str = ""


@dataclass
class TrackerSettings:
    max_gap_plies: int = 2  # moves allowed between two observations (missed frames)
    max_takeback_plies: int = 4
    resync_after: int = 3  # identical unexplained (but sane) frames before resyncing
    start_turn: chess.Color = chess.WHITE  # side to move assumed for a mid-game first frame


class GameTracker:
    def __init__(self, settings: TrackerSettings | None = None) -> None:
        self.settings = settings or TrackerSettings()
        self.board: chess.Board | None = None
        self.finished_games: list[chess.Board] = []
        self._unexplained: Placement | None = None
        self._unexplained_count = 0

    # -- public API -----------------------------------------------------------------
    @property
    def fen(self) -> str | None:
        return self.board.fen() if self.board is not None else None

    def reset(self, board: chess.Board | None = None) -> None:
        if self.board is not None and self.board.move_stack:
            self.finished_games.append(self.board)
        self.board = board
        self._clear_unexplained()

    def set_turn(self, color: chess.Color) -> bool:
        """Override side to move; only allowed before any move was tracked."""
        if self.board is None or self.board.move_stack:
            return False
        self.board.turn = color
        self.board.ep_square = None
        return True

    def update(self, placement: Placement) -> TrackEvent:
        problems = sanity_problems(placement)
        if problems:
            return TrackEvent("rejected", reason="; ".join(problems), fen=self.fen or "")

        if self.board is None:
            return self._start(placement)

        board = self.board
        if board.board_fen() == placement:
            self._clear_unexplained()
            return TrackEvent("unchanged", fen=board.fen())

        if placement == chess.STARTING_BOARD_FEN and board.move_stack:
            return self._start(placement)

        seq = find_move_sequence(board, placement, max_plies=1)
        if seq:
            return self._apply(seq)

        back = self._find_takeback(placement)
        if back:
            undone = [board.pop() for _ in range(back)]
            self._clear_unexplained()
            log.info("takeback of %d ply", back)
            return TrackEvent("takeback", moves=undone, fen=board.fen())

        if self.settings.max_gap_plies > 1:
            seq = find_move_sequence(board, placement, max_plies=self.settings.max_gap_plies)
            if seq:
                return self._apply(seq)

        if not board.move_stack:
            # First move of a mid-game start: the turn guess may have been wrong.
            flipped = board.copy()
            flipped.turn = not flipped.turn
            flipped.ep_square = None
            seq = find_move_sequence(flipped, placement, max_plies=self.settings.max_gap_plies)
            if seq:
                self.board = flipped
                return self._apply(seq)

        return self._unexplained_frame(placement)

    # -- internals --------------------------------------------------------------------
    def _start(self, placement: Placement) -> TrackEvent:
        if placement == chess.STARTING_BOARD_FEN:
            new = chess.Board()
        else:
            new = board_from_placement(placement, self.settings.start_turn)
            if not new.is_valid():
                other = new.copy()
                other.turn = not other.turn
                if other.is_valid():
                    new = other
                else:
                    return TrackEvent("rejected", reason=f"illegal position: {new.status()!r}")
        self.reset(new)
        log.info("new game from %s", new.fen())
        return TrackEvent("new_game", fen=new.fen())

    def _apply(self, moves: list[chess.Move]) -> TrackEvent:
        assert self.board is not None
        san = []
        for move in moves:
            san.append(self.board.san(move))
            self.board.push(move)
        self._clear_unexplained()
        log.info("move %s -> %s", " ".join(san), self.board.fen())
        return TrackEvent("move", moves=moves, san=san, fen=self.board.fen())

    def _find_takeback(self, placement: Placement) -> int:
        assert self.board is not None
        probe = self.board.copy()
        for n in range(1, min(self.settings.max_takeback_plies, len(probe.move_stack)) + 1):
            probe.pop()
            if probe.board_fen() == placement:
                return n
        return 0

    def _unexplained_frame(self, placement: Placement) -> TrackEvent:
        if placement == self._unexplained:
            self._unexplained_count += 1
        else:
            self._unexplained, self._unexplained_count = placement, 1
        if self._unexplained_count >= self.settings.resync_after:
            assert self.board is not None
            turn = self.board.turn
            candidate = board_from_placement(placement, turn)
            if not candidate.is_valid():
                candidate.turn = not turn
            if candidate.is_valid():
                log.warning("resync: no legal path to %s; starting new segment", placement)
                self.reset(candidate)
                return TrackEvent("resync", reason="position not reachable by legal moves",
                                  fen=candidate.fen())
        return TrackEvent(
            "rejected",
            reason="no legal move sequence reaches this position",
            fen=self.fen or "",
        )

    def _clear_unexplained(self) -> None:
        self._unexplained, self._unexplained_count = None, 0
