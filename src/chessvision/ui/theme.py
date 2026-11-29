"""Design tokens: the single source for colours, fonts and sizes.

Colours were sampled from the reference images (see assets/source): cream
#F3E3BF and espresso #23110D from the style references, board blues and
the highlight yellow from the piece screenshot.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Palette:
    cream: str = "#F3E3BF"
    cream_deep: str = "#E9D3A3"  # cards / pressed states on cream
    espresso: str = "#23110D"
    muted: str = "#6B5443"
    accent: str = "#8A5A2B"
    board_light: str = "#CFDAE8"
    board_dark: str = "#527088"
    highlight: str = "#D3BC6C"
    on_dark: str = "#FFFFFF"
    danger: str = "#A4161A"  # the "HATE" in the wordmark, impact marks


@dataclass(frozen=True)
class Arrows:
    """Top-3 engine arrows: best, second, third (with a thin dark outline)."""

    colors: tuple[str, str, str] = ("#2FBF4A", "#3B7DD8", "#E8B92E")
    outline: str = "#23110D"


@dataclass(frozen=True)
class TypeScale:
    display: int = 44
    title: int = 22
    body: int = 14
    caption: int = 12


@dataclass(frozen=True)
class Spacing:
    unit: int = 8
    radius: int = 6

    def __call__(self, n: float) -> int:
        return int(round(self.unit * n))


PALETTE = Palette()

# Move-category colours (our own palette). Imported lazily by name to keep this
# module free of analysis imports at load time.
_CATEGORY_HEX = {
    "Brilliant": "#1BA7A0", "Great": "#5B87B0", "Best": "#5E9B45", "Excellent": "#7DAF4E",
    "Good": "#788F5C", "Book": "#A8855F", "Forced": "#8EA98A", "Inaccuracy": "#EDB83D",
    "Mistake": "#E8892B", "Miss": "#E2675C", "Missed Win": "#CDA42A", "Blunder": "#C9342F",
}


class _CategoryColors(dict):  # type: ignore[type-arg]
    def __missing__(self, key):  # type: ignore[no-untyped-def]
        return _CATEGORY_HEX[getattr(key, "value", key)]


CATEGORY_COLORS = _CategoryColors()
TYPE = TypeScale()
ARROWS = Arrows()
SPACE = Spacing()

DISPLAY_FAMILY = "Anton"
BODY_FAMILY = "Work Sans"
BODY_BOLD_FAMILY = "Work Sans SemiBold"
PIECE_FAMILY = "ChessGlyphs"
FONT_FILES = ("Anton-Regular.ttf", "WorkSans-Regular.ttf", "WorkSans-SemiBold.ttf", "ChessGlyphs.ttf")

# Text/background pairs that must meet WCAG AA (checked by tests).
CONTRAST_PAIRS: tuple[tuple[str, str, str], ...] = (
    ("body text on cream", PALETTE.espresso, PALETTE.cream),
    ("muted text on cream", PALETTE.muted, PALETTE.cream),
    ("accent text on cream", PALETTE.accent, PALETTE.cream),
    ("cream text on espresso", PALETTE.cream, PALETTE.espresso),
    ("cream text on accent", PALETTE.cream, PALETTE.accent),
    ("body text on cream card", PALETTE.espresso, PALETTE.cream_deep),
    ("red accent on cream", PALETTE.danger, PALETTE.cream),
)


def assets_dir() -> Path:
    from chessvision.appinfo import resource_root

    return resource_root() / "assets"


def brand_file(name: str) -> Path:
    """Logo/icon file: the user's artwork in assets/brand/ if present, else the built-in one."""
    custom = assets_dir() / "brand" / name
    return custom if custom.exists() else assets_dir() / name


_fonts_loaded = False


def load_fonts() -> bool:
    """Register the bundled fonts with Qt once. Returns True if all loaded."""
    global _fonts_loaded  # noqa: PLW0603 - process-wide Qt font registry, idempotent
    if _fonts_loaded:
        return True
    from PyQt6.QtGui import QFontDatabase

    ok = True
    for name in FONT_FILES:
        path = assets_dir() / "fonts" / name
        if QFontDatabase.addApplicationFont(str(path)) < 0:
            log.warning("could not load font %s; falling back to system fonts", path)
            ok = False
    _fonts_loaded = ok
    return ok


def relative_luminance(hex_color: str) -> float:
    rgb = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast_ratio(a: str, b: str) -> float:
    la, lb = sorted((relative_luminance(a), relative_luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)
