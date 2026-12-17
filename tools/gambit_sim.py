"""Blitz-simulate games from the chosen Miner Gambit lines and grow the opening tree.

Each game starts from the end of a line. Both sides pick at random among Stockfish's top 3 moves
within --spread cp of the best (varied, human-ish blitz play). Results are grouped by White's
next 3 moves, so the best continuation can be added to the opening. White piece sacrifices that keep
the eval are logged as brilliant candidates. Writes games.jsonl + tree.json every batch (safe to stop).
"""
from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import time
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path

import chess
import chess.engine

SF = os.environ.get("STOCKFISH_PATH") or shutil.which("stockfish") or "/usr/games/stockfish"
VAL = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}
LINES = {
    "miner2": "g1f3 d7d5 e2e3 e7e6 c2c4 c7c5 a2a3 a7a6 d2d4 c5d4 e3d4 d5c4",
    "miner1": "g1f3 d7d5 c2c4 d5d4 e2e3 c7c5 b2b4 d4e3 f2e3 c5b4 d2d4 c8f5",
}
_eng = None


def eng() -> chess.engine.SimpleEngine:
    global _eng
    if _eng is None:
        _eng = chess.engine.SimpleEngine.popen_uci(SF)
        _eng.configure({"Threads": 1, "Hash": 16})
    return _eng


def mat(b: chess.Board) -> int:  # White POV
    return sum(v * (len(b.pieces(p, True)) - len(b.pieces(p, False))) for p, v in VAL.items())


def game(args: tuple[str, int, int, int]) -> dict:
    name, seed, nodes, spread = args
    rng = random.Random(seed)
    b = chess.Board()
    for u in LINES[name].split():
        b.push_uci(u)
    start = b.ply()
    moves, sacs, evals = [], [], []
    while not b.is_game_over(claim_draw=True) and b.ply() - start < 120:
        infos = eng().analyse(b, chess.engine.Limit(nodes=nodes), multipv=3)
        best = infos[0]["score"].pov(b.turn).score(mate_score=10000)
        ok = [i for i in infos if "pv" in i and best - i["score"].pov(b.turn).score(mate_score=10000) <= spread]
        pick = rng.choice(ok)
        m = pick["pv"][0]
        ev = pick["score"].white().score(mate_score=10000)
        evals.append(ev)
        if abs(ev) > 900 and len(evals) > 4 and all(abs(e) > 900 for e in evals[-4:]):
            moves.append(m.uci())
            b.push(m)
            break
        mover_white = b.turn
        m0 = mat(b)
        b.push(m)
        moves.append(m.uci())
        # sacrifice check: White piece left en prise / given, engine still happy
        if mover_white and pick is infos[0] and b.is_attacked_by(chess.BLACK, m.to_square) \
                and VAL.get(b.piece_at(m.to_square).piece_type, 0) >= 3 \
                and not b.is_attacked_by(chess.WHITE, m.to_square) and ev >= -30:
            sacs.append({"ply": len(moves), "move": m.uci(), "eval": ev, "mat_before": m0})
    if b.is_game_over(claim_draw=True):
        res = {"1-0": 1.0, "0-1": 0.0}.get(b.result(claim_draw=True), 0.5)
    else:
        e = evals[-1] if evals else 0
        res = 1.0 if e > 200 else 0.0 if e < -200 else 0.5
    return {"line": name, "seed": seed, "moves": moves, "result": res, "sacs": sacs, "len": len(moves)}


def _set_lines(lines: dict) -> None:
    LINES.clear()
    LINES.update(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--games", type=int, default=10000)
    ap.add_argument("--nodes", type=int, default=1500)
    ap.add_argument("--spread", type=int, default=40)
    ap.add_argument("--minutes", type=float, default=25)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--lines", type=Path, help="JSON {name: 'uci uci ...'} to use instead of the Miner lines")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    if a.lines:
        LINES.clear()
        LINES.update(json.loads(a.lines.read_text()))
    stop = time.time() + a.minutes * 60
    jobs = [(n, i, a.nodes, a.spread) for i in range(a.games // len(LINES)) for n in LINES]
    tree: dict = defaultdict(lambda: [0, 0.0])
    done = 0
    with Pool(a.workers, initializer=_set_lines, initargs=(dict(LINES),)) as p, open(a.out / "games.jsonl", "w") as f:
        for g in p.imap_unordered(game, jobs, chunksize=4):
            f.write(json.dumps(g) + "\n")
            done += 1
            for k in (1, 3, 5):  # White's next 1, 2, 3 moves (plies 1,3,5 after the line)
                key = g["line"] + " " + " ".join(g["moves"][:k])
                tree[key][0] += 1
                tree[key][1] += g["result"]
            if done % 200 == 0:
                f.flush()
                (a.out / "tree.json").write_text(json.dumps(tree))
                print(f"games {done}", flush=True)
            if time.time() > stop:
                p.terminate()
                break
    (a.out / "tree.json").write_text(json.dumps(tree))
    print(f"DONE games {done}", flush=True)


if __name__ == "__main__":
    main()
