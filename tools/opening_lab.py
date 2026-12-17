"""Opening lab: invent, score and tournament gambit "systems" (Miner = White, Royal = Black).

Stages (each writes JSON to --out):
  gen    10000 random gambit lines per colour (own side gives up 1-3 pawns of material)
  score  Stockfish depth eval, classify winning / compensation / losing, keep top 10%
  cross  round 1 (random pairings) -> top 4% -> round 2 (full round robin)

A "system" is the ordered list of the gambiteer's own moves. In a cross game each
side plays its next system move whenever it is legal, otherwise Stockfish moves.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import shutil
from multiprocessing import Pool
from pathlib import Path

import sys

import chess
import chess.engine

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from chessvision.analysis.openings import OpeningBook  # noqa: E402

BOOK = OpeningBook()
MAX_BOOK_PLY = 13  # must leave known theory by White's 7th move at the latest

SF = os.environ.get("STOCKFISH_PATH") or shutil.which("stockfish") or "/usr/games/stockfish"
VAL = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}
OWN_MOVES = 6  # gambiteer moves per line (12 plies)

_eng: chess.engine.SimpleEngine | None = None


def eng() -> chess.engine.SimpleEngine:
    global _eng
    if _eng is None:
        _eng = chess.engine.SimpleEngine.popen_uci(SF)
        _eng.configure({"Threads": 1, "Hash": 16})
    return _eng


def material(b: chess.Board, color: chess.Color) -> int:
    s = 0
    for p, v in VAL.items():
        s += v * (len(b.pieces(p, color)) - len(b.pieces(p, not color)))
    return s


def pick_own(b: chess.Board, rng: random.Random) -> chess.Move:
    """Weighted random move, biased towards gambit-style ideas."""
    me = b.turn
    moves = list(b.legal_moves)
    w = []
    for m in moves:
        pc = b.piece_at(m.from_square)
        x = 1.0
        if pc.piece_type == chess.PAWN:
            x = 3.0 if chess.square_file(m.to_square) in (1, 2, 3, 4, 5, 6) else 1.5
        elif pc.piece_type in (chess.KNIGHT, chess.BISHOP):
            x = 2.0
        elif pc.piece_type == chess.QUEEN:
            x = 0.3
        elif pc.piece_type == chess.KING:
            x = 2.5 if b.is_castling(m) else 0.05
        elif pc.piece_type == chess.ROOK:
            x = 0.4
        if b.is_capture(m):
            x *= 1.5
        # reward offering material: destination attacked by opponent
        if b.is_attacked_by(not me, m.to_square) and not b.is_capture(m):
            x *= 2.5
        w.append(x)
    return rng.choices(moves, weights=w)[0]


def pick_sound(b: chess.Board, rng: random.Random, nodes: int = 8000) -> chess.Move:
    """Random pick among Stockfish's top 5 moves within 80 cp of best; material offers weighted up.
    The first move is fully random among all legal moves 25% of the time, for variety."""
    if b.ply() < 2 and rng.random() < 0.25:
        return pick_own(b, rng)
    infos = eng().analyse(b, chess.engine.Limit(nodes=nodes), multipv=5)
    best = cp_own(infos[0], b.turn)
    cands, w = [], []
    for i in infos:
        if "pv" not in i or best - cp_own(i, b.turn) > 80:
            continue
        m = i["pv"][0]
        x = 1.0
        if b.is_attacked_by(not b.turn, m.to_square) and not b.is_capture(m):
            x = 4.0  # offers material: the gambit idea
        cands.append(m)
        w.append(x)
    return rng.choices(cands, weights=w)[0]


def engine_move(b: chess.Board, nodes: int = 4000, rng: random.Random | None = None) -> chess.Move:
    if rng and rng.random() < 0.25:
        infos = eng().analyse(b, chess.engine.Limit(nodes=nodes), multipv=2)
        return infos[min(1, len(infos) - 1)]["pv"][0]
    return eng().play(b, chess.engine.Limit(nodes=nodes)).move


def gen_one(args: tuple[bool, int]) -> dict | None:
    color, seed = args
    rng = random.Random(seed)
    b = chess.Board()
    ucis: list[str] = os.environ.get("LAB_START", "").split()  # forced first moves, e.g. "e2e4"
    for u in ucis:
        b.push_uci(u)
    own: list[str] = []
    while len(own) < OWN_MOVES:
        if b.turn == color:
            m = pick_sound(b, rng)
            own.append(m.uci())
        else:
            m = engine_move(b, rng=rng)
        ucis.append(m.uci())
        b.push(m)
        if b.is_game_over():
            return None
    if b.turn == color:  # let opponent answer last own move
        pass
    else:
        m = engine_move(b)
        ucis.append(m.uci())
        b.push(m)
    d = material(b, color)
    if not (-3 <= d <= -1):
        return None
    # originality: find where the line leaves the bundled Lichess book
    probe = chess.Board()
    left, base = None, None
    for ply, u in enumerate(ucis, 1):
        probe.push_uci(u)
        info = BOOK.lookup(probe)
        if info is None:
            left = ply
            break
        if info.name:
            base = info.name
    if left is None or left > MAX_BOOK_PLY:
        return None
    return {"color": "w" if color else "b", "own": own, "line": ucis, "mat": d,
            "left_book_ply": left, "based_on": base}


def gen(color: bool, n: int, out: Path, workers: int, minutes: float = 0) -> None:
    import time
    stop = time.time() + minutes * 60 if minutes else float("inf")
    seen: set[str] = set()
    res: list[dict] = []
    seed = random.randrange(10**6)
    with Pool(workers) as p:
        while len(res) < n and time.time() < stop:
            batch = [(color, seed + i) for i in range(400)]
            seed += 2000
            for r in p.imap_unordered(gen_one, batch, chunksize=20):
                if r and " ".join(r["line"]) not in seen:
                    seen.add(" ".join(r["line"]))
                    res.append(r)
                    if len(res) >= n or time.time() >= stop:
                        break
            out.write_text(json.dumps(res[:n]))
            print(f"gen {'W' if color else 'B'}: {len(res)}/{n}", flush=True)
    out.write_text(json.dumps(res[:n]))


def cp_own(info: dict, color: bool) -> int:
    return info["score"].pov(color).score(mate_score=10000)


def score_one(args: tuple[dict, int]) -> dict:
    c, depth = args
    color = c["color"] == "w"
    b = chess.Board()
    for u in c["line"]:
        b.push_uci(u)
    info = eng().analyse(b, chess.engine.Limit(depth=depth))
    c["cp"] = cp_own(info, color)
    cp = c["cp"]
    c["cat"] = "winning" if cp >= 30 else "compensation" if cp >= -60 else "losing"
    return c


def score(inp: Path, out: Path, depth: int, workers: int) -> None:
    cands = json.loads(inp.read_text())
    with Pool(workers) as p:
        done = p.map(score_one, [(c, depth) for c in cands], chunksize=10)
    done.sort(key=lambda c: -c["cp"])
    top = done[: max(1, len(done) // 10)]
    stats = {k: sum(c["cat"] == k for c in done) for k in ("winning", "compensation", "losing")}
    print(inp.name, stats, "top10% cutoff cp:", top[-1]["cp"])
    out.write_text(json.dumps({"stats": stats, "top": top, "all": done}))


def play_game(args: tuple[list[str], list[str], int]) -> float:
    """White system vs black system. Returns white's score."""
    wsys, bsys, nodes = args
    b = chess.Board()
    wi = bi = 0
    bad = 0
    while not b.is_game_over(claim_draw=True) and b.ply() < 100:
        sysm, i = (wsys, wi) if b.turn else (bsys, bi)
        mv = None
        if i < len(sysm):
            m = chess.Move.from_uci(sysm[i])
            if m in b.legal_moves:
                mv = m
        if mv is not None:
            if b.turn:
                wi += 1
            else:
                bi += 1
            b.push(mv)
            continue
        r = eng().play(b, chess.engine.Limit(nodes=nodes), info=chess.engine.INFO_SCORE)
        sc = r.info["score"].white().score(mate_score=10000)
        bad = bad + 1 if abs(sc) > 700 else 0
        b.push(r.move)
        if bad >= 6:
            return 1.0 if sc > 0 else 0.0
    if b.is_game_over(claim_draw=True):
        res = b.result(claim_draw=True)
        return {"1-0": 1.0, "0-1": 0.0}.get(res, 0.5)
    info = eng().analyse(b, chess.engine.Limit(nodes=nodes * 3))
    sc = info["score"].white().score(mate_score=10000)
    return 1.0 if sc > 150 else 0.0 if sc < -150 else 0.5


def cross(miner: Path, royal: Path, out: Path, workers: int, nodes: int, r1_games: int, r2_games: int = 20) -> None:
    M = json.loads(miner.read_text())["top"]
    R = json.loads(royal.read_text())["top"]
    rng = random.Random(1)
    # round 1: every line plays r1_games random opponents
    jobs, idx = [], []
    for i, m in enumerate(M):
        for j in rng.sample(range(len(R)), r1_games):
            jobs.append((m["own"], R[j]["own"], nodes))
            idx.append((i, j))
    for j, r in enumerate(R):
        for i in rng.sample(range(len(M)), r1_games):
            jobs.append((M[i]["own"], r["own"], nodes))
            idx.append((i, j))
    with Pool(workers) as p:
        res = p.map(play_game, jobs, chunksize=10)
    ms, rs = [0.0] * len(M), [0.0] * len(R)
    for (i, j), w in zip(idx, res):
        ms[i] += w
        rs[j] += 1 - w
    keep = max(1, round(len(M) * 0.4))  # 10% -> 4% of the original pool
    mtop = sorted(range(len(M)), key=lambda i: -(ms[i] + M[i]["cp"] / 1000))[:keep]
    rtop = sorted(range(len(R)), key=lambda j: -(rs[j] + R[j]["cp"] / 1000))[:keep]
    print("round1 games:", len(jobs), "keep", keep)
    # round 2: full round robin among survivors, both orders of colour irrelevant (systems fixed)
    pairs = {(i, j) for i in mtop for j in rng.sample(rtop, min(r2_games, len(rtop)))}
    pairs |= {(i, j) for j in rtop for i in rng.sample(mtop, min(r2_games, len(mtop)))}
    pairs_l = sorted(pairs)
    jobs2 = [(M[i]["own"], R[j]["own"], nodes) for i, j in pairs_l]
    with Pool(workers) as p:
        res2 = p.map(play_game, jobs2, chunksize=10)
    m2 = {i: 0.0 for i in mtop}
    r2 = {j: 0.0 for j in rtop}
    mg = {i: 0 for i in mtop}
    rg = {j: 0 for j in rtop}
    for (i, j), w in zip(pairs_l, res2):
        m2[i] += w
        r2[j] += 1 - w
        mg[i] += 1
        rg[j] += 1
    m2 = {i: m2[i] / max(1, mg[i]) for i in mtop}  # score per game
    r2 = {j: r2[j] / max(1, rg[j]) for j in rtop}
    fm = [dict(M[i], r1=ms[i], r2=m2[i]) for i in mtop]
    fr = [dict(R[j], r1=rs[j], r2=r2[j]) for j in rtop]
    fm.sort(key=lambda c: -c["r2"])
    fr.sort(key=lambda c: -c["r2"])
    out.write_text(json.dumps({"miner": fm, "royal": fr}))
    print("round2 games:", len(jobs2))


GRADES = [(10, "Best"), (25, "Excellent"), (50, "Good"), (100, "Inaccuracy"), (250, "Mistake")]  # repo CPL steps


def grade_one(args: tuple[dict, int]) -> dict:
    """Move-by-move check of a finalist: legality, own-move grades, and whether the opponent erred."""
    c, depth = args
    color = c["color"] == "w"
    b = chess.Board()
    grades, opp_loss = [], 0
    for u in c["line"]:
        m = chess.Move.from_uci(u)
        assert m in b.legal_moves, f"illegal {u}"  # chess rules
        mover = b.turn
        info = eng().analyse(b, chess.engine.Limit(depth=depth))
        best = cp_own(info, mover)
        mat0 = material(b, mover)
        b.push(m)
        after = eng().analyse(b, chess.engine.Limit(depth=depth))["score"].pov(mover).score(mate_score=10000)
        cpl = max(0, best - after)
        if mover == color:
            g = next((name for lim, name in GRADES if cpl < lim), "Blunder")
            if cpl < 25 and b.is_attacked_by(not mover, m.to_square) and not b.is_capture(m) \
                    and VAL.get(b.piece_at(m.to_square).piece_type, 0) >= 1 and material(b, mover) == mat0:
                g = "Brilliant" if VAL.get(b.piece_at(m.to_square).piece_type, 0) >= 3 else "Great"
            grades.append(g)
        else:
            opp_loss = max(opp_loss, cpl)
    c["grades"] = grades
    c["opp_max_loss"] = opp_loss
    c["final_cp"] = eng().analyse(b, chess.engine.Limit(depth=depth + 4))["score"].pov(color).score(mate_score=10000)
    pts = {"Brilliant": 5, "Great": 4, "Best": 3, "Excellent": 2, "Good": 1, "Inaccuracy": -2, "Mistake": -5, "Blunder": -10}
    c["quality"] = sum(pts[g] for g in grades)
    c["memo"] = sum(1 for u in c["own"] if b.piece_type_at(chess.parse_square(u[2:4])) == chess.PAWN)  # pawn moves are easy to recall
    c["final_score"] = c["quality"] + c["memo"] + c.get("r2", 0) * 10 + c["final_cp"] / 50 - (10 if opp_loss > 100 else 0)
    return c


def final(inp: Path, out: Path, depth: int, workers: int) -> None:
    d = json.loads(inp.read_text())
    res = {}
    with Pool(workers) as p:
        for side in ("miner", "royal"):
            done = p.map(grade_one, [(c, depth) for c in d[side]], chunksize=2)
            done.sort(key=lambda c: -c["final_score"])
            res[side] = done
    out.write_text(json.dumps(res))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["gen", "score", "cross", "final"])
    ap.add_argument("--out", type=Path, default=Path("lab"))
    ap.add_argument("--n", type=int, default=10000)
    ap.add_argument("--depth", type=int, default=14)
    ap.add_argument("--nodes", type=int, default=4000)
    ap.add_argument("--r1", type=int, default=8)
    ap.add_argument("--r2", type=int, default=20)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--minutes", type=float, default=0, help="time cap per colour for gen (0 = none)")
    ap.add_argument("--color", choices=["w", "b", "both"], default="both")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    if a.stage == "gen":
        if a.color in ("w", "both"):
            gen(True, a.n, a.out / "miner_raw.json", a.workers, a.minutes)
        if a.color in ("b", "both"):
            gen(False, a.n, a.out / "royal_raw.json", a.workers, a.minutes)
    elif a.stage == "score":
        score(a.out / "miner_raw.json", a.out / "miner_scored.json", a.depth, a.workers)
        score(a.out / "royal_raw.json", a.out / "royal_scored.json", a.depth, a.workers)
    elif a.stage == "final":
        final(a.out / "cross.json", a.out / "final.json", a.depth, a.workers)
    else:
        cross(a.out / "miner_scored.json", a.out / "royal_scored.json", a.out / "cross.json", a.workers, a.nodes, a.r1, a.r2)


if __name__ == "__main__":
    main()
