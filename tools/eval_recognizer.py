"""Measure recognition accuracy on screenshots with known positions.

    python tools/eval_recognizer.py --manifest shots.csv --method template --piece-set default
    python tools/eval_recognizer.py --image shot.png --fen "<placement>" [--black-bottom]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import _common  # noqa: F401
import chess
import cv2

from _common import LabelledShot, default_data_dir, parse_placement, read_manifest
from chessvision.chesslogic.placement import placement_to_labels
from chessvision.vision.grid import quad_from_rect
from chessvision.vision.recognizer import Recognizer, load_classifier


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--image", type=Path)
    ap.add_argument("--fen")
    ap.add_argument("--black-bottom", action="store_true")
    ap.add_argument("--manifest", type=Path)
    ap.add_argument("--method", choices=["template", "ml"], default="template")
    ap.add_argument("--piece-set", default="default")
    ap.add_argument("--data-dir", type=Path)
    args = ap.parse_args()
    shots: list[LabelledShot] = read_manifest(args.manifest) if args.manifest else []
    if args.image:
        shots.append(LabelledShot(args.image, parse_placement(args.fen), not args.black_bottom))
    clf = load_classifier(args.method, args.data_dir or default_data_dir(), args.piece_set)
    if clf is None:
        raise SystemExit(f"no {args.method} classifier named {args.piece_set!r}; train or calibrate first")
    rec = Recognizer(clf)
    squares = wrong = exact = 0
    for shot in shots:
        img = cv2.imread(str(shot.image), cv2.IMREAD_COLOR)
        rec.forget_grid()
        quad = quad_from_rect(*shot.corners) if shot.corners else None
        res = rec.recognize(img, shot.white_bottom, quad)
        if not res.ok:
            print(f"{shot.image.name}: {res.error}")
            squares += 64
            wrong += 64
            continue
        truth = placement_to_labels(shot.placement)
        bad = [f"{chess.square_name(s)}:{res.squares[s].label}≠{truth[s]}"
               for s in chess.SQUARES if res.squares[s].label != truth[s]]
        squares += 64
        wrong += len(bad)
        exact += not bad
        print(f"{shot.image.name}: {64 - len(bad)}/64, min confidence {res.min_confidence:.2f}"
              + (f"  {' '.join(bad)}" if bad else ""))
    if squares:
        print(f"\nsquare accuracy {1 - wrong / squares:.2%}; exact positions {exact}/{len(shots)}")


if __name__ == "__main__":
    main()
