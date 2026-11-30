"""The coach: finds the moments that matter in a reviewed game and says why, in a coach's own voice."""

from __future__ import annotations

import re

import chess

from chess.engine import Cp

from tests_support import fools_mate_missed, hung_bishop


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


REAL_PLAYERS = ["levy", "rozman", "gotham", "magnus", "carlsen", "hikaru", "nakamura", "naroditsky", "danya",
                "cramling", "polgar", "polgár", "kasparov", "capablanca", "fischer", "ding", "liren", "firouzja",
                "alireza", "caruana", "fabiano"]


def test_twelve_original_coaches_six_polished() -> None:
    from chessvision.coach.personas import PERSONAS

    assert len(PERSONAS) == 12 and all(p.polished for p in PERSONAS)
    kinds = {"hung_piece", "allowed_mate", "missed_mate", "missed_material", "positional", "default"}
    assert all(kinds <= set(p.tips) for p in PERSONAS), "every coach has its own advice for every kind of mistake"
    assert len({p.tips["hung_piece"] for p in PERSONAS}) == 12
    assert len({p.id for p in PERSONAS}) == len({p.name for p in PERSONAS}) == len({p.colour for p in PERSONAS}) == 12
    text = " ".join(f"{p.name} {p.focus_text} {' '.join(p.openers)} {' '.join(p.tips.values())}" for p in PERSONAS).lower()
    assert not [n for n in REAL_PLAYERS if re.search(rf"\b{n}\b", text)]


def test_explanation_names_the_move_the_better_move_and_the_reason() -> None:
    from chessvision.coach.moments import find_moments
    from chessvision.coach.narrator import explain
    from chessvision.coach.personas import PERSONAS

    board, review = hung_bishop()
    [m] = find_moments(board, review.rows)
    for p in PERSONAS:
        text = explain(m, p)
        assert "Ba6" in text and "Nf3" in text and "bishop" in text and "a6" in text, p.name


def test_coaches_sound_different_but_stay_consistent() -> None:
    from chessvision.coach.moments import find_moments
    from chessvision.coach.narrator import explain
    from chessvision.coach.personas import PERSONAS

    board, review = hung_bishop()
    [m] = find_moments(board, review.rows)
    polished = [p for p in PERSONAS if p.polished]
    assert len({explain(m, p) for p in polished}) == len(polished)
    assert all(explain(m, p) == explain(m, p) for p in polished)


def test_each_coach_puts_its_own_focus_first() -> None:
    from chessvision.coach.moments import find_moments
    from chessvision.coach.narrator import prioritise
    from chessvision.coach.personas import by_id

    board, review = fools_mate_missed()
    moments = find_moments(board, review.rows)
    assert prioritise(moments, by_id("ida-storm"))[0].kind == "missed_mate"  # the attacker: you had a mate
    assert prioritise(moments, by_id("pip"))[0].kind == "allowed_mate"  # the beginners' coach: safety first


def test_inaccuracies_are_not_moments() -> None:
    from chessvision.coach.moments import find_moments
    from tests_support import review_of

    # 1.e4 e5 2.a3?! (an inaccuracy, -40) - not worth a coach's time
    board, review = review_of([("e2e4", [("e2e4", Cp(30))]), ("e7e5", [("e7e5", Cp(30))]),
                               ("a2a3", [("g1f3", Cp(40))])], [("b8c6", Cp(-40))])
    assert review.rows[-1].category.value == "Inaccuracy"
    assert find_moments(board, review.rows) == []


def test_an_even_trade_is_not_missed_material() -> None:
    from chessvision.coach.moments import _wins_material

    b = chess.Board("4k3/8/8/3p4/4P3/8/8/4K3 w - - 0 1")  # exd5: pawn takes an undefended pawn: wins material
    assert _wins_material(b, b.parse_san("exd5"))
    b = chess.Board("4k3/8/2p5/3p4/4P3/8/8/4K3 w - - 0 1")  # d5 defended by c6: pawn for pawn, an even trade
    assert not _wins_material(b, b.parse_san("exd5"))
    b = chess.Board("4k3/8/2p5/3q4/4P3/8/8/4K3 w - - 0 1")  # pawn takes a defended queen: wins material
    assert _wins_material(b, b.parse_san("exd5"))


def test_an_even_trade_is_not_called_a_hanging_piece() -> None:
    from chessvision.coach.moments import find_moments
    from tests_support import review_of

    # 1.e4 e5 2.Nf3 Nc6 3.Bb5 a6 4.Bxc6 (the engine calls giving up the bishop a mistake) dxc6
    plan = [("e2e4", [("e2e4", Cp(30))]), ("e7e5", [("e7e5", Cp(30))]), ("g1f3", [("g1f3", Cp(30))]),
            ("b8c6", [("b8c6", Cp(30))]), ("f1b5", [("f1b5", Cp(30))]), ("a7a6", [("a7a6", Cp(30))]),
            ("b5c6", [("b5a4", Cp(30))]), ("d7c6", [("d7c6", Cp(-150))])]
    board, review = review_of(plan, [("e1g1", Cp(-150))])
    [m] = find_moments(board, review.rows)
    assert m.san == "Bxc6" and m.kind != "hung_piece"


def test_a_piece_the_engine_does_not_take_is_not_called_hanging() -> None:
    from chessvision.coach.moments import find_moments
    from tests_support import review_of

    # 1.e4 e5 2.Ba6?! - attacked by b7, but the engine's best reply is not bxa6 (say, a pin makes it bad)
    plan = [("e2e4", [("e2e4", Cp(30))]), ("e7e5", [("e7e5", Cp(30))]),
            ("f1a6", [("g1f3", Cp(30))]), ("g8f6", [("g8f6", Cp(-250))])]
    board, review = review_of(plan, [("e1f1", Cp(-250))])
    [m] = find_moments(board, review.rows)
    assert m.san == "Ba6" and m.kind != "hung_piece"
