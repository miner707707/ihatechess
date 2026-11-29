"""Build the bundled opening book from the Lichess chess-openings TSVs (CC0).

Usage:
    git clone --depth 1 https://github.com/lichess-org/chess-openings
    python tools/build_openings.py chess-openings src/chessvision/data/openings.tsv.gz

Every position reached along each named line is stored (as an EPD key) so any
prefix of a known opening counts as book.
"""

from __future__ import annotations

import csv
import gzip
import io
import sys
from pathlib import Path

import chess
import chess.pgn


def epd_key(board: chess.Board) -> str:
    return board.epd()


def main(src_dir: str, out_path: str) -> None:
    rows: dict[str, tuple[str, str]] = {}
    for tsv in sorted(Path(src_dir).glob("[a-e].tsv")):
        with tsv.open(encoding="utf-8") as fh:
            for rec in csv.DictReader(fh, delimiter="\t"):
                game = chess.pgn.read_game(io.StringIO(rec["pgn"]))
                if game is None:
                    continue
                board = game.board()
                moves = list(game.mainline_moves())
                for i, move in enumerate(moves):
                    board.push(move)
                    key = epd_key(board)
                    is_final = i == len(moves) - 1
                    # Keep the first sighting, but prefer the line that ends exactly here.
                    if is_final or key not in rows:
                        rows[key] = (rec["eco"], rec["name"] if is_final else "")
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(out, "wt", encoding="utf-8") as fh:
        fh.write("# Source: lichess-org/chess-openings (CC0 1.0)\n")
        for key in sorted(rows):
            eco, name = rows[key]
            fh.write(f"{key}\t{eco}\t{name}\n")
    print(f"wrote {len(rows)} positions to {out}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
