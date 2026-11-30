"""The coach: finds the moments that matter in a reviewed game and says why, in a coach's own voice."""

from __future__ import annotations

import chess
import chess.engine
from chess.engine import Cp, Mate

from chessvision.analysis.review import GameReview, GameReviewer
from chessvision.config import AnalysisConfig
from chessvision.engine.service import PVLine


def review_of(plan: list[tuple[str, list[tuple[str, chess.engine.Score]]]], final: list[tuple[str, chess.engine.Score]]
              ) -> tuple[chess.Board, GameReview]:
    """Play `plan` (move, engine lines before it; scores White POV) and review it with fixed engine answers."""
    b, table = chess.Board(), {}
    for uci, lines in plan:
        table[b.epd()] = lines
        b.push_uci(uci)
    table[b.epd()] = final

    def analyse(board: chess.Board) -> list[PVLine]:
        out = []
        for rank, (u, s) in enumerate(table[board.epd()], 1):
            mv = chess.Move.from_uci(u)
            out.append(PVLine(rank, mv, board.san(mv), s, [mv], 10))
        return out
    return b, GameReviewer(analyse, AnalysisConfig(use_opening_book=False, classify_by="cpl")).review(b)


def hung_bishop() -> tuple[chess.Board, GameReview]:  # 1.e4 e5 2.Ba6?? bxa6
    return review_of([("e2e4", [("e2e4", Cp(30))]), ("e7e5", [("e7e5", Cp(30))]),
                      ("f1a6", [("g1f3", Cp(30))]), ("b7a6", [("b7a6", Cp(-300))])], [("g1f3", Cp(-300))])


def fools_mate_missed() -> tuple[chess.Board, GameReview]:  # 1.f3 e5 2.g4?? a6?! (Qh4# was there)
    return review_of([("f2f3", [("e2e4", Cp(30))]), ("e7e5", [("e7e5", Cp(-20))]),
                      ("g2g4", [("e2e4", Cp(-30))]), ("a7a6", [("d8h4", Mate(-1))])], [("e2e4", Cp(-30))])


def test_hung_piece_is_named_with_its_square() -> None:
    from chessvision.coach.moments import find_moments

    board, review = hung_bishop()
    [m] = find_moments(board, review.rows)
    assert (m.san, m.best_san, m.kind, m.piece, m.square, m.mover) == ("Ba6", "Nf3", "hung_piece", "bishop", "a6", chess.WHITE)
    assert m.phase == "opening" and m.cp_loss >= 300


def test_allowed_and_missed_mate() -> None:
    from chessvision.coach.moments import find_moments

    board, review = fools_mate_missed()
    kinds = {(m.san, m.kind) for m in find_moments(board, review.rows)}
    assert ("g4", "allowed_mate") in kinds and ("a6", "missed_mate") in kinds


def test_good_moves_are_not_moments() -> None:
    from chessvision.coach.moments import find_moments

    board, review = hung_bishop()
    assert all(m.san == "Ba6" for m in find_moments(board, review.rows))
    assert find_moments(board, review.rows, only=chess.BLACK) == []
