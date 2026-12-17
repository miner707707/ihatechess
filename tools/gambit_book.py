"""Turn gambit_sim.py results into a full opening: main line + answers to Black's deviations.

Main line = the line, extended by White's best-scoring next moves from the simulation tree
(at least --min-games games) and Black's most common replies. Then, for every Black move in the
main line, Black's other top-3 replies are checked at --depth and White's best answer is recorded.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
from collections import Counter
from pathlib import Path

import chess
import chess.engine

SF = os.environ.get("STOCKFISH_PATH") or shutil.which("stockfish") or "/usr/games/stockfish"


def san_line(ucis: list[str]) -> str:
    b, out = chess.Board(), []
    for u in ucis:
        m = chess.Move.from_uci(u)
        if b.turn:
            out.append(f"{b.fullmove_number}.")
        out.append(b.san(m))
        b.push(m)
    return " ".join(out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sim", type=Path, required=True)
    ap.add_argument("--depth", type=int, default=18)
    ap.add_argument("--min-games", type=int, default=150)
    ap.add_argument("--lines", type=Path, help="JSON {name: 'uci ...'}; default: the two Miner lines")
    a = ap.parse_args()
    sys_lines = {"miner2": "g1f3 d7d5 e2e3 e7e6 c2c4 c7c5 a2a3 a7a6 d2d4 c5d4 e3d4 d5c4",
                 "miner1": "g1f3 d7d5 c2c4 d5d4 e2e3 c7c5 b2b4 d4e3 f2e3 c5b4 d2d4 c8f5"}
    if a.lines:
        sys_lines = json.loads(a.lines.read_text())
    tree = json.loads((a.sim / "tree.json").read_text())
    games = [json.loads(x) for x in (a.sim / "games.jsonl").read_text().splitlines() if x.strip()]
    eng = chess.engine.SimpleEngine.popen_uci(SF)
    eng.configure({"Threads": 4, "Hash": 256})
    book = {}
    for name, line in sys_lines.items():
        mine = [g for g in games if g["line"] == name]
        hero = len(line.split()) % 2 == 0  # True: White is the gambiteer
        ext: list[str] = []
        for depth_k in (1, 3, 5):
            # white candidates at this depth with enough games
            prefix = " ".join([name] + ext)
            cands = {k: v for k, v in tree.items()
                     if k.startswith(prefix + " ") and len(k.split()) == len(prefix.split()) + 1 and v[0] >= a.min_games}
            if not cands:
                break
            best = max(cands, key=lambda k: (cands[k][1] / cands[k][0]) * (1 if hero else -1))
            ext.append(best.split()[-1])
            # black's most common reply in games that followed ext so far
            follow = [g["moves"][len(ext)] for g in mine if g["moves"][:len(ext)] == ext and len(g["moves"]) > len(ext)]
            if depth_k < 5 and follow:
                ext.append(Counter(follow).most_common(1)[0][0])
        main_line = line.split() + ext
        b = chess.Board()
        side, plies = [], []
        for u in main_line:
            if b.turn != hero:  # opponent to move: check deviations
                infos = eng.analyse(b, chess.engine.Limit(depth=a.depth), multipv=3)
                for i in infos:
                    m = i["pv"][0]
                    if m.uci() == u or len(i["pv"]) < 2:
                        continue
                    b2 = b.copy()
                    b2.push(m)
                    ans = i["pv"][1]
                    side.append({"after": san_line([x.uci() for x in b.move_stack]),
                                 "black": b.san(m), "white_answer": b2.san(ans),
                                 "eval_white": i["score"].white().score(mate_score=10000)})
            info = eng.analyse(b, chess.engine.Limit(depth=a.depth))
            plies.append(info["score"].white().score(mate_score=10000))
            b.push_uci(u)
        final = eng.analyse(b, chess.engine.Limit(depth=a.depth + 4))
        stats = {k: v for k, v in tree.items() if k.startswith(name + " ") and len(k.split()) == 2}
        book[name] = {
            "main_line": san_line(main_line), "main_ucis": main_line,
            "final_eval_white": final["score"].white().score(mate_score=10000),
            "evals_by_ply": plies, "sidelines": side,
            "games": len(mine), "score_white": sum(g["result"] for g in mine) / max(1, len(mine)),
            "gambiteer": "white" if hero else "black",
            "sacrifice_games": sum(1 for g in mine if g["sacs"]),
            "move7_stats": {san_line(line.split() + [k.split()[1]]).split()[-1]: [v[0], round(v[1] / v[0], 3)]
                            for k, v in sorted(stats.items(), key=lambda kv: -kv[1][0])},
        }
        print(name, book[name]["main_line"], book[name]["final_eval_white"], flush=True)
    eng.quit()
    (a.sim / "book.json").write_text(json.dumps(book, indent=1))


if __name__ == "__main__":
    main()
