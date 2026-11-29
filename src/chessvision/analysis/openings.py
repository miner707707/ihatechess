"""Bundled opening book (Lichess chess-openings, CC0), keyed by EPD."""

from __future__ import annotations

import gzip
from dataclasses import dataclass
from functools import cached_property
from importlib import resources
from pathlib import Path

import chess


@dataclass(frozen=True)
class OpeningInfo:
    eco: str
    name: str


class OpeningBook:
    def __init__(self, path: Path | None = None) -> None:
        self._path = path

    @cached_property
    def _table(self) -> dict[str, OpeningInfo]:
        table: dict[str, OpeningInfo] = {}
        if self._path is not None:
            fh = gzip.open(self._path, "rt", encoding="utf-8")
        else:
            ref = resources.files("chessvision") / "data" / "openings.tsv.gz"
            fh = gzip.open(ref.open("rb"), "rt", encoding="utf-8")  # type: ignore[arg-type]
        with fh:
            for line in fh:
                if line.startswith("#"):
                    continue
                epd, eco, name = line.rstrip("\n").split("\t")
                table[epd] = OpeningInfo(eco, name)
        return table

    def __len__(self) -> int:
        return len(self._table)

    def lookup(self, board: chess.Board) -> OpeningInfo | None:
        return self._table.get(board.epd())

    def contains(self, board: chess.Board) -> bool:
        return board.epd() in self._table

    def name_for_game(self, board: chess.Board) -> OpeningInfo | None:
        """Deepest named opening along ``board``'s move stack."""
        probe = board.root()
        best: OpeningInfo | None = None
        for move in board.move_stack:
            probe.push(move)
            info = self._table.get(probe.epd())
            if info is None:
                break
            if info.name:
                best = info
        return best
