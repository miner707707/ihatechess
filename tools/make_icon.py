"""Generate the app logo and icons.

    python tools/make_icon.py                 # built-in logo: a toppled king
    python tools/make_icon.py --from art.png  # your own logo (dark art on a light background)

Built-in: writes assets/logo.png, assets/app_icon.png, assets/app_icon.ico.
--from:   writes the same three files into assets/brand/, which the app prefers
          when present. assets/brand/ is kept out of git (third-party artwork).
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
GLYPHS = ROOT / "assets" / "fonts" / "ChessGlyphs.ttf"
CREAM, ESPRESSO, RED = (243, 227, 191, 255), (35, 17, 13, 255), (164, 22, 26, 255)

import sys


def from_artwork(src: Path) -> None:
    """Cut dark artwork out of a light background, recolour it, build icons."""
    art = Image.open(src).convert("L")
    # alpha = darkness; a soft ramp keeps the anti-aliased edges
    alpha = art.point(lambda v: 0 if v > 235 else 255 if v < 60 else int((235 - v) * 255 / 175))
    logo = Image.new("RGBA", art.size, ESPRESSO)
    logo.putalpha(alpha)
    logo = logo.crop(logo.getbbox())
    side = max(logo.size)
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.alpha_composite(logo, ((side - logo.width) // 2, (side - logo.height) // 2))
    out = ROOT / "assets" / "brand"
    out.mkdir(parents=True, exist_ok=True)
    square.resize((512, 512), Image.LANCZOS).save(out / "logo.png")
    # app icon: the logo on a cream rounded tile with an espresso rim
    S2 = 1024
    tile = Image.new("RGBA", (S2, S2), (0, 0, 0, 0))
    td = ImageDraw.Draw(tile)
    td.rounded_rectangle([24, 24, S2 - 24, S2 - 24], radius=200, fill=CREAM, outline=ESPRESSO, width=28)
    inner = square.resize((760, 760), Image.LANCZOS)
    tile.alpha_composite(inner, ((S2 - 760) // 2, (S2 - 760) // 2 + 10))
    tile.resize((256, 256), Image.LANCZOS).save(out / "app_icon.png")
    tile.save(out / "app_icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("wrote", out / "logo.png", out / "app_icon.png", out / "app_icon.ico")


if len(sys.argv) == 3 and sys.argv[1] == "--from":
    from_artwork(Path(sys.argv[2]))
    sys.exit(0)

S = 1024
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle([24, 24, S - 24, S - 24], radius=200, fill=ESPRESSO)
BAR_TOP = 760
# board edge the king fell onto
d.rounded_rectangle([150, BAR_TOP, S - 150, BAR_TOP + 44], radius=22, fill=CREAM)

king = Image.new("RGBA", (S, S), (0, 0, 0, 0))
kd = ImageDraw.Draw(king)
font = ImageFont.truetype(str(GLYPHS), 700)
kd.text((S / 2, S / 2), "♚", font=font, fill=CREAM, anchor="mm")
king = king.rotate(-78, resample=Image.BICUBIC, expand=True)
king = king.crop(king.getbbox())
# rest the king on the bar, slightly left of centre
x = (S - king.width) // 2 - 40
y = BAR_TOP - king.height + 6
img.alpha_composite(king, (x, y))

# red impact marks where the crown hit the board
hx, hy = x + king.width + 30, BAR_TOP - 40
for dx, dy in ((0, -150), (70, -90), (95, 0)):
    d.line([hx + dx * 0.45, hy + dy * 0.45, hx + dx, hy + dy], fill=RED, width=30)

out = ROOT / "assets"
img.resize((512, 512), Image.LANCZOS).save(out / "logo.png")
img.resize((256, 256), Image.LANCZOS).save(out / "app_icon.png")
img.save(out / "app_icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("wrote logo.png, app_icon.png, app_icon.ico")
