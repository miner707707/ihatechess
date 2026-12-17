"""Share of simulated games where the gambit side plays a Brilliant within the first 30 moves.

Brilliant (same idea as analysis/move_classifier.py): the move is Stockfish's top choice (or within
15 cp), it leaves a piece (>= 3) where the opponent can win it (undefended, or attacked by a cheaper
piece), and the mover is >= +1.00 but < +6.00 afterwards at --depth.

Usage: python tools/brilliant_rate.py SIM_DIR LINES_JSON [--sample 300]
"""
from __future__ import annotations

import argparse
import json
import os
import random
import shutil
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path

import chess
import chess.engine

SF = os.environ.get("STOCKFISH_PATH") or shutil.which("stockfish") or "/usr/games/stockfish"
VAL = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}
MAX_PLY = 60  # first 30 moves
_eng = None
_lines: dict = {}


def init(lines: dict) -> None:
    global _eng, _lines
    _lines = lines
    _eng = chess.engine.SimpleEngine.popen_uci(SF)
    _eng.configure({"Threads": 1, "Hash": 32})


def hanging(b: chess.Board, sq: int) -> bool:
    """Piece on sq (just moved) can be won by the side to move."""
    p = b.piece_at(sq)
    if p is None or VAL[p.piece_type] < 3:
        return False
    atk = b.attackers(b.turn, sq)
    if not atk:
        return False
    if not b.attackers(not b.turn, sq):
        return True
    return min(VAL[b.piece_at(s).piece_type] or 99 for s in atk) < VAL[p.piece_type]


def check(args: tuple[dict, int]) -> tuple[str, bool]:
    g, depth = args
    line = _lines[g["line"]].split()
    hero = len(line) % 2 == 0  # side to move at the end of the line
    b = chess.Board()
    for u in line:
        b.push_uci(u)
    for u in g["moves"]:
        if b.ply() >= MAX_PLY:
            break
        m = chess.Move.from_uci(u)
        if b.turn == hero:
            cap = b.piece_at(m.to_square)
            gain = VAL[cap.piece_type] if cap else (1 if b.is_en_passant(m) else 0)
            b2 = b.copy()
            b2.push(m)
            p = b2.piece_at(m.to_square)
            if p and VAL[p.piece_type] - gain >= 2 and hanging(b2, m.to_square):
                info = _eng.analyse(b, chess.engine.Limit(depth=depth), multipv=2)
                best = info[0]["score"].pov(hero).score(mate_score=10000)
                after = -_eng.analyse(b2, chess.engine.Limit(depth=depth))["score"].relative.score(mate_score=10000)
                if best - after <= 15 and 100 <= after < 600:
                    return g["line"], True, g["seed"], b.ply()
        b.push(m)
    return g["line"], False, g["seed"], -1


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("sim", type=Path)
    ap.add_argument("lines", type=Path)
    ap.add_argument("--sample", type=int, default=300)
    ap.add_argument("--depth", type=int, default=12)
    a = ap.parse_args()
    lines = json.loads(a.lines.read_text())
    games = [json.loads(x) for x in (a.sim / "games.jsonl").read_text().splitlines() if x.strip()]
    by = defaultdict(list)
    for g in games:
        if g["line"] in lines:
            by[g["line"]].append(g)
    rng = random.Random(0)
    jobs = [(g, a.depth) for n in by for g in rng.sample(by[n], min(a.sample, len(by[n])))]
    hits, tot = defaultdict(int), defaultdict(int)
    flags = []
    with Pool(4, initializer=init, initargs=(lines,)) as p:
        for name, ok, seed, ply in p.imap_unordered(check, jobs, chunksize=4):
            tot[name] += 1
            hits[name] += ok
            flags.append({"line": name, "seed": seed, "brilliant": ok, "ply": ply})
    (a.sim / "brilliant_flags.json").write_text(json.dumps(flags))
    res = {n: round(hits[n] / tot[n], 3) for n in tot}
    print(json.dumps(res))
    (a.sim / "brilliant_rate.json").write_text(json.dumps(res))


if __name__ == "__main__":
    main()
