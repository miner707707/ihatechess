"""Application identity. Rename the app here (and in pyproject.toml)."""

from __future__ import annotations

import sys
from pathlib import Path

APP_NAME = "Ihatechess"
APP_ID = "chessvision"  # used for config/data directories; keep stable across renames
APP_AUTHOR = "ChessVision"  # folder name on Windows; keep stable
__version__ = "1.0.0"

FAIR_PLAY_NOTICE = (
    "Fair play: this tool shows engine moves in real time. Using engine assistance "
    "during rated or casual games against other people breaks the rules of every "
    "major chess site and will get accounts banned. Use it for analysing finished "
    "games, studying positions, broadcasts, games against bots, and boards you own."
)

LICENSE_NOTICE = (
    f"{APP_NAME} {__version__}\n"
    "This program is free software: you can redistribute it and/or modify it under "
    "the terms of the GNU General Public License version 3 or later. It comes with "
    "ABSOLUTELY NO WARRANTY. See the LICENSE file for details.\n"
    "Stockfish is a separate program, also licensed under GPLv3 "
    "(https://github.com/official-stockfish/Stockfish)."
)


def resource_root() -> Path:
    """Read-only bundled files (assets, default pictures): PyInstaller's temp dir when frozen."""
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))


def user_root() -> Path:
    """The folder the user sees: next to the .exe when frozen, the project folder otherwise."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]
