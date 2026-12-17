"""Build an interactive playbook page for one gambit line from the simulation data.

Chapters: main line, the opponent's deviations (with the answer), traps (short wins after an
opponent mistake), brilliant games (short wins with a Brilliant), all checked with Stockfish.
Every position is stored as a FEN; the page draws the board itself (no libraries).

Usage: python tools/playbook.py --name NAME --line "uci ..." --sim SIM_DIR --flags FLAGS_JSON --out page.html
"""
from __future__ import annotations

import argparse
import html
import json
import os
import shutil
from pathlib import Path

import chess
import chess.engine

SF = os.environ.get("STOCKFISH_PATH") or shutil.which("stockfish") or "/usr/games/stockfish"
VAL = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}


def mat(b: chess.Board, color: bool) -> int:
    return sum(v * (len(b.pieces(p, color)) - len(b.pieces(p, not color))) for p, v in VAL.items())


def annotate(eng: chess.engine.SimpleEngine, ucis: list[str], hero: bool, depth: int, notes: dict | None = None) -> dict:
    """Plies with SAN, FEN, eval (White POV) and a short auto note."""
    b = chess.Board()
    plies = [{"san": "", "fen": b.fen(), "eval": 0, "note": "Start position."}]
    prev = eng.analyse(b, chess.engine.Limit(depth=depth))["score"].white().score(mate_score=10000)
    for i, u in enumerate(ucis):
        m = chess.Move.from_uci(u)
        mover = b.turn
        best = eng.analyse(b, chess.engine.Limit(depth=depth))
        best_move = best["pv"][0]
        bm_san = b.san(best_move)
        san = b.san(m)
        m0 = mat(b, mover)
        num = f"{b.fullmove_number}." if mover else f"{b.fullmove_number}..."
        b.push(m)
        sc = eng.analyse(b, chess.engine.Limit(depth=depth))["score"].white()
        ev = sc.score(mate_score=10000)
        loss = (prev - ev) if mover else (ev - prev)
        note = []
        if b.is_checkmate():
            note.append("Checkmate.")
        elif sc.is_mate():
            note.append(f"Forced mate in {abs(sc.mate())}.")
        if mat(b, mover) < m0 - 1 and loss < 50:
            note.append("Sacrifice: gives up material for the attack.")
        if loss >= 200:
            note.append(f"Mistake! Better was {bm_san}.")
        elif loss >= 80:
            note.append(f"Inaccuracy. {bm_san} was stronger.")
        elif m == best_move and mover == hero:
            note.append("Engine's top move.")
        if notes and str(i) in notes:
            note.insert(0, notes[str(i)])
        plies.append({"san": f"{num} {san}", "fen": b.fen(), "eval": max(-10000, min(10000, ev)),
                      "note": " ".join(note)})
        prev = ev
    return {"plies": plies}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--line", required=True)
    ap.add_argument("--sim", type=Path, required=True)
    ap.add_argument("--flags", type=Path, required=True)
    ap.add_argument("--book", type=Path, help="book.json from gambit_book.py for sidelines")
    ap.add_argument("--intro", default="")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--depth", type=int, default=16)
    ap.add_argument("--sim-name", required=True, help="line name used in games.jsonl")
    ap.add_argument("--hero", choices=["white", "black"], required=True)
    ap.add_argument("--sim-line", required=True, help="the line the simulated games started from")
    a = ap.parse_args()
    line = a.line.split()
    hero = a.hero == "white"
    sim_line = a.sim_line.split()
    eng = chess.engine.SimpleEngine.popen_uci(SF)
    eng.configure({"Threads": 4, "Hash": 256})
    flags = {f["seed"]: f for f in json.loads(a.flags.read_text()) if f["line"] == a.sim_name}
    games = [json.loads(x) for x in (a.sim / "games.jsonl").read_text().splitlines() if x.strip()]
    games = [g for g in games if g["line"] == a.sim_name and g["seed"] in flags]
    won = [g for g in games if (g["result"] == 1.0) == hero and g["result"] != 0.5]
    chapters = [{"title": "Main line", "kind": "main", **annotate(eng, line, hero, a.depth)}]
    if a.book and a.book.exists():
        book = json.loads(a.book.read_text())
        bk = next(iter(book.values()))
        for s in bk["sidelines"][:6]:
            b = chess.Board()
            ucis = []
            for t in s["after"].split():
                if t[0].isdigit():
                    continue
                ucis.append(b.parse_san(t).uci())
                b.push_san(t)
            try:
                ucis.append(b.parse_san(s["black"]).uci())
                b.push_san(s["black"])
                ucis.append(b.parse_san(s["white_answer"]).uci())
            except ValueError:
                continue
            n = len(ucis) - 2
            mv = f"{n // 2 + 1}.{'' if n % 2 == 0 else '..'}"
            chapters.append({"title": f"{mv}{s['black']} instead: answer {s['white_answer']}", "kind": "side",
                             **annotate(eng, ucis, hero, a.depth - 4)})
    # traps: short wins where the opponent made a big mistake (checked by annotate)
    short = sorted(won, key=lambda g: g["len"])
    traps = [g for g in short if g["len"] <= 40][:12]
    brill = [g for g in short if flags[g["seed"]]["brilliant"]][:6]
    n = 0
    for g in traps:
        ch = annotate(eng, sim_line + g["moves"], hero, a.depth - 4)
        if any("Mistake!" in p["note"] for p in ch["plies"][len(line):]) and n < 4:
            n += 1
            chapters.append({"title": f"Trap {n} (game {g['seed']})", "kind": "trap", **ch})
    for i, g in enumerate(brill[:3], 1):
        chapters.append({"title": f"Brilliant game {i} (game {g['seed']})", "kind": "brilliant",
                         **annotate(eng, sim_line + g["moves"], hero, a.depth - 4)})
    eng.quit()
    data = {"name": a.name, "hero": "White" if hero else "Black", "intro": a.intro, "chapters": chapters,
            "stats": {"games": len(games), "score": round(sum(g["result"] if hero else 1 - g["result"] for g in games) / max(1, len(games)), 3),
                      "brilliant_rate": round(sum(flags[g["seed"]]["brilliant"] for g in games) / max(1, len(games)), 3)}}
    tpl = (Path(__file__).parent / "playbook_template.html").read_text(encoding="utf-8")
    a.out.write_text(tpl.replace("__DATA__", json.dumps(data).replace("</", "<\\/"))
                     .replace("__TITLE__", html.escape(a.name)), encoding="utf-8")
    print("wrote", a.out, "chapters", len(chapters))


if __name__ == "__main__":
    main()
