"""YouTube kit art for Abundance Future Ep 03 "Patthar se Chip?" (Khatpat).

Deterministic, 100% procedural (Pillow + NumPy + the Motion Studio rig) — no
AI image generation, no paid assets. Produces:

    assets/youtube/abundance_future_ep03/thumb.png     1080x1920 thumbnail
    assets/youtube/abundance_future_ep03/thumb.jpg     same, JPEG q=92
    assets/youtube/abundance_future_ep03/cta/*.png     emoji-style icon stickers,
                                                       subscribe pill, confetti,
                                                       and the CTA background
                                                       used by the animated end
                                                       scene (ep03_s13_cta).

Gen-Z direction: big sticker icons, emoji-style pictograms (👍 💬 🔁 🔔 ❤️ ⚡ 💎 🔥 ✨),
bold outlined headline, almost no body text.

Usage:  py -3.11 scripts/make_ep03_youtube.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import rig2d  # noqa: E402

LIB = ROOT / "assets" / "library"
OUT = ROOT / "assets" / "youtube" / "abundance_future_ep03"
CTA = OUT / "cta"

ICON = 512          # final size of the big emoji-style icon sprites
HI = 1024           # working canvas (2x supersample)
SMALL = 128         # confetti sprites

INK = (22, 16, 52, 255)
WHITE = (255, 255, 255, 255)
PAL = {
    "yellow": (255, 200, 61, 255),
    "cyan": (34, 211, 238, 255),
    "green": (46, 213, 115, 255),
    "red": (255, 46, 76, 255),
    "pink": (255, 93, 162, 255),
    "violet": (124, 92, 255, 255),
    "orange": (255, 122, 47, 255),
    "lime": (190, 242, 100, 255),
    "sky": (90, 208, 255, 255),
    "gold": (255, 210, 74, 255),
}
FONT_BLACK = "C:/Windows/Fonts/seguibl.ttf"
FONT_BOLD = "C:/Windows/Fonts/segoeuib.ttf"


def lighten(colour, amount=0.45):
    return tuple(int(round(c + (255 - c) * amount)) for c in colour[:3]) + (255,)


def shade(colour, amount=0.28):
    return tuple(int(round(c * (1.0 - amount))) for c in colour[:3]) + (255,)


# ----------------------------------------------------------------- mask helpers
def grow(mask: Image.Image, px: int) -> Image.Image:
    """Dilate an L mask by roughly px pixels (MaxFilter steps)."""
    steps = ((9, 4), (7, 3), (5, 2), (3, 1))
    remaining = int(px)
    while remaining > 0:
        for k, d in steps:
            if remaining >= d:
                mask = mask.filter(ImageFilter.MaxFilter(k))
                remaining -= d
                break
    return mask


def shrink(mask: Image.Image, px: int) -> Image.Image:
    return ImageChops.invert(grow(ImageChops.invert(mask), px))


def silhouette(mask: Image.Image, fill, *, outline=INK, outline_w=16, border=26,
               size=HI) -> Image.Image:
    """Sticker-style silhouette: white border, dark ink outline, colour fill."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    if border:
        img.paste(WHITE, (0, 0), grow(mask, border))
    if fill is not None:
        if outline_w and outline is not None:
            img.paste(outline, (0, 0), mask)
            img.paste(fill, (0, 0), shrink(mask, outline_w))
        else:
            img.paste(fill, (0, 0), mask)
    elif outline_w and outline is not None:
        img.paste(outline, (0, 0), mask)
    return img


def new_mask(size=HI):
    return Image.new("L", (size, size), 0)


def finish(img: Image.Image, size: int = ICON) -> Image.Image:
    return img.resize((size, size), Image.Resampling.LANCZOS)


# ----------------------------------------------------------------- emoji icons
def add_disc(img: Image.Image, colour, r=0.44, outline_w=0.052) -> None:
    n = img.size[0]
    d = ImageDraw.Draw(img)

    def b(rad):
        return [(0.5 - rad) * n, (0.5 - rad) * n, (0.5 + rad) * n, (0.5 + rad) * n]

    d.ellipse(b(r + outline_w), fill=INK)
    d.ellipse(b(r), fill=colour)
    # glossy top-left highlight (opaque lighter arc so alpha stays intact)
    d.arc([(0.5 - r * 0.80) * n, (0.5 - r * 0.86) * n,
           (0.5 + r * 0.80) * n, (0.5 + r * 0.86) * n],
          205, 282, fill=lighten(colour, 0.55), width=int(0.04 * n))


def icon_like(size: int = HI) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    add_disc(img, PAL["yellow"])
    n = size
    g = new_mask(size)
    gd = ImageDraw.Draw(g)
    gd.rounded_rectangle([0.255 * n, 0.47 * n, 0.36 * n, 0.78 * n], radius=0.035 * n, fill=255)
    gd.rounded_rectangle([0.35 * n, 0.45 * n, 0.73 * n, 0.78 * n], radius=0.085 * n, fill=255)
    thumb = new_mask(size)
    ImageDraw.Draw(thumb).rounded_rectangle(
        [0.395 * n, 0.18 * n, 0.52 * n, 0.58 * n], radius=0.065 * n, fill=255)
    thumb = thumb.rotate(-15, resample=Image.Resampling.BICUBIC, center=(0.46 * n, 0.54 * n))
    g = ImageChops.lighter(g, thumb)
    img.paste(INK, (0, 0), g)
    return img.resize((size, size), Image.Resampling.LANCZOS)


def icon_comment(size: int = HI) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    add_disc(img, PAL["cyan"])
    n = size
    d = ImageDraw.Draw(img)
    ow = 0.04 * n
    d.rounded_rectangle([0.205 * n, 0.25 * n, 0.795 * n, 0.635 * n], radius=0.13 * n,
                        fill=WHITE, outline=INK, width=int(ow))
    d.polygon([(0.33 * n, 0.60 * n), (0.30 * n, 0.80 * n), (0.52 * n, 0.61 * n)],
              fill=WHITE, outline=INK, width=int(ow))
    d.rectangle([0.36 * n, 0.54 * n, 0.50 * n, 0.605 * n], fill=WHITE)
    for cx in (0.365, 0.50, 0.635):
        rr = 0.042 * n
        d.ellipse([cx * n - rr, 0.44 * n - rr, cx * n + rr, 0.44 * n + rr], fill=INK)
    return img


def icon_share(size: int = HI) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    add_disc(img, PAL["green"])
    n = size
    d = ImageDraw.Draw(img)
    a, b, c = (0.315 * n, 0.50 * n), (0.675 * n, 0.285 * n), (0.675 * n, 0.715 * n)
    d.line([a, b], fill=INK, width=int(0.115 * n))
    d.line([a, c], fill=INK, width=int(0.115 * n))
    d.line([a, b], fill=WHITE, width=int(0.055 * n))
    d.line([a, c], fill=WHITE, width=int(0.055 * n))
    for (cx, cy), r in (((a[0], a[1]), 0.115), ((b[0], b[1]), 0.10), ((c[0], c[1]), 0.10)):
        rr = r * n
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=WHITE, outline=INK,
                  width=int(0.045 * n))
    return img


def icon_bell(size: int = HI) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    add_disc(img, PAL["yellow"])
    n = size
    g = new_mask(size)
    gd = ImageDraw.Draw(g)
    gd.ellipse([0.46 * n, 0.165 * n, 0.54 * n, 0.245 * n], fill=255)
    gd.rounded_rectangle([0.305 * n, 0.235 * n, 0.695 * n, 0.66 * n], radius=0.19 * n, fill=255)
    gd.polygon([(0.305 * n, 0.52 * n), (0.695 * n, 0.52 * n),
                (0.80 * n, 0.745 * n), (0.20 * n, 0.745 * n)], fill=255)
    gd.rounded_rectangle([0.175 * n, 0.695 * n, 0.825 * n, 0.775 * n], radius=0.04 * n, fill=255)
    gd.ellipse([0.435 * n, 0.765 * n, 0.565 * n, 0.895 * n], fill=255)
    img.paste(INK, (0, 0), g)
    d = ImageDraw.Draw(img)
    # ring waves
    for box, start, end in (([0.085 * n, 0.22 * n, 0.335 * n, 0.62 * n], 120, 240),
                            ([0.665 * n, 0.22 * n, 0.915 * n, 0.62 * n], -60, 60)):
        d.arc(box, start, end, fill=INK, width=int(0.05 * n))
    return img


def _heart_mask(n):
    m = new_mask(n)
    d = ImageDraw.Draw(m)
    d.ellipse([0.075 * n, 0.15 * n, 0.505 * n, 0.58 * n], fill=255)
    d.ellipse([0.495 * n, 0.15 * n, 0.925 * n, 0.58 * n], fill=255)
    d.polygon([(0.075 * n, 0.43 * n), (0.925 * n, 0.43 * n), (0.5 * n, 0.91 * n)], fill=255)
    d.rectangle([0.25 * n, 0.33 * n, 0.75 * n, 0.50 * n], fill=255)
    return m


def icon_heart(size: int = HI) -> Image.Image:
    img = silhouette(_heart_mask(size), (255, 77, 126, 255), outline_w=int(0.016 * size),
                     border=int(0.026 * size), size=size)
    d = ImageDraw.Draw(img)
    n = size
    d.ellipse([0.235 * n, 0.27 * n, 0.335 * n, 0.36 * n], fill=(255, 160, 190, 255))
    return img


def _bolt_mask(n):
    m = new_mask(n)
    ImageDraw.Draw(m).polygon([
        (0.575 * n, 0.045 * n), (0.215 * n, 0.555 * n), (0.445 * n, 0.555 * n),
        (0.365 * n, 0.955 * n), (0.785 * n, 0.425 * n), (0.535 * n, 0.425 * n)], fill=255)
    return m


def icon_bolt(size: int = HI) -> Image.Image:
    return silhouette(_bolt_mask(size), PAL["yellow"], outline_w=int(0.018 * size),
                      border=int(0.026 * size), size=size)


def _gem_mask(n):
    m = new_mask(n)
    d = ImageDraw.Draw(m)
    d.polygon([(0.24 * n, 0.36 * n), (0.36 * n, 0.20 * n), (0.64 * n, 0.20 * n),
               (0.76 * n, 0.36 * n)], fill=255)
    d.polygon([(0.24 * n, 0.36 * n), (0.76 * n, 0.36 * n), (0.50 * n, 0.88 * n)], fill=255)
    return m


def icon_gem(size: int = HI) -> Image.Image:
    img = silhouette(_gem_mask(size), PAL["sky"], outline_w=int(0.016 * size),
                     border=int(0.024 * size), size=size)
    d = ImageDraw.Draw(img)
    n = size
    w = int(0.022 * n)
    for a, b in (((0.24, 0.36), (0.76, 0.36)), ((0.36, 0.20), (0.435, 0.36)),
                 ((0.64, 0.20), (0.565, 0.36)), ((0.435, 0.36), (0.50, 0.875)),
                 ((0.565, 0.36), (0.50, 0.875))):
        d.line([(a[0] * n, a[1] * n), (b[0] * n, b[1] * n)], fill=WHITE, width=w)
    d.polygon([(0.385 * n, 0.235 * n), (0.50 * n, 0.235 * n), (0.445 * n, 0.34 * n),
               (0.385 * n, 0.34 * n)], fill=(220, 245, 255, 255))
    return img


def _sparkle_mask(n):
    m = new_mask(n)
    ImageDraw.Draw(m).polygon([
        (0.50 * n, 0.015 * n), (0.585 * n, 0.415 * n), (0.985 * n, 0.50 * n),
        (0.585 * n, 0.585 * n), (0.50 * n, 0.985 * n), (0.415 * n, 0.585 * n),
        (0.015 * n, 0.50 * n), (0.415 * n, 0.415 * n)], fill=255)
    return m


def icon_sparkle(size: int = HI, fill=None) -> Image.Image:
    return silhouette(_sparkle_mask(size), fill or (255, 228, 102, 255), outline=None,
                      outline_w=0, border=int(0.028 * size), size=size)


def icon_fire(size: int = HI) -> Image.Image:
    n = size
    outer = new_mask(n)
    ImageDraw.Draw(outer).polygon([
        (0.52 * n, 0.05 * n), (0.63 * n, 0.225 * n), (0.74 * n, 0.17 * n),
        (0.845 * n, 0.42 * n), (0.82 * n, 0.63 * n), (0.69 * n, 0.81 * n),
        (0.50 * n, 0.925 * n), (0.31 * n, 0.82 * n), (0.19 * n, 0.62 * n),
        (0.20 * n, 0.42 * n), (0.31 * n, 0.285 * n), (0.37 * n, 0.41 * n),
        (0.40 * n, 0.20 * n)], fill=255)
    img = silhouette(outer, PAL["orange"], outline_w=int(0.016 * n), border=int(0.026 * n), size=n)
    inner = new_mask(n)
    ImageDraw.Draw(inner).polygon([
        (0.52 * n, 0.40 * n), (0.625 * n, 0.58 * n), (0.645 * n, 0.72 * n),
        (0.52 * n, 0.85 * n), (0.395 * n, 0.73 * n), (0.40 * n, 0.58 * n)], fill=255)
    img.paste(PAL["yellow"], (0, 0), inner)
    return img


def icon_play_round(size: int = HI) -> Image.Image:
    """Red YouTube-style play button (rounded rect + white triangle)."""
    n = size
    w, h = int(n * 1.28), int(n * 0.9)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=int(h * 0.28), fill=255)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    img.paste(WHITE, (0, 0), grow(mask, 24))
    img.paste(INK, (0, 0), mask)
    img.paste(shade(PAL["red"], 0.30), (0, 0), shrink(mask, 14))
    top = Image.new("L", (w, h), 0)
    ImageDraw.Draw(top).rounded_rectangle([14, 14, w - 15, h - 1 - int(h * 0.16)],
                                          radius=int(h * 0.24), fill=255)
    img.paste(PAL["red"], (0, 0), top)
    ImageDraw.Draw(img).polygon([(w * 0.405, h * 0.29), (w * 0.405, h * 0.71),
                                 (w * 0.635, h * 0.50)], fill=WHITE)
    return img


def make_icons() -> None:
    CTA.mkdir(parents=True, exist_ok=True)

    def save(img, name, size=ICON):
        finish(img, size).save(CTA / name)
        return img

    save(icon_like(), "icon_like.png")
    save(icon_comment(), "icon_comment.png")
    save(icon_share(), "icon_share.png")
    save(icon_bell(), "icon_bell.png")
    save(icon_heart(), "icon_heart.png")
    save(icon_bolt(), "icon_bolt.png")
    save(icon_gem(), "icon_gem.png")
    save(icon_fire(), "icon_fire.png")
    save(icon_sparkle(fill=(255, 228, 102, 255)), "icon_sparkle_yellow.png")
    save(icon_sparkle(fill=(255, 255, 255, 255)), "icon_sparkle_white.png")
    save(icon_sparkle(fill=(255, 93, 162, 255)), "icon_sparkle_pink.png")
    save(icon_sparkle(fill=(90, 230, 255, 255)), "icon_sparkle_cyan.png")
    play = icon_play_round()
    finish_w = play.resize((640, 450), Image.Resampling.LANCZOS)  # 640x450 keeps aspect 128:90
    finish_w.save(CTA / "play_round.png")

    # Subscribe pill (640x170): red gradient-ish pill + white play triangle; text added by the scene.
    pw, ph = 1280, 340
    mask = Image.new("L", (pw, ph), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, pw - 1, ph - 1], radius=int(ph * 0.46), fill=255)
    pill = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    pill.paste(WHITE, (0, 0), grow(mask, 30))
    pill.paste(INK, (0, 0), mask)
    pill.paste(shade(PAL["red"], 0.34), (0, 0), shrink(mask, 16))
    body = Image.new("L", (pw, ph), 0)
    ImageDraw.Draw(body).rounded_rectangle([16, 16, pw - 17, ph - 1 - int(ph * 0.15)],
                                           radius=int(ph * 0.42), fill=255)
    pill.paste(PAL["red"], (0, 0), body)
    gloss = Image.new("L", (pw, ph), 0)
    ImageDraw.Draw(gloss).rounded_rectangle([60, 34, pw - 60, int(ph * 0.38)], radius=int(ph * 0.16),
                                            fill=255)
    pill.paste(lighten(PAL["red"], 0.22), (0, 0), gloss)
    ImageDraw.Draw(pill).polygon([(pw * 0.070, ph * 0.285), (pw * 0.070, ph * 0.715),
                                  (pw * 0.165, ph * 0.50)], fill=WHITE)
    pill.resize((640, 170), Image.Resampling.LANCZOS).save(CTA / "btn_subscribe.png")

    # Label pill (dark navy, white rim) for "LIKE / COMMENT / SHARE / SUBSCRIBE" captions.
    lw, lh = 512, 176
    pm = Image.new("L", (lw, lh), 0)
    ImageDraw.Draw(pm).rounded_rectangle([0, 0, lw - 1, lh - 1], radius=lh // 2, fill=255)
    label = Image.new("RGBA", (lw, lh), (0, 0, 0, 0))
    label.paste((255, 255, 255, 255), (0, 0), grow(pm, 8))
    label.paste((24, 18, 60, 245), (0, 0), shrink(pm, 10))
    label.resize((256, 88), Image.Resampling.LANCZOS).save(CTA / "pill.png")

    # ----- confetti sprites
    def dot(colour, name):
        m = new_mask(SMALL)
        ImageDraw.Draw(m).ellipse([0.14 * SMALL] * 2 + [0.86 * SMALL] * 2, fill=255)
        finish(silhouette(m, colour, outline=None, outline_w=0, border=5, size=SMALL),
               SMALL).save(CTA / f"dot_{name}.png")

    for key in ("cyan", "yellow", "pink", "orange", "lime", "violet"):
        dot(PAL[key], key)

    def tri(colour, name):
        m = new_mask(SMALL)
        ImageDraw.Draw(m).polygon([(0.5 * SMALL, 0.12 * SMALL), (0.9 * SMALL, 0.84 * SMALL),
                                   (0.1 * SMALL, 0.84 * SMALL)], fill=255)
        finish(silhouette(m, colour, outline=None, outline_w=0, border=5, size=SMALL),
               SMALL).save(CTA / f"tri_{name}.png")

    tri(PAL["yellow"], "yellow")
    tri(PAL["pink"], "pink")
    tri(PAL["cyan"], "cyan")

    def sq(colour, name):
        m = new_mask(SMALL)
        ImageDraw.Draw(m).rounded_rectangle([0.16 * SMALL, 0.16 * SMALL, 0.84 * SMALL, 0.84 * SMALL],
                                            radius=0.14 * SMALL, fill=255)
        finish(silhouette(m, colour, outline=None, outline_w=0, border=5, size=SMALL),
               SMALL).save(CTA / f"sq_{name}.png")

    sq(PAL["pink"], "pink")
    sq(PAL["cyan"], "cyan")
    sq(PAL["yellow"], "yellow")
    sq(PAL["lime"], "lime")

    def ring(colour, name):
        m = new_mask(SMALL)
        d = ImageDraw.Draw(m)
        d.ellipse([0.12 * SMALL, 0.12 * SMALL, 0.88 * SMALL, 0.88 * SMALL], fill=255)
        d.ellipse([0.33 * SMALL, 0.33 * SMALL, 0.67 * SMALL, 0.67 * SMALL], fill=0)
        finish(silhouette(m, colour, outline=None, outline_w=0, border=6, size=SMALL),
               SMALL).save(CTA / f"ring_{name}.png")

    ring(PAL["cyan"], "cyan")
    ring(PAL["pink"], "pink")
    ring(PAL["yellow"], "yellow")


# ----------------------------------------------------------------- CTA background
def make_cta_background() -> None:
    w, h = 1080, 1920
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    top = np.array([27, 17, 80], np.float32)
    mid = np.array([62, 33, 150], np.float32)
    bot = np.array([18, 11, 54], np.float32)
    u = yy / (h - 1)
    ramp = np.where(u < 0.55, u / 0.55, (u - 0.55) / 0.45)
    base = np.where(u[..., None] < 0.55, top + (mid - top) * ramp[..., None],
                    mid + (bot - mid) * ramp[..., None])

    def glow(cx, cy, radius, colour, strength):
        d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / radius
        fall = np.clip(1.0 - d, 0.0, 1.0) ** 2.2
        return np.array(colour, np.float32) * (fall[..., None] * strength)

    base = base + glow(160, 520, 640, (50, 210, 255), 0.34)
    base = base + glow(960, 1420, 700, (255, 90, 175), 0.40)
    base = base + glow(540, 1180, 560, (255, 205, 80), 0.20)
    base = base + glow(540, 180, 480, (140, 110, 255), 0.22)
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    # diagonal halftone dots
    for row, y in enumerate(range(-40, h + 60, 46)):
        for x in range(-40, w + 60, 46):
            cx = x + (23 if row % 2 else 0)
            r = 2.0 + 4.0 * max(0.0, 1.0 - abs(y - 260) / 1300.0)
            od.ellipse([cx - r, y - r, cx + r, y + r], fill=(255, 255, 255, 16))
    # big soft outline rings
    for cx, cy, r, width in ((120, 900, 250, 10), (990, 760, 190, 8), (540, 1620, 320, 9)):
        od.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(255, 255, 255, 26), width=width)
    img = Image.alpha_composite(img, overlay)
    # gentle vignette
    arr = np.asarray(img.convert("RGB"), np.float32)
    nx = (xx - (w - 1) / 2) / (w / 2)
    ny = (yy - (h - 1) / 2) / (h / 2)
    rad = np.sqrt(nx * nx + ny * ny) / math.sqrt(2.0)
    vig = 1.0 - 0.38 * np.clip((rad - 0.45) / 0.55, 0.0, 1.0) ** 1.6
    arr *= vig[..., None]
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").save(CTA / "cta_bg.png")


# ----------------------------------------------------------------- thumbnail
def load_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def text_sticker(text: str, font, fill, *, stroke=INK, stroke_w=14, shadow=(255, 93, 162, 255),
                 shadow_off=(12, 14), angle=0.0, pad=40) -> Image.Image:
    """Render outlined bold text with a coloured offset shadow into a rotated RGBA layer."""
    probe = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    l, t, r, b = probe.textbbox((0, 0), text, font=font, stroke_width=stroke_w)
    tw, th = r - l, b - t
    layer = Image.new("RGBA", (tw + pad * 2 + abs(shadow_off[0]), th + pad * 2 + abs(shadow_off[1])),
                      (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    ox, oy = pad - l, pad - t
    if shadow is not None:
        d.text((ox + shadow_off[0], oy + shadow_off[1]), text, font=font, fill=shadow,
               stroke_width=stroke_w, stroke_fill=shadow)
    d.text((ox, oy), text, font=font, fill=fill, stroke_width=stroke_w, stroke_fill=stroke)
    if angle:
        layer = layer.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
    return layer


def paste_center(base: Image.Image, layer: Image.Image, center) -> None:
    x = int(round(center[0] - layer.width / 2))
    y = int(round(center[1] - layer.height / 2))
    base.alpha_composite(layer, dest=(max(0, x), max(0, y)),
                         source=(max(0, -x), max(0, -y), layer.width - max(0, x + layer.width - base.width),
                                 layer.height - max(0, y + layer.height - base.height)))


def rotated(img: Image.Image, angle: float, scale: float = 1.0) -> Image.Image:
    if scale != 1.0:
        img = img.resize((max(1, round(img.width * scale)), max(1, round(img.height * scale))),
                         Image.Resampling.LANCZOS)
    return img.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True) if angle else img


def radial_glow_layer(w, h, cx, cy, radius, colour, strength) -> Image.Image:
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / radius
    fall = np.clip(1.0 - d, 0.0, 1.0) ** 2.0 * strength
    rgba = np.zeros((h, w, 4), np.uint8)
    rgba[..., 0], rgba[..., 1], rgba[..., 2] = colour
    rgba[..., 3] = np.clip(fall * 255.0, 0, 255).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA")


def make_thumbnail() -> None:
    W, H = 1080, 1920
    base = Image.open(LIB / "env_khatpat_terrace_02" / "bg.png").convert("RGBA")

    # darken top & bottom a little so stickers pop
    arr = np.asarray(base.convert("RGB"), np.float32)
    yy = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None, None]
    shade_amount = np.clip(0.52 - 0.80 * yy, 0.0, 0.52) + np.clip((yy - 0.78) / 0.22, 0.0, 1.0) * 0.42
    arr = arr * (1.0 - shade_amount) + np.array([18, 10, 56], np.float32) * shade_amount
    base = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

    # glowing halos: chip (yellow), quartz (cyan), headline (pink)
    base = Image.alpha_composite(base, radial_glow_layer(W, H, 810, 800, 430, (255, 205, 80), 0.60))
    base = Image.alpha_composite(base, radial_glow_layer(W, H, 240, 790, 360, (60, 220, 255), 0.36))
    base = Image.alpha_composite(base, radial_glow_layer(W, H, 540, 300, 560, (255, 70, 160), 0.30))

    # halftone dots
    dots = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dd = ImageDraw.Draw(dots)
    for row, y in enumerate(range(420, 1060, 44)):
        for x in range(20, W, 44):
            cx = x + (22 if row % 2 else 0)
            fall = max(0.0, 1.0 - abs(y - 740) / 340.0)
            r = 2.0 + 3.5 * fall
            dd.ellipse([cx - r, y - r, cx + r, y + r], fill=(255, 255, 255, 24))
    base = Image.alpha_composite(base, dots)

    def lib_icon(name, size, angle=0.0):
        img = Image.open(CTA / name).convert("RGBA")
        return rotated(img.resize((size, size), Image.Resampling.LANCZOS), angle)

    # top badges
    pill = Image.new("RGBA", (660, 74), (0, 0, 0, 0))
    pd = ImageDraw.Draw(pill)
    pd.rounded_rectangle([0, 0, 660, 74], radius=37, fill=(20, 14, 56, 235))
    pd.rounded_rectangle([1, 1, 659, 73], radius=37, outline=(255, 255, 255, 255), width=4)
    base.alpha_composite(pill, dest=(56, 58))
    d = ImageDraw.Draw(base)
    f_tag = load_font(FONT_BOLD, 33)
    d.text((56 + 34, 58 + 19), "ABUNDANCE FUTURE \u00b7 EP 03", font=f_tag, fill=(255, 233, 184, 255))
    kp = Image.new("RGBA", (224, 74), (0, 0, 0, 0))
    kd = ImageDraw.Draw(kp)
    kd.rounded_rectangle([0, 0, 224, 74], radius=37, fill=(255, 93, 162, 255))
    kd.rounded_rectangle([1, 1, 223, 73], radius=37, outline=(255, 255, 255, 255), width=4)
    base.alpha_composite(kp, dest=(800, 58))
    d = ImageDraw.Draw(base)
    f_kp = load_font(FONT_BLACK, 34)
    d.text((800 + 44, 58 + 17), "KHATPAT", font=f_kp, fill=(255, 255, 255, 255))

    # headline stickers:  PATTHAR / se CHIP?!
    f_big = load_font(FONT_BLACK, 196)
    f_mid = load_font(FONT_BLACK, 112)
    f_huge = load_font(FONT_BLACK, 250)
    paste_center(base, text_sticker("PATTHAR", f_big, (255, 255, 255, 255), stroke_w=18,
                                    shadow=(255, 93, 162, 255), shadow_off=(12, 14), angle=-3),
                 (520, 260))
    paste_center(base, text_sticker("se", f_mid, (255, 233, 184, 255), stroke_w=14,
                                    shadow=(34, 211, 238, 255), shadow_off=(8, 10), angle=-3),
                 (620, 280))
    paste_center(base, text_sticker("CHIP?!", f_huge, (255, 212, 63, 255), stroke_w=22,
                                    shadow=(34, 211, 238, 255), shadow_off=(14, 16), angle=1.5),
                 (560, 480))

    # quartz -> bolt -> chip cluster
    quartz = Image.open(LIB / "prop_ep03_quartz_01" / "quartz.png").convert("RGBA")
    quartz = rotated(quartz.resize((300, 300), Image.Resampling.LANCZOS), 8)
    paste_center(base, quartz, (190, 866))
    chip = Image.open(LIB / "prop_ep03_chip_01" / "chip.png").convert("RGBA")
    chip = rotated(chip.resize((470, 352), Image.Resampling.LANCZOS), -7)
    paste_center(base, chip, (778, 846))
    bolt = lib_icon("icon_bolt.png", 168, 12)
    paste_center(base, bolt, (492, 856))

    # characters (same rigs / library assets as the film)
    # Safe-area: keep faces out of bottom 380 px (y ≤ 1540) and right 150 px
    ratta = rig2d.render(LIB / "chr_ratta_01", pose="lecture", expression="confident",
                         transform={"x": 260, "y": 1220, "scale": 1.30, "rotation": -3,
                                    "opacity": 1.0, "flip_x": False},
                         canvas_size=(W, H))
    khurach = rig2d.render(LIB / "chr_khurach_01", pose="excited", expression="happy",
                           transform={"x": 720, "y": 1380, "scale": 1.24, "rotation": 3,
                                      "opacity": 1.0, "flip_x": True},
                           canvas_size=(W, H))
    base.alpha_composite(ratta)
    base.alpha_composite(khurach)

    # floating emoji stickers around the scene (all y ≤ 1540 to stay out of bottom 380 px safe zone)
    paste_center(base, lib_icon("icon_sparkle_pink.png", 118, -10), (84, 350))
    paste_center(base, lib_icon("icon_sparkle_yellow.png", 126, 12), (960, 370))
    paste_center(base, lib_icon("icon_sparkle_white.png", 80, 0), (660, 280))
    paste_center(base, lib_icon("icon_heart.png", 128, 14), (880, 1050))
    paste_center(base, lib_icon("icon_sparkle_cyan.png", 78, -6), (160, 1020))
    paste_center(base, lib_icon("icon_fire.png", 118, -6), (280, 1480))

    # bottom CTA icon row: like / comment / share / bell
    band = Image.new("RGBA", (W, 250), (0, 0, 0, 0))
    ImageDraw.Draw(band).rounded_rectangle([0, 0, W, 250], radius=0, fill=(16, 10, 52, 120))
    base.alpha_composite(band, dest=(0, 1620))
    for name, cx, angle in (("icon_like.png", 270, -7), ("icon_comment.png", 450, 5),
                            ("icon_share.png", 630, -5), ("icon_bell.png", 810, 7)):
        paste_center(base, lib_icon(name, 148, angle), (cx, 1722))

    OUT.mkdir(parents=True, exist_ok=True)
    thumb = base.convert("RGB")
    thumb.save(OUT / "thumb.png", optimize=True)
    thumb.save(OUT / "thumb.jpg", quality=93, subsampling=0, optimize=True, progressive=True)
    # 1280x720 horizontal variant for YouTube's custom thumbnail slot (safe-center crop).
    wide = Image.new("RGB", (1280, 720), (16, 10, 52))
    band_img = thumb.crop((0, 700, 1080, 1308)).resize((1280, 720), Image.Resampling.LANCZOS)
    wide.paste(band_img, (0, 0))
    wide.save(OUT / "thumb_16x9.jpg", quality=92, subsampling=0, optimize=True)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    CTA.mkdir(parents=True, exist_ok=True)
    make_icons()
    make_cta_background()
    make_thumbnail()
    files = sorted(p.relative_to(ROOT).as_posix() for p in OUT.rglob("*") if p.is_file())
    print(f"wrote {len(files)} files under {OUT.relative_to(ROOT)}")
    for name in ("thumb.png", "thumb.jpg", "thumb_16x9.jpg"):
        print("  ", name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
