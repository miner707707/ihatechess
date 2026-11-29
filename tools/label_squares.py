"""Open the sample labelling window (review/fix labels before training).

    python tools/label_squares.py [--samples DIR]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import _common  # noqa: F401
from _common import default_data_dir
from PyQt6.QtWidgets import QApplication

from chessvision.ui.dialogs import LabelTool
from chessvision.vision.samples import SampleStore


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--samples", type=Path)
    args = ap.parse_args()
    app = QApplication(sys.argv)
    tool = LabelTool(SampleStore(args.samples or default_data_dir() / "samples"))
    tool.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
