#!/usr/bin/env python3
"""Make the iHateChess (Roblox) promo art: icons, thumbnails, UI mockups, lobby concepts.

    python3 roblox/tools/make_promo.py        # writes roblox/promo/*.png

Needs Pillow, python-chess and PyQt6 (QtSvg renders the piece SVGs, as the desktop app does).
Emoji come from Noto Color Emoji (SIL OFL) when installed; otherwise they are skipped.
Everything is drawn at 2x and downscaled once, for clean edges.
"""
from __future__ import annotations

import math
import os
from functools import lru_cache
from pathlib import Path

import chess
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "roblox" / "promo"
FONTS = ROOT / "assets" / "fonts"
PIECES = ROOT / "site" / "play" / "pieces" / "cburnett"
LOGO = ROOT / "site" / "play" / "logo.png"
EMOJI_FONT = Path("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf")

CREAM, INK, WALNUT, RED, BG = "#F3E3BF", "#23110D", "#8A5A2B", "#A4161A", "#12100E"
PANEL, PANEL2, MUTED = "#1D1916", "#272220", "#A89A85"
BRILLIANT, BLUNDER, GREAT, BEST = "#1BACA6", "#CA3431", "#5C8BB0", "#81B64C"
INACC, GOLD = "#F7C045", "#F7C631"
LIGHT_SQ, DARK_SQ = "#F3E3BF", "#B5835A"
ANTON, WORK = "Anton-Regular.ttf", "WorkSans-SemiBold.ttf"


# ---------------------------------------------------------------- basics
def rgb(c: str, a: int = 255) -> tuple[int, int, int, int]:
    c = c.lstrip("#")
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), a


def mix(c1: str, c2: str, t: float) -> str:
    a, b = rgb(c1), rgb(c2)
    return "#%02X%02X%02X" % tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


@lru_cache(maxsize=None)
def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


def blank(w: int, h: int, color: str | None = None) -> Image.Image:
    return Image.new("RGBA", (w, h), rgb(color) if color else (0, 0, 0, 0))


def put(dst: Image.Image, src: Image.Image, x: float, y: float, center: bool = True) -> None:
    """alpha_composite that accepts centre anchoring and off-canvas positions."""
    if center:
        x, y = x - src.width / 2, y - src.height / 2
    x, y = int(round(x)), int(round(y))
    l, t = max(0, -x), max(0, -y)
    src = src.crop((l, t, min(src.width, dst.width - x), min(src.height, dst.height - y)))
    if src.width > 0 and src.height > 0:
        dst.alpha_composite(src, (x + l, y + t))


def glow(layer: Image.Image, color: str, r: float, strength: float = 1.0) -> Image.Image:
    a = layer.getchannel("A").filter(ImageFilter.GaussianBlur(r))
    out = Image.new("RGBA", layer.size, rgb(color))
    out.putalpha(a.point(lambda v: min(255, int(v * strength))))
    return out


def shadow(layer: Image.Image, r: float, alpha: float = 0.6, color: str = "#000000") -> Image.Image:
    return glow(layer, color, r, alpha)


def padded(layer: Image.Image, pad: int) -> Image.Image:
    out = blank(layer.width + 2 * pad, layer.height + 2 * pad)
    out.alpha_composite(layer, (pad, pad))
    return out


def with_fx(layer: Image.Image, glow_color: str | None = None, glow_r: float = 0, drop: float = 0,
            drop_r: float = 0, glow_strength: float = 1.6) -> Image.Image:
    pad = int(glow_r * 3 + drop + drop_r * 3) + 4
    lay = padded(layer, pad)
    out = blank(*lay.size)
    if drop:
        put(out, shadow(lay, drop_r or 1, 0.75), drop, drop, center=False)
    if glow_color:
        g = glow(lay, glow_color, glow_r, glow_strength)
        out.alpha_composite(g)
        out.alpha_composite(g)
    out.alpha_composite(lay)
    return out


def radial(w: int, h: int, inner: str, outer: str, cx: float, cy: float, r: float) -> Image.Image:
    # radial_gradient is 128 at its edge midpoints; double it so it reaches 255 smoothly (no seam)
    k = 8  # built at 1/8 size and upscaled; a gradient loses nothing
    g = Image.radial_gradient("L").point(lambda v: min(255, v * 2)).resize((int(4 * r / k),) * 2, Image.BICUBIC)
    small = Image.new("L", (w // k, h // k), 255)
    small.paste(g, (int((cx - 2 * r) / k), int((cy - 2 * r) / k)))
    mask = small.resize((w, h), Image.BICUBIC)
    return Image.composite(blank(w, h, outer), blank(w, h, inner), mask)


def vgrad(w: int, h: int, top: str, bottom: str) -> Image.Image:
    g = Image.linear_gradient("L").resize((w, h))
    return Image.composite(blank(w, h, bottom), blank(w, h, top), g)


def vignette(im: Image.Image, strength: int = 200) -> None:
    w, h = im.size
    g = Image.radial_gradient("L").resize((int(w * 1.25), int(h * 1.45)))
    mask = Image.new("L", (w, h), 0)
    mask.paste(g, (int(-w * 0.125), int(-h * 0.225)))
    mask = mask.point(lambda v: max(0, min(255, int((v - 110) * strength / 145))))
    dark = blank(w, h, "#000000")
    dark.putalpha(mask)
    im.alpha_composite(dark)


def text(s: str, size: int, fill: str | tuple[str, str] = CREAM, name: str = ANTON, stroke: int = 0,
         stroke_fill: str = INK, angle: float = 0, glow_color: str | None = None, glow_r: float = 0,
         drop: float = 0, track: int = 0) -> Image.Image:
    """A text layer with optional vertical-gradient fill, outline, glow, drop shadow and tilt."""
    f = font(name, size)
    chars = list(s) if track else [s]
    widths = [f.getlength(c) for c in chars]
    l, t, r, b = f.getbbox(s, stroke_width=stroke)
    w = int(sum(widths) + track * (len(chars) - 1) + 2 * stroke + 4) if track else r - l + 4
    lay = blank(w, b - t + 4)
    mask = Image.new("L", lay.size, 0)
    d, dm = ImageDraw.Draw(lay), ImageDraw.Draw(mask)
    x = 2 - (0 if track else l) + (stroke if track else 0)
    for c, cw in zip(chars, widths):
        pos = (x, 2 - t)
        if stroke:
            d.text(pos, c, font=f, fill=rgb(stroke_fill), stroke_width=stroke, stroke_fill=rgb(stroke_fill))
        dm.text(pos, c, font=f, fill=255)
        x += cw + track
    top, bottom = (fill, fill) if isinstance(fill, str) else fill
    lay.paste(vgrad(lay.width, lay.height, top, bottom), (0, 0), mask)
    out = with_fx(lay, glow_color, glow_r, drop, drop * 0.6)
    return out.rotate(angle, Image.BICUBIC, expand=True) if angle else out


# ---------------------------------------------------------------- pieces, emoji, logo
@lru_cache(maxsize=None)
def _qt_app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtGui import QGuiApplication
    return QGuiApplication.instance() or QGuiApplication([])


@lru_cache(maxsize=None)
def piece(code: str, px: int) -> Image.Image:
    """cburnett SVG piece rendered with QtSvg (same renderer the desktop app uses)."""
    _qt_app()
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QImage, QPainter
    from PyQt6.QtSvg import QSvgRenderer
    img = QImage(px, px, QImage.Format.Format_RGBA8888)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    QSvgRenderer(str(PIECES / f"{code}.svg")).render(p)
    p.end()
    buf = img.constBits()
    buf.setsize(img.sizeInBytes())
    return Image.frombuffer("RGBA", (px, px), bytes(buf), "raw", "RGBA", img.bytesPerLine(), 1).copy()


@lru_cache(maxsize=None)
def emoji(ch: str, px: int, outline: int = 0) -> Image.Image:
    """Noto Color Emoji (bitmap, 109pt) scaled to px, optionally with a white sticker outline."""
    if not EMOJI_FONT.exists():  # ponytail: no emoji font -> no emoji, the art still reads
        return blank(1, 1)
    f = ImageFont.truetype(str(EMOJI_FONT), 109)
    lay = blank(180, 180)
    ImageDraw.Draw(lay).text((20, 20), ch, font=f, embedded_color=True)
    lay = lay.crop(lay.getbbox())
    lay = lay.resize((px, round(px * lay.height / lay.width)), Image.LANCZOS)
    if outline:
        lay = padded(lay, outline + 2)
        a = lay.getchannel("A").filter(ImageFilter.MaxFilter(outline * 2 + 1)).filter(ImageFilter.GaussianBlur(1.2))
        st = Image.new("RGBA", lay.size, (255, 255, 255, 255))
        st.putalpha(a)
        st.alpha_composite(lay)
        lay = st
    return with_fx(lay, drop=px * 0.04, drop_r=px * 0.04)


@lru_cache(maxsize=None)
def logo(px: int, color: str = CREAM) -> Image.Image:
    src = Image.open(LOGO).convert("RGBA").resize((px, px), Image.LANCZOS)
    out = blank(px, px, color)
    out.putalpha(src.getchannel("A"))
    return out


def star(d: ImageDraw.ImageDraw, cx: float, cy: float, r: float, fill) -> None:
    pts = [(cx + (r if i % 2 == 0 else r * 0.45) * math.sin(i * math.pi / 5),
            cy - (r if i % 2 == 0 else r * 0.45) * math.cos(i * math.pi / 5)) for i in range(10)]
    d.polygon(pts, fill=fill)


def badge(sym: str, color: str, px: int, ring: bool = True) -> Image.Image:
    """Chess.com-style grade badge: coloured disc with a white '!!', '??', '?!', '!' or a star."""
    lay = blank(px, px)
    d = ImageDraw.Draw(lay)
    d.ellipse((0, 0, px - 1, px - 1), fill=rgb("#FFFFFF") if ring else rgb(color))
    m = px * 0.07 if ring else 0
    d.ellipse((m, m, px - 1 - m, px - 1 - m), fill=rgb(color))
    if sym == "*":
        star(d, px / 2, px / 2 + px * 0.02, px * 0.3, rgb("#FFFFFF"))
    else:
        f = font(WORK, int(px * (0.5 if len(sym) > 1 else 0.62)))
        d.text((px / 2, px / 2 + px * 0.02), sym, font=f, fill=rgb("#FFFFFF"), anchor="mm",
               stroke_width=px // 40 if px >= 120 else 0, stroke_fill=rgb("#FFFFFF"))
    return with_fx(lay, drop=px * 0.05, drop_r=px * 0.05)


# ---------------------------------------------------------------- board
def board_image(board: chess.Board, sq: int, *, tint: dict[str, str] | None = None,
                glows: dict[str, str] | None = None, arrows: list[tuple[str, str, str]] | None = None,
                badges: dict[str, tuple[str, str]] | None = None,
                emojis: dict[str, tuple[str, float]] | None = None,
                frame: int | None = None, margin: int | None = None, coords: bool = False) -> Image.Image:
    """Board with wood frame plus highlights, glowing pieces, arrows, grade badges and emoji.
    The transparent margin keeps badges/emoji that stick out over the edge."""
    frame = int(sq * 0.28) if frame is None else frame
    margin = sq if margin is None else margin
    n = 8 * sq
    size = n + 2 * (frame + margin)
    im = blank(size, size)
    ox = oy = frame + margin
    fr = blank(n + 2 * frame, n + 2 * frame)
    d = ImageDraw.Draw(fr)
    d.rounded_rectangle((0, 0, fr.width - 1, fr.height - 1), radius=frame, fill=rgb("#2B1A12"))
    d.rounded_rectangle((frame * 0.45, frame * 0.45, fr.width - 1 - frame * 0.45, fr.height - 1 - frame * 0.45),
                        radius=frame * 0.6, outline=rgb(WALNUT), width=max(2, frame // 9))
    sh = shadow(padded(fr, sq), sq * 0.3, 0.85)
    put(im, sh, ox - frame - sq, oy - frame - sq + sq * 0.18, center=False)
    put(im, fr, ox - frame, oy - frame, center=False)
    d = ImageDraw.Draw(im)
    centre = lambda s: (ox + chess.square_file(s) * sq + sq / 2, oy + (7 - chess.square_rank(s)) * sq + sq / 2)  # noqa: E731
    for s in chess.SQUARES:
        x, y = ox + chess.square_file(s) * sq, oy + (7 - chess.square_rank(s)) * sq
        light = (chess.square_file(s) + chess.square_rank(s)) % 2 == 1
        d.rectangle((x, y, x + sq - 1, y + sq - 1), fill=rgb(LIGHT_SQ if light else DARK_SQ))
        if coords and (chess.square_file(s) == 0 or chess.square_rank(s) == 0):
            f = font(WORK, int(sq * 0.17))
            c = rgb(DARK_SQ if light else LIGHT_SQ)
            if chess.square_file(s) == 0:
                d.text((x + sq * 0.06, y + sq * 0.04), str(chess.square_rank(s) + 1), font=f, fill=c)
            if chess.square_rank(s) == 0:
                d.text((x + sq * 0.94, y + sq * 0.97), "abcdefgh"[chess.square_file(s)], font=f, fill=c, anchor="rb")
    tl = blank(*im.size)
    td = ImageDraw.Draw(tl)
    for name, col in (tint or {}).items():
        x, y = centre(chess.parse_square(name))
        td.rectangle((x - sq / 2, y - sq / 2, x + sq / 2 - 1, y + sq / 2 - 1), fill=rgb(col, 150))
    im.alpha_composite(tl)
    for s, p in board.piece_map().items():
        code = ("w" if p.color else "b") + p.symbol().upper()
        pc = piece(code, int(sq * 0.96))
        x, y = centre(s)
        g = (glows or {}).get(chess.square_name(s))
        if g:
            gl = padded(pc, sq // 2)
            gg = glow(gl, g, sq * 0.13, 3.5)
            for _ in range(3):
                put(im, gg, x, y)
            put(im, glow(gl, "#FFFFFF", sq * 0.035, 3.0), x, y)
        put(im, pc, x, y)
    al = blank(*im.size)
    ad = ImageDraw.Draw(al)
    for a, b, col in arrows or []:
        (x1, y1), (x2, y2) = centre(chess.parse_square(a)), centre(chess.parse_square(b))
        ang = math.atan2(y2 - y1, x2 - x1)
        ux, uy, nx, ny = math.cos(ang), math.sin(ang), -math.sin(ang), math.cos(ang)
        w, hl, hw = sq * 0.11, sq * 0.42, sq * 0.27
        x1, y1 = x1 + ux * sq * 0.25, y1 + uy * sq * 0.25
        bx, by = x2 - ux * hl, y2 - uy * hl
        ad.polygon([(x1 + nx * w, y1 + ny * w), (bx + nx * w, by + ny * w), (bx + nx * hw, by + ny * hw), (x2, y2),
                    (bx - nx * hw, by - ny * hw), (bx - nx * w, by - ny * w), (x1 - nx * w, y1 - ny * w)],
                   fill=rgb(col, 215))
    im.alpha_composite(al)
    for name, (sym, col) in (badges or {}).items():
        x, y = centre(chess.parse_square(name))
        put(im, badge(sym, col, int(sq * 0.46)), x + sq * 0.42, y - sq * 0.42)
    for name, (ch, scale) in (emojis or {}).items():
        x, y = centre(chess.parse_square(name))
        e = emoji(ch, int(sq * scale), outline=max(2, sq // 30))
        put(im, e, x - sq * 0.1, y - sq * 0.42 - e.height * 0.36)
    return im


def board_from(moves: str = "", fen: str | None = None) -> chess.Board:
    b = chess.Board(fen) if fen else chess.Board()
    for m in moves.split():
        b.push_san(m)
    return b


def save(im: Image.Image, name: str, size: tuple[int, int]) -> None:
    im.convert("RGB").resize(size, Image.LANCZOS).save(OUT / name, optimize=True)
    print("wrote", OUT / name)


# ---------------------------------------------------------------- shared UI bits
def avatar(px: int, body: str, bg: str) -> Image.Image:
    """Generic blocky head-and-shoulders silhouette (not any platform's character)."""
    lay = blank(px, px)
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle((0, 0, px - 1, px - 1), radius=px * 0.22, fill=rgb(bg))
    hs = px * 0.36
    d.rounded_rectangle((px / 2 - hs / 2, px * 0.2, px / 2 + hs / 2, px * 0.2 + hs), radius=px * 0.05, fill=rgb(body))
    d.rounded_rectangle((px * 0.16, px * 0.62, px * 0.84, px * 1.1), radius=px * 0.08, fill=rgb(body))
    mask = Image.new("L", lay.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, px - 1, px - 1), radius=px * 0.22, fill=255)
    lay.putalpha(mask)
    return lay


def rank_chip(name: str, color: str, h: int) -> Image.Image:
    f = font(WORK, int(h * 0.5))
    w = int(f.getlength(name.upper()) + h * 1.35)
    lay = blank(w, h)
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=h / 2, fill=rgb(color, 55), outline=rgb(color), width=max(2, h // 16))
    r = h * 0.28
    cx, cy = h * 0.55, h / 2
    d.polygon([(cx + r * math.cos(math.pi / 3 * i + math.pi / 6), cy + r * math.sin(math.pi / 3 * i + math.pi / 6))
               for i in range(6)], fill=rgb(color))
    d.text((h * 1.0, h / 2), name.upper(), font=f, fill=rgb(CREAM), anchor="lm")
    return lay


def clock(s: str, w: int, h: int, active: bool, low: bool = False) -> Image.Image:
    lay = blank(w, h)
    d = ImageDraw.Draw(lay)
    bg, fg = (CREAM, INK) if active else (PANEL2, MUTED)
    if low:
        bg, fg = RED, "#FFFFFF"
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=h * 0.22, fill=rgb(bg))
    d.text((w - h * 0.32, h / 2), s, font=font(WORK, int(h * 0.58)), fill=rgb(fg), anchor="rm")
    if active:  # little hourglass tick
        cx, cy, r = h * 0.48, h / 2, h * 0.2
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=rgb(fg), width=max(2, h // 18))
        d.line((cx, cy, cx, cy - r * 0.7), fill=rgb(fg), width=max(2, h // 18))
        d.line((cx, cy, cx + r * 0.5, cy), fill=rgb(fg), width=max(2, h // 18))
    return lay


def player_card(w: int, h: int, name: str, rank: tuple[str, str], rating: str, time: str, active: bool,
                body: str, bg: str, low: bool = False) -> Image.Image:
    lay = blank(w, h)
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=h * 0.2, fill=rgb(PANEL),
                        outline=rgb(CREAM if active else PANEL2), width=max(2, h // 40))
    pad = h * 0.14
    av = avatar(int(h - 2 * pad), body, bg)
    put(lay, av, pad, pad, center=False)
    x = pad * 2 + av.width
    d.text((x, h * 0.36), name, font=font(WORK, int(h * 0.25)), fill=rgb(CREAM), anchor="lm")
    chip = rank_chip(rank[0], rank[1], int(h * 0.27))
    put(lay, chip, x, h * 0.55, center=False)
    d.text((x + chip.width + h * 0.1, h * 0.55 + chip.height / 2), rating, font=font(WORK, int(h * 0.19)),
           fill=rgb(MUTED), anchor="lm")
    ck = clock(time, int(h * 1.55), int(h * 0.5), active, low)
    put(lay, ck, w - pad - ck.width, (h - ck.height) / 2, center=False)
    return lay


def sparkle_button(px: int, on: bool = True) -> Image.Image:
    """Round 'effects' toggle: four-point sparkle, teal when on."""
    lay = blank(px, px)
    d = ImageDraw.Draw(lay)
    d.ellipse((0, 0, px - 1, px - 1), fill=rgb(PANEL2), outline=rgb(BRILLIANT if on else MUTED), width=max(2, px // 22))
    c = rgb(BRILLIANT if on else MUTED)
    for cx, cy, r in ((px * 0.47, px * 0.53, px * 0.28), (px * 0.7, px * 0.3, px * 0.12)):
        k = r * 0.22
        d.polygon([(cx, cy - r), (cx + k, cy - k), (cx + r, cy), (cx + k, cy + k), (cx, cy + r), (cx - k, cy + k),
                   (cx - r, cy), (cx - k, cy - k)], fill=c)
    return lay


def icon_button(px: int, kind: str) -> Image.Image:
    lay = blank(px, px)
    d = ImageDraw.Draw(lay)
    d.ellipse((0, 0, px - 1, px - 1), fill=rgb(PANEL2))
    c, lw = rgb(CREAM), max(2, px // 14)
    if kind == "gear":
        cx = cy = px / 2
        for i in range(8):
            a = i * math.pi / 4
            d.line((cx + math.cos(a) * px * 0.17, cy + math.sin(a) * px * 0.17,
                    cx + math.cos(a) * px * 0.29, cy + math.sin(a) * px * 0.29), fill=c, width=lw + 2)
        d.ellipse((cx - px * 0.2, cy - px * 0.2, cx + px * 0.2, cy + px * 0.2), outline=c, width=lw)
    elif kind == "back":
        d.line((px * 0.58, px * 0.3, px * 0.4, px * 0.5, px * 0.58, px * 0.7), fill=c, width=lw, joint="curve")
    return lay


def action_button(w: int, h: int, label: str, kind: str, color: str = PANEL2) -> Image.Image:
    lay = blank(w, h)
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=h * 0.28, fill=rgb(color))
    c, lw = rgb(CREAM), max(2, h // 20)
    ix, iy, s = w / 2, h * 0.4, h * 0.2
    if kind == "flag":
        d.line((ix - s * 0.8, iy - s, ix - s * 0.8, iy + s), fill=c, width=lw)
        d.polygon([(ix - s * 0.8, iy - s), (ix + s, iy - s * 0.5), (ix - s * 0.8, iy)], fill=c)
    elif kind == "half":
        d.text((ix, iy), "½", font=font(WORK, int(h * 0.36)), fill=c, anchor="mm")
    elif kind == "chat":
        d.rounded_rectangle((ix - s, iy - s * 0.8, ix + s, iy + s * 0.5), radius=s * 0.3, fill=c)
        d.polygon([(ix - s * 0.5, iy + s * 0.4), (ix - s * 0.6, iy + s), (ix, iy + s * 0.4)], fill=c)
    elif kind == "emote":
        put(lay, emoji("😂", int(h * 0.42)), ix, iy)
    d.text((w / 2, h * 0.78), label, font=font(WORK, int(h * 0.17)), fill=rgb(MUTED), anchor="mm")
    return lay


# ---------------------------------------------------------------- icons (512)
def icon_main() -> None:
    S = 1024
    im = radial(S, S, "#D11E24", "#1A0606", S / 2, S * 0.46, S * 0.78)
    rays = blank(S, S)
    d = ImageDraw.Draw(rays)
    for i in range(16):
        a0, a1 = i * math.pi / 8, i * math.pi / 8 + math.pi / 20
        d.polygon([(S / 2, S * 0.42), (S / 2 + math.cos(a0) * S, S * 0.42 + math.sin(a0) * S),
                   (S / 2 + math.cos(a1) * S, S * 0.42 + math.sin(a1) * S)], fill=(255, 220, 180, 18))
    im.alpha_composite(rays.filter(ImageFilter.GaussianBlur(4)))
    lg = logo(560)
    put(im, with_fx(lg, "#FFB36B", 26, drop=10, drop_r=14, glow_strength=0.9), S / 2, S * 0.4)
    t1 = text("iHATE", 230, fill=("#FFFFFF", CREAM), stroke=16, drop=14, angle=-5)
    t2 = text("CHESS", 150, fill=(GOLD, "#F39A1E"), stroke=14, drop=12, angle=-5, track=6)
    put(im, t1, S / 2, S * 0.68)
    put(im, t2, S / 2 + 6, S * 0.82)
    put(im, emoji("💀", 150, outline=8).rotate(14, Image.BICUBIC, expand=True), S * 0.79, S * 0.27)
    vignette(im, 150)
    save(im, "icon_512.png", (512, 512))


def icon_alt() -> None:
    S = 1024
    im = radial(S, S, "#1E5F5C", "#060B0C", S / 2, S * 0.5, S * 0.8)
    # a tilted 3x3 board patch behind the hero piece
    patch = blank(3 * 300, 3 * 300)
    d = ImageDraw.Draw(patch)
    for i in range(3):
        for j in range(3):
            d.rectangle((i * 300, j * 300, i * 300 + 299, j * 300 + 299), fill=rgb(LIGHT_SQ if (i + j) % 2 else DARK_SQ, 70))
    put(im, patch.rotate(18, Image.BICUBIC, expand=True), S / 2, S / 2)
    kn = piece("wN", 640)
    put(im, glow(padded(kn, 120), BRILLIANT, 34, 3.0), S * 0.5, S * 0.52)
    put(im, glow(padded(kn, 120), "#FFFFFF", 9, 3.0), S * 0.5, S * 0.52)
    put(im, kn, S * 0.5, S * 0.52)
    put(im, badge("!!", BRILLIANT, 250), S * 0.73, S * 0.27)
    put(im, emoji("🥶", 210, outline=9).rotate(-12, Image.BICUBIC, expand=True), S * 0.27, S * 0.3)
    put(im, text("iHATECHESS", 120, fill=("#FFFFFF", CREAM), stroke=12, drop=10, angle=-4, track=2), S / 2, S * 0.83)
    vignette(im, 170)
    save(im, "icon_512_alt.png", (512, 512))


# ---------------------------------------------------------------- thumbnails (1920x1080)
W, H = 3840, 2160


def thumb_bg(inner: str, outer: str, cx: float, cy: float) -> Image.Image:
    im = radial(W, H, inner, outer, cx, cy, W * 0.62)
    # faint diagonal checker texture
    tex = blank(int(W * 1.4), int(H * 1.6))
    d = ImageDraw.Draw(tex)
    s = 240
    for i in range(tex.width // s + 1):
        for j in range(tex.height // s + 1):
            if (i + j) % 2:
                d.rectangle((i * s, j * s, i * s + s, j * s + s), fill=(255, 255, 255, 10))
    put(im, tex.rotate(12, Image.BICUBIC), W / 2, H / 2)
    return im


def place_board(im: Image.Image, b: Image.Image, cx: float, cy: float, angle: float) -> None:
    put(im, b.rotate(angle, Image.BICUBIC, expand=True), cx, cy)


def thumb_brilliant() -> None:
    im = thumb_bg("#147C78", "#050B0C", W * 0.66, H * 0.5)
    b = board_from("e4 e5 Nf3 d6 Bc4 Bg4 Nc3 g6 Nxe5")
    bi = board_image(b, 200, tint={"f3": BRILLIANT, "e5": BRILLIANT}, glows={"e5": BRILLIANT},
                     badges={"e5": ("!!", BRILLIANT)}, arrows=[("g4", "d1", "#E8A33B")], emojis={"e8": ("🥶", 1.2)})
    place_board(im, bi, W * 0.71, H * 0.53, -6)
    put(im, text("BRILLIANT", 430, fill=("#FFFFFF", "#BFF7F3"), stroke=26, glow_color=BRILLIANT, glow_r=50,
                 drop=24, angle=6), W * 0.25, H * 0.3)
    put(im, text("MOVE!!", 470, fill=("#6CF2EA", BRILLIANT), stroke=28, glow_color=BRILLIANT, glow_r=50,
                 drop=24, angle=6), W * 0.25, H * 0.58)
    put(im, badge("!!", BRILLIANT, 300), W * 0.38, H * 0.84)
    put(im, emoji("🥶", 400, outline=14).rotate(-10, Image.BICUBIC, expand=True), W * 0.14, H * 0.84)
    vignette(im, 160)
    save(im, "thumb_1.png", (1920, 1080))


def thumb_blunder() -> None:
    im = thumb_bg("#7A0F12", "#0B0303", W * 0.68, H * 0.5)
    b = board_from("e4 e5 Qh5 Nc6 Qxe5+")
    bi = board_image(b, 200, tint={"h5": BLUNDER, "e5": BLUNDER}, glows={"e5": "#FF2A2A"},
                     badges={"e5": ("??", BLUNDER)}, arrows=[("c6", "e5", "#FF4D4D")], emojis={"e5": ("😭", 1.35)})
    place_board(im, bi, W * 0.71, H * 0.53, 5)
    put(im, text("BLUNDER", 520, fill=("#FFFFFF", "#FFD1CF"), stroke=30, glow_color=BLUNDER, glow_r=60,
                 drop=28, angle=-5), W * 0.245, H * 0.38)
    put(im, emoji("💀", 380, outline=14).rotate(8, Image.BICUBIC, expand=True), W * 0.19, H * 0.72)
    put(im, badge("??", BLUNDER, 280), W * 0.36, H * 0.7)
    put(im, text("SHE WAS FREE", 150, fill=(CREAM, "#E9C98E"), stroke=14, drop=12, angle=-5, track=8), W * 0.25, H * 0.92)
    vignette(im, 170)
    save(im, "thumb_2.png", (1920, 1080))


def thumb_fork() -> None:
    im = thumb_bg("#2E4E73", "#05070C", W * 0.66, H * 0.5)
    b = chess.Board("2q2rk1/pp2Nppp/2r5/8/8/4B3/PPP2PPP/3R2K1 b - - 0 20")
    assert b.is_valid() and b.is_check()  # Ne7+ really forks K, Q and R
    bi = board_image(b, 200, tint={"e7": GOLD, "c8": "#E8604C", "c6": "#E8604C", "g8": "#E8604C"}, glows={"e7": GOLD},
                     arrows=[("e7", "c8", GOLD), ("e7", "c6", GOLD), ("e7", "g8", GOLD)],
                     badges={"e7": ("!", GREAT)},
                     emojis={"c8": ("😰", 0.95), "c6": ("😰", 0.95), "g8": ("😰", 0.95)})
    place_board(im, bi, W * 0.71, H * 0.53, -5)
    put(im, text("TRIPLE", 560, fill=("#FFFFFF", "#D6E6F5"), stroke=32, glow_color=GREAT, glow_r=60, drop=26,
                 angle=5), W * 0.22, H * 0.3)
    put(im, text("FORK!", 640, fill=("#FFE36B", "#F39A1E"), stroke=34, glow_color="#F39A1E", glow_r=60, drop=26,
                 angle=5, track=16), W * 0.22, H * 0.64)
    put(im, emoji("😰", 300, outline=12).rotate(-12, Image.BICUBIC, expand=True), W * 0.4, H * 0.87)
    vignette(im, 160)
    save(im, "thumb_3.png", (1920, 1080))


def versus_card(w: int, h: int, name: str, rank: tuple[str, str], rating: str, delta: str, time: str,
                body: str, bg: str, accent: str, low: bool, tilt: float) -> Image.Image:
    lay = blank(w, h)
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=70, fill=rgb(PANEL), outline=rgb(accent), width=14)
    top = vgrad(w - 28, int(h * 0.55), mix(accent, PANEL, 0.35), PANEL)
    m = Image.new("L", top.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, top.width - 1, top.height + 80), radius=58, fill=255)
    lay.paste(top, (14, 14), m)
    av = avatar(int(w * 0.5), body, bg)
    put(lay, with_fx(av, drop=20, drop_r=24), w / 2, h * 0.31)
    d.text((w / 2, h * 0.6), name, font=font(WORK, 92), fill=rgb(CREAM), anchor="mm")
    chip = rank_chip(rank[0], rank[1], 96)
    put(lay, chip, w / 2, h * 0.69)
    d.text((w / 2 - 20, h * 0.79), rating, font=font(ANTON, 120), fill=rgb(CREAM), anchor="rm")
    d.text((w / 2 + 20, h * 0.79), delta, font=font(ANTON, 120), fill=rgb(BEST if delta.startswith("+") else BLUNDER),
           anchor="lm")
    ck = clock(time, int(w * 0.62), 150, not low, low)
    put(lay, ck, w / 2, h * 0.9)
    return with_fx(lay, glow_color=accent, glow_r=50, drop=30, drop_r=30, glow_strength=0.8).rotate(tilt, Image.BICUBIC,
                                                                                                     expand=True)


def thumb_cooked() -> None:
    im = radial(W, H, "#8E1A12", "#0A0403", W / 2, H * 0.55, W * 0.6)
    flames = blank(W, H)
    d = ImageDraw.Draw(flames)
    for i in range(46):  # flame tongues along the bottom
        x = i * W / 45
        hgt = H * (0.25 + 0.2 * abs(math.sin(i * 1.7)) + 0.12 * abs(math.sin(i * 0.53)))
        d.polygon([(x - 140, H), (x + 140, H), (x + 30 * math.sin(i), H - hgt)], fill=(255, 120, 30, 110))
    im.alpha_composite(flames.filter(ImageFilter.GaussianBlur(40)))
    tag = text("RANKED", 130, fill=("#FFFFFF", "#FFD1CF"), name=WORK, track=14)
    tg = blank(tag.width + 120, tag.height + 50)
    ImageDraw.Draw(tg).rounded_rectangle((0, 0, tg.width - 1, tg.height - 1), radius=tg.height / 2, fill=rgb(RED))
    put(tg, tag, tg.width / 2, tg.height / 2)
    put(im, with_fx(tg, RED, 30), W / 2, H * 0.09)
    put(im, versus_card(940, 1300, "pawnstorm_99", ("Silver", "#B8C0C8"), "1042", "-24", "0:00", "#6E7C8C", "#2B3440",
                        RED, True, 4), W * 0.17, H * 0.57)
    put(im, versus_card(940, 1300, "KnightmareXD", ("Diamond", "#8FB8FF"), "1931", "+24", "3:12", "#E0B04A", "#3A2C18",
                        "#8FB8FF", False, -4), W * 0.83, H * 0.57)
    put(im, text("VS", 360, fill=(GOLD, "#F39A1E"), stroke=24, glow_color="#FF7A1E", glow_r=50, drop=20), W / 2, H * 0.32)
    put(im, text("YOU GOT", 400, fill=("#FFFFFF", "#FFE0C2"), stroke=30, glow_color="#FF5A1E", glow_r=60, drop=26,
                 angle=-3), W / 2, H * 0.56)
    put(im, text("COOKED", 560, fill=("#FFD25A", "#FF6A1E"), stroke=34, glow_color="#FF3A1E", glow_r=70, drop=30,
                 angle=-3), W / 2, H * 0.8)
    put(im, emoji("🔥", 300, outline=12).rotate(10, Image.BICUBIC, expand=True), W * 0.6, H * 0.27)
    put(im, emoji("💀", 270, outline=12).rotate(-12, Image.BICUBIC, expand=True), W * 0.4, H * 0.28)
    vignette(im, 150)
    save(im, "thumb_4.png", (1920, 1080))


# ---------------------------------------------------------------- match mockups
MOCK_LINE = "e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5 Nxd5 Nxf7"
MOCK_GRADES = {9: ("?!", INACC), 10: ("!!", BRILLIANT)}  # ply index -> grade; others: best


def mock_board(sq: int) -> Image.Image:
    b = board_from(MOCK_LINE)
    return board_image(b, sq, tint={"g5": "#E7C64A", "f7": BRILLIANT}, glows={"f7": BRILLIANT},
                       arrows=[("f7", "d8", BRILLIANT), ("f7", "h8", BRILLIANT)], badges={"f7": ("!!", BRILLIANT)},
                       emojis={"d8": ("😰", 0.7), "h8": ("😰", 0.7)}, coords=True, frame=int(sq * 0.12),
                       margin=int(sq * 0.6))


def grade(ply: int) -> tuple[str, str]:
    return MOCK_GRADES.get(ply, ("*", BEST))


def fork_banner(w: int, h: int) -> Image.Image:
    lay = blank(w, h)
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=h * 0.5, fill=rgb("#0E3D3B", 235), outline=rgb(BRILLIANT),
                        width=max(3, h // 25))
    t = text("BRILLIANT FORK!!", int(h * 0.56), fill=("#FFFFFF", "#BFF7F3"), stroke=max(2, h // 22), track=3)
    bd = badge("!!", BRILLIANT, int(h * 0.74))
    put(lay, bd, h * 0.55, h / 2)
    put(lay, t, w / 2 + h * 0.25, h / 2)
    return with_fx(lay, BRILLIANT, h * 0.25, drop=h * 0.08, drop_r=h * 0.1)


def move_chip(n: str, san: str, g: tuple[str, str], h: int, last: bool = False) -> Image.Image:
    f = font(WORK, int(h * 0.42))
    label = f"{n} {san}" if n else san
    w = int(f.getlength(label) + h * 1.35)
    lay = blank(w, h)
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=h * 0.3, fill=rgb(mix(g[1], PANEL2, 0.55) if last else PANEL2))
    put(lay, badge(g[0], g[1], int(h * 0.55), ring=False), h * 0.42, h / 2)
    d.text((h * 0.8, h / 2), label, font=f, fill=rgb(CREAM), anchor="lm")
    return lay


def mockup_portrait() -> None:
    w, h = 2160, 3840
    im = vgrad(w, h, "#1A1512", BG)
    d = ImageDraw.Draw(im)
    # top bar
    put(im, icon_button(150, "back"), 140, 210)
    d.text((w / 2, 180), "CASUAL", font=font(ANTON, 110), fill=rgb(CREAM), anchor="mm")
    d.text((w / 2, 270), "10 min  ·  Round 3", font=font(WORK, 56), fill=rgb(MUTED), anchor="mm")
    put(im, sparkle_button(150), w - 320, 210)
    put(im, icon_button(150, "gear"), w - 140, 210)
    pad = 60
    put(im, player_card(w - 2 * pad, 290, "KnightmareXD", ("Diamond", "#8FB8FF"), "1931", "4:51", True,
                        "#E0B04A", "#3A2C18"), pad, 370, center=False)
    sq = 240
    bi = mock_board(sq)
    by = 820 + 4 * sq  # board centre y
    put(im, bi, w / 2, by)
    put(im, fork_banner(1560, 210), w / 2, by + 1.5 * sq)  # over the empty third rank
    put(im, player_card(w - 2 * pad, 290, "pawnstorm_99  (you)", ("Silver", "#B8C0C8"), "1042", "5:07", False,
                        "#6E7C8C", "#2B3440"), pad, by + 4 * sq + 70, center=False)
    # move strip
    y = by + 4 * sq + 440
    d.text((pad, y), "MOVES", font=font(WORK, 52), fill=rgb(MUTED), anchor="ls")
    sans = MOCK_LINE.split()
    x, row = pad, y + 40
    for i, san in enumerate(sans):
        chip = move_chip(f"{i // 2 + 1}." if i % 2 == 0 else "", san, grade(i), 120, last=i == len(sans) - 1)
        if x + chip.width > w - pad:
            x, row = pad, row + 150
        put(im, chip, x, row, center=False)
        x += chip.width + 22
    # bottom actions
    labels = (("Resign", "flag"), ("Draw", "half"), ("React", "chat"), ("Emote", "emote"))
    bw = (w - 2 * pad - 3 * 40) / 4
    for i, (lab, kind) in enumerate(labels):
        put(im, action_button(int(bw), 220, lab, kind), pad + i * (bw + 40), h - 290, center=False)
    save(im, "mockup_match.png", (1080, 1920))


def mockup_wide() -> None:
    im = vgrad(W, H, "#1A1512", BG)
    d = ImageDraw.Draw(im)
    sq = 232
    bi = mock_board(sq)
    bx, by = 140 + 4 * sq + 80, H / 2 + 40
    put(im, bi, bx, by)
    put(im, fork_banner(1500, 200), bx, by + 1.5 * sq)  # over the empty third rank
    put(im, icon_button(130, "back"), 110, 130)
    # right panel
    px0, pw = 2240, W - 2240 - 100
    d.text((px0, 150), "CASUAL", font=font(ANTON, 120), fill=rgb(CREAM), anchor="lm")
    d.text((px0 + 470, 160), "10 min · Round 3", font=font(WORK, 56), fill=rgb(MUTED), anchor="lm")
    put(im, sparkle_button(130), W - 260, 150)
    put(im, icon_button(130, "gear"), W - 110 - 10, 150)
    put(im, player_card(pw, 280, "KnightmareXD", ("Diamond", "#8FB8FF"), "1931", "4:51", True, "#E0B04A", "#3A2C18"),
        px0, 270, center=False)
    ml_top, ml_h = 600, 900
    d.rounded_rectangle((px0, ml_top, px0 + pw, ml_top + ml_h), radius=50, fill=rgb(PANEL))
    d.text((px0 + 60, ml_top + 90), "MOVES", font=font(WORK, 52), fill=rgb(MUTED), anchor="ls")
    d.text((px0 + pw - 60, ml_top + 90), "Two Knights: Fried Liver", font=font(WORK, 46), fill=rgb(MUTED), anchor="rs")
    sans = MOCK_LINE.split()
    rh = 120
    for r in range((len(sans) + 1) // 2):
        y = ml_top + 140 + r * rh
        if r % 2:
            d.rounded_rectangle((px0 + 20, y, px0 + pw - 20, y + rh - 10), radius=24, fill=rgb(PANEL2))
        d.text((px0 + 70, y + rh / 2 - 5), f"{r + 1}.", font=font(WORK, 58), fill=rgb(MUTED), anchor="lm")
        for c in range(2):
            i = r * 2 + c
            if i >= len(sans):
                break
            x = px0 + 230 + c * 620
            g = grade(i)
            if i == len(sans) - 1:
                d.rounded_rectangle((x - 20, y + 8, x + 520, y + rh - 18), radius=24, fill=rgb(mix(g[1], PANEL2, 0.5)))
            put(im, badge(g[0], g[1], 80, ring=False), x + 45, y + rh / 2 - 5)
            d.text((x + 110, y + rh / 2 - 5), sans[i], font=font(WORK, 64), fill=rgb(CREAM), anchor="lm")
    put(im, player_card(pw, 280, "pawnstorm_99  (you)", ("Silver", "#B8C0C8"), "1042", "5:07", False, "#6E7C8C",
                        "#2B3440"), px0, ml_top + ml_h + 50, center=False)
    labels = (("Resign", "flag"), ("Draw", "half"), ("React", "chat"), ("Emote", "emote"))
    bw = (pw - 3 * 36) / 4
    for i, (lab, kind) in enumerate(labels):
        put(im, action_button(int(bw), 200, lab, kind), px0 + i * (bw + 36), H - 270, center=False)
    save(im, "mockup_match_wide.png", (1920, 1080))


# ---------------------------------------------------------------- lobby concepts (isometric)
class Iso:
    """Isometric projector: world (x right-down, y left-down, z up) -> screen pixels."""

    def __init__(self, ox: float, oy: float, u: float) -> None:
        self.ox, self.oy, self.u = ox, oy, u
        self.c, self.s = math.cos(math.pi / 6), math.sin(math.pi / 6)

    def __call__(self, x: float, y: float, z: float = 0) -> tuple[float, float]:
        return self.ox + (x - y) * self.c * self.u, self.oy + (x + y) * self.s * self.u - z * self.u


def shade(c: str, k: float) -> tuple[int, int, int, int]:
    return rgb(mix(c, "#000000", k) if k > 0 else mix(c, "#FFFFFF", -k))


def box(im: Image.Image, P: Iso, x: float, y: float, z: float, w: float, d: float, h: float, color: str,
        top: str | None = None, outline: bool = True) -> None:
    dr = ImageDraw.Draw(im)
    t = [P(x, y, z + h), P(x + w, y, z + h), P(x + w, y + d, z + h), P(x, y + d, z + h)]
    r = [P(x + w, y, z), P(x + w, y + d, z), P(x + w, y + d, z + h), P(x + w, y, z + h)]
    l_ = [P(x, y + d, z), P(x + w, y + d, z), P(x + w, y + d, z + h), P(x, y + d, z + h)]
    ol = shade(color, 0.6) if outline else None
    dr.polygon(r, fill=shade(color, 0.32), outline=ol)
    dr.polygon(l_, fill=shade(color, 0.15), outline=ol)
    dr.polygon(t, fill=rgb(top) if top else shade(color, -0.08), outline=ol)


def warp(dst: Image.Image, src: Image.Image, o: tuple[float, float], va: tuple[float, float],
         vb: tuple[float, float]) -> None:
    """Paste src so its pixel (a, b) lands at o + a*va + b*vb (an affine map onto an iso plane)."""
    det = va[0] * vb[1] - va[1] * vb[0]
    ia, ib = (vb[1] / det, -vb[0] / det), (-va[1] / det, va[0] / det)
    coeffs = (ia[0], ia[1], -(ia[0] * o[0] + ia[1] * o[1]), ib[0], ib[1], -(ib[0] * o[0] + ib[1] * o[1]))
    dst.alpha_composite(src.transform(dst.size, Image.AFFINE, coeffs, Image.BICUBIC))


def on_plane(dst: Image.Image, src: Image.Image, o: tuple[float, float], a: tuple[float, float],
             b: tuple[float, float]) -> None:
    """Map src's top-left/top-right/bottom-left corners onto screen points o, a, b."""
    warp(dst, src, o, ((a[0] - o[0]) / src.width, (a[1] - o[1]) / src.width),
         ((b[0] - o[0]) / src.height, (b[1] - o[1]) / src.height))


def on_top(dst: Image.Image, P: Iso, src: Image.Image, x: float, y: float, z: float, w: float, d: float) -> None:
    on_plane(dst, src, P(x, y, z), P(x + w, y, z), P(x, y + d, z))


def on_wall_y(dst: Image.Image, P: Iso, src: Image.Image, x: float, z: float, w: float) -> None:
    """Onto the back-right wall (y = 0), top-left at (x, z), w long; height keeps the aspect."""
    h = w * src.height / src.width
    on_plane(dst, src, P(x, 0, z), P(x + w, 0, z), P(x, 0, z - h))


def on_wall_x(dst: Image.Image, P: Iso, src: Image.Image, y: float, z: float, w: float) -> None:
    """Onto the back-left wall (x = 0). Reading left to right runs toward -y, so it spans y .. y - w."""
    h = w * src.height / src.width
    on_plane(dst, src, P(0, y, z), P(0, y - w, z), P(0, y, z - h))


def mini_board(px: int, b: chess.Board | None = None) -> Image.Image:
    sq = px // 8
    lay = blank(sq * 8, sq * 8)
    d = ImageDraw.Draw(lay)
    for i in range(8):
        for j in range(8):
            d.rectangle((i * sq, j * sq, i * sq + sq - 1, j * sq + sq - 1), fill=rgb(LIGHT_SQ if (i + j) % 2 == 0 else DARK_SQ))
    if b is not None:
        for s, p in b.piece_map().items():
            put(lay, piece(("w" if p.color else "b") + p.symbol().upper(), sq),
                chess.square_file(s) * sq + sq / 2, (7 - chess.square_rank(s)) * sq + sq / 2)
    return lay


def eyes(im: Image.Image, P: Iso, x: float, y: float, z: float, facing: str) -> None:
    d = ImageDraw.Draw(im)
    for off in (-0.1, 0.06):
        if facing == "+x":  # face on the plane x = x + 0.2
            q = [P(x + 0.201, y + off, z + 0.3), P(x + 0.201, y + off + 0.05, z + 0.3),
                 P(x + 0.201, y + off + 0.05, z + 0.2), P(x + 0.201, y + off, z + 0.2)]
        else:  # "+y": face on the plane y = y + 0.2
            q = [P(x + off, y + 0.201, z + 0.3), P(x + off + 0.05, y + 0.201, z + 0.3),
                 P(x + off + 0.05, y + 0.201, z + 0.2), P(x + off, y + 0.201, z + 0.2)]
        d.polygon(q, fill=rgb("#1A1210"))


def figure(im: Image.Image, P: Iso, x: float, y: float, color: str, facing: str = "+x", seated: bool = True,
           z: float = 0.0) -> None:
    """Generic blocky avatar centred on (x, y): stool or legs, torso, two arms, head, hair block.
    facing '+x' / '-x' (seated players reach toward the board that way) or '+y'. Faces only on visible sides."""
    skin, dark = mix(color, "#F1D2B0", 0.78), mix(color, "#000000", 0.55)
    if seated:
        box(im, P, x - 0.28, y - 0.28, z, 0.56, 0.56, 0.5, "#3B2A20")
        hip = z + 0.5
    else:
        box(im, P, x - 0.12, y - 0.24, z, 0.24, 0.2, 0.7, dark)
        box(im, P, x - 0.12, y + 0.04, z, 0.24, 0.2, 0.7, dark)
        hip = z + 0.7

    def arm(ay: float) -> None:
        if seated:
            box(im, P, x if facing == "+x" else x - 0.58, ay, hip + 0.4, 0.58, 0.16, 0.16, color)
        else:
            box(im, P, x - 0.08, ay, hip + 0.02, 0.16, 0.16, 0.62, color)

    arm(y - 0.46)
    box(im, P, x - 0.2, y - 0.3, hip, 0.4, 0.6, 0.72, color)
    arm(y + 0.3)
    box(im, P, x - 0.2, y - 0.2, hip + 0.72, 0.4, 0.4, 0.4, skin)
    box(im, P, x - 0.22, y - 0.22, hip + 1.1, 0.44, 0.44, 0.1, dark)
    if facing in ("+x", "+y"):
        eyes(im, P, x, y, hip + 0.72, facing)


def chess_table(im: Image.Image, P: Iso, x: float, y: float, colors: tuple[str, str], pos: chess.Board) -> None:
    """Table top spans x..x+1.5, y..y+1.5; players sit at the -x (back) and +x (front) ends."""
    figure(im, P, x - 0.55, y + 0.75, colors[0], "+x")
    box(im, P, x + 0.35, y + 0.35, 0, 0.8, 0.8, 0.85, "#2B1A12")
    box(im, P, x, y, 0.85, 1.5, 1.5, 0.14, "#5C3A20")
    on_top(im, P, mini_board(480, pos), x + 0.1, y + 0.1, 0.99, 1.3, 1.3)
    figure(im, P, x + 2.05, y + 0.75, colors[1], "-x")


def neon_text(s: str, size: int, color: str, track: int = 10) -> Image.Image:
    t = padded(text(s, size, fill=("#FFFFFF", mix(color, "#FFFFFF", 0.4)), track=track), size // 2)
    out = blank(*t.size)
    out.alpha_composite(glow(t, color, size * 0.22, 2.5))
    out.alpha_composite(glow(t, color, size * 0.06, 3.0))
    out.alpha_composite(t)
    return out


def leaderboard_panel(w: int = 1200, h: int = 860) -> Image.Image:
    lay = blank(w, h, "#1A0F0C")
    d = ImageDraw.Draw(lay)
    d.rectangle((0, 0, w - 1, h - 1), outline=rgb(GOLD), width=14)
    d.text((w / 2, 110), "TOP RATED", font=font(ANTON, 110), fill=rgb(GOLD), anchor="mm")
    rows = (("1", "KnightmareXD", "2318"), ("2", "en_passant_enjoyer", "2244"), ("3", "QueenGambitch", "2190"),
            ("4", "pawnstorm_99", "2102"), ("5", "BlunderBus", "2055"))
    for i, (n, nm, r) in enumerate(rows):
        y = 230 + i * 120
        if i % 2 == 0:
            d.rectangle((30, y - 50, w - 30, y + 50), fill=rgb("#2A1B15"))
        d.text((80, y), n, font=font(ANTON, 80), fill=rgb([GOLD, "#B8C0C8", "#B4733C", CREAM, CREAM][i]), anchor="lm")
        d.text((180, y), nm, font=font(WORK, 66), fill=rgb(CREAM), anchor="lm")
        d.text((w - 70, y), r, font=font(ANTON, 76), fill=rgb(CREAM), anchor="rm")
    return with_fx(lay, GOLD, 30, glow_strength=0.8)


def puzzle_station(im: Image.Image, P: Iso, x: float, y: float, sign_px: int, sign_z: float = 2.4) -> None:
    box(im, P, x, y, 0, 1.6, 1.6, 0.25, "#3A2C18")
    box(im, P, x + 0.5, y + 0.5, 0.25, 0.6, 0.6, 1.0, "#2B1A12")
    box(im, P, x + 0.15, y + 0.15, 1.25, 1.3, 1.3, 0.12, GOLD)
    pz = board_from("e4 e5 Bc4 Nc6 Qh5 Nf6")  # mate in one: Qxf7#
    on_top(im, P, mini_board(480, pz), x + 0.25, y + 0.25, 1.37, 1.1, 1.1)
    sign = blank(900, 260)
    dd = ImageDraw.Draw(sign)
    dd.rounded_rectangle((0, 0, 899, 259), radius=60, fill=rgb(GOLD))
    dd.text((450, 132), "DAILY PUZZLE", font=font(ANTON, 150), fill=rgb(INK), anchor="mm")
    sign = sign.resize((sign_px, sign_px * 260 // 900), Image.LANCZOS)
    sx, sy = P(x + 0.8, y + 0.8, sign_z)
    put(im, with_fx(sign, GOLD, sign_px * 0.04, drop=sign_px * 0.02, drop_r=sign_px * 0.02), sx, sy)
    put(im, emoji("🧩", sign_px * 28 // 100, outline=6), sx + sign_px * 0.55, sy - sign_px * 0.12)


def post(im: Image.Image, P: Iso, x: float, y: float, color: str) -> None:
    box(im, P, x, y, 0.4, 0.26, 0.26, 1.7, "#1C0C0C", top=color)
    lamp = blank(*im.size)
    cx, cy = P(x + 0.13, y + 0.13, 2.1)
    ImageDraw.Draw(lamp).ellipse((cx - 30, cy - 30, cx + 30, cy + 30), fill=rgb(color))
    im.alpha_composite(glow(lamp, color, 40, 2.0))


def arena(im: Image.Image, P: Iso, x: float, y: float, n: float, inside, ring: str = RED,
          label: str = "RANKED") -> None:
    """Raised ranked platform: glow under the edge, lit inner line, a neon floor decal along the front-left strip,
    corner posts; inside() draws its contents (a table centred on the platform)."""
    g = blank(*im.size)
    ImageDraw.Draw(g).polygon([P(x - 0.3, y - 0.3), P(x + n + 0.3, y - 0.3), P(x + n + 0.3, y + n + 0.3),
                               P(x - 0.3, y + n + 0.3)], fill=rgb(ring))
    im.alpha_composite(glow(g, ring, 70, 1.3))
    box(im, P, x, y, 0, n, n, 0.4, "#2A0E0E", top="#3A1414")
    ln = blank(*im.size)
    inner = [P(x + 0.3, y + 0.3, 0.4), P(x + n - 0.3, y + 0.3, 0.4), P(x + n - 0.3, y + n - 0.3, 0.4),
             P(x + 0.3, y + n - 0.3, 0.4)]
    ImageDraw.Draw(ln).line(inner + [inner[0]], fill=rgb("#FF5050"), width=12)
    im.alpha_composite(glow(ln, "#FF2020", 18, 2.0))
    im.alpha_composite(ln)
    decal = text(label, 200, fill=("#FFFFFF", "#FFC9C9"), glow_color=ring, glow_r=12, track=14)
    dw = n - 1.4
    dh = dw * decal.height / decal.width
    on_top(im, P, decal, x + 0.3, y + n - 0.25 - dh, 0.41, dw, dh)
    for px, py in ((x + 0.05, y + 0.05), (x + n - 0.31, y + 0.05), (x + 0.05, y + n - 0.31)):
        post(im, P, px, py, ring)
    inside()
    post(im, P, x + n - 0.31, y + n - 0.31, ring)


def room(im: Image.Image, P: Iso, nx: float, ny: float, wall_h: float, floor_a: str, floor_b: str, wall: str,
         trim: str = "#FFB36B") -> None:
    d = ImageDraw.Draw(im)
    d.polygon([P(0, 0, 0), P(0, 0, wall_h), P(nx, 0, wall_h), P(nx, 0, 0)], fill=shade(wall, 0.2))
    d.polygon([P(0, 0, 0), P(0, 0, wall_h), P(0, ny, wall_h), P(0, ny, 0)], fill=shade(wall, 0.38))
    for i in range(int(nx)):
        for j in range(int(ny)):
            d.polygon([P(i, j), P(i + 1, j), P(i + 1, j + 1), P(i, j + 1)], fill=rgb(floor_a if (i + j) % 2 else floor_b))
    ln = blank(*im.size)
    ImageDraw.Draw(ln).line([P(0, ny, 0.05), P(0, 0, 0.05), P(nx, 0, 0.05)], fill=rgb(trim), width=8)
    im.alpha_composite(glow(ln, trim, 20, 1.5))
    im.alpha_composite(ln)


def draw_sorted(items: list[tuple[float, object]]) -> None:
    """Painter's algorithm: items are (x + y of the object's centre, draw callback), back to front."""
    for _, f in sorted(items, key=lambda t: t[0]):
        f()


def concept_tag(im: Image.Image) -> None:
    t = text("CONCEPT ART · NOT IN-GAME FOOTAGE", 54, fill=(MUTED, MUTED), name=WORK, track=4)
    put(im, t, W - 60 - t.width, H - 60 - t.height, center=False)


def lobby_1() -> None:
    im = radial(W, H, "#2A1A14", "#0A0706", W / 2, H * 0.45, W * 0.5)
    P = Iso(1790, 620, 150)
    room(im, P, 13, 11, 3.4, "#2E221B", "#261C16", "#3A2A22")
    on_wall_y(im, P, neon_text("iHATECHESS", 300, RED), 1.2, 3.4, 8.4)
    on_wall_y(im, P, with_fx(logo(400), "#FFB36B", 18), 10.0, 3.2, 2.3)
    on_wall_x(im, P, leaderboard_panel(), 5.8, 3.2, 4.0)
    games = [board_from("e4 e5 Nf3 Nc6 Bb5 a6"), board_from("d4 d5 c4 e6 Nc3 Nf6"),
             board_from("e4 c5 Nf3 d6 d4 cxd4"), board_from("e4 e6 d4 d5 Nc3 Bb4")]
    pal = [("#C0392B", "#2E86C1"), ("#27AE60", "#F39C12"), ("#8E44AD", "#16A085"), ("#D35400", "#7F8C8D")]
    tables = [(1.8, 1.2), (1.8, 4.4), (5.0, 1.2), (5.0, 4.4)]
    items: list[tuple[float, object]] = [
        (x + y + 1.5, (lambda x=x, y=y, k=k: chess_table(im, P, x, y, pal[k], games[k])))
        for k, (x, y) in enumerate(tables)]
    items.append((1.6 + 8.3 + 1.6, lambda: puzzle_station(im, P, 1.6, 8.3, 560)))
    ax, ay, n = 8.2, 3.8, 4.0
    items.append((ax + ay + n, lambda: arena(im, P, ax, ay, n, lambda: chess_table(
        im, P, ax + n / 2 - 0.75, ay + n / 2 - 0.75, ("#E74C3C", "#ECF0F1"), board_from("e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5")))))
    for x, y, c, f in ((5.4, 8.4, "#3498DB", "+y"), (6.5, 9.4, "#E67E22", "+x"), (11.4, 1.5, "#1ABC9C", "+y")):
        items.append((x + y, lambda x=x, y=y, c=c, f=f: figure(im, P, x, y, c, f, seated=False)))
    draw_sorted(items)
    concept_tag(im)
    put(im, text("LOBBY CONCEPT", 120, fill=("#FFFFFF", CREAM), stroke=10, drop=8, track=4), 110, H - 300, center=False)
    vignette(im, 120)
    save(im, "lobby_concept_1.png", (1920, 1080))


def lobby_2() -> None:
    """Closer camera on the ranked arena: spectator stands on the left, neon sign on the right wall."""
    im = radial(W, H, "#2A0C10", "#060304", W * 0.55, H * 0.5, W * 0.5)
    P = Iso(1838, 500, 190)
    room(im, P, 11, 10, 3.6, "#21161A", "#1A1114", "#2A1A1E", trim="#FF5A6A")
    on_wall_y(im, P, neon_text("iHATECHESS", 300, BRILLIANT), 2.3, 3.0, 7.2)
    on_wall_x(im, P, with_fx(logo(400), BRILLIANT, 18), 9.6, 3.4, 1.4)
    crowd = ["#E67E22", "#3498DB", "#9B59B6", "#1ABC9C", "#E74C3C", "#F1C40F", "#ECF0F1", "#2ECC71"]
    for k, (sx, sh) in enumerate(((0.0, 1.2), (0.7, 0.8), (1.4, 0.4))):  # three steps, back to front
        box(im, P, sx, 1.0, 0, 0.7, 8.0, sh, "#2B1A1E", top="#3A2428")
        for j, yy in enumerate((1.6, 2.9, 4.2, 5.5, 6.8, 8.1)):
            if (j + k) % 3 != 2:
                figure(im, P, sx + 0.35, yy + 0.3 * (k % 2), crowd[(j + 3 * k) % len(crowd)], "+x", seated=False, z=sh)
    ax, ay, n = 3.6, 2.6, 4.4
    tx, ty = ax + n / 2 - 0.75, ay + n / 2 - 0.75
    arena(im, P, ax, ay, n, lambda: chess_table(im, P, tx, ty, ("#E74C3C", "#ECF0F1"),
                                                board_from("e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5 Nxd5 Nxf7")))
    puzzle_station(im, P, 9.4, 3.6, 600, sign_z=3.0)
    hx, hy = P(tx - 0.55, ty + 0.75, 2.3)
    put(im, emoji("😰", 130, outline=6), hx, hy)
    fx, fy = P(tx + 2.05, ty + 0.75, 2.3)
    put(im, badge("!!", BRILLIANT, 120), fx, fy)
    concept_tag(im)
    put(im, text("RANKED ARENA CONCEPT", 120, fill=("#FFFFFF", CREAM), stroke=10, drop=8, track=4), 110, H - 300,
        center=False)
    vignette(im, 130)
    save(im, "lobby_concept_2.png", (1920, 1080))


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for f in (icon_main, icon_alt, thumb_brilliant, thumb_blunder, thumb_fork, thumb_cooked, mockup_portrait,
              mockup_wide, lobby_1, lobby_2):
        f()


if __name__ == "__main__":
    import sys
    only = sys.argv[1:]
    if only:
        OUT.mkdir(parents=True, exist_ok=True)
        for name in only:
            globals()[name]()
    else:
        main()
