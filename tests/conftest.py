from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _find_stockfish() -> str | None:
    env = os.environ.get("STOCKFISH_PATH")
    if env and Path(env).exists():
        return env
    for cand in (shutil.which("stockfish"), str(Path.home() / "bin" / "stockfish"),
                 "/usr/games/stockfish", "/usr/local/bin/stockfish", "/opt/homebrew/bin/stockfish"):
        if cand and Path(cand).exists():
            return cand
    return None


@pytest.fixture(scope="session")
def stockfish_path() -> str:
    path = _find_stockfish()
    if path is None:
        pytest.skip("Stockfish not found (set STOCKFISH_PATH)")
    return path
