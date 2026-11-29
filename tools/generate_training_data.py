"""Cut labelled square crops out of screenshots with a known position.

Examples:
    # one screenshot, white at the bottom, board found automatically
    python tools/generate_training_data.py --image shot.png --fen "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR"

    # many screenshots listed in a CSV manifest: image,fen,orientation[,x,y,w,h]
    python tools/generate_training_data.py --manifest shots.csv

Crops are written to <data dir>/samples/<label>/*.png (or --out). Review them
with tools/label_squares.py before training.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import _common  # noqa: F401  (sets sys.path)
import cv2

from _common import LabelledShot, default_data_dir, parse_placement, read_manifest
from chessvision.chesslogic.placement import placement_to_labels
from chessvision.vision.grid import detect_grid, quad_from_rect, slice_squares, warp_board
from chessvision.vision.samples import SampleStore


def process(shot: LabelledShot, store: SampleStore) -> int:
    img = cv2.imread(str(shot.image), cv2.IMREAD_COLOR)
    if img is None:
        print(f"skip {shot.image}: cannot read")
        return 0
    if shot.corners:
        quad = quad_from_rect(*shot.corners)
    else:
        grid = detect_grid(img)
        if grid is None:
            print(f"skip {shot.image}: board not found (give x,y,w,h in the manifest)")
            return 0
        quad = grid.quad
    labels = placement_to_labels(shot.placement)
    crops = slice_squares(warp_board(img, quad), shot.white_bottom)
    for sq, crop in crops.items():
        store.save(labels[sq], crop, tag=shot.image.stem[:20])
    return len(crops)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--image", type=Path)
    ap.add_argument("--fen", help="placement or full FEN of the screenshot")
    ap.add_argument("--black-bottom", action="store_true", help="board shown from Black's side")
    ap.add_argument("--rect", help="board rectangle x,y,w,h inside the image (skip auto-detect)")
    ap.add_argument("--manifest", type=Path)
    ap.add_argument("--out", type=Path, help="samples directory (default: <data dir>/samples)")
    args = ap.parse_args()
    shots: list[LabelledShot] = []
    if args.manifest:
        shots += read_manifest(args.manifest)
    if args.image:
        if not args.fen:
            ap.error("--image needs --fen")
        rect = [float(v) for v in args.rect.split(",")] if args.rect else None
        shots.append(LabelledShot(args.image, parse_placement(args.fen), not args.black_bottom, rect))
    if not shots:
        ap.error("give --image/--fen or --manifest")
    store = SampleStore(args.out or default_data_dir() / "samples")
    total = sum(process(s, store) for s in shots)
    print(f"wrote {total} crops to {store.root}")
    print("counts:", {k: v for k, v in store.counts().items() if v})


if __name__ == "__main__":
    main()
