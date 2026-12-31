"""M5 - Episode 04 art plates, brand intro layers, animatic placeholders, contact sheets.

No video is rendered here: this module only draws PNG assets.
"""
from __future__ import annotations

import math
import random
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import ART, BUILD, CAPTIONS, PROJECT, REPO, W, H, load_spec, dump_json  # noqa: E402
from art_common import (INK, P, E, R, L, vgrad, glow, vignette, grain, rgb, shade, mix, draw_bust,
                        draw_figure, draw_glass, draw_plate_food, draw_watch, draw_leaf, draw_flower,
                        draw_clock_face, draw_machine, draw_sphinx, CAST)  # noqa: E402
from art_sets import (new_img, soft_ellipse, bokeh, fire, room_wide, room_base, room_table, room_chair,
                      portrait, bg_room_blur, bg_lab_blur, bg_stream_blur, bg_lawn_blur)  # noqa: E402

TEXT = ART / "text"
PLATES = ART / "plates"
ANIMATIC = ART / "animatic"
BRAND = ART / "brand"
SPHINX = None


def paste_text(img: Image.Image, name: str, cx: int, cy: int, scale: float = 1.0, alpha: float = 1.0,
               rotate: float = 0.0, crop_to_alpha: bool = True):
    p = TEXT / f"{name}.png"
    if not p.exists():
        raise FileNotFoundError(p)
    sp = Image.open(p).convert("RGBA")
    if crop_to_alpha:
        bbox = sp.getbbox()
        if bbox:
            sp = sp.crop(bbox)
    if scale != 1.0:
        sp = sp.resize((max(1, int(sp.width * scale)), max(1, int(sp.height * scale))), Image.Resampling.LANCZOS)
    if rotate:
        sp = sp.rotate(rotate, expand=True, resample=Image.BICUBIC)
    if alpha < 1.0:
        sp.putalpha(sp.getchannel("A").point(lambda v: int(v * alpha)))
    img.alpha_composite(sp, (int(cx - sp.width / 2), int(cy - sp.height / 2)))


def finish(img: Image.Image, seed: int = 1) -> Image.Image:
    out = img.convert("RGB")
    grain(out, 3.5, seed)
    return out


# ================================================================== S01
def s01_01():
    img = new_img("#3A1F16", "#120A08")
    d = ImageDraw.Draw(img)
    # table wood surface with bokeh fire far back
    vgrad(img, "#1A0F0B", "#3A2016", (0, 0, W, 520))
    glow(img, 1180, 300, 500, "#FF9A3C", 0.55)
    bokeh(img, 22, seed=4, colour="#FFB45A", area=(700, 40, 1900, 700), rmax=60, alpha=80)
    P(d, [(0, 640), (W, 600), (W, H), (0, H)], "#4A2A1A", INK, 6)
    P(d, [(0, 640), (W, 600), (W, 622), (0, 664)], "#6E4326", "#2B1810", 3)
    for i in range(8):
        y = 690 + i * 52
        L(d, [(0, y), (W, y - 26)], "#3A2016", 3)
    # glass huge at right-centre
    draw_glass(img, 1130, 600, 3.05, wine=True, level=0.56)
    # ripple rings on surface
    for rx, ry, a in [(190, 28, 210), (300, 44, 130), (380, 56, 80)]:
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        ld.ellipse([1130 - rx, 380 - ry, 1130 + rx, 380 + ry], outline=(255, 225, 210, a), width=5)
        img.alpha_composite(layer)
    glow(img, 800, 900, 380, "#FF7A3C", 0.2)
    vignette(img, 0.5)
    return finish(img, 11)


def s01_02():
    return finish(room_wide(door_open=True, guests=[("psychologist", 310, "normal"), ("medical_man", 500, "normal"),
                                                    ("editor", 700, "normal"), ("filby", 900, "normal"),
                                                    ("narrator", 1100, "normal")],
                            expressions={"psychologist": "surprised", "medical_man": "surprised", "editor": "surprised",
                                         "filby": "surprised", "narrator": "worry"},
                            mouths={"psychologist": "open", "medical_man": "small", "editor": "small", "filby": "open", "narrator": "small"},
                            tt_door="dishevelled", fire_intensity=1.0), 12)


def s01_03():
    img = new_img("#22364E", "#0D1118")
    d = ImageDraw.Draw(img)
    # doorway frame around TT
    R(d, (520, 40, 1400, H + 20), "#3A231A", INK, 8)
    vgrad(img, "#3E5873", "#16222F", (556, 80, 1364, H))
    glow(img, 960, 700, 700, "#6A9AD0", 0.45)
    # floor line
    P(d, [(556, 980), (1364, 980), (1500, H), (420, H)], "#2A3642", INK, 5)
    # TT full figure, transfers standing in doorway (medium, feet to face)
    draw_figure(img, 960, 1000, 880, "tt", variant="dishevelled", pose="limp", mouth="small", expr="shaken")
    # cold spill on edges
    vignette(img, 0.48)
    return finish(img, 13)


def s01_04():
    img = bg_room_blur(side="left", dark=True)
    draw_bust(img, 560, 500, 2.15, "medical_man", expr="surprised", mouth="open")
    draw_bust(img, 1360, 520, 2.15, "filby", expr="surprised", mouth="small")
    # soft crossfade seam in the middle
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.rectangle([930, 0, 990, H], fill=(12, 8, 7, 200))
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(18)))
    vignette(img, 0.4)
    return finish(img, 14)


def s01_05():
    img = bg_room_blur(side="left")
    # TT close-up on right half, fire bokeh left
    draw_bust(img, 1340, 520, 2.9, "tt", expr="shaken", mouth="small", variant="dishevelled")
    vignette(img, 0.42)
    return finish(img, 15)


# ================================================================== S02 brand
def s02_01():
    img = Image.new("RGBA", (W, H), (30, 27, 23, 255))
    # subtle radial warm sheen behind mark
    glow(img, 960, 440, 620, "#8A6A32", 0.28)
    logo = Image.open(REPO / "assets" / "brand" / "logo_gold.png").convert("RGBA")
    target = 520
    logo = logo.resize((target, target), Image.Resampling.LANCZOS)
    img.alpha_composite(logo, ((W - target) // 2, 110))
    # faint gold rule
    d = ImageDraw.Draw(img)
    L(d, [(760, 700), (1160, 700)], (214, 164, 84, 180), 3)
    vignette(img, 0.35)
    return finish(img, 21)


def brand_layers():
    """Static layers for the reusable 7 s ident (renderer animates them)."""
    BRAND.mkdir(parents=True, exist_ok=True)
    base = Image.new("RGBA", (W, H), (30, 27, 23, 255))
    glow(base, 960, 430, 640, "#8A6A32", 0.30)
    base.convert("RGB").save(BRAND / "brand_bg.png")
    logo = Image.open(REPO / "assets" / "brand" / "logo_gold.png").convert("RGBA")
    logo = logo.resize((520, 520), Image.Resampling.LANCZOS)
    logo_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    logo_layer.alpha_composite(logo, ((W - 520) // 2, 90))
    logo_layer.save(BRAND / "brand_logo.png")
    # text placement layers (each 1920x1080 transparent, ready to fade/wipe in ffmpeg)
    def place(name, out, cx, cy, scale=1.0):
        p = TEXT / f"{name}.png"
        sp = Image.open(p).convert("RGBA")
        bb = sp.getbbox()
        if bb:
            sp = sp.crop(bb)
        if scale != 1.0:
            sp = sp.resize((int(sp.width * scale), int(sp.height * scale)), Image.Resampling.LANCZOS)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        lay.alpha_composite(sp, (int(cx - sp.width / 2), int(cy - sp.height / 2)))
        lay.save(BRAND / out)
    place("brand_title1", "brand_line1_studio.png", 960, 700)
    place("brand_present", "brand_line2_present.png", 960, 782, 0.95)
    place("brand_present", "brand_line2b_present_left.png", 640, 760, 0.9)
    place("brand_series", "brand_line3_series.png", 1010, 700, 1.0)
    place("brand_title3", "brand_line4_title.png", 960, 858, 1.0)
    place("ep_label", "brand_line4_episode.png", 760, 700, 0.9)
    place("brand_title3", "brand_line4_title_right.png", 1070, 700, 1.0)
    metadata = {
        "duration_s": 7.0, "fps": 30, "background": "#1E1B17",
        "logo": "assets/brand/logo_gold.png (unchanged, 520x520, alpha mask reveal left-to-right along infinity path)",
        "timeline": [
            {"t0": 0.0, "t1": 2.5, "layer": "brand_logo.png", "motion": "wipe-reveal left to right (mask x 0->full), scale 0.96->1.00"},
            {"t0": 2.5, "t1": 4.5, "layer": "brand_line1_studio.png", "motion": "fade in + tracking settle"},
            {"t0": 4.5, "t1": 7.0, "layer": "brand_line3_series.png", "motion": "fade in; one gold sheen at 4.5 s"},
            {"t0": 5.0, "t1": 7.0, "layer": "brand_line4_episode.png + brand_line4_title_right.png", "motion": "fade in; title 'आठ दिन'"},
            {"t0": 6.6, "t1": 7.0, "layer": "brand_logo.png", "motion": "sheen wipe into fireplace flame of S03 (transition)"},
        ],
        "sound": "three rising felt-piano notes (brand motif) + shimmer, resolved by 6.0 s",
    }
    dump_json(BRAND / "brand_layers.json", metadata)


# ================================================================== S03
def s03_01():
    return finish(room_wide(door_open=False, fire_intensity=1.05, lamp_level=1.15,
                            guests=[("psychologist", 310, "normal"), ("medical_man", 500, "normal"),
                                    ("editor", 700, "normal"), ("filby", 900, "normal"), ("narrator", 1100, "normal")],
                            mouths={"filby": "smile", "medical_man": "line"}), 31)


def s03_02():
    img = bg_room_blur(side="right")
    d = ImageDraw.Draw(img)
    # hand from right holding folded note
    P(d, [(1080, 560), (1500, 470), (1870, 520), (1920, 900), (1500, 1000), (1120, 930)], "#C99A78", INK, 7)
    P(d, [(1080, 560), (1220, 540), (1260, 760), (1120, 930)], "#A97C5E", INK, 5)
    # paper (slightly rotated layer)
    paper = Image.new("RGBA", (980, 760), (0, 0, 0, 0))
    pd = ImageDraw.Draw(paper)
    P(pd, [(40, 60), (930, 30), (950, 700), (60, 720)], "#F3EAD6", INK, 7)
    P(pd, [(40, 60), (930, 30), (930, 64), (42, 96)], "#E2D6BC", "#8C7F6A", 3)
    # fold crease
    L(pd, [(60, 390), (945, 360)], "#C9BCA2", 4)
    doc = Image.open(TEXT / "note_text.png").convert("RGBA")
    bb = doc.getbbox()
    if bb:
        doc = doc.crop(bb)
    paper.alpha_composite(doc, (120, 90))
    paper = paper.rotate(5, expand=True, resample=Image.BICUBIC)
    img.alpha_composite(paper, (300, 150))
    # thumb over paper
    E(d, (1180, 520, 1330, 690), "#D2A079", INK, 6)
    bokeh(img, 12, seed=9, colour="#FFB45A", area=(0, 0, 900, 500), rmax=46, alpha=70)
    vignette(img, 0.4)
    return finish(img, 32)


def s03_03():
    img = bg_room_blur(side="right")
    draw_bust(img, 660, 520, 1.95, "filby", expr="laugh", mouth="laugh")
    draw_bust(img, 1250, 520, 1.95, "psychologist", expr="stern", mouth="small")
    # Filby lifts a spoon; second ghost in sleeve
    d = ImageDraw.Draw(img)
    L(d, [(830, 900), (1010, 640)], "#C9C4BA", 22)
    E(d, (965, 600, 1070, 690), "#D8D3C9", INK, 5)
    L(d, [(860, 880), (960, 760)], "#8E8A82", 6)
    # hidden spoon ghost near his sleeve
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.line([(900, 880), (1040, 760)], fill=(220, 220, 220, 80), width=14)
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(4)))
    vignette(img, 0.38)
    return finish(img, 33)


def s03_04():
    img = bg_room_blur(side="left")
    # OTS: Filby's shoulder and back of head, left foreground, dark
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw_bust(layer, 300, 380, 3.0, "filby", expr="neutral", mouth="line")
    arr = np.asarray(layer).astype(np.float32)
    arr[..., :3] *= 0.35
    img.alpha_composite(Image.fromarray(arr.astype(np.uint8), "RGBA"))
    draw_bust(img, 1260, 480, 2.0, "editor", expr="stern", mouth="small")
    # fork laid down on table edge foreground
    d = ImageDraw.Draw(img)
    L(d, [(1080, 980), (1500, 940)], "#C9C4BA", 14)
    for k in range(4):
        L(d, [(1500, 940 - k * 6), (1580, 926 - k * 6)], "#C9C4BA", 8)
    vignette(img, 0.4)
    return finish(img, 34)


def s03_05():
    img = bg_room_blur(side="right")
    draw_bust(img, 560, 520, 1.75, "medical_man", expr="neutral", mouth="open")
    draw_bust(img, 1330, 520, 1.75, "editor", expr="worry", mouth="small")
    d = ImageDraw.Draw(img)
    # three lines drawn in the air + fourth with watch chain
    gold = "#F0D08A"
    for i, (x, y1, y2) in enumerate([(840, 300, 300), (840, 420, 420), (840, 600, 600)]):
        L(d, [(x, 330), (x + 110, 300)], gold, 9)
        E(d, (x - 10, 320, x + 14, 344), gold, INK, 2)
    L(d, [(940, 610), (1060, 520)], "#E8E2D2", 9)
    E(d, (930, 600, 980, 650), "#C9A24E", INK, 3)
    for k in range(7):
        a = k * 0.9
        E(d, (1010 + k * 10, 540 + math.sin(a) * 16, 1024 + k * 10, 554 + math.sin(a) * 16), "#C9A24E", INK, 2)
    vignette(img, 0.4)
    return finish(img, 35)


def s03_06():
    img = bg_room_blur(side="left")
    draw_bust(img, 900, 500, 2.25, "filby", expr="laugh", mouth="laugh")
    # raised glass to the empty chair
    draw_glass(img, 1380, 600, 1.25, wine=True, level=0.6, tilt=-14)
    # suggestion of arm sleeve
    d = ImageDraw.Draw(img)
    P(d, [(1040, 760), (1240, 720), (1300, 860), (1100, 960)], "#3F5A3F", INK, 8)
    vignette(img, 0.38)
    return finish(img, 36)


def s03_07():
    img = bg_room_blur(side="right", dark=True)
    # dark passage behind him on the left
    d = ImageDraw.Draw(img)
    R(d, (140, 240, 500, 900), "#0D0908", INK, 8)
    glow(img, 320, 560, 240, "#3A4E6A", 0.25)
    draw_bust(img, 1240, 520, 2.55, "narrator", expr="worry", mouth="line")
    vignette(img, 0.45)
    return finish(img, 37)


# ================================================================== S04
def s04_01():
    return finish(room_wide(door_open=False, fire_intensity=0.95, editor_fg=True,
                            guests=[("psychologist", 310, "normal"), ("medical_man", 500, "normal"),
                                    ("editor", 700, "normal"), ("filby", 900, "normal"), ("narrator", 1100, "normal")],
                            extra_tt_walk=(560, "dishevelled", "limp"),
                            mouths={"medical_man": "small", "filby": "small"}), 41)


def s04_02():
    img = bg_room_blur(side="left")
    draw_bust(img, 960, 520, 2.25, "tt", expr="tired", mouth="small", variant="dishevelled")
    draw_glass(img, 1330, 760, 1.15, wine=True, level=0.28)
    vignette(img, 0.38)
    return finish(img, 42)


def s04_03():
    return finish(room_wide(door_open=False, fire_intensity=1.0,
                            guests=[("medical_man", 640, "normal"), ("editor", 830, "normal"), ("filby", 1010, "normal"),
                                    ("narrator", 1160, "normal")],
                            extra_tt_walk=(360, "dishevelled", "limp"),
                            expressions={"medical_man": "stern"}, mouths={"medical_man": "small"}), 43)


def s04_04():
    img = bg_room_blur(side="right")
    draw_bust(img, 700, 520, 2.0, "editor", expr="smirk", mouth="laugh")
    draw_bust(img, 1240, 520, 2.0, "filby", expr="laugh", mouth="laugh")
    d = ImageDraw.Draw(img)
    # headline mimed in the air (thin gold strokes)
    L(d, [(880, 300), (1100, 280)], "#F0D08A", 8)
    L(d, [(890, 350), (1080, 334)], "#F0D08A", 6)
    vignette(img, 0.4)
    return finish(img, 44)


def s04_05():
    img = bg_room_blur(side="right")
    # TT washed, eating hungrily above; plate of mutton in foreground (tilt-up shot)
    draw_bust(img, 1020, 390, 2.05, "tt", expr="tired", mouth="open", variant="washed")
    draw_plate_food(img, 900, 890, 1.7)
    d = ImageDraw.Draw(img)
    # fork & knife in hands
    L(d, [(560, 860), (720, 930)], "#C9C4BA", 16)
    L(d, [(1300, 860), (1140, 930)], "#C9C4BA", 16)
    vignette(img, 0.36)
    return finish(img, 45)


# ================================================================== S05
def s05_01():
    img = bg_room_blur(side="right")
    # fire between them
    glow(img, 960, 640, 360, "#FF8A3C", 0.55)
    draw_bust(img, 540, 520, 2.0, "tt", expr="stern", mouth="small", variant="washed")
    draw_bust(img, 1380, 520, 2.05, "filby", expr="smirk", mouth="open")
    vignette(img, 0.42)
    return finish(img, 51)


def s05_02():
    img = bg_room_blur(side="right", dark=True)
    d = ImageDraw.Draw(img)
    # TT chin soft in background
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw_bust(layer, 1400, 180, 2.6, "tt", variant="washed", expr="tired", mouth="line")
    layer = layer.filter(ImageFilter.GaussianBlur(7))
    arr = np.asarray(layer).astype(np.float32); arr[..., 3] *= 0.55
    img.alpha_composite(Image.fromarray(arr.astype(np.uint8), "RGBA"))
    d = ImageDraw.Draw(img)
    # two sleeves/arms across frame: Doctor's fingers on TT's wrist
    P(d, [(60, 640), (620, 590), (760, 760), (200, 860)], "#3B3F4A", INK, 9)       # doctor coat sleeve
    P(d, [(620, 610), (900, 640), (980, 760), (720, 790), (640, 720)], "#C99A78", INK, 8)  # doctor hand
    P(d, [(1120, 640), (1800, 600), (1870, 760), (1240, 830)], "#5B2B2A", INK, 9)   # TT sleeve
    P(d, [(1120, 640), (900, 620), (780, 720), (920, 800), (1240, 830)], "#C99A78", INK, 8)  # TT wrist/hand
    for k in range(4):
        E(d, (700 + k * 52, 668 + k * 8, 790 + k * 52, 730 + k * 8), "#D2A079", INK, 5)  # fingers
    # pulse rings
    for r, a in [(60, 180), (110, 120), (165, 70)]:
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(layer).ellipse([820 - r, 700 - r * 0.6, 820 + r, 700 + r * 0.6], outline=(240, 120, 100, a), width=5)
        img.alpha_composite(layer)
    vignette(img, 0.46)
    return finish(img, 52)


def s05_03():
    img = bg_room_blur(side="left")
    draw_bust(img, 960, 500, 2.25, "editor", expr="stern", mouth="open")
    d = ImageDraw.Draw(img)
    # folded arms hint at bottom
    P(d, [(520, 980), (900, 900), (1000, 1040), (600, 1080)], "#2F3D5C", INK, 8)
    P(d, [(1380, 980), (1020, 900), (920, 1040), (1320, 1080)], "#26324C", INK, 8)
    vignette(img, 0.4)
    return finish(img, 53)


def s05_04():
    img = bg_room_blur(side="right", dark=True)
    d = ImageDraw.Draw(img)
    # table surface foreground
    P(d, [(0, 760), (W, 720), (W, H), (0, H)], "#3E2418", INK, 7)
    draw_watch(img, 520, 770, 1.65)
    # TT sleeve with green stain + leaf fragment on the right
    P(d, [(1040, 520), (1760, 430), (1900, 820), (1280, 980), (1010, 860)], "#5B2B2A", INK, 9)
    P(d, [(1040, 520), (1200, 500), (1320, 900), (1200, 980), (1010, 860)], "#3E1C1C", INK, 6)
    P(d, [(1360, 660), (1520, 610), (1580, 720), (1470, 800), (1350, 760)], "#5F8A3A", INK, 5)
    P(d, [(1400, 680), (1500, 650), (1540, 720), (1460, 760)], "#7DA84E", "#2F4A1C", 3)
    draw_leaf(img, 1180, 520, 1.15, angle=-24, colour="#6E9B3F")
    vignette(img, 0.44)
    return finish(img, 54)


def s05_05():
    return finish(portrait("tt", 2.85, 960, 520, expr="stern", mouth="open", variant="washed", bg="room"), 55)


def s05_06():
    return finish(room_wide(door_open=False, fire_intensity=0.85, lamp_level=0.75,
                            guests=[("psychologist", 310, "normal"), ("medical_man", 500, "normal"),
                                    ("editor", 700, "normal"), ("filby", 900, "normal"), ("narrator", 1100, "normal")],
                            tt_seated=("washed", "small", "stern"),
                            expressions={"filby": "stern"}, mouths={"filby": "small"}), 56)


# ================================================================== S06 laboratory
def lab_wide(tt_pos=None, tt_variant="clean", clock_hands=(10, 1), machine_dx=0, ff=1.0,
             housekeeper=False, broken=False, saddle_tt=False, machine_scale=1.0, flash=0.0):
    img = new_img("#8AA6B8", "#26343E")
    # back wall light plaster
    vgrad(img, "#9DB7C6", "#5E7686", (0, 0, W, 760))
    d = ImageDraw.Draw(img)
    # ceiling beams
    for x in range(-40, W, 320):
        P(d, [(x, 0), (x + 150, 0), (x + 90, 80), (x - 40, 80)], "#4A3A2E", INK, 5)
    # high window, screen-right (cool daylight)
    R(d, (1300, 90, 1800, 560), "#2A3A44", INK, 10)
    R(d, (1322, 112, 1778, 538), "#D9EEF8", INK, 5)
    L(d, [(1550, 112), (1550, 538)], "#2A3A44", 12)
    L(d, [(1322, 325), (1778, 325)], "#2A3A44", 12)
    # light shafts
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.polygon([(1322, 112), (1778, 112), (1250, 960), (520, 960)], fill=(215, 238, 250, 46))
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(22)))
    d = ImageDraw.Draw(img)
    # workbench foreground left with tools + apparatus
    P(d, [(0, 780), (700, 760), (800, 900), (0, 940)], "#6A4A32", INK, 7)
    P(d, [(0, 940), (800, 900), (800, 980), (0, 1030)], "#4A3222", INK, 7)
    for i, (x, w, h, col) in enumerate([(80, 26, 120, "#C9C4BA"), (140, 18, 90, "#B9812E"), (220, 40, 60, "#7A8A96"),
                                         (330, 24, 140, "#8A9AA6"), (600, 70, 44, "#3E4A54")]):
        R(d, (x, 760 - h, x + w, 780), col, INK, 4)
    # brass lamp / jar
    E(d, (420, 660, 540, 786), "#C9A24E", INK, 5)
    R(d, (400, 640, 560, 676), "#8E6C2E", INK, 5)
    # floor
    vgrad(img, "#4A5560", "#2A323A", (0, 880, W, H))
    d = ImageDraw.Draw(img)
    for i in range(-5, 12):
        L(d, [(i * 190, 880), (i * 260 - 260, H)], "#333C45", 4)
    # lab clock on back wall (centre-left)
    draw_clock_face(img, 700, 300, 78, clock_hands[0], clock_hands[1])
    # shelves + glassware on back wall right of clock
    for y in (520, 640):
        R(d, (900, y, 1240, y + 16), "#5A4636", INK, 4)
    for i, x in enumerate((930, 990, 1060, 1130, 1190)):
        draw_glass(img, x, 520, 0.5, wine=(i % 2 == 0), level=0.45)
        E(d, (x - 22, 590, x + 22, 640), ["#9FD8E8", "#E0A85A", "#C9E0C0"][i % 3], INK, 3) if i == 1 else None
    # machine centre-right
    mcx = 1110 + machine_dx
    draw_machine(img, mcx, 900, 1.18 * machine_scale, broken=broken, tilt=70 if broken else 0)
    # TT
    if tt_pos:
        x, floor, h = tt_pos
        draw_figure(img, x, floor, h, "tt", variant=tt_variant, pose="stand", mouth="small", expr="excited")
    if saddle_tt:
        # seated TT on saddle (bust above machine)
        draw_bust(img, mcx - 6, 900 - 1.18 * 232 - 10, 0.8 * machine_scale, "tt", variant="clean", expr="excited", mouth="small")
        # hands on levers
        d = ImageDraw.Draw(img)
        E(d, (mcx + 150, 900 - 1.18 * 350, mcx + 200, 900 - 1.18 * 310), "#C99A78", INK, 4)
        E(d, (mcx + 205, 900 - 1.18 * 338, mcx + 250, 900 - 1.18 * 300), "#C99A78", INK, 4)
    if housekeeper:
        # motion-smeared housekeeper shooting across frame left->right
        for k, (hx, alpha) in enumerate([(240, 60), (540, 110), (860, 170), (1180, 140), (1480, 90)]):
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            draw_figure(layer, hx, 900, 520, "housekeeper", variant="normal", pose="stand", mouth="line")
            arr = np.asarray(layer).astype(np.float32); arr[..., 3] *= alpha / 255.0
            layer = Image.fromarray(arr.astype(np.uint8), "RGBA").filter(ImageFilter.GaussianBlur(3 + abs(k - 2)))
            img.alpha_composite(layer)
        d = ImageDraw.Draw(img)
        for k in range(9):
            y = 420 + k * 38
            L(d, [(160, y), (520, y - 30)], (240, 245, 250, 120), 4)
    if flash > 0:
        layer = Image.new("RGBA", (W, H), (255, 255, 255, int(255 * flash)))
        img.alpha_composite(layer)
    vignette(img, 0.36)
    return img


def s06_01():
    return finish(lab_wide(tt_pos=(760, 905, 340), tt_variant="clean", clock_hands=(10, 1)), 61)


def s06_02():
    img = bg_lab_blur()
    d = ImageDraw.Draw(img)
    # bench top
    P(d, [(0, 560), (W, 540), (W, H), (0, H)], "#6A4A32", INK, 8)
    for i in range(5):
        L(d, [(0, 640 + i * 80), (W, 616 + i * 80)], "#4E3422", 4)
    # screws + screwdriver + oil can at centre
    draw_machine(img, 290, 1000, 0.9)
    # oil can
    P(d, [(1290, 610), (1500, 590), (1560, 830), (1300, 850)], "#B9812E", INK, 8)
    P(d, [(1500, 620), (1660, 470), (1690, 500), (1530, 660)], "#C9A24E", INK, 7)
    P(d, [(1250, 830), (1590, 800), (1600, 860), (1260, 890)], "#8E6C2E", INK, 6)
    E(d, (1420, 560, 1460, 590), "#3A2A1A", None, 0)
    # TT hands (clean skin)
    P(d, [(620, 640), (830, 560), (980, 690), (870, 800), (650, 760)], "#C99A78", INK, 8)
    P(d, [(1000, 640), (1210, 590), (1300, 740), (1120, 830), (960, 760)], "#D2A079", INK, 8)
    E(d, (760, 560, 870, 640), "#D2A079", INK, 6)
    E(d, (700, 640, 800, 720), "#C99A78", INK, 6)
    E(d, (1060, 640, 1170, 720), "#D2A079", INK, 6)
    # screwdriver in right hand
    L(d, [(900, 720), (1260, 470)], "#8A9AA6", 16)
    L(d, [(940, 700), (1080, 600)], "#B9812E", 30)
    # tiny screw on machine
    E(d, (292, 860, 322, 886), "#C9C4BA", INK, 4)
    L(d, [(307, 862), (307, 884)], "#4A4A4A", 3)
    vignette(img, 0.36)
    return finish(img, 62)


def s06_03():
    img = lab_wide(clock_hands=(10, 1))
    draw_bust(img, 760, 320, 1.9, "tt", expr="excited", mouth="small", variant="clean")
    # raised hands on the two levers on the right foreground
    d = ImageDraw.Draw(img)
    for k, (lx, tip) in enumerate([(1420, 620), (1600, 650)]):
        P(d, [(lx - 14, 900), (lx + 14, 900), (lx + 10, tip), (lx - 10, tip)], "#8E6C2E", INK, 7)
        E(d, (lx - 24, tip - 60, lx + 24, tip + 4), "#F6F1E6", INK, 7)
        E(d, (lx - 40, tip + 10, lx + 36, tip + 96), "#C99A78", INK, 7)
    vignette(img, 0.38)
    return finish(img, 63)


def s06_04():
    img = bg_lab_blur()
    d = ImageDraw.Draw(img)
    # brass lever panel close-up: two white levers
    P(d, [(260, 760), (1660, 720), (1720, H), (220, H)], "#8E6C2E", INK, 10)
    P(d, [(300, 790), (1630, 752), (1660, 900), (280, 936)], "#C9A24E", INK, 6)
    for k, (lx, tx, ty) in enumerate([(620, 660, 240), (1220, 1300, 210)]):
        P(d, [(lx - 28, 800), (lx + 28, 800), (tx + 16, ty + 60), (tx - 16, ty + 60)], "#3E3428", INK, 8)
        P(d, [(lx - 34, 820), (lx + 34, 820), (tx + 22, ty + 70), (tx - 22, ty + 70)], "#C9A24E", INK, 6)
        E(d, (tx - 62, ty - 70, tx + 62, ty + 80), "#F6F1E6", INK, 9)
        # hand gripping the right lever
        if k == 1:
            E(d, (tx - 90, ty - 10, tx + 90, ty + 140), "#C99A78", INK, 9)
            for f in range(3):
                R(d, (tx - 70 + f * 46, ty - 40, tx - 36 + f * 46, ty + 60), "#D2A079", INK, 5, radius=14)
    # motion arcs
    for r in (160, 240):
        d.arc([1220 - r, 260 - r, 1220 + r, 260 + r], 200, 320, fill=(245, 240, 220, 160), width=8)
    glow(img, 1220, 300, 300, "#FFF2C8", 0.2)
    vignette(img, 0.4)
    return finish(img, 64)


def s06_05():
    img = bg_lab_blur()
    d = ImageDraw.Draw(img)
    # big lab clock reading 10:01 with ghost 3:30 hand overlay
    draw_clock_face(img, 960, 520, 300, 10, 1)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    # ghost 3:30
    L(ld, [(960, 520), (960 + 150, 520 + 86)], (200, 60, 50, 130), 14)
    ld.arc([960 - 290, 520 - 290, 960 + 290, 520 + 290], 0, 180, fill=(200, 60, 50, 90), width=6)
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(2)))
    paste_text(img, "clock_1001", 960, 900, 1.25)
    vignette(img, 0.36)
    return finish(img, 65)


def s06_06():
    return finish(lab_wide(tt_pos=(760, 905, 340), tt_variant="clean", clock_hands=(10, 1),
                           housekeeper=True, saddle_tt=False), 66)


# ================================================================== S07 time stream
def stream_sky(img, phase=0.0, sun=True, moon=False, green=False):
    """phase 0 = day, 0.5 = night; replaces sky area of img."""
    day_top, day_bot = ("#7FB2D6", "#F6D48A") if not green else ("#A8C98A", "#EFE2A8")
    night_top, night_bot = "#101A30", "#2A3A5E"
    if green:
        vgrad(img, "#B7D28E", "#E9DE9E", (0, 0, W, H))
        return

    def blend(pa, pb, t):
        return mix(pa, pb, t)
    # blend day->night by phase cosine
    t = 0.5 - 0.5 * math.cos(phase * 2 * math.pi)
    vgrad(img, blend(day_top, night_top, t), blend(day_bot, night_bot, t))
    d = ImageDraw.Draw(img)
    if sun:
        sx = 200 + ((phase * 1.4) % 1.0) * (W - 400)
        sy = 520 - math.sin(((phase * 1.4) % 1.0) * math.pi) * 380
        glow(img, sx, sy, 260, "#FFE0A0" if t < 0.5 else "#FFB060", 0.7 * (1 - t * 0.6))
        E(d, (sx - 60, sy - 60, sx + 60, sy + 60), "#FFF0C0", "#FFC860", 6)
    if moon:
        mx = 300 + ((phase * 0.8 + 0.3) % 1.0) * (W - 600)
        my = 260 - math.sin(((phase * 0.8 + 0.3) % 1.0) * math.pi) * 120
        E(d, (mx - 46, my - 46, mx + 46, my + 46), "#E8ECF4", "#9AA8C0", 5)
        E(d, (mx - 10, my - 30, mx + 40, my + 24), "#C8D0E0", None, 0) if t > 0.5 else None


def stream_plate(night=False, green=False, buildings=False, machine=True, tt=None, dials=False, green_distant=False):
    img = new_img("#1B2E4A", "#0C1726")
    if green:
        img = bg_stream_blur(green=True)
        vgrad(img, "#C9D99A", "#EBDFA4", (0, 0, W, 430))
        d = ImageDraw.Draw(img)
        # distant strange buildings on horizon
        for bx, bw, bh in [(300, 90, 200), (460, 70, 300), (600, 120, 180), (1320, 80, 240), (1460, 110, 330), (1640, 70, 210)]:
            P(d, [(bx - bw / 2, 470), (bx - bw / 3, 470 - bh), (bx, 470 - bh - 40), (bx + bw / 3, 470 - bh), (bx + bw / 2, 470)], "#8A9A8A", INK, 5)
            E(d, (bx - 14, 470 - bh + 30, bx + 14, 470 - bh + 66), "#E0D8A0", INK, 3)
        # endless green ground
        vgrad(img, "#8FA860", "#4E6A3A", (0, 470, W, H))
        d = ImageDraw.Draw(img)
        rng = random.Random(12)
        for _ in range(140):
            x = rng.randint(0, W); y = rng.randint(520, H - 10)
            L(d, [(x, y), (x - 8, y - 26)], "#6E9446", 4)
        for k in range(5):
            P(d, [(k * 480 - 120, 560 + k * 34), (k * 480 + 120, 540 + k * 34), (k * 480 + 320, 620 + k * 60), (k * 480 - 20, 620 + k * 60)], "#9DB06A", "#6E8A4A", 3)
        if machine:
            draw_machine(img, 960, 980, 0.65)
            if tt:
                draw_bust(img, 960, 560, 0.42, "tt", variant="journey_dirty" if tt == "dirty" else "clean", expr="excited", mouth="small")
        glow(img, 960, 300, 700, "#FFF2B0", 0.22)
        vignette(img, 0.34)
        return img
    if buildings:
        img = bg_stream_blur(night=night)
        d = ImageDraw.Draw(img)
        # skyline layers: far (light), mid, near
        layers = [("#7E8EA0", 380, 0.8), ("#4A5A70", 480, 0.6), ("#2A3648", 600, 0.45)] if not night else \
                 [("#2A3A56", 380, 0.8), ("#1A2638", 480, 0.6), ("#0E1624", 600, 0.45)]
        rng = random.Random(31)
        for li, (col, base, sc) in enumerate(layers):
            x = -60
            while x < W + 100:
                bw = rng.randint(70, 150)
                bh = rng.randint(80, 420) * sc + (li * 30)
                P(d, [(x, base), (x, base - bh), (x + bw * 0.3, base - bh - rng.randint(10, 60)), (x + bw, base - bh * 0.8), (x + bw, base)], col, INK, 4)
                for wy in range(int(base - bh + 30), int(base - 20), 44):
                    for wx in range(int(x + 18), int(x + bw - 18), 34):
                        if rng.random() < 0.55:
                            R(d, (wx, wy, wx + 14, wy + 20), "#FFD98A" if not night else "#FFCF70", None, 0)
                x += bw + rng.randint(6, 30)
        # foreground rocks / machine
        P(d, [(0, 900), (520, 860), (760, 1080), (0, 1080)], "#3A342C", INK, 6)
        draw_machine(img, 420, 1000, 0.7)
        if tt:
            draw_bust(img, 414, 660, 0.5, "tt", variant=tt, expr="awed", mouth="small")
        vignette(img, 0.36)
        return img
    stream_sky(img, phase=0.5 if night else 0.1, sun=True, moon=True)
    d = ImageDraw.Draw(img)
    if not machine:
        return img
    draw_machine(img, 1100, 985, 0.95)
    if tt:
        draw_bust(img, 1100, 985 - 0.95 * 232 - 20, 0.66, "tt", variant=tt, expr="awed", mouth="small")
    # speed streaks
    rng = random.Random(41)
    for _ in range(16):
        y = rng.randint(80, 760); x = rng.randint(-100, W)
        L(d, [(x, y), (x + rng.randint(240, 760), y)], (255, 240, 200, 70) if not night else (170, 190, 240, 60), rng.randint(3, 9))
    return img


def s07_01():
    # split day/night backdrop + machine + TT
    img = stream_plate(night=False, machine=False)
    draw_machine(img, 1020, 990, 1.0)
    draw_bust(img, 1020, 990 - 232 - 16, 0.72, "tt", variant="clean", expr="awed", mouth="small")
    # vertical half tint to suggest window light cycling
    layer = Image.new("RGBA", (W, H), (20, 40, 90, 60))
    ImageDraw.Draw(layer).rectangle([0, 0, 420, H], fill=(20, 40, 90, 70))
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(40)))
    vignette(img, 0.36)
    return finish(img, 71)


def s07_02():
    img = new_img("#6FA2CC", "#1B2430")
    stream_sky(img, phase=0.15, sun=True, moon=True)
    d = ImageDraw.Draw(img)
    # sun as glowing arc across sky
    d.arc([-300, 120, 2220, 1500], 200, 340, fill="#FFE6A8", width=26)
    glow(img, 960, 520, 640, "#FFD27A", 0.35)
    # moon
    E(d, (1500, 190, 1620, 310), "#E8ECF4", "#9AA8C0", 5)
    # laboratory walls dissolving into streaks
    for k, a in enumerate([120, 80, 40]):
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        ld.rectangle([0, 0, 240 - k * 70, H], fill=(35, 48, 58, a))
        ld.rectangle([W - (240 - k * 70), 0, W, H], fill=(35, 48, 58, a))
        img.alpha_composite(layer)
    # tiny machine and TT on ground line
    vgrad(img, "#5E7A6A", "#2A3A30", (0, 900, W, H))
    draw_machine(img, 960, 1040, 0.42)
    vignette(img, 0.38)
    return finish(img, 72)


def s07_03():
    img = bg_stream_blur(night=False)
    d = ImageDraw.Draw(img)
    # shaking streaks
    rng = random.Random(51)
    for _ in range(22):
        y = rng.randint(60, 900); x = rng.randint(-200, W)
        L(d, [(x, y), (x + rng.randint(300, 800), y + rng.randint(-20, 20))], (255, 235, 190, 80), rng.randint(4, 12))
    # TT face in upper centre, knuckles gripping lever in foreground
    draw_bust(img, 960, 400, 1.9, "tt", variant="clean", expr="worry", mouth="small")
    P(d, [(540, 820), (1400, 760), (1500, 1080), (460, 1080)], "#8E6C2E", INK, 10)
    L(d, [(1000, 780), (1060, 560)], "#F6F1E6", 44)
    E(d, (980, 480, 1150, 640), "#F6F1E6", INK, 9)
    P(d, [(880, 620), (1180, 590), (1240, 780), (980, 830), (860, 760)], "#C99A78", INK, 9)
    for f in range(4):
        E(d, (900 + f * 66, 590, 1000 + f * 66, 680), "#D2A079", INK, 6)
    vignette(img, 0.42)
    return finish(img, 73)


def s07_04():
    return finish(stream_plate(buildings=True, night=False, tt="clean"), 74)


def s07_05():
    img = bg_stream_blur(night=True)
    d = ImageDraw.Draw(img)
    paste_text(img, "year_802701", 960, 470, 1.5, alpha=0.35)
    # brass panel with four year dials racing
    P(d, [(260, 300), (1660, 280), (1700, 820), (220, 840)], "#5E4626", INK, 12)
    P(d, [(310, 340), (1610, 322), (1640, 780), (270, 800)], "#8E6C2E", INK, 7)
    for i, cx in enumerate((520, 820, 1120, 1420)):
        E(d, (cx - 120, 410, cx + 120, 650), "#2B2018", INK, 10)
        E(d, (cx - 100, 430, cx + 100, 630), "#F2E8D2", INK, 6)
        # racing digits ring
        for k in range(10):
            a = k * 36 + i * 17
            tx = cx + math.sin(math.radians(a)) * 70
            ty = 530 - math.cos(math.radians(a)) * 70
            E(d, (tx - 16, ty - 16, tx + 16, ty + 16), "#F2E8D2", "#8C7F6A", 2)
        L(d, [(cx, 530), (cx + 46, 470)], "#B5322B", 8)
        E(d, (cx - 12, 518, cx + 12, 542), "#C9A24E", INK, 3)
    # motion blur hint
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    for k in range(6):
        ld.arc([420 - k * 10, 400 - k * 8, 1520 + k * 10, 660 + k * 8], 200, 340, fill=(255, 230, 160, 40), width=5)
    img.alpha_composite(layer)
    vignette(img, 0.42)
    return finish(img, 75)


def s07_06():
    img = bg_stream_blur(night=False)
    d = ImageDraw.Draw(img)
    rng = random.Random(61)
    for _ in range(28):
        y = rng.randint(50, H - 50); x = rng.randint(-300, W)
        L(d, [(x, y), (x + rng.randint(360, 1000), y + rng.randint(-10, 10))], (255, 240, 200, rng.randint(50, 120)), rng.randint(4, 14))
    draw_bust(img, 960, 500, 2.55, "tt", variant="clean", expr="laugh", mouth="laugh")
    vignette(img, 0.38)
    return finish(img, 76)


def s07_07():
    return finish(stream_plate(green=True, machine=True, tt="clean"), 77)


# ================================================================== S08
def s08_01():
    return finish(portrait("tt", 3.6, 960, 520, expr="worry", mouth="line", variant="clean", bg="stream", eyes="open"), 81)


def _ghost_wall(img):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    # translucent stone wall
    P(d, [(260, 120), (1660, 120), (1660, 980), (260, 980)], (160, 160, 150, 120), (30, 30, 30, 200), 8)
    for row in range(7):
        y = 120 + row * 123
        L(d, [(260, y), (1660, y)], (40, 40, 40, 170), 5)
        off = 0 if row % 2 == 0 else 140
        for x in range(260 + off, 1660, 280):
            L(d, [(x, y), (x, min(980, y + 123))], (40, 40, 40, 150), 5)
    img.alpha_composite(layer)


def s08_02():
    img = new_img("#7A7E86", "#2A2C32")
    d = ImageDraw.Draw(img)
    stream_sky(img, phase=0.45, sun=False, moon=False)
    # grey wash
    layer = Image.new("RGBA", (W, H), (90, 92, 98, 150))
    img.alpha_composite(layer)
    _ghost_wall(img)
    draw_machine(img, 960, 1000, 0.95)
    draw_bust(img, 960, 985 - 0.95 * 232 - 20, 0.6, "tt", variant="clean", expr="worry", mouth="small")
    # overlap highlight where machine intersects wall
    glow(img, 960, 760, 320, "#FFFFFF", 0.22)
    vignette(img, 0.42)
    return finish(img, 82)


def s08_03():
    img = bg_stream_blur(night=True)
    d = ImageDraw.Draw(img)
    # brass panel with white lever, hand hovering above
    P(d, [(560, 760), (1360, 730), (1440, H), (500, H)], "#5E4626", INK, 10)
    P(d, [(610, 790), (1320, 762), (1380, 980), (560, 1000)], "#8E6C2E", INK, 6)
    P(d, [(930, 800), (990, 800), (1010, 520), (970, 520)], "#3E3428", INK, 8)
    E(d, (920, 400, 1060, 560), "#F6F1E6", INK, 10)
    # hovering hand (reaching from the right)
    P(d, [(1380, 500), (1680, 440), (1820, 640), (1560, 760), (1360, 660)], "#C99A78", INK, 9)
    for f in range(3):
        E(d, (1230 + f * 46, 380 - f * 8, 1330 + f * 46, 450 - f * 8), "#D2A079", INK, 6)
    # ghost second hand position (doubt)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.ellipse([1010, 290, 1230, 420], outline=(255, 240, 200, 110), width=8)
    img.alpha_composite(layer)
    for r in (120, 190, 260):
        d.arc([990 - r, 470 - r, 990 + r, 470 + r], 250, 20, fill=(255, 240, 200, 120), width=5)
    vignette(img, 0.42)
    return finish(img, 83)


def s08_04():
    img = bg_stream_blur(night=True)
    d = ImageDraw.Draw(img)
    P(d, [(480, 780), (1440, 750), (1520, H), (420, H)], "#5E4626", INK, 12)
    P(d, [(530, 810), (1400, 782), (1460, 1000), (480, 1020)], "#8E6C2E", INK, 7)
    # lever slammed over
    P(d, [(900, 820), (980, 820), (1300, 420), (1230, 390)], "#3E3428", INK, 10)
    P(d, [(930, 840), (1000, 840), (1330, 440), (1260, 420)], "#C9A24E", INK, 5)
    E(d, (1170, 300, 1380, 480), "#F6F1E6", INK, 12)
    # hand yanking hard
    P(d, [(800, 760), (1160, 480), (1320, 560), (1060, 860), (880, 880)], "#C99A78", INK, 10)
    for f in range(4):
        E(d, (1130 + f * 44, 420 + f * 10, 1240 + f * 44, 500 + f * 10), "#D2A079", INK, 6)
    P(d, [(560, 640), (860, 740), (840, 880), (520, 820)], "#5B2B2A", INK, 9)
    # snap motion blur lines
    for k in range(8):
        L(d, [(1180 + k * 16, 300 - k * 4), (1420 + k * 10, 240 + k * 14)], (255, 245, 220, 150), 6)
    vignette(img, 0.42)
    return finish(img, 84)


def s08_05():
    img = bg_lawn_blur(dusk=False, hail=0.7)
    d = ImageDraw.Draw(img)
    # turf foreground
    P(d, [(0, 760), (W, 720), (W, H), (0, H)], "#5E7A3A", INK, 8)
    rng = random.Random(85)
    for _ in range(180):
        x = rng.randint(0, W); y = rng.randint(760, H - 6)
        L(d, [(x, y), (x - 8, y - 28)], "#7A9A48", 4)
    # overturned machine + tumbling TT
    draw_machine(img, 1220, 900, 1.0, broken=True, tilt=74)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw_figure(layer, 760, 900, 420, "tt", variant="journey_dirty", pose="limp", mouth="open", expr="shaken")
    layer = layer.rotate(-64, center=(760, 760), resample=Image.BICUBIC)
    img.alpha_composite(layer)
    # one white flash halo
    glow(img, 1100, 700, 460, "#FFFFFF", 0.65)
    vignette(img, 0.34)
    return finish(img, 85)


# ================================================================== S09 sphinx lawn
def lawn_wide(sphinx=True, sphinx_cx=1320, sphinx_s=1.0, haze=0.0, hail=0.0, dusk=False,
              tt=None, machine=False, flowers=True, dusk_strong=False):
    img = bg_lawn_blur(dusk=dusk, hail=hail)
    if dusk_strong:
        layer = Image.new("RGBA", (W, H), (40, 30, 60, 90))
        img.alpha_composite(layer)
    d = ImageDraw.Draw(img)
    # horizon bushes ring
    rng = random.Random(9)
    for i in range(9):
        bx = 60 + i * 230
        E(d, (bx - 130, 480, bx + 150, 640), "#3E5A32" if not dusk else "#26301F", INK, 6)
        if flowers:
            for k in range(5):
                fx = bx - 80 + k * 38; fy = 500 + (k % 3) * 26
                E(d, (fx - 9, fy - 9, fx + 9, fy + 9), "#F2E9D8", "#8C8478", 2)
    # lawn midground
    P(d, [(0, 700), (W, 680), (W, H), (0, H)], "#8A9E52" if not dusk else "#4A5638", None, 0)
    for _ in range(120):
        x = rng.randint(0, W); y = rng.randint(700, H - 8)
        L(d, [(x, y), (x - 6, y - 24)], "#A2B862" if not dusk else "#5A6A44", 3)
    if sphinx:
        draw_sphinx(img, sphinx_cx, 880, sphinx_s, dusk=dusk)
    if machine:
        draw_machine(img, 520, 920, 0.82)
    if tt:
        x, y, h, variant, pose = tt
        draw_figure(img, x, y, h, "tt", variant=variant, pose=pose, mouth="small", expr="tired")
    if haze > 0:
        layer = Image.new("RGBA", (W, H), (226, 230, 225, int(255 * haze)))
        img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(1)))
    if hail > 0:
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        rr = random.Random(91)
        for _ in range(int(150 * hail)):
            x = rr.randint(0, W); y = rr.randint(0, H); r = rr.randint(4, 11)
            ld.ellipse([x - r, y - r, x + r, y + r], fill=(240, 246, 250, rr.randint(120, 210)), outline=(190, 200, 210, 200), width=1)
            ld.line([(x, y - 40), (x - 10, y - 10)], fill=(235, 242, 248, 90), width=2)
        img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(0.8)))
    vignette(img, 0.36)
    return img


def s09_01():
    img = bg_lawn_blur()
    d = ImageDraw.Draw(img)
    vgrad(img, "#7A8E4A", "#3E4E2A", (0, 0, W, H))
    d = ImageDraw.Draw(img)
    rng = random.Random(101)
    # grass / crushed flowers ground-level
    for _ in range(260):
        x = rng.randint(0, W); y = rng.randint(0, H)
        L(d, [(x, y), (x - 10, y - 36)], "#5E7A3A" if rng.random() < 0.7 else "#93AC5A", rng.randint(3, 6))
    for fx, fy in [(260, 760), (480, 860), (1380, 800), (1650, 700), (1540, 920)]:
        draw_flower(img, fx, fy, 0.55, petals=8, colour="#EFE6D6", stem=False, angle=rng.randint(-40, 40))
    # hailstones
    for _ in range(70):
        x = rng.randint(0, W); y = rng.randint(0, H); r = rng.randint(6, 16)
        E(d, (x - r, y - r, x + r, y + r), "#EFF4F8", "#AAB6C2", 3)
        E(d, (x - r * 0.4, y - r * 0.5, x - r * 0.05, y - r * 0.15), "#FFFFFF", None, 0)
    # TT hand landing among them (from right)
    P(d, [(1080, 640), (1500, 560), (1840, 620), (1920, 940), (1620, 1020), (1260, 980), (1100, 860)], "#C99A78", INK, 10)
    P(d, [(1080, 640), (1240, 610), (1300, 860), (1100, 860)], "#A97C5E", INK, 7)
    for f in range(4):
        P(d, [(760 + f * 70, 700 + f * 22), (860 + f * 70, 680 + f * 22), (900 + f * 70, 820 + f * 22), (790 + f * 70, 840 + f * 22)], "#D2A079", INK, 7)
    vignette(img, 0.42)
    return finish(img, 91)


def s09_02():
    img = lawn_wide(sphinx=True, sphinx_cx=1240, sphinx_s=1.25, haze=0.38, hail=0.35,
                    tt=(420, 920, 430, "journey_dirty", "limp"), machine=True)
    return finish(img, 92)


def s09_03():
    img = new_img("#C9D6DC", "#8E9A8E")
    # low-angle: sky above and giant sphinx face
    vgrad(img, "#B7CFE0", "#F1DFB4", (0, 0, W, 700))
    draw_sphinx(img, 960, 1900, 2.2)
    glow(img, 1400, 260, 360, "#FFE2A0", 0.4)
    vignette(img, 0.4)
    return finish(img, 93)


def s09_04():
    img = lawn_wide(sphinx=False, haze=0.2)
    # darken for dial insert
    layer = Image.new("RGBA", (W, H), (20, 18, 16, 170))
    img.alpha_composite(layer)
    d = ImageDraw.Draw(img)
    P(d, [(220, 250), (1700, 230), (1740, 850), (180, 870)], "#5E4626", INK, 12)
    P(d, [(270, 290), (1650, 272), (1684, 808), (232, 828)], "#8E6C2E", INK, 7)
    for i, cx in enumerate((480, 800, 1120, 1440)):
        E(d, (cx - 120, 360, cx + 120, 600), "#2B2018", INK, 10)
        E(d, (cx - 100, 380, cx + 100, 580), "#F2E8D2", INK, 6)
        L(d, [(cx, 480), (cx + 60, 400)], "#B5322B", 9)
        E(d, (cx - 12, 468, cx + 12, 492), "#C9A24E", INK, 3)
    paste_text(img, "year_802701", 960, 700, 1.15)
    paste_text(img, "year_802701_hi", 960, 930, 0.95)
    vignette(img, 0.36)
    return finish(img, 94)


def s09_05():
    img = lawn_wide(sphinx=True, sphinx_cx=1500, sphinx_s=0.9, machine=True,
                    tt=(700, 920, 520, "journey_dirty", "stand"), dusk=False)
    # pushing pose: tilt TT's whole figure is already standing next to the machine
    d = ImageDraw.Draw(img)
    L(d, [(690, 780), (600, 800)], "#C99A78", 26)
    L(d, [(700, 830), (590, 850)], "#C99A78", 26)
    vignette(img, 0.36)
    return finish(img, 95)


def s09_06():
    img = bg_lawn_blur()
    d = ImageDraw.Draw(img)
    # lower: hands leaving levers
    P(d, [(500, 860), (1400, 830), (1480, H), (440, H)], "#8E6C2E", INK, 10)
    for lx in (760, 1120):
        P(d, [(lx - 18, 900), (lx + 18, 900), (lx + 12, 700), (lx - 12, 700)], "#3E3428", INK, 8)
        E(d, (lx - 46, 620, lx + 46, 740), "#F6F1E6", INK, 9)
    P(d, [(520, 900), (760, 820), (900, 900), (760, 1000)] if False else [(650, 0), (650, 0)], None, 0)
    # upper: TT face (tilt up)
    draw_bust(img, 960, 330, 1.6, "tt", variant="journey_dirty", expr="resolve", mouth="line")
    vignette(img, 0.38)
    return finish(img, 96)


def s09_07():
    img = lawn_wide(sphinx=True, sphinx_cx=1260, sphinx_s=1.55, machine=True,
                    tt=(430, 940, 300, "journey_dirty", "stand"), dusk=False)
    # long shadow from sphinx toward TT
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.polygon([(1260, 880), (520, 1010), (420, 940), (900, 860)], fill=(30, 30, 20, 90))
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(14)))
    return finish(img, 97)


# ================================================================== S10
def s10_01():
    return finish(room_wide(door_open=False, night=True, fire_intensity=0.8, lamp_level=0.55,
                            guests=[("psychologist", 310, "normal"), ("medical_man", 500, "normal"),
                                    ("editor", 700, "normal"), ("filby", 900, "normal"), ("narrator", 1100, "normal")],
                            tt_seated=("washed", "line", "tired"),
                            expressions={"filby": "serious", "narrator": "soft"},
                            mouths={"filby": "line", "narrator": "line"}), 1101)


def s10_02():
    img = bg_room_blur(side="left", dark=True, warmth=0.7)
    draw_bust(img, 960, 520, 2.25, "tt", expr="tired", mouth="small", variant="washed")
    d = ImageDraw.Draw(img)
    P(d, [(500, 980), (900, 900), (1000, 1060), (560, 1080)], "#6A5F56", INK, 8)
    vignette(img, 0.48)
    return finish(img, 1102)


def s10_03():
    img = bg_room_blur(side="right", dark=True, warmth=0.7)
    draw_bust(img, 640, 520, 2.0, "tt", expr="tired", mouth="line", variant="washed")
    draw_bust(img, 1280, 500, 2.05, "filby", expr="serious", mouth="small")
    d = ImageDraw.Draw(img)
    # Filby's hand on TT's sleeve
    P(d, [(1060, 900), (900, 880), (760, 820), (800, 760), (980, 800), (1100, 820)], "#3F5A3F", INK, 8)
    P(d, [(840, 790), (700, 760), (680, 830), (770, 850)], "#D2A079", INK, 7)
    vignette(img, 0.46)
    return finish(img, 1103)


def s10_04():
    img = bg_room_blur(side="left", dark=True, warmth=0.75)
    draw_bust(img, 960, 520, 2.8, "tt", expr="soft", mouth="smile", variant="washed")
    # a tired small smile
    d = ImageDraw.Draw(img)
    d.arc([960 - 40, 520 + 120, 960 + 40, 520 + 168], 15, 165, fill=INK, width=6)
    vignette(img, 0.42)
    return finish(img, 1104)


def s10_05():
    img = bg_room_blur(side="right", dark=True, warmth=0.7)
    d = ImageDraw.Draw(img)
    # rug surface
    P(d, [(0, 420), (W, 380), (W, H), (0, H)], "#6A2622", INK, 8)
    P(d, [(0, 500), (W, 460), (W, H), (0, H)], "#8A3A2A", "#4A1A16", 5)
    for i in range(7):
        L(d, [(0, 600 + i * 70), (W, 560 + i * 70)], "#6A2622", 5)
    # wilted white flower
    draw_flower(img, 860, 700, 1.6, petals=10, colour="#F7F3EA", stem=True, wilt=0.6, angle=18)
    # narrator's hand from the right
    P(d, [(1240, 640), (1620, 540), (1900, 620), (1920, 940), (1560, 980), (1260, 900)], "#C89A78", INK, 10)
    P(d, [(1240, 640), (1400, 610), (1440, 860), (1260, 900)], "#A57C60", INK, 7)
    for f in range(3):
        P(d, [(1080 + f * 60, 700 + f * 14), (1180 + f * 60, 680 + f * 14), (1210 + f * 60, 800 + f * 14), (1110 + f * 60, 820 + f * 14)], "#D2A079", INK, 7)
    glow(img, 860, 700, 300, "#FFF2D8", 0.25)
    vignette(img, 0.42)
    return finish(img, 1105)


# ================================================================== S11
def s11_01():
    img = bg_lawn_blur(dusk=True, hail=0.0)
    d = ImageDraw.Draw(img)
    # flowering bushes behind TT
    for i, (bx, by, s) in enumerate([(1180, 640, 1.0), (1500, 600, 1.2), (1760, 680, 0.9)]):
        E(d, (bx - 200 * s, by - 150 * s, bx + 200 * s, by + 170 * s), "#2E3A2A", INK, 6)
        E(d, (bx - 80 * s, by - 120 * s, bx + 120 * s, by + 80 * s), "#3A4A32", None, 0)
        for k in range(6):
            fx = bx - 150 * s + k * 60 * s; fy = by - 100 * s + (k % 3) * 70 * s
            E(d, (fx - 12, fy - 12, fx + 12, fy + 12), "#E8E2D2", "#8C8478", 2)
    draw_bust(img, 700, 500, 2.2, "tt", variant="journey_dirty", expr="worry", mouth="small")
    # rim light from bushes (right)
    glow(img, 1350, 520, 420, "#E0B070", 0.3)
    vignette(img, 0.48)
    return finish(img, 111)


def s11_02():
    img = bg_lawn_blur(dusk=True)
    d = ImageDraw.Draw(img)
    # dark green foreground leaves
    for bx, by, r in [(160, 200, 220), (1760, 240, 260), (100, 900, 260), (1800, 920, 240)]:
        E(d, (bx - r, by - r * 0.6, bx + r, by + r * 0.6), "#1E2A1C", INK, 6)
    # lever close-up
    P(d, [(520, 860), (1400, 830), (1480, H), (460, H)], "#8E6C2E", INK, 12)
    P(d, [(560, 880), (1360, 852), (1420, 1040), (520, 1050)], "#C9A24E", INK, 6)
    P(d, [(900, 880), (980, 880), (1000, 560), (940, 560)], "#3E3428", INK, 10)
    E(d, (880, 400, 1040, 590), "#F6F1E6", INK, 12)
    # small pale hand laying the white flower on the lever
    P(d, [(1160, 620), (1400, 560), (1600, 640), (1640, 840), (1440, 900), (1180, 800)], "#E3C3A6", INK, 9)
    for f in range(4):
        P(d, [(1000 + f * 46, 520 + f * 12), (1080 + f * 46, 500 + f * 12), (1110 + f * 46, 600 + f * 12), (1020 + f * 46, 620 + f * 12)], "#E9CDB2", INK, 7)
    draw_flower(img, 980, 440, 0.9, petals=9, colour="#F7F3EA", stem=True, wilt=0.2, angle=-20)
    glow(img, 980, 430, 260, "#FFF2D8", 0.35)
    vignette(img, 0.5)
    return finish(img, 112)


def s11_03():
    img = bg_lawn_blur(dusk=True)
    # dusk deep tint
    layer = Image.new("RGBA", (W, H), (30, 24, 48, 110))
    img.alpha_composite(layer)
    d = ImageDraw.Draw(img)
    # framing leaves
    for bx, by, r, c in [(140, 160, 300, "#18221A"), (1780, 160, 320, "#18221A"), (120, 960, 300, "#141C16"),
                         (1800, 980, 320, "#141C16"), (960, 40, 210, "#1E2A20"), (400, 1040, 200, "#1E2A20"), (1540, 1050, 220, "#1E2A20")]:
        E(d, (bx - r, by - r * 0.62, bx + r, by + r * 0.62), c, INK, 8)
        L(d, [(bx - r, by), (bx + r, by - 10)], "#2A3A2C", 5)
    # small silhouette figure with large eyes catching light once, garland
    P(d, [(860, 1000), (800, 760), (860, 580), (1060, 580), (1120, 760), (1060, 1000)], "#1A1E1C", "#0C0E0C", 8)
    E(d, (850, 360, 1070, 600), "#1E2220", "#0C0E0C", 8)
    E(d, (890, 470, 946, 530), "#F1E6B8", "#0C0E0C", 6)
    E(d, (974, 470, 1030, 530), "#F1E6B8", "#0C0E0C", 6)
    E(d, (908, 486, 928, 512), "#263A2A", None, 0)
    E(d, (992, 486, 1012, 512), "#263A2A", None, 0)
    E(d, (906, 464, 920, 478), "#FFFFFF", None, 0)
    E(d, (990, 464, 1004, 478), "#FFFFFF", None, 0)
    # garland of white flowers
    for k in range(9):
        a = math.pi * (0.1 + k * 0.1)
        fx = 960 - math.cos(a) * 120; fy = 600 + math.sin(a) * 90
        E(d, (fx - 16, fy - 16, fx + 16, fy + 16), "#EFE8D8", "#8C8478", 3)
        E(d, (fx - 5, fy - 5, fx + 5, fy + 5), "#E9C25B", None, 0)
    glow(img, 960, 500, 240, "#F1E6B8", 0.22)
    vignette(img, 0.55)
    return finish(img, 113)


# ================================================================== S12 end card
def s12_01():
    base = lawn_wide(sphinx=True, sphinx_cx=1320, sphinx_s=1.15, dusk=True, dusk_strong=True, machine=False)
    arr = np.asarray(base.convert("RGB")).astype(np.float32) * 0.34
    base = Image.fromarray(arr.astype(np.uint8), "RGB").convert("RGBA")
    # darken the right 55 % further (clear zone for YouTube end screen)
    layer = Image.new("RGBA", (W, H), (8, 6, 8, 0))
    ld = ImageDraw.Draw(layer)
    ld.rectangle([int(W * 0.45), 0, W, H], fill=(8, 6, 8, 150))
    base.alpha_composite(layer.filter(ImageFilter.GaussianBlur(40)))
    d = ImageDraw.Draw(base)
    # left third text, all inside x<760
    paste_text(base, "end_title", 300, 400, 0.95, crop_to_alpha=False)
    paste_text(base, "end_question", 360, 520, 0.92, crop_to_alpha=False)
    paste_text(base, "next_ep_cont", 300, 680, 0.9, crop_to_alpha=False)
    L(d, [(220, 610), (520, 610)], "#D6A454", 4)
    glow(base, 300, 500, 380, "#D6A454", 0.10)
    vignette(base, 0.5)
    return finish(base, 121)


SHOT_FUNCS = {
    "S01_01": s01_01, "S01_02": s01_02, "S01_03": s01_03, "S01_04": s01_04, "S01_05": s01_05,
    "S02_01": s02_01, "S03_01": s03_01, "S03_02": s03_02, "S03_03": s03_03, "S03_04": s03_04,
    "S03_05": s03_05, "S03_06": s03_06, "S03_07": s03_07, "S04_01": s04_01, "S04_02": s04_02,
    "S04_03": s04_03, "S04_04": s04_04, "S04_05": s04_05, "S05_01": s05_01, "S05_02": s05_02,
    "S05_03": s05_03, "S05_04": s05_04, "S05_05": s05_05, "S05_06": s05_06, "S06_01": s06_01,
    "S06_02": s06_02, "S06_03": s06_03, "S06_04": s06_04, "S06_05": s06_05, "S06_06": s06_06,
    "S07_01": s07_01, "S07_02": s07_02, "S07_03": s07_03, "S07_04": s07_04, "S07_05": s07_05,
    "S07_06": s07_06, "S07_07": s07_07, "S08_01": s08_01, "S08_02": s08_02, "S08_03": s08_03,
    "S08_04": s08_04, "S08_05": s08_05, "S09_01": s09_01, "S09_02": s09_02, "S09_03": s09_03,
    "S09_04": s09_04, "S09_05": s09_05, "S09_06": s09_06, "S09_07": s09_07, "S10_01": s10_01,
    "S10_02": s10_02, "S10_03": s10_03, "S10_04": s10_04, "S10_05": s10_05, "S11_01": s11_01,
    "S11_02": s11_02, "S11_03": s11_03, "S12_01": s12_01,
}


def make_animatic_placeholder(shot: dict, out: Path):
    img = Image.new("RGB", (W, H), (26, 22, 20))
    d = ImageDraw.Draw(img)
    # grid
    for x in range(0, W, 120):
        L(d, [(x, 0), (x, H)], (44, 38, 34), 2)
    for y in range(0, H, 120):
        L(d, [(0, y), (W, y)], (44, 38, 34), 2)
    L(d, [(0, 0), (W, H)], (56, 46, 40), 3)
    L(d, [(W, 0), (0, H)], (56, 46, 40), 3)
    # Colour stripe by scene world
    pal = {"S06": (110, 150, 170), "S08": (120, 120, 130), "S09": (170, 180, 110), "S11": (110, 96, 130),
           "S12": (60, 50, 46), "S02": (214, 164, 84)}.get(shot["scene"], (170, 96, 54))
    d.rectangle([0, 0, W, 26], fill=pal)
    R(d, (360, 300, 1560, 760), (18, 15, 14), "#D6A454", 5, radius=22)
    from PIL import ImageFont
    try:
        font_b = ImageFont.truetype(str(REPO / "assets" / "fonts" / "Poppins-Bold.ttf"), 88)
        font_m = ImageFont.truetype(str(REPO / "assets" / "fonts" / "Poppins-ExtraBold.ttf"), 120)
        font_s = ImageFont.truetype(str(REPO / "assets" / "fonts" / "Poppins-Bold.ttf"), 36)
    except Exception:
        font_b = font_m = font_s = None
    d.text((960, 380), "ANIMATIC PLACEHOLDER", font=font_s, fill=(214, 164, 84), anchor="mm")
    d.text((960, 490), shot["id"], font=font_m, fill=(244, 238, 227), anchor="mm")
    d.text((960, 590), shot["framing"][:70], font=font_s, fill=(200, 190, 176), anchor="mm")
    d.text((960, 650), f"{shot['start_s']:.2f}s  +{shot['duration_s']:.2f}s  ({shot['frames']} frames @30fps)",
           font=font_s, fill=(200, 190, 176), anchor="mm")
    d.text((960, 705), "camera: " + shot["camera"][:80], font=font_s, fill=(160, 150, 138), anchor="mm")
    d.text((960, 1000), "NOT FINAL ART - replaced by art/plates/" + shot["id"] + ".png",
           font=font_s, fill=(140, 130, 120), anchor="mm")
    img.save(out)


def contact_sheet(paths, out: Path, cols=6, cell=(426, 240)):
    rows = (len(paths) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell[0], rows * cell[1]), (16, 14, 13))
    d = ImageDraw.Draw(sheet)
    for i, p in enumerate(paths):
        im = Image.open(p).convert("RGB").resize(cell, Image.Resampling.LANCZOS)
        x, y = (i % cols) * cell[0], (i // cols) * cell[1]
        sheet.paste(im, (x, y))
        d.text((x + 8, y + 8), p.stem, fill=(255, 235, 180))
    sheet.save(out)


def generate(only_shots: list[str] | None = None):
    spec = load_spec()
    PLATES.mkdir(parents=True, exist_ok=True)
    ANIMATIC.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    missing = [s["id"] for s in spec["shots"] if s["id"] not in SHOT_FUNCS]
    if missing:
        raise RuntimeError(f"missing shot art functions: {missing}")
    for i, sh in enumerate(spec["shots"]):
        sid = sh["id"]
        if only_shots and sid not in only_shots:
            continue
        img = SHOT_FUNCS[sid]()
        if img.size != (W, H):
            img = img.resize((W, H), Image.Resampling.LANCZOS)
        img.convert("RGB").save(PLATES / f"{sid}.png", optimize=False)
        print(f"[plate] {i+1:02d}/{len(spec['shots'])} {sid}", flush=True)
    brand_layers()
    tl = BUILD / "timeline.json"
    import json
    if tl.exists():
        for sh in json.loads(tl.read_text(encoding="utf-8"))["shots"]:
            make_animatic_placeholder(sh, ANIMATIC / f"{sh['id']}.png")
    if not only_shots:
        paths = [PLATES / f"{s['id']}.png" for s in spec["shots"]]
        contact_sheet(paths, ART.parent / "previews" / "plates_contact_sheet.jpg", cols=6)
        contact_sheet([ANIMATIC / f"{s['id']}.png" for s in spec["shots"]],
                      ART.parent / "previews" / "animatic_contact_sheet.jpg", cols=6)
    print(f"art done in {time.time() - t0:.1f}s -> {PLATES}")


if __name__ == "__main__":
    only = [a for a in sys.argv[1:] if not a.startswith("--")] or None
    generate(only)
