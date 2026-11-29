"""Shared helpers for the command-line tools."""

from __future__ import annotations

import csv
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import chess  # noqa: E402

from chessvision.config import data_dir_for, load_config  # noqa: E402


@dataclass
class LabelledShot:
    image: Path
    placement: str
    white_bottom: bool
    corners: list[float] | None = None  # x, y, w, h of the board inside the image


def default_data_dir() -> Path:
    return data_dir_for(load_config())


def parse_placement(fen: str) -> str:
    return chess.Board(fen).board_fen() if " " in fen.strip() else chess.BaseBoard(fen).board_fen()


def read_manifest(path: Path) -> list[LabelledShot]:
    """CSV with columns: image, fen, orientation (white|black), [x, y, w, h]."""
    shots: list[LabelledShot] = []
    with path.open(newline="", encoding="utf-8") as fh:
        for row in csv.reader(fh):
            if not row or row[0].startswith("#") or row[0] == "image":
                continue
            corners = [float(v) for v in row[3:7]] if len(row) >= 7 else None
            shots.append(LabelledShot((path.parent / row[0]).resolve(), parse_placement(row[1]),
                                      row[2].strip().lower() != "black", corners))
    return shots
