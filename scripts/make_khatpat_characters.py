"""Procedurally build the original Khatpat characters as ams.asset/1 library rigs.

Run from the repository root:
    py -3.11 scripts/make_khatpat_characters.py            # both characters
    py -3.11 scripts/make_khatpat_characters.py ratta      # one character

Writes only inside assets/library/chr_ratta_01/ and assets/library/chr_khurach_01/.
Deterministic (no randomness, no external assets). Pillow only.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import library  # noqa: E402
import rig2d  # noqa: E402

S = 2  # supersampling factor
CLEAR = (0, 0, 0, 0)


# --------------------------------------------------------------------------- helpers
def rgba(hex_text: str, alpha: int = 255):
    value = hex_text.lstrip("#")
    return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16), alpha)


def new_canvas(w, h):
    return Image.new("RGBA", (w * S, h * S), CLEAR)


def sc(v):
    return int(round(v * S))


def _box(box):
    return [sc(v) for v in box]


def ell(d, box, fill=None, outline=None, width=0):
    d.ellipse(_box(box), fill=fill, outline=outline, width=int(width) if width else 0)


def ring(d, box, width, fill):
    d.ellipse(_box(box), outline=fill, width=max(1, sc(width)))


def rrect(d, box, radius, fill=None, outline=None, width=0):
    d.rounded_rectangle(
        _box(box), radius=sc(radius), fill=fill, outline=outline,
        width=max(1, sc(width)) if width else 0,
    )


def capsule(d, p0, p1, r0, fill, r1=None):
    """Thick round-capped stroke from p0 to p1 (optionally tapering to r1)."""
    r1 = r0 if r1 is None else r1
    steps = max(2, int(max(abs(p1[0] - p0[0]), abs(p1[1] - p0[1])) / 2) + 1)
    for i in range(steps):
        t = i / (steps - 1)
        x = p0[0] + (p1[0] - p0[0]) * t
        y = p0[1] + (p1[1] - p0[1]) * t
        r = r0 + (r1 - r0) * t
        ell(d, (x - r, y - r, x + r, y + r), fill)


def bezier(p0, p1, p2, n=28):
    pts = []
    for i in range(n + 1):
        t = i / n
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        pts.append((x, y))
    return pts


def stroke_path(d, pts, r0, r1, fill):
    for i in range(len(pts) - 1):
        a = i / (len(pts) - 1)
        b = (i + 1) / (len(pts) - 1)
        capsule(d, pts[i], pts[i + 1], r0 + (r1 - r0) * a, fill, r0 + (r1 - r0) * b)


def poly(d, pts, fill):
    d.polygon([(sc(x), sc(y)) for x, y in pts], fill=fill)


def arc(d, box, start, end, width, fill):
    d.arc(_box(box), start=start, end=end, fill=fill, width=max(1, sc(width)))


def gradient_layer(im, shape_fn, top, bottom, y0, y1):
    """Fill a shape with a vertical two-colour gradient (top -> bottom)."""
    mask = Image.new("L", im.size, 0)
    shape_fn(ImageDraw.Draw(mask))
    ys = np.clip((np.arange(im.height, dtype=np.float32) - sc(y0)) / max(1, sc(y1) - sc(y0)), 0.0, 1.0)
    grad = np.zeros((im.height, im.width, 4), dtype=np.uint8)
    for c in range(3):
        grad[..., c] = np.round(top[c] + (bottom[c] - top[c]) * ys)[:, None].astype(np.uint8)
    grad[..., 3] = np.asarray(mask)
    return Image.alpha_composite(im, Image.fromarray(grad, "RGBA"))


def gradient_alpha(alpha, size, top, bottom, y0, y1):
    """Build an RGBA vertical gradient masked by an alpha channel."""
    ys = np.clip((np.arange(alpha.height, dtype=np.float32) - sc(y0)) / max(1, sc(y1) - sc(y0)), 0.0, 1.0)
    grad = np.zeros((alpha.height, alpha.width, 4), dtype=np.uint8)
    for c in range(3):
        grad[..., c] = np.round(top[c] + (bottom[c] - top[c]) * ys)[:, None].astype(np.uint8)
    grad[..., 3] = np.asarray(alpha)
    return Image.fromarray(grad, "RGBA")


def glow_layer(glyph_im, radius=5.0, strength=0.75):
    """Blurred copy of the cyan glyphs used as a soft glow underneath."""
    alpha = glyph_im.getchannel("A")
    blurred = alpha.filter(ImageFilter.GaussianBlur(sc(radius)))
    arr = np.asarray(blurred, dtype=np.float32) * strength
    out = np.zeros((glyph_im.height, glyph_im.width, 4), dtype=np.uint8)
    out[..., 0], out[..., 1], out[..., 2] = 80, 236, 250
    out[..., 3] = np.clip(arr, 0, 255).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def composite(base, top):
    return Image.alpha_composite(base, top)


def save_layer(im, layers_dir, name):
    out = im.resize((im.width // S, im.height // S), Image.Resampling.LANCZOS)
    out.save(layers_dir / name, optimize=False)


def mirror(im, pivot):
    """Horizontal mirror in supersampled space; returns (image, mirrored pivot)."""
    return im.transpose(Image.Transpose.FLIP_LEFT_RIGHT), (im.width // S - pivot[0], pivot[1])


# =========================================================================== RATTA
RATTA_ID = "chr_ratta_01"
R = {
    "ink": rgba("#0D0B24"),
    "indigo_hi": rgba("#4547B0"),
    "indigo": rgba("#2C2C7A"),
    "indigo_lo": rgba("#15143E"),
    "indigo_edge": rgba("#7375E0"),
    "cream": rgba("#F5E5C3"),
    "cream_sh": rgba("#D7BE93"),
    "panel": rgba("#090C26"),
    "cyan": rgba("#3CE9F4"),
    "cyan_soft": rgba("#A6F7FB"),
    "cyan_deep": rgba("#127E96"),
}


def ratta_slate(w, h, radius, panel, trim, rivets):
    """One rounded slate tier with bevel gradient, ink edge, cream trim, dark display panel."""
    im = new_canvas(w, h)
    # soft dark underside to lift the slate off the background
    under = new_canvas(w, h)
    d = ImageDraw.Draw(under)
    rrect(d, (8, 14, w - 8, h - 2), radius, rgba("#07061A", 150))
    under = under.filter(ImageFilter.GaussianBlur(sc(4)))
    im = composite(im, under)
    d = ImageDraw.Draw(im)
    rrect(d, (6, 4, w - 6, h - 10), radius, R["indigo"])
    im = gradient_layer(
        im,
        lambda md: rrect(md, (6, 4, w - 6, h - 10), radius, 255),
        R["indigo_hi"], R["indigo_lo"], 4, h - 10,
    )
    d = ImageDraw.Draw(im)
    # bevel highlight along the top edge
    rrect(d, (20, 11, w - 20, 16), 3, rgba("#8E90FF", 150))
    # ink outline
    rrect(d, (6, 4, w - 6, h - 10), radius, outline=R["ink"], width=3.5)
    # cream trim band
    tx0, ty0, tx1, ty1 = trim
    rrect(d, (tx0, ty0, tx1, ty1), 7, R["cream"])
    rrect(d, (tx0 + 4, ty1 - 4, tx1 - 4, ty1), 2, R["cream_sh"])
    for cx, cy, cr in rivets:
        ell(d, (cx - cr, cy - cr, cx + cr, cy + cr), R["indigo_lo"])
    # dark display recess with a thin cyan rim
    px0, py0, px1, py1 = panel
    rrect(d, (px0, py0, px1, py1), 20, R["panel"])
    rrect(d, (px0 + 2, py0 + 2, px1 - 2, py1 - 2), 18, outline=R["cyan_deep"], width=2)
    rrect(d, (px0 + 10, py0 + 6, px1 - 10, py0 + 10), 2, rgba("#25306B", 160))
    return im


def ratta_glyph(canvas_size, draw_fn):
    """Draw cyan display glyphs with a soft glow on a transparent canvas."""
    w, h = canvas_size
    crisp = new_canvas(w, h)
    draw_fn(ImageDraw.Draw(crisp), R)
    layer = composite(glow_layer(crisp, 5.0, 0.8), crisp)
    return layer


def build_ratta():
    asset_dir = library.LIBRARY_ROOT / RATTA_ID
    layers = asset_dir / "layers"
    layers.mkdir(parents=True, exist_ok=True)
    (asset_dir / "renders").mkdir(parents=True, exist_ok=True)

    top_size, mid_size, bot_size = (236, 124), (324, 134), (420, 150)
    top = ratta_slate(*top_size, 30, (34, 44, 202, 100), (52, 18, 184, 33),
                      [(38, 28, 5), (198, 28, 5), (118, 26, 4)])
    mid = ratta_slate(*mid_size, 30, (52, 26, 272, 92), (40, 104, 284, 118),
                      [(28, 111, 4.5), (296, 111, 4.5), (162, 41, 0)])
    bot = ratta_slate(*bot_size, 34, (125, 44, 295, 116), (58, 20, 362, 36),
                      [(44, 28, 5), (376, 28, 5), (46, 124, 4), (374, 124, 4)])
    save_layer(top, layers, "tier_top.png")
    save_layer(mid, layers, "tier_mid.png")
    save_layer(bot, layers, "tier_bottom.png")

    C, SFT = R["cyan"], R["cyan_soft"]

    # ---- eyes slot on top tier (panel centre 118, 72)
    def _dot(d, x, y, r=3.0, fill=None):
        ell(d, (x - r, y - r, x + r, y + r), fill or R["panel"])

    def eyes_neutral(d, c):
        for cx in (92, 144):
            rrect(d, (cx - 10, 57, cx + 10, 87), 10, c["cyan"])
            ell(d, (cx - 6, 62, cx - 1, 67), c["cyan_soft"])
    def eyes_curious(d, c):
        ell(d, (75, 57, 105, 87), c["cyan"])
        ell(d, (83, 65, 94, 76), c["panel"])
        ell(d, (139, 62, 153, 76), c["cyan"])
        ell(d, (143, 66, 148, 71), c["panel"])
        arc(d, (132, 50, 160, 66), 200, 320, 3.5, c["cyan_soft"])
    def eyes_happy(d, c):
        arc(d, (74, 60, 108, 94), 200, 340, 6, c["cyan"])
        arc(d, (128, 60, 162, 94), 200, 340, 6, c["cyan"])
    def eyes_confident(d, c):
        capsule(d, (78, 68), (104, 76), 4.5, c["cyan"])
        capsule(d, (132, 76), (158, 68), 4.5, c["cyan"])
        ell(d, (88, 70, 93, 75), c["cyan_soft"])
        ell(d, (143, 70, 148, 75), c["cyan_soft"])
    def eyes_surprised(d, c):
        for cx in (90, 146):
            ring(d, (cx - 13, 59, cx + 13, 85), 5, c["cyan"])
            ell(d, (cx - 4, 68, cx + 4, 76), c["cyan"])
    def eyes_scanning(d, c):
        rrect(d, (78, 68, 104, 76), 4, c["cyan"])
        ring(d, (136, 62, 156, 82), 4.5, c["cyan"])
        ell(d, (143, 69, 149, 75), c["cyan_soft"])
    ratta_eyes = {
        "neutral": (eyes_neutral, top_size), "curious": (eyes_curious, top_size),
        "happy": (eyes_happy, top_size), "confident": (eyes_confident, top_size),
        "surprised": (eyes_surprised, top_size), "scanning": (eyes_scanning, top_size),
    }
    for name, (fn, size) in ratta_eyes.items():
        save_layer(ratta_glyph(size, fn), layers, f"eyes_{name}.png")

    # ---- mouth slot on middle tier (panel centre 162, 59)
    def mouth_neutral(d, c):
        capsule(d, (140, 59), (184, 59), 4, c["cyan"])
        ell(d, (157, 54, 167, 64), c["cyan"])
    def mouth_smile(d, c):
        arc(d, (124, 36, 200, 86), 25, 155, 6, c["cyan"])
    def mouth_talk(d, c):
        for cx, hh in ((136, 7), (149, 15), (162, 21), (175, 14), (188, 8)):
            rrect(d, (cx - 4, 59 - hh, cx + 4, 59 + hh), 4, c["cyan"])
    def mouth_flat(d, c):
        capsule(d, (138, 59), (186, 59), 2.5, c["cyan_soft"])
    def mouth_oh(d, c):
        ring(d, (151, 45, 173, 73), 5, c["cyan"])
    def mouth_wobble(d, c):
        pts = [(130, 59), (138, 50), (147, 68), (156, 50), (165, 68), (174, 50), (183, 65), (194, 59)]
        for a, b in zip(pts, pts[1:]):
            capsule(d, a, b, 4, c["cyan"])
    def mouth_excited(d, c):
        for cx, hh in ((127, 8), (139, 20), (151, 28), (163, 22), (175, 27), (187, 17), (198, 7)):
            rrect(d, (cx - 4, 59 - hh, cx + 4, 59 + hh), 4, c["cyan"])
    ratta_mouth = {
        "neutral": (mouth_neutral, mid_size), "smile": (mouth_smile, mid_size),
        "talk": (mouth_talk, mid_size), "flat": (mouth_flat, mid_size),
        "oh": (mouth_oh, mid_size), "wobble": (mouth_wobble, mid_size),
        "excited": (mouth_excited, mid_size),
    }
    for name, (fn, size) in ratta_mouth.items():
        save_layer(ratta_glyph(size, fn), layers, f"mouth_{name}.png")

    # ---- core slot on bottom tier (panel centre 210, 80)
    def core_steady(d, c):
        ring(d, (190, 60, 230, 100), 5, c["cyan"])
        ell(d, (204, 74, 216, 86), c["cyan"])
    def core_pulse(d, c):
        ring(d, (186, 56, 234, 104), 5, c["cyan"])
        ring(d, (198, 68, 222, 92), 4, c["cyan_soft"])
        ell(d, (205, 75, 215, 85), c["cyan"])
    def core_think(d, c):
        for cx, rr in ((184, 6), (210, 8), (236, 6)):
            ell(d, (cx - rr, 80 - rr, cx + rr, 80 + rr), c["cyan"])
    def core_alert(d, c):
        poly(d, [(210, 56), (234, 80), (210, 104), (186, 80)], c["cyan"])
        poly(d, [(210, 68), (222, 80), (210, 92), (198, 80)], c["panel"])
        ell(d, (205, 75, 215, 85), c["cyan"])
    def core_sparkle(d, c):
        poly(d, [(210, 54), (217, 73), (236, 80), (217, 87), (210, 106),
                 (203, 87), (184, 80), (203, 73)], c["cyan"])
        ell(d, (205, 75, 215, 85), c["cyan_soft"])
    ratta_core = {
        "steady": (core_steady, bot_size), "pulse": (core_pulse, bot_size),
        "think": (core_think, bot_size), "alert": (core_alert, bot_size),
        "sparkle": (core_sparkle, bot_size),
    }
    for name, (fn, size) in ratta_core.items():
        save_layer(ratta_glyph(size, fn), layers, f"core_{name}.png")

    def slot(parent, pivot, z, prefix, names):
        return {"parent": parent, "pivot": list(pivot), "offset": [0, 0], "z": z,
                "variants": {n: {"file": f"layers/{prefix}_{n}.png"} for n in names}}

    rig = {
        "schema": library.RIG_SCHEMA,
        "space": {"units": "rig_px", "origin": "root at bottom tier bottom centre"},
        "parts": [
            {"id": "tier_bottom", "file": "layers/tier_bottom.png", "parent": "root",
             "pivot": [210, 136], "offset": [0, 0], "z": 10},
            {"id": "tier_mid", "file": "layers/tier_mid.png", "parent": "root",
             "pivot": [162, 120], "offset": [0, -154], "z": 20},
            {"id": "tier_top", "file": "layers/tier_top.png", "parent": "root",
             "pivot": [118, 110], "offset": [0, -288], "z": 30},
        ],
        "slots": {
            "core": slot("tier_bottom", (210, 136), 14, "core", ratta_core),
            "mouth": slot("tier_mid", (162, 120), 24, "mouth", ratta_mouth),
            "eyes": slot("tier_top", (118, 110), 34, "eyes", ratta_eyes),
        },
        "expressions": {
            "neutral": {"eyes": "neutral", "mouth": "neutral", "core": "steady"},
            "curious": {"eyes": "curious", "mouth": "oh", "core": "think"},
            "confident": {"eyes": "confident", "mouth": "smile", "core": "pulse"},
            "thinking": {"eyes": "scanning", "mouth": "flat", "core": "think"},
            "surprised": {"eyes": "surprised", "mouth": "oh", "core": "alert"},
            "delighted": {"eyes": "happy", "mouth": "excited", "core": "sparkle"},
        },
    }
    poses = {
        "schema": library.POSES_SCHEMA,
        "poses": {
            "neutral": {"expression": "neutral", "root": {"rotation": 0.0}, "parts": {}},
            "curious": {
                "expression": "curious", "root": {"rotation": -2.0},
                "parts": {
                    "tier_top": {"rotation": -7.0, "offset": [0, -6]},
                    "tier_mid": {"rotation": 2.0, "offset": [0, -2]},
                    "tier_bottom": {"rotation": -1.0},
                },
            },
            "lecture": {
                "expression": "confident", "root": {"rotation": 2.0},
                "parts": {
                    "tier_top": {"rotation": 5.0},
                    "tier_mid": {"rotation": -3.0},
                    "tier_bottom": {"rotation": 1.0},
                },
            },
            "think": {
                "expression": "thinking", "root": {"rotation": -1.0},
                "parts": {
                    "tier_top": {"rotation": -6.0, "offset": [0, -2]},
                    "tier_mid": {"rotation": 3.0, "offset": [-8, 0]},
                    "tier_bottom": {"rotation": 0.0},
                },
            },
            "startled": {
                "expression": "surprised", "root": {"rotation": -3.0},
                "parts": {
                    "tier_top": {"rotation": -5.0, "offset": [0, -12]},
                    "tier_mid": {"rotation": -4.0, "offset": [0, -6]},
                    "tier_bottom": {"rotation": 4.0},
                },
            },
            "cheer": {
                "expression": "delighted", "root": {"rotation": 3.0},
                "parts": {
                    "tier_top": {"rotation": 4.0, "offset": [0, -4]},
                    "tier_mid": {"rotation": -2.0, "offset": [0, -10]},
                    "tier_bottom": {"rotation": -1.0},
                },
            },
        },
    }
    identity = {
        "schema": library.IDENTITY_SCHEMA,
        "character_id": RATTA_ID,
        "summary": "Ratta: a polite, overconfident artificial intelligence built from three floating indigo slate tiers with warm cream trim and cyan displays.",
        "traits": {
            "form": "three floating rounded slate-like tiers, no humanoid body",
            "tier_palette": "indigo slate gradient with warm cream trim bands",
            "display": "cyan glowing glyphs in dark recessed panels (eyes, voice waveform, core)",
            "personality": "polite, intelligent, overconfident, genuinely curious; predicts what should happen",
            "species": "original artificial intelligence (Khatpat universe)",
        },
        "palette": {
            "indigo_highlight": "#4547B0", "indigo": "#2C2C7A", "indigo_deep": "#15143E",
            "cream": "#F5E5C3", "cream_shade": "#D7BE93", "display_recess": "#090C26",
            "cyan": "#3CE9F4", "cyan_soft": "#A6F7FB", "cyan_deep": "#127E96", "ink": "#0D0B24",
        },
        "proportions": {
            "bottom_tier": "420 x 150", "middle_tier": "324 x 134", "top_tier": "236 x 124",
            "tier_gap_units": 16, "total_height_units": 406,
        },
        "invariants": [
            "exactly three floating slate tiers, bottom widest and top smallest",
            "indigo slate gradient with warm cream trim bands",
            "cyan glowing display glyphs only; no painted human face",
            "dark ink outline and dark recessed display panels",
            "tier order and gaps never change",
        ],
    }
    manifest = {
        "schema": library.SCHEMA, "id": RATTA_ID, "type": "character", "version": "1.0.0",
        "name": "Ratta",
        "tags": ["character", "khatpat", "original_ip", "ai", "cutout", "rigged"],
        "asset_class": "rigged_2d_cutout",
        "provenance": {
            "origin": "procedural", "generator": "scripts/make_khatpat_characters.py",
            "model": None, "prompt": None, "seed": None, "source": None, "created": "2026-12-29",
        },
        "licence": {
            "name": "AMS Original - Khatpat (Abundance India)", "commercial_use": True,
            "attribution_required": False,
            "notes": "Original character drawn procedurally inside AMS; no third-party assets.",
        },
        "files": {"identity": "identity.json", "rig": "rig.json",
                  "poses": "poses.json", "layers": "layers"},
    }
    for name, data in (("identity.json", identity), ("rig.json", rig), ("poses.json", poses)):
        (asset_dir / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                                      encoding="utf-8", newline="\n")
    library.write_asset(asset_dir, manifest)
    asset = library.validate_asset(asset_dir)
    sheet = rig2d.pose_sheet(
        asset["path"], ["neutral", "curious", "lecture", "think", "startled", "cheer"],
        ["neutral", "curious", "confident", "thinking", "surprised", "delighted"],
        transform={"x": 230, "y": 470, "scale": 0.92}, cell=(460, 560),
        background=(236, 226, 205),
    )
    sheet.save(asset_dir / "renders" / "pose_sheet.png", optimize=False)
    return asset_dir


# =========================================================================== KHURACH
KHURACH_ID = "chr_khurach_01"
K = {
    "ink": rgba("#3A1810"),
    "rust_hi": rgba("#EE8A4C"),
    "rust": rgba("#C9562A"),
    "rust_lo": rgba("#8E3418"),
    "rust_dark": rgba("#6B2712"),
    "amber": rgba("#F2A55F"),
    "belly": rgba("#F6BE85"),
    "belly_line": rgba("#C56A32"),
    "tip": rgba("#FFE2BE"),
    "mask": rgba("#2A1A23"),
    "mask_hi": rgba("#4B303D"),
    "mask_ink": rgba("#140A10"),
    "mask_bolt": rgba("#8A5A4A"),
    "eye": rgba("#FFE9C4"),
    "pupil": rgba("#2A1208"),
}


def build_khurach():
    asset_dir = library.LIBRARY_ROOT / KHURACH_ID
    layers = asset_dir / "layers"
    layers.mkdir(parents=True, exist_ok=True)
    (asset_dir / "renders").mkdir(parents=True, exist_ok=True)
    for stale in layers.glob("*.png"):
        stale.unlink()

    # ------------------------------------------------------------------ body (300 x 270)
    BW, BH = 300, 270
    body = new_canvas(BW, BH)
    d = ImageDraw.Draw(body)
    # single short rounded crest fin on top (not an ear)
    rrect(d, (128, 22, 172, 78), 20, K["rust_dark"])
    rrect(d, (134, 28, 158, 72), 12, K["rust"])
    rrect(d, (138, 32, 148, 66), 5, K["rust_hi"])
    rrect(d, (128, 22, 172, 78), 20, outline=K["ink"], width=3.5)
    # pebble-like pod body: wide rounded base, narrower shoulders
    d2 = body.copy()
    rrect(ImageDraw.Draw(d2), (44, 58, 256, 250), 96, K["rust"])
    body = d2
    body = gradient_layer(body, lambda md: rrect(md, (44, 58, 256, 250), 96, 255),
                          K["rust_hi"], K["rust_lo"], 58, 250)
    d = ImageDraw.Draw(body)
    # side shading crescent
    rrect(d, (198, 88, 246, 226), 24, rgba("#7A2C14", 70))
    # lighter top highlight
    rrect(d, (74, 68, 150, 80), 6, rgba("#FFC08A", 150))
    rrect(d, (44, 58, 256, 250), 96, outline=K["ink"], width=3.5)
    # belly plate with three segment lines and two rivets
    rrect(d, (112, 142, 188, 232), 30, K["belly"])
    for y in (166, 190, 214):
        capsule(d, (124, y), (176, y), 2.5, K["belly_line"])
    rrect(d, (112, 142, 188, 232), 30, outline=K["ink"], width=3)
    for cx in (96, 204):
        ell(d, (cx - 5, 170, cx + 5, 180), K["rust_dark"])
        ell(d, (cx - 5, 204, cx + 5, 214), K["rust_dark"])
    save_layer(body, layers, "body.png")

    # ------------------------------------------------------------------ mask slot (300 x 270)
    def mask_base(eye_fn):
        im = new_canvas(BW, BH)
        dd = ImageDraw.Draw(im)
        rrect(dd, (54, 76, 246, 140), 32, K["mask"])
        rrect(dd, (64, 82, 236, 90), 4, K["mask_hi"])
        rrect(dd, (154, 128, 196, 134), 3, rgba("#1B0F16", 180))
        rrect(dd, (54, 76, 246, 140), 32, outline=K["mask_ink"], width=3.5)
        ell(dd, (60, 104, 72, 116), K["mask_bolt"])
        ell(dd, (228, 104, 240, 116), K["mask_bolt"])
        eye_fn(dd)
        return im

    def k_pupil(dd, x, y, r):
        ell(dd, (x - r, y - r, x + r, y + r), K["pupil"])
        ell(dd, (x - r * 0.55, y - r * 0.8, x - r * 0.05, y - r * 0.25), rgba("#FFFFFF", 235))

    def k_open(dd):
        for cx, px in ((112, 114), (188, 190)):
            rrect(dd, (cx - 18, 92, cx + 18, 124), 16, K["eye"])
            k_pupil(dd, px, 108, 7.5)
    def k_curious(dd):
        ell(dd, (92, 90, 128, 126), K["eye"]); k_pupil(dd, 113, 109, 7)
        ell(dd, (176, 98, 202, 124), K["eye"]); k_pupil(dd, 190, 112, 4.5)
        capsule(dd, (94, 84), (122, 78), 3, K["amber"])
    def k_happy(dd):
        arc(dd, (92, 96, 130, 132), 200, 340, 6, K["eye"])
        arc(dd, (170, 96, 208, 132), 200, 340, 6, K["eye"])
    def k_squint(dd):
        for cx, px in ((112, 116), (188, 192)):
            rrect(dd, (cx - 19, 104, cx + 19, 126), 10, K["eye"])
            rrect(dd, (cx - 21, 92, cx + 21, 108), 6, K["mask"])
            k_pupil(dd, px, 115, 5)
        capsule(dd, (86, 88), (128, 96), 3.5, K["amber"])
        capsule(dd, (172, 96), (214, 88), 3.5, K["amber"])
    def k_wide(dd):
        for cx, px in ((112, 112), (188, 188)):
            ell(dd, (cx - 21, 86, cx + 21, 128), K["eye"])
            k_pupil(dd, px, 107, 5)
    def k_wink(dd):
        rrect(dd, (94, 92, 130, 124), 16, K["eye"]); k_pupil(dd, 114, 108, 7.5)
        arc(dd, (168, 94, 208, 132), 200, 340, 6, K["eye"])
    for name, fn in (("open", k_open), ("curious", k_curious), ("happy", k_happy),
                     ("squint", k_squint), ("wide", k_wide), ("wink", k_wink)):
        save_layer(mask_base(fn), layers, f"eyes_{name}.png")

    # ------------------------------------------------------------------ front claws (viewer-left; right is mirrored)
    # Canvas 200 x 200, shoulder pivot at (152, 155). A short arm sweeps up-left
    # to a big rounded palm with two open pincer fingers pointing upward.
    CW, CH = 200, 200
    shoulder = (152, 155)
    arm_pts = bezier((152, 157), (126, 120), (98, 122), 22)
    sil = new_canvas(CW, CH)
    sd = ImageDraw.Draw(sil)
    stroke_path(sd, arm_pts, 41, 46, (255, 255, 255, 255))
    ell(sd, (36, 76, 132, 168), (255, 255, 255, 255))
    claw = gradient_alpha(sil.getchannel("A"), (CW, CH), K["rust_hi"], K["rust_lo"], 76, 168)
    d = ImageDraw.Draw(claw)
    # shaded underside of the palm
    ell(d, (48, 112, 126, 166), rgba("#8E3418", 80))
    # open pincer fingers: dark rim first, then amber body and a soft inner light
    outer = bezier((60, 100), (20, 58), (42, 14), 26)
    inner = bezier((108, 96), (124, 48), (86, 14), 26)
    for pts, r0, r1 in ((outer, 23, 10), (inner, 22, 9)):
        stroke_path(d, pts, r0 + 3.5, r1 + 3.5, K["ink"])
        stroke_path(d, pts, r0, r1, K["amber"])
        stroke_path(d, pts, r0 * 0.36, r1 * 0.36, rgba("#FFD2A0", 150))
    # pale pincer tips
    for cx, cy in ((42, 13), (86, 13)):
        ell(d, (cx - 15, cy - 14, cx + 15, cy + 14), K["ink"])
        ell(d, (cx - 12, cy - 11, cx + 12, cy + 11), K["tip"])
        ell(d, (cx - 6, cy - 6, cx - 1, cy - 1), rgba("#FFFFFF", 170))
    # palm silhouette + knuckle rivets
    ell(d, (36, 76, 132, 168), outline=K["ink"], width=sc(3.5))
    ell(d, (70, 132, 88, 150), K["rust_dark"])
    ell(d, (94, 142, 108, 156), K["rust_dark"])
    save_layer(claw, layers, "claw_upper.png")

    upper_r, upper_r_pivot = mirror(claw, shoulder)
    save_layer(upper_r, layers, "claw_upper_r.png")

    # ------------------------------------------------------------------ curled tail (3 chained segments)
    # All three layers share a 180 x 210 design space. With zero rotations they
    # overlay into one compact spiral tail beside the body; poses rotate the
    # chain to sway and curl it.
    TW, TH = 180, 210
    tail_base_pts = bezier((16, 188), (58, 186), (86, 146), 26)
    tail_mid_pts = bezier((72, 160), (118, 148), (124, 104), 24)
    tail_tip_pts = bezier((118, 112), (138, 54), (92, 44), 24)
    tail_hook_pts = bezier((92, 44), (56, 40), (62, 80), 18)

    def tail_bands(d, pts, indices, half, colour):
        for idx in indices:
            x, y = pts[idx]
            nx, ny = pts[idx + 1][0] - pts[idx - 1][0], pts[idx + 1][1] - pts[idx - 1][1]
            ln = max(1e-6, (nx * nx + ny * ny) ** 0.5)
            ux, uy = -ny / ln, nx / ln
            capsule(d, (x - ux * half, y - uy * half), (x + ux * half, y + uy * half), 4.0, colour)

    tb = new_canvas(TW, TH)
    d = ImageDraw.Draw(tb)
    stroke_path(d, tail_base_pts, 27, 24, K["ink"])
    stroke_path(d, tail_base_pts, 23, 20, K["rust"])
    tail_bands(d, tail_base_pts, (8, 14, 20), 16, K["amber"])
    hx0, hy0 = tail_base_pts[24]
    ell(d, (hx0 - 5, hy0 - 5, hx0 + 5, hy0 + 5), K["rust_dark"])
    save_layer(tb, layers, "tail_base.png")

    tm = new_canvas(TW, TH)
    d = ImageDraw.Draw(tm)
    stroke_path(d, tail_mid_pts, 24, 20, K["ink"])
    stroke_path(d, tail_mid_pts, 20, 17, K["rust"])
    tail_bands(d, tail_mid_pts, (6, 12, 18), 14, K["amber"])
    save_layer(tm, layers, "tail_mid.png")

    tt = new_canvas(TW, TH)
    d = ImageDraw.Draw(tt)
    stroke_path(d, tail_hook_pts, 17, 12, K["ink"])
    stroke_path(d, tail_tip_pts, 21, 17, K["ink"])
    stroke_path(d, tail_hook_pts, 14, 9, K["amber"])
    stroke_path(d, tail_tip_pts, 17, 13, K["rust"])
    tail_bands(d, tail_tip_pts, (6, 12, 18), 12, K["amber"])
    # pale bulb at the very tip of the hook
    hx, hy = tail_hook_pts[-1]
    ell(d, (hx - 15, hy - 15, hx + 15, hy + 15), K["ink"])
    ell(d, (hx - 12, hy - 12, hx + 12, hy + 12), K["tip"])
    ell(d, (hx - 7, hy - 7, hx - 1, hy - 1), rgba("#FFFFFF", 160))
    save_layer(tt, layers, "tail_tip.png")

    # ------------------------------------------------------------------ feet (70 x 44), pivot (35, 28)
    foot = new_canvas(70, 44)
    d = ImageDraw.Draw(foot)
    rrect(d, (6, 10, 64, 40), 15, K["rust_dark"])
    rrect(d, (6, 10, 64, 40), 15, outline=K["ink"], width=3)
    capsule(d, (44, 20), (44, 34), 2, K["ink"])
    capsule(d, (54, 20), (54, 34), 2, K["ink"])
    save_layer(foot, layers, "foot.png")
    foot_r, foot_r_pivot = mirror(foot, (35, 28))
    save_layer(foot_r, layers, "foot_r.png")

    def part(pid, file, parent, pivot, offset, z):
        return {"id": pid, "file": file, "parent": parent, "pivot": list(pivot),
                "offset": list(offset), "z": z}

    rig = {
        "schema": library.RIG_SCHEMA,
        "space": {"units": "rig_px", "origin": "root at body bottom centre"},
        "parts": [
            part("foot_l", "layers/foot.png", "root", (35, 28), (-56, -6), 8),
            part("foot_r", "layers/foot_r.png", "root", foot_r_pivot, (56, -6), 9),
            part("tail_base", "layers/tail_base.png", "body", (16, 188), (88, -39), 12),
            part("tail_mid", "layers/tail_mid.png", "tail_base", (72, 160), (56, -28), 13),
            part("tail_tip", "layers/tail_tip.png", "tail_mid", (118, 112), (46, -48), 14),
            part("body", "layers/body.png", "root", (150, 245), (0, 0), 30),
            part("claw_l", "layers/claw_upper.png", "body", shoulder, (-58, -53), 40),
            part("claw_r", "layers/claw_upper_r.png", "body", upper_r_pivot, (58, -53), 42),
        ],
        "slots": {
            "eyes": {
                "parent": "body", "pivot": [150, 245], "offset": [0, 0], "z": 34,
                "variants": {name: {"file": f"layers/eyes_{name}.png"}
                             for name in ("open", "curious", "happy", "squint", "wide", "wink")},
            },
        },
        "expressions": {
            "open": {"eyes": "open"}, "curious": {"eyes": "curious"},
            "happy": {"eyes": "happy"}, "focus": {"eyes": "squint"},
            "surprised": {"eyes": "wide"}, "sly": {"eyes": "wink"},
        },
    }
    # Shoulder offsets put each claw pivot at body-canvas (92, 192); the body
    # pivot (150, 245) is the root, so offset = (92-150, 192-245). Positive
    # rotation raises the viewer-left claw toward the face; the mirrored right
    # claw uses the opposite sign. Tail segments chain so zero rotations rebuild
    # the shared 180 x 210 tail drawing.

    def pose(expression, root, parts):
        return {"expression": expression, "root": {"rotation": root}, "parts": parts}

    poses = {
        "schema": library.POSES_SCHEMA,
        "poses": {
            "neutral": pose("open", 0.0, {}),
            "curious": pose("curious", 1.5, {
                "body": {"rotation": 1.5},
                "claw_l": {"rotation": 14.0}, "claw_r": {"rotation": -6.0},
                "tail_base": {"rotation": -4.0}, "tail_mid": {"rotation": -8.0},
                "tail_tip": {"rotation": -10.0},
            }),
            "tinker": pose("focus", 3.0, {
                "body": {"rotation": 3.0},
                "claw_l": {"rotation": 34.0}, "claw_r": {"rotation": -10.0},
                "tail_base": {"rotation": -6.0}, "tail_mid": {"rotation": -10.0},
                "tail_tip": {"rotation": -14.0},
            }),
            "excited": pose("happy", -2.5, {
                "body": {"rotation": -2.0},
                "claw_l": {"rotation": 26.0}, "claw_r": {"rotation": -26.0},
                "tail_base": {"rotation": 4.0}, "tail_mid": {"rotation": 8.0},
                "tail_tip": {"rotation": 10.0},
            }),
            "sneaky": pose("sly", 4.0, {
                "body": {"rotation": 4.0},
                "claw_l": {"rotation": 30.0}, "claw_r": {"rotation": -16.0},
                "tail_base": {"rotation": -8.0}, "tail_mid": {"rotation": -12.0},
                "tail_tip": {"rotation": -16.0},
            }),
            "startled": pose("surprised", -3.0, {
                "body": {"rotation": -2.0, "offset": [0, -8]},
                "claw_l": {"rotation": 20.0}, "claw_r": {"rotation": -20.0},
                "tail_base": {"rotation": 6.0}, "tail_mid": {"rotation": 10.0},
                "tail_tip": {"rotation": 14.0},
            }),
        },
    }
    identity = {
        "schema": library.IDENTITY_SCHEMA,
        "character_id": KHURACH_ID,
        "summary": "Khurach: a small, compact rust-orange original species with a dark facial mask, two oversized expressive front claws and a distinctive curled segmented tail.",
        "traits": {
            "form": "compact pebble-pod body, two large pincer claws, three-segment curled tail, two stub feet, single rounded crest fin",
            "face": "dark visor-like facial mask with warm cream eyes; no snout, ears, whiskers or fur",
            "personality": "curious, mischievous, brave, impatient; opens things to discover how they work",
            "species": "original fictional species (Khatpat universe); not a fox, cat, dog or other animal",
        },
        "palette": {
            "rust_highlight": "#EE8A4C", "rust": "#C9562A", "rust_deep": "#8E3418",
            "amber": "#F2A55F", "belly": "#F6BE85", "claw_tip": "#FFE2BE",
            "mask": "#2A1A23", "mask_highlight": "#4B303D", "eye": "#FFE9C4", "ink": "#3A1810",
        },
        "proportions": {
            "body": "300 x 270", "claw": "200 x 200 each (palm + two open pincer fingers)",
            "tail": "180 x 210 shared space, three chained layers", "total_height_units": 270,
        },
        "invariants": [
            "compact rust-orange body with lighter segmented belly plate",
            "dark visor-like mask with warm cream eyes",
            "two oversized front pincer claws (pale tips), larger than the feet",
            "three-segment curled tail behind the body",
            "no ears, snout, whiskers, fur, or familiar-animal silhouette",
        ],
    }
    manifest = {
        "schema": library.SCHEMA, "id": KHURACH_ID, "type": "character", "version": "1.0.0",
        "name": "Khurach",
        "tags": ["character", "khatpat", "original_ip", "original_species", "cutout", "rigged"],
        "asset_class": "rigged_2d_cutout",
        "provenance": {
            "origin": "procedural", "generator": "scripts/make_khatpat_characters.py",
            "model": None, "prompt": None, "seed": None, "source": None, "created": "2026-12-29",
        },
        "licence": {
            "name": "AMS Original - Khatpat (Abundance India)", "commercial_use": True,
            "attribution_required": False,
            "notes": "Original character drawn procedurally inside AMS; no third-party assets.",
        },
        "files": {"identity": "identity.json", "rig": "rig.json",
                  "poses": "poses.json", "layers": "layers"},
    }
    for name, data in (("identity.json", identity), ("rig.json", rig), ("poses.json", poses)):
        (asset_dir / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                                      encoding="utf-8", newline="\n")
    library.write_asset(asset_dir, manifest)
    asset = library.validate_asset(asset_dir)
    sheet = rig2d.pose_sheet(
        asset["path"], ["neutral", "curious", "tinker", "excited", "sneaky", "startled"],
        ["open", "curious", "happy", "focus", "surprised", "sly"],
        transform={"x": 205, "y": 500, "scale": 0.95}, cell=(460, 560),
        background=(236, 226, 205),
    )
    sheet.save(asset_dir / "renders" / "pose_sheet.png", optimize=False)
    return asset_dir


def main(argv):
    wanted = [arg.lower() for arg in argv[1:]] or ["ratta", "khurach"]
    for name, builder in (("ratta", build_ratta), ("khurach", build_khurach)):
        if name in wanted:
            path = builder()
            print(f"asset: {path}")
            print(f"hash:  {library.asset_hash(path)}")
            print(f"sheet: {path / 'renders' / 'pose_sheet.png'}")


if __name__ == "__main__":
    main(sys.argv)
