"""Train recognition from labelled crops.

    python tools/train_classifier.py --name lichess-cburnett            # ML model
    python tools/train_classifier.py --name lichess-cburnett --templates # template piece set

Reads <data dir>/samples (or --samples), holds out 20 % for a quick accuracy
check, then trains on everything and writes
    <data dir>/models/<name>.joblib       (ML)
    <data dir>/piece_sets/<name>.npz      (templates)
Select it in the app (Recognition method + piece set name) or in config.json.
"""

from __future__ import annotations

import argparse
import random
from pathlib import Path

import _common  # noqa: F401
from _common import default_data_dir
from chessvision.chesslogic.placement import PIECE_LABELS
from chessvision.vision.classifier import MLClassifier, PieceSet, TemplateClassifier
from chessvision.vision.features import crop_features
from chessvision.vision.samples import SampleStore


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", required=True)
    ap.add_argument("--samples", type=Path)
    ap.add_argument("--data-dir", type=Path)
    ap.add_argument("--templates", action="store_true", help="build a template piece set instead")
    args = ap.parse_args()
    data_dir = args.data_dir or default_data_dir()
    store = SampleStore(args.samples or data_dir / "samples")
    crops, labels = store.load_all()
    if not crops:
        raise SystemExit(f"no samples in {store.root}")
    print("samples per label:", {k: v for k, v in store.counts().items() if v})

    idx = list(range(len(crops)))
    random.Random(0).shuffle(idx)
    cut = max(1, len(idx) // 5)
    test, train = idx[:cut], idx[cut:]

    def build(sel: list[int]):
        if args.templates:
            ps = PieceSet(args.name)
            empties = [crop_features(crops[i]).fg_fraction for i in sel if labels[i] == "empty"]
            pieces = [crop_features(crops[i]).fg_fraction for i in sel if labels[i] != "empty"]
            for i in sel:
                ps.add_example(labels[i], crop_features(crops[i]))
            if empties and pieces:
                lo, hi = max(empties), min(pieces)
                ps.empty_threshold = max(0.015, lo + 0.25 * (hi - lo))
            missing = [lbl for lbl in PIECE_LABELS if lbl not in ps.templates]
            if missing:
                raise SystemExit(f"templates need every piece; missing samples for {missing}")
            return ps, TemplateClassifier(ps)
        clf = MLClassifier().fit([crops[i] for i in sel], [labels[i] for i in sel])
        return clf, clf

    if len(set(labels[i] for i in train)) > 1 and len(test) >= 13:
        _, clf = build(train)
        wrong = [(labels[i], clf.classify(crops[i])[0]) for i in test]
        wrong = [w for w in wrong if w[0] != w[1]]
        print(f"hold-out accuracy: {1 - len(wrong) / len(test):.2%} on {len(test)} crops"
              + (f"; confusions: {wrong[:10]}" if wrong else ""))
    artefact, _ = build(idx)
    if args.templates:
        out = artefact.save(data_dir / "piece_sets" / f"{args.name}.npz")
    else:
        out = artefact.save(data_dir / "models" / f"{args.name}.joblib")
    print(f"saved {out}")


if __name__ == "__main__":
    main()
