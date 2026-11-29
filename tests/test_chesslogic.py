from __future__ import annotations

import chess
import chess.pgn
import io
import pytest

from chessvision.chesslogic.move_diff import changed_squares, find_move, find_move_sequence
from chessvision.chesslogic.pgn_export import MoveAnnotation, export_pgn
from chessvision.chesslogic.placement import (
    board_from_placement,
    labels_to_placement,
    placement_to_labels,
    sanity_problems,
)
from chessvision.chesslogic.tracker import GameTracker, TrackerSettings


def after(fen: str, *uci: str) -> chess.Board:
    b = chess.Board(fen)
    for m in uci:
        b.push_uci(m)
    return b


# --- placements ------------------------------------------------------------------------

def test_label_roundtrip() -> None:
    labels = placement_to_labels(chess.STARTING_BOARD_FEN)
    assert labels[chess.E1] == "wK" and labels[chess.D8] == "bQ" and labels[chess.E4] == "empty"
    assert labels_to_placement(labels) == chess.STARTING_BOARD_FEN


@pytest.mark.parametrize("placement,needle", [
    ("8/8/8/8/8/8/8/K7", "black has 0 kings"),
    ("k7/8/8/8/8/8/8/KK6", "white has 2 kings"),
    ("k7/8/8/8/8/8/8/K6P", "white pawn on first or last rank"),
    ("kQQQ4/8/8/8/8/8/PPPPPPPP/K7", "promoted"),
])
def test_sanity_rejects(placement: str, needle: str) -> None:
    assert any(needle in p for p in sanity_problems(placement))


def test_sanity_accepts_start() -> None:
    assert sanity_problems(chess.STARTING_BOARD_FEN) == []


def test_board_from_placement_castling_assumed_only_when_home() -> None:
    b = board_from_placement("r3k2r/8/8/8/8/8/8/4K2R", chess.WHITE)
    assert b.castling_xfen() == "Kkq"


# --- FEN generation -----------------------------------------------------------------

def test_fen_fields_from_history() -> None:
    t = GameTracker()
    t.update(chess.STARTING_BOARD_FEN)
    ev = t.update(after(chess.STARTING_FEN, "e2e4").board_fen())
    assert ev.kind == "move" and ev.san == ["e4"]
    # python-chess only records an ep square when a capture is actually possible
    assert t.fen == "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"
    for uci in ("e7e5", "g1f3", "b8c6", "f1c4", "g8f6", "e1g1"):
        t.update(after(t.fen, uci).board_fen())
    assert t.fen == "r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQ1RK1 b kq - 5 4"


def test_castling_rights_lost_by_rook_move_not_guessed_from_board() -> None:
    t = GameTracker()
    t.update(chess.STARTING_BOARD_FEN)
    for uci in ("g1f3", "g8f6", "h1g1", "b8c6", "g1h1"):
        t.update(after(t.fen, uci).board_fen())
    # Rook is back on h1, but White may no longer castle short.
    assert t.board is not None and t.board.castling_xfen() == "Qkq"


def test_en_passant_square_in_fen() -> None:
    t = GameTracker()
    t.update(chess.STARTING_BOARD_FEN)
    for uci in ("e2e4", "a7a6", "e4e5", "d7d5"):
        t.update(after(t.fen, uci).board_fen())
    assert t.fen is not None and t.fen.split()[3] == "d6"


# --- move diffing ---------------------------------------------------------------------

@pytest.mark.parametrize("fen,uci", [
    ("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "e1g1"),  # white short castle
    ("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "e1c1"),  # white long castle
    ("r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1", "e8g8"),  # black short castle
    ("r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1", "e8c8"),  # black long castle
    ("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 2", "e5d6"),  # white en passant
    ("4k3/8/8/8/3Pp3/8/8/4K3 b - d3 0 2", "e4d3"),  # black en passant
    ("4k3/P7/8/8/8/8/8/4K3 w - - 0 1", "a7a8q"),  # promotion to queen
    ("4k3/P7/8/8/8/8/8/4K3 w - - 0 1", "a7a8n"),  # underpromotion
    ("1r2k3/P7/8/8/8/8/8/4K3 w - - 0 1", "a7b8r"),  # capture-promotion
    ("4k3/8/8/8/8/8/p7/4K3 b - - 0 1", "a2a1b"),  # black underpromotion
])
def test_find_move_special(fen: str, uci: str) -> None:
    board = chess.Board(fen)
    target = after(fen, uci).board_fen()
    move = find_move(board, target)
    assert move == chess.Move.from_uci(uci)
    assert board.fen() == fen  # unchanged


def test_en_passant_changes_three_squares() -> None:
    fen = "4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 2"
    assert changed_squares(chess.Board(fen).board_fen(), after(fen, "e5d6").board_fen()) == {
        chess.E5, chess.D6, chess.D5}


def test_illegal_target_not_found() -> None:
    board = chess.Board()
    bogus = after(chess.STARTING_FEN, "e2e4").board_fen().replace("RNBQKBNR", "RNBQKB1R")
    assert find_move_sequence(board, bogus, max_plies=2) is None


def test_two_ply_gap() -> None:
    board = chess.Board()
    target = after(chess.STARTING_FEN, "e2e4", "c7c5").board_fen()
    assert find_move_sequence(board, target) == [chess.Move.from_uci("e2e4"), chess.Move.from_uci("c7c5")]


def test_castling_into_check_is_not_accepted() -> None:
    fen = "r3k2r/8/8/8/8/8/5r2/R3K2R w KQkq - 0 1"  # f2 rook: e1 in check, cannot castle
    target = "r3k2r/8/8/8/8/8/5r2/R4RK1"
    assert find_move(chess.Board(fen), target) is None


# --- tracker ---------------------------------------------------------------------------

def test_tracker_takeback_and_new_game() -> None:
    t = GameTracker()
    t.update(chess.STARTING_BOARD_FEN)
    t.update(after(chess.STARTING_FEN, "d2d4").board_fen())
    t.update(after(chess.STARTING_FEN, "d2d4", "d7d5").board_fen())
    ev = t.update(after(chess.STARTING_FEN, "d2d4").board_fen())
    assert ev.kind == "takeback" and t.board is not None and len(t.board.move_stack) == 1
    ev = t.update(chess.STARTING_BOARD_FEN)
    # Going back to the start: a takeback of one ply is preferred over a new game.
    assert ev.kind in ("takeback", "new_game")


def test_tracker_rejects_then_resyncs() -> None:
    t = GameTracker(TrackerSettings(resync_after=2))
    t.update(chess.STARTING_BOARD_FEN)
    weird = "4k3/8/8/8/8/8/8/4K2R"
    assert t.update(weird).kind == "rejected"
    ev = t.update(weird)
    assert ev.kind == "resync" and t.board is not None and t.board.board_fen() == weird
    assert len(t.finished_games) == 0  # no moves had been played, nothing archived


def test_tracker_rejects_insane_placement() -> None:
    t = GameTracker()
    ev = t.update("8/8/8/8/8/8/8/8")
    assert ev.kind == "rejected" and "kings" in ev.reason


def test_tracker_midgame_turn_fixed_on_first_move() -> None:
    t = GameTracker(TrackerSettings(start_turn=chess.WHITE))
    start = "r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R"  # picked up mid-game
    t.update(start)
    # Black actually moves next (guess was wrong): ...Nf6
    b = chess.Board(start + " b KQkq - 0 1")
    b.push_uci("g8f6")
    ev = t.update(b.board_fen())
    assert ev.kind == "move" and ev.san == ["Nf6"]


# --- PGN export ------------------------------------------------------------------------

def test_pgn_roundtrip_with_annotations() -> None:
    b = after(chess.STARTING_FEN, "f2f3", "e7e5", "g2g4", "d8h4")
    text = export_pgn(b, headers={"White": "Me"},
                      annotations={2: MoveAnnotation(chess.pgn.NAG_BLUNDER, "loses at once")})
    game = chess.pgn.read_game(io.StringIO(text))
    assert game is not None
    assert game.headers["White"] == "Me" and game.headers["Result"] == "0-1"
    moves = list(game.mainline())
    assert [n.san() for n in moves] == ["f3", "e5", "g4", "Qh4#"]
    assert chess.pgn.NAG_BLUNDER in moves[2].nags and moves[2].comment == "loses at once"


def test_pgn_from_custom_start_sets_fen_header() -> None:
    b = chess.Board("4k3/P7/8/8/8/8/8/4K3 w - - 0 1")
    b.push_uci("a7a8q")
    text = export_pgn(b)
    assert '[SetUp "1"]' in text and '[FEN "4k3/P7/8/8/8/8/8/4K3 w - - 0 1"]' in text
    assert "a8=Q+" in text
