"""Build and write PGN from a tracked game, optionally with review annotations."""

from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass
from pathlib import Path

import chess
import chess.pgn

from chessvision.appinfo import APP_NAME, __version__


@dataclass
class MoveAnnotation:
    nag: int | None = None  # e.g. chess.pgn.NAG_BLUNDER
    comment: str = ""


def build_game(
    board: chess.Board,
    headers: dict[str, str] | None = None,
    annotations: dict[int, MoveAnnotation] | None = None,
) -> chess.pgn.Game:
    """Create a PGN game from ``board``'s move stack.

    ``annotations`` maps a 0-based ply index to a NAG and comment.
    """
    root = board.root()
    game = chess.pgn.Game()
    game.headers["Event"] = "ChessVision capture"
    game.headers["Site"] = "Screen"
    game.headers["Date"] = _dt.date.today().strftime("%Y.%m.%d")
    game.headers["Annotator"] = f"{APP_NAME} {__version__}"
    if root.fen() != chess.STARTING_FEN:
        game.setup(root)
    for key, value in (headers or {}).items():
        game.headers[key] = value

    node: chess.pgn.GameNode = game
    for ply, move in enumerate(board.move_stack):
        node = node.add_variation(move)
        ann = (annotations or {}).get(ply)
        if ann is not None:
            if ann.nag is not None:
                node.nags.add(ann.nag)
            if ann.comment:
                node.comment = ann.comment
    outcome = board.outcome(claim_draw=False)
    game.headers["Result"] = outcome.result() if outcome else "*"
    return game


def export_pgn(
    board: chess.Board,
    headers: dict[str, str] | None = None,
    annotations: dict[int, MoveAnnotation] | None = None,
) -> str:
    game = build_game(board, headers, annotations)
    exporter = chess.pgn.StringExporter(headers=True, variations=True, comments=True)
    return game.accept(exporter) + "\n"


def save_pgn(path: Path, board: chess.Board, **kwargs: object) -> Path:
    path.write_text(export_pgn(board, **kwargs), encoding="utf-8")  # type: ignore[arg-type]
    return path
