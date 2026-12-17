"""Grow gambit lines towards positions where the gambit side often gets a Brilliant.

Each round: simulate games from every line (gambit_sim.py), check them for a Brilliant in the
first 30 moves (brilliant_rate.py), then extend each line with the gambit side's next move that
had the highest Brilliant rate (min --min-games games, gambit side scoring >= --min-score), plus
the opponent's most common reply. The gambit side is the side to move at the end of each line.

Usage: python tools/brilliant_search.py LINES_JSON OUT_DIR [--rounds 3 --games 1500]
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(cmd: list[str]) -> None:
    subprocess.run([sys.executable, "-I", *cmd], check=True, env=os.environ)


def round_(lines: dict, out: Path, games: int, minutes: float) -> tuple[list, dict]:
    out.mkdir(parents=True, exist_ok=True)
    (out / "lines.json").write_text(json.dumps(lines))
    run([str(HERE / "gambit_sim.py"), "--out", str(out), "--lines", str(out / "lines.json"),
         "--games", str(games * len(lines)), "--minutes", str(minutes), "--nodes", "1000"])
    run([str(HERE / "brilliant_rate.py"), str(out), str(out / "lines.json"), "--sample", str(games)])
    flags = {(f["line"], f["seed"]): f["brilliant"] for f in json.loads((out / "brilliant_flags.json").read_text())}
    gs = [json.loads(x) for x in (out / "games.jsonl").read_text().splitlines() if x.strip()]
    return [g for g in gs if (g["line"], g["seed"]) in flags], flags


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("lines", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--rounds", type=int, default=3)
    ap.add_argument("--games", type=int, default=1500)
    ap.add_argument("--minutes", type=float, default=6)
    ap.add_argument("--min-games", type=int, default=60)
    ap.add_argument("--min-score", type=float, default=0.45)
    a = ap.parse_args()
    lines = json.loads(a.lines.read_text())
    history = []
    for r in range(a.rounds + 1):
        gs, flags = round_(lines, a.out / f"round{r}", a.games, a.minutes)
        rates = json.loads((a.out / f"round{r}" / "brilliant_rate.json").read_text())
        history.append({"round": r, "lines": dict(lines), "brilliant_rate": rates})
        print(f"round {r}: {rates}", flush=True)
        if r == a.rounds:
            break
        for name, line in list(lines.items()):
            hero_white = len(line.split()) % 2 == 0
            mine = [g for g in gs if g["line"] == name and len(g["moves"]) >= 2]
            by = defaultdict(list)
            for g in mine:
                by[g["moves"][0]].append(g)
            best, best_rate = None, -1.0
            for mv, grp in by.items():
                if len(grp) < a.min_games:
                    continue
                score = sum(g["result"] if hero_white else 1 - g["result"] for g in grp) / len(grp)
                rate = sum(flags[(name, g["seed"])] for g in grp) / len(grp)
                if score >= a.min_score and rate > best_rate:
                    best, best_rate = mv, rate
            if best is None:
                continue
            reply = Counter(g["moves"][1] for g in by[best]).most_common(1)[0][0]
            lines[name] = f"{line} {best} {reply}"
            print(f"  {name}: + {best} {reply} (branch brilliant rate {best_rate:.2f}, n={len(by[best])})", flush=True)
    (a.out / "history.json").write_text(json.dumps(history, indent=1))


if __name__ == "__main__":
    main()
