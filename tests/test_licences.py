"""Every piece set we ship carries its licence text (and, for CC BY, its author's name)."""

from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
# From lichess-org/lila COPYING.md: set -> (a line from the official licence text, required attribution)
EXPECTED = {
    "celtic": ("MIT License", "Maurizio Monge"),
    "fantasy": ("MIT License", "Maurizio Monge"),
    "spatial": ("MIT License", "Maurizio Monge"),
    "cburnett": ("Version 2, June 1991", "Colin M.L. Burnett"),
    "merida": ("Version 2, June 1991", "Armando Hernandez Marroquin"),
    "papercut": ("Attribution 4.0 International", "Nikolay Anzarov"),
    "totoy": ("Attribution 4.0 International", "Kosal Sen"),
    "chessnut": ("Apache License", "Alexis Luengas"),
    "rhosgfx": ("CC0 1.0 Universal", "RhosGFX"),
    "mpchess": ("Version 3, 29 June 2007", "Maxime Chupin"),
}
FOLDERS = [ROOT / "assets" / "pieces", ROOT / "mobile" / "pieces", ROOT / "site" / "play" / "pieces"]


@pytest.mark.parametrize("folder", FOLDERS, ids=lambda f: f.relative_to(ROOT).as_posix())
def test_each_shipped_piece_set_has_its_licence(folder: Path) -> None:
    sets = sorted(p.name for p in folder.iterdir() if p.is_dir())
    assert sets and set(sets) <= set(EXPECTED), f"unknown piece set in {folder}: {set(sets) - set(EXPECTED)}"
    for name in sets:
        licence = folder / name / "LICENSE"
        assert licence.is_file(), f"{name}: no LICENSE"
        text = licence.read_text(encoding="utf-8")
        line, author = EXPECTED[name]
        assert line in text and author in text, f"{name}: LICENSE lacks {line!r} or {author!r}"
