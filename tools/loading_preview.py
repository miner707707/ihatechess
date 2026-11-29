"""Render the loading screen to PNG frames and an animated GIF (headless).

    python tools/loading_preview.py docs/loading [--seconds 12] [--fps 12]
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--seconds", type=float, default=12.0)
    ap.add_argument("--fps", type=int, default=12)
    ap.add_argument("--gallery", type=Path, help="picture folder (default: app gallery)")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    from PIL import Image
    from PyQt6.QtWidgets import QApplication

    from chessvision.gallery import default_gallery_dir, load_banner, load_pictures
    from chessvision.ui.loading import SplashScreen
    from chessvision.ui.theme import load_fonts

    app = QApplication.instance() or QApplication([])
    load_fonts()
    folder = args.gallery or default_gallery_dir()
    pics = load_pictures(folder)
    splash = SplashScreen(pics, load_banner(folder, pics))
    splash.show()
    app.processEvents()
    frames = []
    n = int(args.seconds * args.fps)
    for i in range(n):
        t = i / args.fps
        splash.set_status("Waking up Stockfish…" if t < args.seconds * 0.6 else "Ready! Click to continue",
                          min(1.0, t / (args.seconds * 0.6)))
        splash.panel.set_time(t)
        app.processEvents()
        img = splash.grab().toImage()
        path = args.out / f"frame_{i:03d}.png"
        img.save(str(path))
        frames.append(Image.open(path).convert("RGB").resize((img.width() // 2, img.height() // 2)).quantize(colors=96, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE))
    for t, name in ((1.0, "still_1.png"), (6.8, "still_2.png")):
        splash.panel.set_time(t)
        app.processEvents()
        splash.grab().save(str(args.out / name))
    gif = args.out / "loading_preview.gif"
    frames[0].save(gif, save_all=True, append_images=frames[1:], duration=int(1000 / args.fps), loop=0,
                   optimize=True)
    for f in args.out.glob("frame_*.png"):
        f.unlink()
    print("wrote", gif, "and stills")


if __name__ == "__main__":
    main()
