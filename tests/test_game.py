from __future__ import annotations

import chess
import pytest

from chessvision.game import GameModel, ImportError_

M = chess.Move.from_uci


def test_play_back_forward_and_branch() -> None:
    g = GameModel()
    for u in ("e2e4", "e7e5", "g1f3"):
        assert g.play(M(u))
    assert not g.play(M("e2e4"))  # illegal now
    assert g.back() and g.back()
    assert g.cursor == 1 and g.board.fen().split()[1] == "b"
    assert g.play(M("e7e5"))  # same move as recorded: keeps the rest of the line
    assert len(g.moves) == 3 and g.cursor == 2
    g.back()
    assert g.play(M("c7c5"))  # different move: replaces the rest
    assert [m.uci() for m in g.moves] == ["e2e4", "c7c5"]
    g.goto(0)
    assert g.board.board_fen() == chess.STARTING_BOARD_FEN and g.forward()


def test_undo_and_reset() -> None:
    g = GameModel()
    g.play(M("d2d4"))
    g.play(M("d7d5"))
    assert g.undo() and [m.uci() for m in g.moves] == ["d2d4"]
    g.play(M("d7d5"))
    g.back()
    assert g.undo() and g.moves == [] and g.cursor == 0  # undoes the shown move and the rest
    g.reset()
    assert g.moves == [] and g.board.fen() == chess.STARTING_FEN


def test_edit_clear_put_turn_castling() -> None:
    g = GameModel()
    g.play(M("e2e4"))
    g.clear()
    assert g.board.board_fen() == "8/8/8/8/8/8/8/8" and g.board.turn == chess.WHITE
    assert "White needs a king" in g.problems()
    g.put(chess.E1, chess.Piece(chess.KING, chess.WHITE))
    g.put(chess.H1, chess.Piece(chess.ROOK, chess.WHITE))
    g.put(chess.E8, chess.Piece(chess.KING, chess.BLACK))
    assert g.problems() == []
    g.set_castling(True, True, False, False)
    assert g.castling_flags() == (True, False, False, False)  # no a1 rook: long castling dropped
    g.set_turn(chess.BLACK)
    assert g.board.turn == chess.BLACK
    g.put(chess.H1, None)
    assert g.board.piece_at(chess.H1) is None and g.castling_flags() == (False, False, False, False)


def test_import_fen_variants() -> None:
    g = GameModel()
    assert g.load_text("r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3") == "position"
    assert g.board.piece_at(chess.C6) == chess.Piece(chess.KNIGHT, chess.BLACK)
    g.load_text("8/8/8/4k3/8/8/4K3/8")  # bare placement
    assert g.board.turn == chess.WHITE and g.problems() == []
    g.load_text("https://lichess.org/analysis/standard/8/8/8/4k3/8/8/4K3/7Q_b_-_-_0_1")
    assert g.board.turn == chess.BLACK and g.board.piece_at(chess.H1) is not None
    with pytest.raises(ImportError_):
        g.load_text("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR x KQkq - 0 1")


CHESSCOM_PGN = """[Event "Live Chess"]
[Site "Chess.com"]
[White "me"]
[Black "you"]
[Result "1-0"]
[TimeControl "600"]

1. e4 {[%clk 0:09:58.9]} 1... e5 {[%clk 0:09:57.1]} 2. Qh5 {[%clk 0:09:55]} 2... Nc6
3. Bc4 Nf6?? 4. Qxf7# 1-0"""


def test_import_chesscom_pgn_with_clocks() -> None:
    g = GameModel()
    desc = g.load_text(CHESSCOM_PGN)
    assert desc == "game with 7 moves" and g.board.is_checkmate()
    assert g.headers["White"] == "me" and g.cursor == 7


def test_import_lichess_link_uses_fetcher() -> None:
    g = GameModel()
    seen = []
    desc = g.load_text("https://lichess.org/AbCdEfGh/black",
                       fetch=lambda gid: seen.append(gid) or "1. d4 d5 2. c4 *")
    assert seen == ["AbCdEfGh"] and desc == "Lichess game AbCdEfGh" and len(g.moves) == 3


def test_import_rejects_chesscom_link_and_garbage() -> None:
    g = GameModel()
    with pytest.raises(ImportError_, match="Share"):
        g.load_text("https://www.chess.com/game/live/123456789")
    with pytest.raises(ImportError_):
        g.load_text("hello there")
    with pytest.raises(ImportError_):
        g.load_text("1. e4 e5 2. Ke3 Ke6 3. Qxf7")  # illegal move


def test_lichess_training_link_is_not_a_game() -> None:
    from chessvision.game import LICHESS_URL

    assert LICHESS_URL.search("https://lichess.org/training/daily") is None
    assert LICHESS_URL.search("https://lichess.org/q7ZvsdUF").group(1) == "q7ZvsdUF"
    assert LICHESS_URL.search("https://lichess.org/q7ZvsdUFAB12").group(1) == "q7ZvsdUF"


def test_edit_that_changes_nothing_keeps_the_game() -> None:
    g = GameModel()
    for u in ("e2e4", "e7e5", "e1e2", "e8e7"):
        assert g.play(chess.Move.from_uci(u))
    g.set_turn(chess.WHITE)  # clicking the side that is already to move
    g.set_castling(True, False, False, False)  # impossible right: cleaned away, so nothing changes
    assert len(g.moves) == 4 and g.cursor == 4
    g.set_turn(chess.BLACK)  # a real change still starts a fresh game from the position
    assert g.moves == [] and g.board.turn == chess.BLACK


def test_castling_possible_follows_kings_and_rooks() -> None:
    g = GameModel()
    assert g.castling_possible() == (True, True, True, True)
    for u in ("e2e4", "e7e5", "e1e2", "a7a5", "e2e1", "a8a6"):
        g.play(chess.Move.from_uci(u))
    assert g.castling_flags() == (False, False, True, False)  # White's king moved; Black's a-rook moved
    assert g.castling_possible() == (True, True, True, False)  # but White's king is home again
