"""Move categories and the rules that assign them.

All numbers come from :class:`chessvision.config.AnalysisConfig`.

Inputs per move (see :class:`MoveFacts`): the engine's best line before the
move (and the second-best line), the evaluation after the move, whether the
move is in the opening book, and the material it gives up by static exchange.
Evaluations are White-POV ``Score`` objects; everything below is converted to
the **mover's** point of view.

Default grading: expected points (Chess.com's published scale)
------------------------------------------------------------
Expected points = win% / 100 from the win-probability model. A move "gives
away" the drop in expected points: Best = engine's top move; Excellent ≤ 0.02;
Good ≤ 0.05; Inaccuracy ≤ 0.10; Mistake ≤ 0.20; Blunder > 0.20.
Brilliant = a good piece sacrifice: best or nearly best (≤ 0.02), at least
``brilliant_min_sacrifice`` [2] pawns of material given up (found by static
exchange *and* along the engine's best reply line; a pawn move counts only if
it gives up ≥ 3), the mover is ≥ ``brilliant_min_eval_cp`` [+1.00] afterwards,
and was not already completely winning (< ``decided_threshold_cp`` [6.00]).
Great = the top move when every alternative gives away ≥ ``great_min_gap`` [0.10].
Chess.com's exact model is proprietary, so labels can still differ from theirs.

The older centipawn and Lichess win-% modes are kept (``classify_by``).

Definitions (defaults in brackets)
----------------------------------
CPL (centipawn loss) = max(0, best_eval_before − eval_after), mover POV, capped
at ``cpl_cap`` [1000]; mate scores count as ±(``mate_score_cp`` − N).

Rules, applied in this order (first match wins):

0. **Forced →** the mover had only one legal move.
1. **Blunder (??)** if the move *allows* a forced mate that did not exist
   before, or *misses* a forced mate the mover had (``missed_mate_is_blunder``).
   A missed mate where the mover still has a mate is not a blunder.
2. **Brilliant (!!)** (heuristic) the move is the engine's top choice, gives up
   at least ``brilliant_min_sacrifice`` [2] pawns of material by static
   exchange, and the mover's eval after the move is ≥ ``brilliant_min_eval_cp``
   [+100] and not lower than before by more than the Best threshold.
3. **Great (!)** (heuristic) the move is the top choice and the second-best
   line is at least ``great_gap_cp`` [200] worse for the mover, and the
   position was not already decided.
4. **Book** the position after the move is in the bundled opening list (only
   checked within the first ``book_max_ply`` [30] plies).
   **Missed Win** the mover was ≥ ``missed_win_from_cp`` [+300] and is now within
   ±``missed_win_to_cp`` [100] (winning → roughly equal).
   **Miss ✕** the opponent's previous move was a Mistake/Blunder/Missed Win and this
   move loses ≥ ``good_max_cpl`` [50] (but < 250) instead of punishing it.
5. **Best** the move is the engine's top choice, or CPL < ``best_max_cpl`` [10].
   **Excellent** CPL < ``excellent_max_cpl`` [25].
6. **Good** CPL < ``good_max_cpl`` [50].
7. **Inaccuracy (?!)** CPL < ``inaccuracy_max_cpl`` [100].
8. **Mistake (?)** CPL < ``mistake_max_cpl`` [250].
9. **Blunder (??)** otherwise.

With ``classify_by = "win_pct"`` rules 5–9 use the drop in win percentage
instead (Best ≤ 1, Inaccuracy ≥ 5, Mistake ≥ 10, Blunder ≥ 15 points; Lichess
uses the same 5/10/15 steps).

Decided positions: if the mover's eval before the move is beyond
±``decided_threshold_cp`` [600] *and* the eval after stays beyond the same
threshold on the same side, the result did not change; the move is labelled
Best/Good only (never Inaccuracy/Mistake/Blunder from CPL alone) and is
excluded from CPL and accuracy averages (``counted = False``). Mate rules
(1) still apply.

Brilliant and Great are heuristics written for this app. They are **not** the
same as Chess.com's or Lichess's proprietary logic and will disagree with them
at times.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass

import chess
import chess.pgn

from chessvision.analysis.win_prob import WinModel, get_model
from chessvision.config import AnalysisConfig
from chessvision.engine.score import Score, mate_for, mover_cp


class Category(enum.Enum):
    BRILLIANT = "Brilliant"
    GREAT = "Great"
    BEST = "Best"
    EXCELLENT = "Excellent"
    GOOD = "Good"
    BOOK = "Book"
    FORCED = "Forced"
    INACCURACY = "Inaccuracy"
    MISTAKE = "Mistake"
    MISS = "Miss"
    MISSED_WIN = "Missed Win"
    BLUNDER = "Blunder"

    @property
    def symbol(self) -> str:
        """Plain-text symbol (PGN-style where one exists); icons are drawn in the UI."""
        return _SYMBOLS[self]

    @property
    def nag(self) -> int | None:
        return _NAGS.get(self)


_SYMBOLS = {
    Category.BRILLIANT: "!!", Category.GREAT: "!", Category.BEST: "★", Category.EXCELLENT: "✓✓",
    Category.GOOD: "✓", Category.BOOK: "Bk", Category.FORCED: "→", Category.INACCURACY: "?!",
    Category.MISTAKE: "?", Category.MISS: "✕", Category.MISSED_WIN: "−", Category.BLUNDER: "??",
}
_NAGS = {
    Category.BRILLIANT: chess.pgn.NAG_BRILLIANT_MOVE, Category.GREAT: chess.pgn.NAG_GOOD_MOVE,
    Category.FORCED: chess.pgn.NAG_FORCED_MOVE, Category.INACCURACY: chess.pgn.NAG_DUBIOUS_MOVE,
    Category.MISTAKE: chess.pgn.NAG_MISTAKE, Category.MISS: chess.pgn.NAG_MISTAKE,
    Category.MISSED_WIN: chess.pgn.NAG_MISTAKE, Category.BLUNDER: chess.pgn.NAG_BLUNDER,
}
DISPLAY_ORDER = (Category.BRILLIANT, Category.GREAT, Category.BEST, Category.EXCELLENT, Category.GOOD,
                 Category.BOOK, Category.FORCED, Category.INACCURACY, Category.MISTAKE, Category.MISS,
                 Category.MISSED_WIN, Category.BLUNDER)


@dataclass
class MoveFacts:
    mover: chess.Color
    played: chess.Move
    best_move: chess.Move | None
    best_before: Score  # eval of the best line before the move (White POV)
    after: Score  # eval of the position after the played move (White POV)
    second_before: Score | None = None  # second-best line before the move
    in_book: bool = False
    material_given: int = 0  # pawn units given up by static exchange (>= 0)
    legal_moves: int = 0  # number of legal moves the mover had (1 = forced)
    moved_piece: chess.PieceType = chess.PAWN
    pieces_given: int = 0  # value of pieces (not pawns) given up along the line
    opponent_erred: bool = False  # opponent's previous move was a mistake/blunder/missed win


@dataclass
class Classification:
    category: Category
    cpl: int
    win_before: float  # mover POV
    win_after: float
    counted: bool  # included in CPL / accuracy averages
    reason: str = ""

    @property
    def win_drop(self) -> float:
        return max(0.0, self.win_before - self.win_after)


class MoveClassifier:
    def __init__(self, cfg: AnalysisConfig | None = None, model: WinModel | None = None) -> None:
        self.cfg = cfg or AnalysisConfig()
        self.model = model or get_model(self.cfg.win_prob_model)

    def cpl(self, facts: MoveFacts) -> int:
        c = self.cfg
        before = mover_cp(facts.best_before, facts.mover, c.mate_score_cp)
        after = mover_cp(facts.after, facts.mover, c.mate_score_cp)
        return min(c.cpl_cap, max(0, before - after))

    def classify(self, facts: MoveFacts) -> Classification:
        c = self.cfg
        mover = facts.mover
        before_cp = mover_cp(facts.best_before, mover, c.mate_score_cp)
        after_cp = mover_cp(facts.after, mover, c.mate_score_cp)
        cpl = self.cpl(facts)
        win_before = self.model(before_cp)
        win_after = self.model(after_cp)
        is_top = facts.best_move is not None and facts.played == facts.best_move

        decided = (
            (before_cp >= c.decided_threshold_cp and after_cp >= c.decided_threshold_cp)
            or (before_cp <= -c.decided_threshold_cp and after_cp <= -c.decided_threshold_cp)
        )

        def result(cat: Category, reason: str, counted: bool | None = None) -> Classification:
            return Classification(cat, cpl, win_before, win_after,
                                  (not decided) if counted is None else counted, reason)

        # 0. Only one legal move
        if facts.legal_moves == 1:
            return result(Category.FORCED, "only legal move")

        # 1. Mate rules
        opp = not mover
        had_mate = mate_for(facts.best_before, mover) is not None
        still_mate = mate_for(facts.after, mover) is not None
        opp_mate_before = mate_for(facts.best_before, opp) is not None
        opp_mate_after = mate_for(facts.after, opp) is not None
        if opp_mate_after and not opp_mate_before:
            return result(Category.BLUNDER, "allows a forced mate", counted=True)
        if had_mate and not still_mate and c.missed_mate_is_blunder:
            return result(Category.BLUNDER, "misses a forced mate", counted=True)

        ep_loss = max(0.0, win_before - win_after) / 100.0  # expected points given away

        # 2. Brilliant: a good piece sacrifice (Chess.com's description): best or nearly
        #    best, material really given up, better position afterwards, and the mover
        #    was not already completely winning without it.
        near_best = is_top or ep_loss <= c.ep_excellent_max
        real_sacrifice = (facts.pieces_given >= 3 and facts.material_given >= 1) or (
            facts.material_given >= c.brilliant_min_sacrifice
            and (facts.moved_piece != chess.PAWN or facts.material_given >= 3))
        if (near_best and real_sacrifice and after_cp >= c.brilliant_min_eval_cp
                and before_cp < c.decided_threshold_cp):
            return result(Category.BRILLIANT, f"sound sacrifice of {facts.material_given}")

        # 3. Great: the only good move (every alternative loses a lot), or it turns the game.
        if is_top and facts.second_before is not None and not decided:
            second_cp = mover_cp(facts.second_before, mover, c.mate_score_cp)
            gap_ep = max(0.0, win_before - self.model(second_cp)) / 100.0
            gap_ok = gap_ep >= c.great_min_gap if c.classify_by == "expected_points" \
                else before_cp - second_cp >= c.great_gap_cp
            if gap_ok:
                return result(Category.GREAT, "only move that holds the evaluation")

        # 4. Book
        if facts.in_book:
            return result(Category.BOOK, "opening theory")

        # Missed win: a winning position thrown back to roughly equal.
        if (before_cp >= c.missed_win_from_cp and -c.missed_win_to_cp < after_cp < c.missed_win_to_cp
                and not is_top):
            return result(Category.MISSED_WIN, "a winning position became equal")

        # Miss: the opponent just erred and this move doesn't punish it.
        if facts.opponent_erred and not is_top and not decided:
            missed = (c.ep_good_max <= ep_loss <= c.ep_mistake_max) if c.classify_by == "expected_points" \
                else (c.good_max_cpl <= cpl < c.mistake_max_cpl)
            if missed:
                return result(Category.MISS, "didn't punish the opponent's mistake")

        # Decided positions: no CPL-based penalties.
        if decided:
            cat = Category.BEST if (is_top or cpl < c.best_max_cpl) else (
                Category.EXCELLENT if cpl < c.excellent_max_cpl else Category.GOOD)
            return result(cat, "position already decided")

        # 5–9.
        if c.classify_by == "expected_points":
            if is_top or ep_loss <= c.ep_best_max:
                return result(Category.BEST, "")
            if ep_loss <= c.ep_excellent_max:
                return result(Category.EXCELLENT, "")
            if ep_loss <= c.ep_good_max:
                return result(Category.GOOD, "")
            if ep_loss <= c.ep_inaccuracy_max:
                return result(Category.INACCURACY, "")
            if ep_loss <= c.ep_mistake_max:
                return result(Category.MISTAKE, "")
            return result(Category.BLUNDER, "")
        if c.classify_by == "win_pct":
            drop = max(0.0, win_before - win_after)
            if is_top or drop <= c.best_max_win_drop:
                return result(Category.BEST, "")
            if drop <= c.best_max_win_drop * 2.5:
                return result(Category.EXCELLENT, "")
            if drop < c.inaccuracy_min_win_drop:
                return result(Category.GOOD, "")
            if drop < c.mistake_min_win_drop:
                return result(Category.INACCURACY, "")
            if drop < c.blunder_min_win_drop:
                return result(Category.MISTAKE, "")
            return result(Category.BLUNDER, "")

        if is_top or cpl < c.best_max_cpl:
            return result(Category.BEST, "")
        if cpl < c.excellent_max_cpl:
            return result(Category.EXCELLENT, "")
        if cpl < c.good_max_cpl:
            return result(Category.GOOD, "")
        if cpl < c.inaccuracy_max_cpl:
            return result(Category.INACCURACY, "")
        if cpl < c.mistake_max_cpl:
            return result(Category.MISTAKE, "")
        return result(Category.BLUNDER, "")
