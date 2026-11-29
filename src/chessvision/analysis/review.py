"""Full-game review: evaluate every position, classify every move, summarise.

The reviewer takes an ``analyse`` callable (board → engine lines) so it can be
driven by a real engine (:func:`engine_analyser`) or by fixed fixtures in tests.
Review always runs at full engine strength.
"""

from __future__ import annotations

import logging
import threading
from collections import Counter
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field

import chess
import chess.engine

from chessvision.analysis.accuracy import average_cpl, game_accuracy, move_accuracy
from chessvision.analysis.material import given_up, pieces_given_up
from chessvision.analysis.move_classifier import Category, Classification, MoveClassifier, MoveFacts
from chessvision.analysis.openings import OpeningBook
from chessvision.analysis.rating_estimate import estimate_rating
from chessvision.chesslogic.pgn_export import MoveAnnotation
from chessvision.config import AnalysisConfig
from chessvision.engine.discovery import popen_engine
from chessvision.engine.score import Score, format_score, terminal_score
from chessvision.engine.service import PVLine, analyse_lines

log = logging.getLogger(__name__)

Analyser = Callable[[chess.Board], list[PVLine]]
Progress = Callable[[int, int], None]


@dataclass
class MoveRow:
    ply: int  # 0-based
    move_number: int
    mover: chess.Color
    san: str
    uci: str
    eval_before: Score  # best line before the move, White POV
    eval_after: Score
    best_san: str
    classification: Classification
    accuracy: float

    @property
    def category(self) -> Category:
        return self.classification.category

    @property
    def cpl(self) -> int:
        return self.classification.cpl

    @property
    def label(self) -> str:
        dots = "." if self.mover == chess.WHITE else "..."
        return f"{self.move_number}{dots} {self.san}"

    def as_cells(self) -> list[str]:
        return [f"{self.move_number}{'.' if self.mover == chess.WHITE else '...'}", self.san,
                format_score(self.eval_before), format_score(self.eval_after),
                str(self.cpl), self.category.value]


@dataclass
class SideSummary:
    counts: Counter[Category] = field(default_factory=Counter)
    accuracy: float | None = None
    acpl: float | None = None
    estimated_rating: int | None = None


@dataclass
class GameReview:
    rows: list[MoveRow]
    white: SideSummary
    black: SideSummary
    opening: str = ""
    cancelled: bool = False

    def annotations(self) -> dict[int, MoveAnnotation]:
        out: dict[int, MoveAnnotation] = {}
        for r in self.rows:
            comment = f"{r.category.value} ({format_score(r.eval_after)})"
            if r.category in (Category.INACCURACY, Category.MISTAKE, Category.BLUNDER, Category.MISS,
                              Category.MISSED_WIN):
                comment += f" Best was {r.best_san}."
            out[r.ply] = MoveAnnotation(r.category.nag, comment)
        return out


class GameReviewer:
    def __init__(self, analyse: Analyser, cfg: AnalysisConfig | None = None,
                 book: OpeningBook | None = None) -> None:
        self.analyse = analyse
        self.cfg = cfg or AnalysisConfig()
        self.classifier = MoveClassifier(self.cfg)
        self.book = book if book is not None else (OpeningBook() if self.cfg.use_opening_book else None)

    def review(self, game: chess.Board, progress: Progress | None = None,
               cancel: threading.Event | None = None) -> GameReview:
        board = game.root()
        moves = list(game.move_stack)
        positions = [board.copy()]
        for m in moves:
            board.push(m)
            positions.append(board.copy())

        evals: list[tuple[Score, PVLine | None, PVLine | None]] = []
        total = len(positions)
        cancelled = False
        for i, pos in enumerate(positions):
            if cancel is not None and cancel.is_set():
                cancelled = True
                break
            term = terminal_score(pos)
            if term is not None:
                evals.append((term, None, None))
            else:
                lines = self.analyse(pos)
                if not lines:
                    evals.append((chess.engine.Cp(0), None, None))
                else:
                    evals.append((lines[0].score, lines[0], lines[1] if len(lines) > 1 else None))
            if progress:
                progress(i + 1, total)

        rows: list[MoveRow] = []
        for ply, move in enumerate(moves):
            if ply + 1 >= len(evals):
                break
            before = positions[ply]
            best_score, best_line, second_line = evals[ply]
            after_score = evals[ply + 1][0]
            in_book = bool(self.book and ply < self.cfg.book_max_ply
                           and self.book.contains(positions[ply + 1]))
            reply_line = evals[ply + 1][1]
            moved = before.piece_at(move.from_square)
            prev_cat = rows[-1].category if rows else None
            facts = MoveFacts(
                mover=before.turn, played=move,
                legal_moves=before.legal_moves.count(),
                opponent_erred=prev_cat in (Category.MISTAKE, Category.BLUNDER, Category.MISSED_WIN),
                best_move=best_line.move if best_line else None,
                best_before=best_score, after=after_score,
                second_before=second_line.score if second_line else None,
                in_book=in_book, material_given=given_up(before, move, reply_line.pv if reply_line else None),
                moved_piece=moved.piece_type if moved else chess.PAWN,
                pieces_given=pieces_given_up(before, move, reply_line.pv if reply_line else None))
            cls = self.classifier.classify(facts)
            rows.append(MoveRow(
                ply=ply, move_number=before.fullmove_number, mover=before.turn,
                san=before.san(move), uci=move.uci(), eval_before=best_score,
                eval_after=after_score, best_san=best_line.san if best_line else "",
                classification=cls, accuracy=move_accuracy(cls.win_before, cls.win_after)))

        opening = ""
        if self.book is not None:
            info = self.book.name_for_game(game)
            opening = f"{info.eco} {info.name}" if info else ""
        return GameReview(rows, summarise(rows, chess.WHITE), summarise(rows, chess.BLACK),
                          opening, cancelled)


def summarise(rows: list[MoveRow], color: chess.Color) -> SideSummary:
    mine = [r for r in rows if r.mover == color]
    counted = [r for r in mine if r.classification.counted]
    acpl = average_cpl(r.cpl for r in counted)
    return SideSummary(
        counts=Counter(r.category for r in mine),
        accuracy=game_accuracy(r.accuracy for r in counted),
        acpl=acpl,
        estimated_rating=estimate_rating(acpl),
    )


@contextmanager
def engine_analyser(path: str, depth: int | None, time_s: float | None = None,
                    threads: int = 1, hash_mb: int = 128) -> Iterator[Analyser]:
    """Open a full-strength engine for review; yields an ``Analyser``."""
    engine = popen_engine(path)
    try:
        opts = {k: v for k, v in {"Threads": threads, "Hash": hash_mb,
                                  "UCI_LimitStrength": False}.items() if k in engine.options}
        engine.configure(opts)
        limit = chess.engine.Limit(depth=depth, time=time_s)
        yield lambda board: analyse_lines(engine, board, limit, multipv=2)
    finally:
        engine.quit()
