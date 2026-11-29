"""Entry point.

    python -m chessvision                         # desktop app (control panel + overlay)
    python -m chessvision engine-check [PATH]     # verify a Stockfish binary
    python -m chessvision calibrate-pieces start.png --name default [--black-bottom]
    python -m chessvision recognize shot.png [--black-bottom]
    python -m chessvision review game.pgn [--depth 16]
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from chessvision.appinfo import APP_NAME, FAIR_PLAY_NOTICE, __version__
from chessvision.config import data_dir_for, default_config_dir, load_config
from chessvision.log import setup_logging

log = logging.getLogger("chessvision")


def _cmd_engine_check(args: argparse.Namespace) -> int:
    from chessvision.engine.discovery import EngineValidationError, find_stockfish, validate_engine

    cfg = load_config()
    path = args.path or cfg.engine.path
    found = find_stockfish(path)
    if found is None:
        print("Stockfish not found. Download it from https://stockfishchess.org/download/ "
              "and set its path in the app or config.json.")
        return 1
    try:
        info = validate_engine(found)
    except EngineValidationError as exc:
        print(f"Engine check failed: {exc}")
        return 1
    print(f"OK: {info.name} at {info.path}")
    return 0


def _read_image(path: Path):  # type: ignore[no-untyped-def]
    import cv2

    img = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if img is None:
        raise SystemExit(f"cannot read image {path}")
    return img


def _cmd_calibrate(args: argparse.Namespace) -> int:
    from chessvision.vision.classifier import piece_set_from_position
    from chessvision.vision.grid import detect_grid, slice_squares, warp_board

    img = _read_image(args.image)
    grid = detect_grid(img)
    if grid is None:
        print("Board not found in the image. Crop it closer to the board and try again.")
        return 1
    crops = slice_squares(warp_board(img, grid.quad), not args.black_bottom)
    ps = piece_set_from_position(args.name, crops)
    out = ps.save(data_dir_for(load_config()) / "piece_sets" / f"{args.name}.npz")
    print(f"Saved piece set {args.name!r} to {out}")
    return 0


def _cmd_recognize(args: argparse.Namespace) -> int:
    from chessvision.vision.recognizer import Recognizer, load_classifier

    cfg = load_config()
    clf = load_classifier(args.method or cfg.recognition.method, data_dir_for(cfg),
                          args.piece_set or cfg.recognition.piece_set)
    if clf is None:
        print("No piece set or model yet. Run calibrate-pieces first.")
        return 1
    res = Recognizer(clf).recognize(_read_image(args.image), not args.black_bottom)
    if not res.ok:
        print(f"Recognition failed: {res.error}")
        return 1
    print(res.placement)
    print(f"min confidence {res.min_confidence:.2f}, mean {res.mean_confidence:.2f}")
    return 0


def _cmd_review(args: argparse.Namespace) -> int:
    import chess.pgn

    from chessvision.analysis.review import GameReviewer, engine_analyser
    from chessvision.engine.discovery import find_stockfish

    cfg = load_config()
    path = find_stockfish(cfg.engine.path)
    if path is None:
        print("Stockfish not found.")
        return 1
    with open(args.pgn, encoding="utf-8") as fh:
        game = chess.pgn.read_game(fh)
    if game is None:
        print("No game in file.")
        return 1
    board = game.end().board()
    depth = args.depth or cfg.engine.review_depth
    with engine_analyser(str(path), depth, cfg.engine.review_time_limit_s,
                         cfg.engine.threads, cfg.engine.hash_mb) as analyse:
        review = GameReviewer(analyse, cfg.analysis).review(
            board, progress=lambda d, t: print(f"\r{d}/{t}", end="", file=sys.stderr))
    print(file=sys.stderr)
    print(f"{'#':>6}  {'Move':8} {'Before':>7} {'After':>7} {'CPL':>5}  Category")
    for row in review.rows:
        n, mv, eb, ea, cpl, cat = row.as_cells()
        print(f"{n:>6}  {mv:8} {eb:>7} {ea:>7} {cpl:>5}  {cat}")
    for name, side in (("White", review.white), ("Black", review.black)):
        counts = ", ".join(f"{c.value} {n}" for c, n in side.counts.most_common())
        acc = f"{side.accuracy:.1f}%" if side.accuracy is not None else "n/a"
        est = side.estimated_rating if side.estimated_rating is not None else "n/a"
        print(f"{name}: accuracy {acc}, ACPL {side.acpl or 0:.0f}, "
              f"estimated performance {est} | {counts}")
    if review.opening:
        print(f"Opening: {review.opening}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="chessvision", description=f"{APP_NAME} {__version__}",
                                 epilog=FAIR_PLAY_NOTICE)
    ap.add_argument("--debug", action="store_true", help="verbose logging")
    ap.add_argument("--no-splash", action="store_true", help="skip the animated loading screen")
    ap.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("engine-check", help="verify a Stockfish binary")
    p.add_argument("path", nargs="?", default="")
    p = sub.add_parser("calibrate-pieces", help="learn a piece set from a start-position screenshot")
    p.add_argument("image", type=Path)
    p.add_argument("--name", default="default")
    p.add_argument("--black-bottom", action="store_true")
    p = sub.add_parser("recognize", help="print the placement in a screenshot")
    p.add_argument("image", type=Path)
    p.add_argument("--black-bottom", action="store_true")
    p.add_argument("--method", choices=["template", "ml"])
    p.add_argument("--piece-set")
    p = sub.add_parser("review", help="analyse a PGN file")
    p.add_argument("pgn", type=Path)
    p.add_argument("--depth", type=int)
    args = ap.parse_args(argv)

    cfg = load_config()
    setup_logging(args.debug or cfg.debug,
                  None if args.cmd else default_config_dir() / "chessvision.log")
    handlers = {"engine-check": _cmd_engine_check, "calibrate-pieces": _cmd_calibrate,
                "recognize": _cmd_recognize, "review": _cmd_review}
    if args.cmd:
        return handlers[args.cmd](args)
    from chessvision.ui.launcher import run

    return run(debug=args.debug, splash=not args.no_splash)


if __name__ == "__main__":
    sys.exit(main())
