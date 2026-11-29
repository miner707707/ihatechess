"""Render an animated GIF of the interactive board (moves sliding, arrows, eval bar).

    python tools/board_preview.py docs/board_preview.gif [--plies 14]
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

OPERA = ("e4 e5 Nf3 d6 d4 Bg4 dxe5 Bxf3 Qxf3 dxe5 Bc4 Nf6 Qb3 Qe7 Nc3 c6 Bg5 b5 Nxb5 cxb5 "
         "Bxb5+ Nbd7 O-O-O Rd8 Rxd7 Rxd7 Rd1 Qe6 Bxd7+ Nxd7 Qb8+ Nxb8 Rd8#").split()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--plies", type=int, default=len(OPERA))
    args = ap.parse_args()

    import chess
    import chess.engine
    from PIL import Image
    from PyQt6.QtWidgets import QApplication

    from chessvision.engine.discovery import find_stockfish
    from chessvision.engine.service import analyse_lines
    from chessvision.ui.board_view import BoardView
    from chessvision.ui.theme import load_fonts

    app = QApplication.instance() or QApplication([])
    load_fonts()
    view = BoardView()
    view.resize(560, 512)
    view.show()
    sf = find_stockfish("")
    engine = chess.engine.SimpleEngine.popen_uci(str(sf)) if sf else None
    frames: list[Image.Image] = []

    def snap(n: int = 1) -> None:
        app.processEvents()
        img = view.grab().toImage()
        path = args.out.with_suffix(".frame.png")
        img.save(str(path))
        im = Image.open(path).convert("RGB").resize((img.width() * 3 // 4, img.height() * 3 // 4))
        im = im.quantize(colors=128, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        frames.extend([im] * n)
        path.unlink()

    board = chess.Board()
    for i, san in enumerate(OPERA[: args.plies]):
        move = board.parse_san(san)
        board.push(move)
        view.set_board(board, last_move=move, animate=move)
        total = view._anim.duration()
        view._anim.pause()
        for t in (0.0, 0.3, 0.6, 0.85):
            view._anim.setCurrentTime(int(total * t))
            snap()
        view.set_board(board, last_move=move)  # end of the animation
        snap()
        if engine is not None and not board.is_game_over():
            lines = analyse_lines(engine, board, chess.engine.Limit(depth=12), 3)
            view._arrow_anim.stop()
            view.set_arrows([ln.move for ln in lines])
            view._arrow_anim.stop()
            view._arrow_alpha = 1.0
            view.set_score(lines[0].score if lines else None)
            view._bar_anim.stop()
            from chessvision.ui.geometry import eval_fraction
            view._bar = eval_fraction(view.score)
        else:
            view.set_arrows([])
        snap(6 if i < args.plies - 1 else 20)
    if engine is not None:
        engine.quit()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(args.out, save_all=True, append_images=frames[1:], duration=90, loop=0, optimize=True)
    print("wrote", args.out, len(frames), "frames")


if __name__ == "__main__":
    main()
