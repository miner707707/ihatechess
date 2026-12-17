"""Leaderboard page for opening_lab.py results: podium with little characters + ranked table.

Usage: python tools/opening_lab_board.py LAB_DIR OUT.html
Uses the newest stage found: cross.json > *_scored.json > *_raw.json.
"""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path

import chess

PODIUM = [("#f5c542", "#b8860b"), ("#cfd6e0", "#8a94a3"), ("#e0965a", "#9a5a2a")]  # gold, silver, bronze


def san(line: list[str], n: int = 14) -> str:
    b = chess.Board()
    out = []
    for i, u in enumerate(line[:n]):
        m = chess.Move.from_uci(u)
        if b.turn:
            out.append(f"{b.fullmove_number}.")
        out.append(b.san(m))
        b.push(m)
    return " ".join(out)


def character(kind: str, body: str, shade: str, size: int) -> str:
    """Little chess-pawn buddy. kind 'miner' wears a helmet with a lamp, 'royal' a crown."""
    hat = (
        '<path d="M26 30 Q50 6 74 30 Z" fill="#f2c14e" stroke="#222" stroke-width="2.5"/>'
        '<rect x="22" y="28" width="56" height="7" rx="3" fill="#d9a520" stroke="#222" stroke-width="2.5"/>'
        '<circle cx="50" cy="21" r="6" fill="#fff8b0" stroke="#222" stroke-width="2"/>'
        '<path d="M50 21 L20 -2 L80 -2 Z" fill="#fff8b0" opacity=".35"/>'
        if kind == "miner" else
        '<path d="M28 32 L32 10 L42 22 L50 6 L58 22 L68 10 L72 32 Z" fill="#ffd34d" stroke="#222" stroke-width="2.5"/>'
        '<circle cx="50" cy="6" r="3.5" fill="#e8394d"/><circle cx="32" cy="10" r="3" fill="#3d8bfd"/>'
        '<circle cx="68" cy="10" r="3" fill="#3d8bfd"/>'
    )
    return f"""<svg width="{size}" height="{size * 1.3:.0f}" viewBox="0 -4 100 130">
  <ellipse cx="50" cy="124" rx="34" ry="5" fill="#000" opacity=".25"/>
  <path d="M22 120 Q22 98 36 92 L64 92 Q78 98 78 120 Z" fill="{body}" stroke="#222" stroke-width="3"/>
  <rect x="30" y="84" width="40" height="10" rx="5" fill="{shade}" stroke="#222" stroke-width="3"/>
  <path d="M38 84 Q34 70 40 64 L60 64 Q66 70 62 84 Z" fill="{body}" stroke="#222" stroke-width="3"/>
  <circle cx="50" cy="48" r="22" fill="{body}" stroke="#222" stroke-width="3"/>
  <circle cx="42" cy="46" r="4" fill="#222"/><circle cx="58" cy="46" r="4" fill="#222"/>
  <circle cx="43.3" cy="44.6" r="1.3" fill="#fff"/><circle cx="59.3" cy="44.6" r="1.3" fill="#fff"/>
  <path d="M43 56 Q50 62 57 56" fill="none" stroke="#222" stroke-width="2.5" stroke-linecap="round"/>
  <circle cx="36" cy="54" r="3.5" fill="#ff8fa3" opacity=".6"/><circle cx="64" cy="54" r="3.5" fill="#ff8fa3" opacity=".6"/>
  <g transform="translate(0,2)">{hat}</g>
</svg>"""


def load(lab: Path) -> tuple[str, list[dict], list[dict], str]:
    if (lab / "final.json").exists():
        d = json.loads((lab / "final.json").read_text())
        return "Finalists: legal-move check, Brilliant-to-Blunder grades, matches", d["miner"], d["royal"], "final"
    if (lab / "cross.json").exists():
        d = json.loads((lab / "cross.json").read_text())
        return "Final round (top 4%, games vs each other)", d["miner"], d["royal"], "r2"
    if (lab / "miner_scored.json").exists() and (lab / "royal_scored.json").exists():
        m = json.loads((lab / "miner_scored.json").read_text())["top"]
        r = json.loads((lab / "royal_scored.json").read_text())["top"]
        return "Stockfish eval (top 10%)", m, r, "cp"
    m = json.loads((lab / "miner_raw.json").read_text()) if (lab / "miner_raw.json").exists() else []
    r = json.loads((lab / "royal_raw.json").read_text()) if (lab / "royal_raw.json").exists() else []
    return "Generating candidates...", m, r, ""


def fmt(c: dict, key: str) -> str:
    if key == "final":
        return f"{c['final_score']:.0f}"
    if key == "r2":
        return f"{c['r2'] * 100:.0f}%"
    if key == "cp":
        return f"{c['cp'] / 100:+.2f}"
    return "-"


def board(title: str, kind: str, rows: list[dict], key: str, colors: tuple[str, str]) -> str:
    rows = rows[:10]
    pod = ""
    for place in (1, 0, 2):  # 2nd, 1st, 3rd left to right
        if place >= len(rows):
            continue
        c = rows[place]
        gold, dark = PODIUM[place]
        h = (150, 110, 80)[place]
        pod += f"""<div class="spot">
  {character(kind, colors[0], colors[1], (96, 80, 72)[place])}
  <div class="pname">{kind.title()} #{place + 1}</div>
  <div class="block" style="height:{h}px;background:linear-gradient({gold},{dark})"><span>{place + 1}</span></div>
</div>"""
    trs = ""
    for i, c in enumerate(rows):
        extra = ""
        if "grades" in c:
            extra = (f' &middot; eval {c["final_cp"] / 100:+.2f} &middot; won {c.get("r2", 0) * 100:.0f}% &middot; '
                     + html.escape(" ".join(c["grades"])))
        trs += (f'<tr><td class="rk">#{i + 1}</td><td class="mini">{character(kind, colors[0], colors[1], 26)}</td>'
                f'<td class="mv">{html.escape(san(c["line"]))}<div class="base">'
                f'leaves theory at ply {c.get("left_book_ply", "?")} &middot; from {html.escape(str(c.get("based_on") or "start"))}'
                f'{extra}</div></td><td class="sc">{fmt(c, key)}</td></tr>')
    return f"""<section><h2>{title}</h2><div class="podium">{pod}</div>
<table><tr class="hd"><th>RANK</th><th></th><th>LINE</th><th>SCORE</th></tr>{trs}</table></section>"""


def main() -> None:
    lab, out = Path(sys.argv[1]), Path(sys.argv[2])
    stage, m, r, key = load(lab)
    page = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Gambit Lab leaderboard</title>
<meta name="claude:search" content="Leaderboard for invented chess gambits: Miner Gambit for White and Royal Gambit for Black. Shows a gold, silver and bronze podium with little pawn characters and a ranked table of opening lines with Stockfish scores. Like a game top-players board.">
<style>
body{{margin:0;background:linear-gradient(#6cb7ff,#d8ecff 55%,#9aa6b2 55%);font-family:'Trebuchet MS',system-ui,sans-serif;color:#fff}}
h1{{text-align:center;font-size:44px;letter-spacing:4px;margin:18px 0 0;text-shadow:0 3px 0 #1b2633}}
.stage{{text-align:center;color:#1b2633;font-weight:700;margin-bottom:10px}}
.wrap{{display:flex;gap:28px;justify-content:center;padding:0 20px 30px;flex-wrap:wrap}}
section{{background:#15181d;border-radius:18px;padding:16px 18px;width:min(600px,100%);box-shadow:0 10px 30px #0006}}
h2{{text-align:center;margin:4px 0 8px;font-size:28px;letter-spacing:3px}}
.podium{{display:flex;justify-content:center;align-items:flex-end;gap:10px;margin-bottom:12px}}
.spot{{display:flex;flex-direction:column;align-items:center;width:150px}}
.pname{{font-weight:700;margin:2px 0 4px}}
.block{{width:100%;border-radius:8px 8px 0 0;display:flex;justify-content:center;align-items:flex-start;border:3px solid #111}}
.block span{{font-size:44px;font-weight:900;color:#fff;text-shadow:0 3px 0 #0007;margin-top:4px}}
table{{width:100%;border-collapse:collapse}}
.hd th{{background:#eee;color:#222;padding:6px;font-size:14px;letter-spacing:2px}}
.hd th:last-child{{color:#e8394d}}
td{{padding:4px 6px;border-bottom:1px solid #2a2f37}}
.rk{{color:#5fe0d6;font-weight:900;font-size:18px}}
.mv{{font-size:13.5px;font-weight:700}} .base{{font-size:11px;color:#9aa;font-weight:400}}
.sc{{color:#f7d64a;font-weight:900;font-size:18px;text-align:right}}
.mini svg{{display:block}}
</style></head><body>
<h1>GAMBIT LAB</h1><div class="stage">{html.escape(stage)} &middot; {len(m)} Miner lines &middot; {len(r)} Royal lines</div>
<div class="wrap">{board("MINER GAMBIT (WHITE)", "miner", m, key, ("#fafafa", "#c9c9c9"))}
{board("ROYAL GAMBIT (BLACK)", "royal", r, key, ("#3a3f4a", "#22252b"))}</div>
</body></html>"""
    out.write_text(page, encoding="utf-8")
    print("wrote", out)


if __name__ == "__main__":
    main()
