"""Build Episode 3 "SAND se AI" — 77.0s, 9 revised scenes, 3 voices.
New 2D/3D/2.5D distribution per user spec: 2D=80%, 3D only 2-3 wow moments,
rest 2.5D. Scene 1 uses 2.5D fallback (3 layers: sand photo, wafer, chip PNG)
with zoom+parallax instead of full 3D Blender render.

Locked SFX cue map (from ams_ep03_assets.py): cuts at
0/6/14/24/33/40/48/60/69/77s.

Writes (all new files; Ep02 untouched):
    projects/electronics_ep03_{hi,en,bn}.json
    projects/electronics_ep03_{hi,en,bn}_draft.json   (540x960)
    projects/electronics_ep03_{hi,en,bn}_narration.wav
    projects/electronics_ep03_{hi,en,bn}_script.txt
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

from build_ep02 import FPS, SPEAKERS, SR  # noqa: E402
from build_ep02_v2 import (ad_photo, ad_text, pop_kf,  # noqa: E402
                            formula_positions, shift_times, tf_chips, tf_text)
from ep03_tts_probe import SCENES as PROBE_SCENES, synth  # noqa: E402
from ep03_audio_master import (MUSIC_NAME, SFX_NAME,  # noqa: E402
                               prepare_ep03_audio)
from validator import validate_project  # noqa: E402

# Supertonic preset voices: Meera=F1, Arjun=M1, Nisha=F5 (5th female), Kabir=M5 (10th voice).
EP03_SPEAKERS = {
    **SPEAKERS,
    "nisha": {"name": "NISHA", "role": "TECH EXPLAINER", "voice": "F5",
              "color": "peach", "avatar": "assets/images/ep02_meera_avatar.png",
              "say_name": "Nisha"},
    "kabir": {"name": "KABIR", "role": "AI STORYTELLER", "voice": "M5",
              "color": "teal", "avatar": "assets/images/ep02_arjun_avatar.png",
              "say_name": "Kabir"},
}


def ad_circle(*args, **kwargs):
    """ad_photo wrapper that crops the photo into a circle."""
    el = ad_photo(*args, **kwargs)
    el["shape"] = "circle"
    return el

OUT_DIR = Path(os.environ.get("AMS_EP03_OUT_DIR", str(ROOT / "projects")))
PROJECT_NAME = "electronics_ep03_{lang}.json"
DRAFT_NAME = "electronics_ep03_{lang}_draft.json"
NARR_NAME = "electronics_ep03_{lang}_narration.wav"
SCRIPT_NAME = "electronics_ep03_{lang}_script.txt"

# palette (anchored to Ep03 brief, updated for 77s direction)
INK = "#12264A"
INK_SOFT = "#465C80"
BLUE = "#1677FF"
BLUE_DEEP = "#0D4CB0"
GOLD = "#F5B324"
GOLD_DEEP = "#B36A00"
PEACH = "#D95C45"
MINT = "#16865D"
BROWN = "#8A5A2B"
BROWN_DEEP = "#6B4420"
TEAL = "#00796B"
TEAL_PALE = "#00897B"
WHITE = "#FFFFFF"

# New scene order and durations for 77s total
SCENE_ORDER = ["ep03-hook", "ep03-lanes", "ep03-doping", "ep03-diode",
               "ep03-oneway", "ep03-led", "ep03-transistor", "ep03-bits",
               "ep03-next"]

# Per-scene target durations (sum should be 77s when including transitions)
SCENE_TARGETS = {
    "ep03-hook": 6.0,
    "ep03-lanes": 8.0,
    "ep03-doping": 10.0,
    "ep03-diode": 9.0,
    "ep03-oneway": 7.0,
    "ep03-led": 8.0,
    "ep03-transistor": 12.0,
    "ep03-bits": 9.0,
    "ep03-next": 8.0,
}

# Outgoing transitions (AMS timeline semantics): scene i -> scene i+1.
TRANSITIONS = {
    "ep03-hook": {"type": "dissolve", "duration": 0.20},
    "ep03-lanes": {"type": "slide_left", "duration": 0.2333},
    "ep03-doping": {"type": "dissolve", "duration": 0.20},
    "ep03-diode": {"type": "wipe", "duration": 0.20},
    "ep03-oneway": {"type": "dissolve", "duration": 0.20},
    "ep03-led": {"type": "slide_left", "duration": 0.2333},
    "ep03-transistor": {"type": "dissolve", "duration": 0.20},
    "ep03-bits": {"type": "wipe", "duration": 0.20},
    "ep03-next": None,
}

# Per-language audio master
LANG_GAIN = {"hi": 1.0, "en": 1.0, "bn": 1.0, "mag": 1.0, "bho": 1.0}
LANG_POST = {"hi": (0.84, 1.50), "en": (0.80, 1.21), "bn": (0.80, 1.35),
             "mag": (0.84, 1.50), "bho": (0.84, 1.50)}
LANG_MUSIC = {"hi": 0.72, "en": 0.75, "bn": 0.75, "mag": 0.72, "bho": 0.72}
LANG_SFX = {"hi": 0.58, "en": 0.56, "bn": 0.58, "mag": 0.58, "bho": 0.58}

HOOK_OFFSET = 0.16


def tf_bg(name: str) -> dict:
    return {
        "kind": "image", "path": f"assets/images/ep03_light_{name}.png",
        "x": 540, "y": 960, "width": 1080, "start": 0, "in": 0.16,
        "glow": False, "bob": 0, "zoom_in": 0.0, "slide": 0, "phase": 0,
    }


def tf_overlay(name: str, start: float, inside: float = 0.22, end=None,
               out: float = 0.0) -> dict:
    el = {
        "kind": "image", "path": f"assets/images/ep03_light_{name}.png",
        "x": 540, "y": 960, "width": 1080, "start": start, "in": inside,
        "glow": False, "bob": 0, "zoom_in": 0.0, "slide": 0, "phase": 0,
    }
    if end is not None:
        el["end"] = end
    if out:
        el["out"] = out
    return el


def tf_sprite(name: str, x: float, y: float, width: float, height: float,
              start: float, inside: float = 0.26, end=None, out: float = 0.0) -> dict:
    el = {
        "kind": "image", "path": f"assets/images/ep03_light_{name}.png",
        "x": x, "y": y, "width": width, "height": height,
        "start": start, "in": inside, "glow": False, "bob": 0,
        "zoom_in": 0.0, "slide": 0, "phase": 0,
    }
    if end is not None:
        el["end"] = end
    if out:
        el["out"] = out
    return el


def tf_flow(points, start, color=BLUE, count=14, speed=300, size=10,
            trail=0.22, wobble=8, wobble_speed=1.2, end=None, out=0.0,
            edge_fade=0.04) -> dict:
    el = {
        "kind": "flow", "start": start, "in": 0.25,
        "paths": [{
            "points": [[round(x, 1), round(y, 1)] for x, y in points],
            "color": color, "count": count, "speed": speed, "size": size,
            "trail": trail, "wobble": wobble, "wobble_speed": wobble_speed,
            "phase": 0.0, "edge_fade": edge_fade,
        }],
    }
    if end is not None:
        el["end"] = end
    if out:
        el["out"] = out
    return el


def loop_points(cx=540, cy=1180, half_w=320, half_h=320, rad=70):
    """Rounded-rect loop, counter-clockwise from bottom centre (left first)."""
    import math
    pts = [(cx - half_w + rad, cy + half_h), (cx - half_w, cy + half_h - rad),
           (cx - half_w, cy - half_h + rad), (cx + half_w - rad, cy - half_h),
           (cx + half_w, cy - half_h + rad), (cx + half_w, cy + half_h - rad),
           (cx + half_w - rad, cy + half_h)]
    out = []
    corners = [((cx - half_w + rad, cy + half_h - rad), 90, 180),
               ((cx - half_w + rad, cy - half_h + rad), 180, 270),
               ((cx + half_w - rad, cy - half_h + rad), 270, 360),
               ((cx + half_w - rad, cy + half_h - rad), 0, 90)]
    seg = [((cx, cy + half_h), (cx - half_w + rad, cy + half_h)),
           ((cx - half_w, cy + half_h - rad), (cx - half_w, cy - half_h + rad)),
           ((cx - half_w + rad, cy - half_h), (cx + half_w - rad, cy - half_h)),
           ((cx + half_w, cy - half_h + rad), (cx + half_w, cy + half_h - rad)),
           ((cx + half_w - rad, cy + half_h), (cx, cy + half_h))]
    pts_all = [(cx, cy + half_h)]
    for i, (p0, p1) in enumerate(seg):
        pts_all.append(p1 if i < 4 else p1)
        if i < 4:
            (ox, oy), a0, a1 = corners[i]
            for k in range(1, 7):
                a = math.radians(a0 + (a1 - a0) * k / 6)
                pts_all.append((ox + math.cos(a) * rad, oy + math.sin(a) * rad))
    return [(round(x, 1), round(y, 1)) for x, y in pts_all]


# ============================================================
# NEW Scene 1: Hook — 0–6s · "Ret se chip, aur usi me AI?"
# 2.5D fallback: 3 layers (sand photo, wafer, chip PNG) with zoom+parallax
# Movement: 0-1.2s slow push-in (scale 1→1.15); 
#           1.2-2.5s snap zoom + radial light burst; 
#           2.5-4.2s grain→chip cross-dissolve + chip bounce landing;
#           4.2-6s chip glow + pulses, text pop
# ============================================================
def scene_hook(t):
    dur = t["dur"]  # 6.0
    els = []

    # Layer 1 (back): sand + chip plate — slow push-in (0-1.2s) then drift
    els.append(ad_photo(
        "assets/images/ep03_light_hook.png",
        kf={"zoom": [[0.0, 1.00], [1.2, 1.10], [2.5, 1.15], [4.2, 1.06],
                     [dur, 1.08]],
            "focal_y": [[0.0, 0.50], [dur, 0.52]]},
        focal_x=0.5, focal_y=0.5, grain=0.04, vignette=0.08))

    # Layer 2 (mid): chip PNG — morph/pop target (bounce landing 2.5-4.2s)
    els.append(ad_photo(
        "assets/images/ep01_chip.png",
        x=280, y=700, width=520, height=520,
        grain=0.0, vignette=0.0, exposure=1.0, contrast=1.0, saturation=1.0,
        kf={"opacity": [[2.25, 0.0], [2.85, 1.0], [dur, 1.0]],
            "zoom": [[2.25, 1.00], [2.85, 1.12], [3.15, 1.00],
                     [4.2, 1.04], [dur, 1.06]],
            "y": [[2.25, 700], [2.85, 706], [3.15, 700], [dur, 700]]}))

    # Layer 3 (front): electron spark on the chip pin (glow/pulse 4.2-6s)
    els.append(ad_circle(
        "assets/images/ep03_light_electron.png",
        x=565, y=1075, width=90, height=90,
        grain=0.0, vignette=0.0, exposure=1.0, contrast=1.0, saturation=1.0,
        kf={"opacity": [[4.10, 0.0], [4.45, 1.0], [dur, 1.0]],
            "zoom": [[4.10, 1.00], [4.55, 1.30], [5.05, 1.00],
                     [5.55, 1.30], [dur, 1.00]]}))

    # Headline (brown -> ink), placed inside top/right safe zones
    els.append(ad_text("EP03 | ELECTRONICS + AI", x=470, y=285, size=26,
                       colour=BLUE, start=0.0, fade=0.22, slide_y=8,
                       tracking=5))
    els.append(ad_text("SAND", x=470, y=380, size=168, colour=BROWN,
                       start=0.04, kf=pop_kf(0.04, 168, 188, 168)))
    els.append(ad_text("> CHIP > AI?", x=470, y=520, size=104, colour=INK,
                       start=0.18, kf=pop_kf(0.18, 104, 122, 104)))
    els.append(ad_text("ONE TINY SWITCH = FULL STORY!", x=470, y=1300, size=40,
                       colour=GOLD_DEEP, start=4.20,
                       kf=pop_kf(4.20, 40, 50, 40), tracking=1))

    return "ad_scene", {
        "background": "#FFF6E3", "background_bottom": "#F8E7C6",
        "seed": 1301, "elements": els,
    }


# ============================================================
# Scene 2: Three Lanes — 6–14s · Copper / Rubber / Silicon
# 2D isometric (existing ep03_light_lanes + ad_text labels)
# ============================================================
def scene_lanes(t):
    dur = t["dur"]  # 8.0
    # camera left→right pan: 0.75→2.45s me -500px; total duration pan
    pan = [[0.0, 0.0], [0.75, 0.0], [2.45, -500.0], [dur, -500.0]]
    els = [
        ad_photo("assets/images/ep03_light_lanes.png",
                 x=0, y=0, width=1620, height=1920,
                 kf={"x": pan}, zoom=1.0, focal_x=0.5, focal_y=0.5,
                 grain=0.035, vignette=0.07),
    ]
    # lane name captions ride with the pan
    lanes = (("COPPER", 300, BLUE, 0.96), ("RUBBER", 800, INK_SOFT, 2.96),
             ("SILICON", 1300, TEAL, 4.96))
    for label, cx, colour, ts in lanes:
        els.append(ad_text(label, x=cx, y=1742, size=46, colour=colour,
                           start=ts, fade=0.22, slide_y=0,
                           kf={"opacity": [[round(ts, 3), 0.0],
                                           [round(min(ts + 0.24, dur), 3), 1.0]],
                               "x": [[0.0, cx], [0.75, cx], [2.45, cx - 500.0],
                                     [dur, cx - 500.0]]}, tracking=2))
    # sticky note caption
    els.append(ad_text("Last quiz: 3 A", x=935, y=662, size=34, colour=INK,
                       start=0.55, fade=0.24, slide_y=0,
                       kf={"opacity": [[0.55, 0.0], [0.79, 1.0]],
                           "x": [[0.0, 935], [0.72, 935], [2.45, 435.0],
                                 [dur, 435.0]]}))

    els += [
        ad_text("THREE LANES", y=172, size=32, colour=BLUE, start=0.04,
                fade=0.22, slide_y=10, tracking=6),
        ad_text("CONDUCTOR | INSULATOR", y=288, size=74, colour=INK,
                start=0.10, fade=0.26, slide_y=22),
        ad_text("SEMICONDUCTOR", y=398, size=100, colour=TEAL, start=0.26,
                fade=0.26, slide_y=22),
    ]
    return "ad_scene", {
        "background": "#FFF8EC", "background_bottom": "#F4E8D0",
        "seed": 1302, "elements": els,
    }


# ============================================================
# Scene 3: Doping — 14–24s · "Masala" in Silicon
# 2.5D fallback: lattice panels + depth shading (no full 3D Blender)
# ============================================================
def scene_doping(t):
    dur = t["dur"]  # 10.0
    els = [
        ad_photo("assets/images/ep03_light_doping.png",
                 kf={"zoom": [[0.0, 1.03], [dur, 1.09]]},
                 focal_x=0.5, focal_y=0.52, grain=0.035, vignette=0.07),
    ]
    # extra electron drops into the N-type panel (2.5D: simple y-anim + opacity)
    els.append(ad_circle("assets/images/ep03_light_electron.png",
        x=182, y=905, width=210, height=210,
        grain=0.0, vignette=0.0, exposure=1.0, contrast=1.0, saturation=1.0,
        kf={"opacity": [[1.50, 0.0], [1.65, 1.0]],
            "y": [[1.50, 715], [1.66, 913], [1.76, 905], [1.86, 893],
                  [1.96, 905], [2.06, 893]]},
    ))
    # hole drops into the P-type panel
    els.append(ad_circle("assets/images/ep03_light_hole.png",
        x=687, y=905, width=210, height=210,
        grain=0.0, vignette=0.0, exposure=1.0, contrast=1.0, saturation=1.0,
        kf={"opacity": [[3.50, 0.0], [3.65, 1.0]],
            "y": [[3.50, 715], [3.66, 913], [3.76, 905], [3.86, 893],
                  [3.96, 893], [4.06, 905]]},
    ))
    els += [
        ad_text("DOPING = A LITTLE MASALA", y=172, size=32, colour=BROWN, start=0.04,
                fade=0.22, slide_y=10, tracking=6),
        ad_text("N-TYPE", x=300, y=292, size=112, colour=BLUE_DEEP, start=0.10,
                fade=0.26, slide_y=24),
        ad_text("P-TYPE", x=790, y=292, size=112, colour=PEACH, start=0.30,
                fade=0.26, slide_y=24),
        ad_text("EXTRA ELECTRON", x=287, y=722, size=34, colour=BLUE, start=0.62,
                fade=0.24, slide_y=10, tracking=1.5),
        ad_text("HOLE", x=792, y=722, size=34, colour=PEACH, start=1.05,
                fade=0.24, slide_y=10, tracking=1.5),
        ad_text("BOTH ARE NEUTRAL", y=1712, size=44, colour=MINT, start=4.50,
                kf=pop_kf(4.50, 44, 54, 44), tracking=1.5),
    ]
    return "ad_scene", {
        "background": "#F0F9FF", "background_bottom": "#DAECFC",
        "seed": 1303, "elements": els,
    }


# ============================================================
# Scene 4: P + N = Diode — 24–33s · One-way gate
# 2D isometric blocks (pseudo-3D shadow) + formula tokens
# ============================================================
def scene_diode(t):
    dur = t["dur"]  # 9.0
    hit = 2.62  # authored cue-relative offset for block collision
    els = [
        ad_photo("assets/images/ep03_light_diode.png",
                 kf={"zoom": [[0.0, 1.02], [dur, 1.07]]},
                 focal_x=0.5, focal_y=0.52, grain=0.03, vignette=0.06),
        ad_photo("assets/images/ep03_light_pblock.png",
                 x=60, y=870, width=360, height=520,
                 grain=0.0, vignette=0.0, exposure=1.0, contrast=1.0, saturation=1.0,
                 kf={"x": [[0.0, 60], [1.50, 60], [hit, 178],
                           [hit + 0.10, 171], [hit + 0.24, 178]]}),
        ad_photo("assets/images/ep03_light_nblock.png",
                 x=660, y=870, width=360, height=520,
                 grain=0.0, vignette=0.0, exposure=1.0, contrast=1.0, saturation=1.0,
                 kf={"x": [[0.0, 660], [1.50, 660], [hit, 542],
                           [hit + 0.10, 549], [hit + 0.24, 542]]}),
        ad_circle("assets/images/ep03_light_junction.png",
                 x=440, y=1030, width=200, height=200,
                 grain=0.0, vignette=0.0, exposure=1.0, contrast=1.0, saturation=1.0,
                 kf={"opacity": [[hit - 0.04, 0.0], [hit + 0.12, 1.0]],
                     "zoom": [[hit - 0.04, 1.6], [hit + 0.30, 1.0]]}),
        ad_text("SILICON SPECIAL", y=176, size=30, colour=TEAL, start=0.04,
                fade=0.22, slide_y=10, tracking=6),
    ]
    tokens = ["P", "+", "N", "=", "DIODE"]
    widths = {"P": 82, "+": 74, "N": 92, "=": 74, "DIODE": 402}
    gap = 30
    total = sum(widths[k] for k in tokens) + gap * (len(tokens) - 1)
    cursor = 540 - total / 2
    centers = {}
    for tok in tokens:
        centers[tok] = round(cursor + widths[tok] / 2, 1)
        cursor += widths[tok] + gap
    colours = {"P": PEACH, "+": INK_SOFT, "N": BLUE, "=": INK_SOFT, "DIODE": TEAL}
    times = {"P": 0.10, "+": 0.50, "N": 0.90, "=": 1.30, "DIODE": hit - 0.06}
    overshoot = {"P": 132, "+": 132, "N": 132, "=": 132, "DIODE": 148}
    for tok in tokens:
        ts = times[tok]
        els.append(ad_text(tok, x=centers[tok], y=300, size=116,
                           colour=colours[tok], start=ts,
                           kf=pop_kf(ts, 116, overshoot[tok], 116)))
    els += [
        ad_text("P = ANODE", x=258, y=1612, size=46, colour=PEACH, start=3.15,
                fade=0.24, slide_y=14, tracking=1),
        ad_text("N = CATHODE", x=822, y=1612, size=46, colour=BLUE, start=3.50,
                fade=0.24, slide_y=14, tracking=1),
        ad_text("FORWARD ~ 0.7 V", y=1712, size=46, colour=INK, start=3.92,
                kf=pop_kf(3.92, 46, 56, 46), tracking=1.5),
    ]
    return "ad_scene", {
        "background": "#FFF6E3", "background_bottom": "#FCEBCD",
        "seed": 1304, "elements": els,
    }


# ============================================================
# Scene 5: One-way — 33–40s · Forward vs Reverse
# 2D flow + 2.5D gate flap (rotate + shadow)
# ============================================================
def scene_oneway(t):
    dur = t["dur"]  # 7.0
    els = [
        tf_bg("oneway"),
        # Forward flow: electrons gate se smoothly nikalte hain
        tf_flow([[150, 1160], [380, 1160], [540, 1160], [700, 1160], [930, 1160]],
                start=0.40, color=BLUE, count=18, speed=290, size=10,
                trail=0.22, wobble=9, wobble_speed=1.4, end=3.60, out=0.10),
        # 2.5D gate flap: rotate + shadow (simulated via opacity + slight scale)
        tf_overlay("gate_closed", start=3.70, inside=0.12),
        tf_text("DIODE GATE", y=172, size=32, color=TEAL, tracking=6,
                start=0.08, inside=0.34, slide=10),
        tf_text("ONE WAY", y=276, size=176, color=INK, start=0.14, inside=0.42),
        tf_text("FORWARD = ON", y=905, size=48, color=BLUE_DEEP,
                start=0.95, inside=0.28, tracking=2, anim="fade",
                end=3.60, slide=0),
        tf_text("REVERSE = BLOCKED", y=905, size=48, color=PEACH,
                start=3.80, inside=0.28, tracking=2, anim="fade", slide=0),
        tf_text("CURRENT", y=1428, size=36, color=BLUE_DEEP, tracking=4,
                start=0.75, inside=0.26, anim="fade", slide=0, end=3.60),
        tf_chips([("ONE WAY ONLY", TEAL), ("ALMOST ZERO REVERSE", PEACH)],
                 y=1660, start=4.20, stagger=0.42, size=38, max_width=940),
    ]
    return "text_flow", {"elements": els}


# ============================================================
# Scene 6: LED — 40–48s · Diode that gives light
# 2D + bloom (glow/rays code se; 3D render optional, magar zaruri nahi)
# ============================================================
def scene_led(t):
    dur = t["dur"]  # 8.0
    path = list(reversed(loop_points()))
    els = [
        tf_bg("led"),
        tf_flow(path, start=0.35, color=BLUE, count=26, speed=430, size=10,
                trail=0.20, wobble=0, wobble_speed=0, edge_fade=0.0),
        tf_overlay("led_on", start=1.80, inside=0.26),
        tf_text("LIGHT FROM CURRENT", y=172, size=32, color=TEAL, tracking=5,
                start=0.08, inside=0.34, slide=10),
        tf_text("LED = DIODE + LIGHT", y=282, size=96, color=INK, start=0.14,
                inside=0.42, width=1020),
        tf_chips([("SERIES RESISTOR", GOLD_DEEP), ("LIGHT ON", TEAL)],
                 y=1650, start=1.78, stagger=0.34, size=38, max_width=940),
    ]
    return "text_flow", {"elements": els}


# ============================================================
# Scene 7: Transistor — 48–60s · Voltage-controlled switch (main hero)
# 2D isometric vector + dramatic light (existing transistor assets)
# 3D hero optional: metal gate plate press; warna 2.5D shear/shadow se same feel
# ============================================================
def scene_transistor(t):
    dur = t["dur"]  # 12.0
    els = [
        tf_bg("transistor"),
        tf_overlay("gate_press", start=3.0, inside=0.10, end=3.95, out=0.24),
        tf_flow([[330, 1110], [430, 1110], [540, 1110], [650, 1110], [750, 1110]],
                start=3.10, color=BLUE, count=16, speed=250, size=12,
                trail=0.26, wobble=0, wobble_speed=0, edge_fade=0.05, end=7.4,
                out=0.25),
        tf_text("MOSFET SWITCH", y=172, size=32, color=BLUE, tracking=6,
                start=0.08, inside=0.34, slide=10),
        tf_text("TRANSISTOR = SWITCH", y=276, size=88, color=INK, start=0.14,
                inside=0.42),
        tf_text("SOURCE", x=310, y=958, size=36, color=WHITE, weight="bold",
                start=0.34, inside=0.26, tracking=2, width=260),
        tf_text("DRAIN", x=770, y=958, size=36, color=WHITE, weight="bold",
                start=0.46, inside=0.26, tracking=2, width=260),
        tf_text("GATE", x=540, y=1456, size=38, color=WHITE, weight="bold",
                start=0.58, inside=0.26, tracking=2, width=260),
        tf_text("GATE = CONTROL", y=1606, size=42, color=BLUE, tracking=2,
                start=2.88, inside=0.26, anim="fade"),
        tf_chips([("GATE VOLTAGE", BLUE), ("CURRENT ON", TEAL)],
                 y=1682, start=3.12, stagger=0.42, size=38, max_width=940),
    ]
    return "text_flow", {"elements": els}


# ============================================================
# Scene 8: Bits & AI — 60–69s · ON=1, OFF=0
# 2.5D: 2D switch grid + parallax + depth blur. Fractal zoom 2D me hi karo.
# ============================================================
def scene_bits(t):
    dur = t["dur"]  # 9.0
    els = [
        ad_photo("assets/images/ep03_light_switches.png",
                 kf={"zoom": [[0.0, 3.4], [0.9, 3.4], [5.2, 1.0]],
                     "focal_x": [[0.0, 0.464], [0.9, 0.464], [5.2, 0.5]],
                     "focal_y": [[0.0, 0.633], [0.9, 0.633], [5.2, 0.5]]},
                 focal_x=0.5, focal_y=0.5, grain=0.035, vignette=0.07),
        ad_photo("assets/images/ep03_light_titlecard.png", x=40, y=85,
                 width=1000, height=430, grain=0.0, vignette=0.0,
                 exposure=1.0, contrast=1.0, saturation=1.0,
                 kf={"opacity": [[0.02, 0.0], [0.22, 1.0]]}),
        ad_photo("assets/images/ep03_light_bottomcard.png", x=40, y=1467,
                 width=1000, height=330, grain=0.0, vignette=0.0,
                 exposure=1.0, contrast=1.0, saturation=1.0,
                 kf={"opacity": [[0.02, 0.0], [0.22, 1.0]]}),
        ad_text("INSIDE AI CHIP", y=172, size=32, colour=BLUE, start=0.06,
                fade=0.22, slide_y=10, tracking=6),
        ad_text("ON = 1 | OFF = 0", y=288, size=112, colour=INK, start=0.12,
                fade=0.26, slide_y=24),
        ad_text("SWITCHES = BITS", y=436, size=46, colour=GOLD_DEEP, start=0.72,
                fade=0.24, slide_y=14, tracking=3),
    ]
    # Rapid zoom-out (pull-back) effect simulated via focal_length animation
    # Digits appear during the pull-back
    digits = (("1", 190, BLUE, 0.62), ("0", 318, PEACH, 0.92),
              ("1", 446, TEAL, 1.22), ("0", 574, BLUE, 1.52),
              ("1", 702, PEACH, 1.82), ("0", 830, GOLD_DEEP, 2.12))
    for label, x, colour, ts in digits:
        els.append(ad_text(label, x=x, y=1560, size=72, colour=colour,
                           start=ts, kf=pop_kf(ts, 72, 94, 72)))
    els += [
        ad_text("BILLIONS OF SWITCHES", x=396, y=1690, size=40, colour=BLUE,
                start=5.70, fade=0.24, slide_y=14, tracking=1),
        ad_text("AI", x=806, y=1690, size=56, colour=TEAL, start=6.10,
                kf=pop_kf(6.10, 56, 72, 56)),
    ]
    return "ad_scene", {
        "background": "#FFF6E3", "background_bottom": "#FAEBCC",
        "seed": 1308, "elements": els,
    }


# ============================================================
# Scene 9: Quiz + Next — 69–77s · Logic Gates tease
# 2D UI/cards only
# ============================================================
def scene_next(t):
    dur = t["dur"]  # 8.0
    els = [
        tf_bg("notes"),
        tf_text("SEMICONDUCTOR", x=335, y=712, size=42, color=INK, start=0.50,
                inside=0.26, slide=12, width=450),
        tf_text("control current", x=335, y=782, size=36, color=INK_SOFT,
                weight="regular", start=0.64, inside=0.26, slide=12, width=450),
        tf_text("DIODE", x=745, y=1038, size=56, color=TEAL, start=1.30,
                inside=0.26, slide=12, width=450),
        tf_text("one way only", x=745, y=1108, size=36, color=INK_SOFT,
                weight="regular", start=1.44, inside=0.26, slide=12, width=450),
        tf_text("TRANSISTOR", x=348, y=1352, size=50, color=INK, start=2.10,
                inside=0.26, slide=12, width=470),
        tf_text("switch: ON / OFF", x=348, y=1422, size=36, color=INK_SOFT,
                weight="regular", start=2.24, inside=0.26, slide=12, width=470),
        tf_sprite("quizcard", 540, 1703, 928, 350, start=3.88, inside=0.28),
        tf_sprite("nexttag", 540, 224, 860, 154, start=5.94, inside=0.28),
        tf_text("QUIZ", x=209, y=1576, size=36, color=INK, start=3.98,
                inside=0.22, slide=8, tracking=3, width=180),
        tf_text("LED ulta lagayi: ON or OFF?", x=540, y=1668, size=48,
                color=INK, start=4.04, inside=0.28, slide=16, width=840),
        tf_text("COMMENT KARO >", x=540, y=1754, size=44, color=BLUE,
                start=4.62, inside=0.26, slide=14, tracking=1.5, width=700),
        tf_text("NEXT: LOGIC GATES", y=224, size=62, color=INK, start=6.06,
                inside=0.26, slide=14, tracking=2, width=800),
    ]
    return "text_flow", {"elements": els}


# ------------------------------------------------------------------
BUILDERS = {
    "ep03-hook": scene_hook,
    "ep03-lanes": scene_lanes,
    "ep03-doping": scene_doping,
    "ep03-diode": scene_diode,
    "ep03-oneway": scene_oneway,
    "ep03-led": scene_led,
    "ep03-transistor": scene_transistor,
    "ep03-bits": scene_bits,
    "ep03-next": scene_next,
}

# narration lead/gap/tail per scene id
NARR = {s["id"]: {"lead": s["lead"], "gap": s["gap"], "tail": s["tail"],
                  "lines": s["lines"]} for s in PROBE_SCENES}
LANG_KEY = {"hi": 2, "en": 3, "bn": 4, "mag": 5, "bho": 5}  # index in PROBE line tuple

# Magahi / Bhojpuri narration (Devanagari text, spoken by the Hindi Supertonic
# voices F1/M1). "mag" is the primary name; "bho" is accepted as an alias.
MAG_LINES = {
    "ep03-hook": [
        ("meera", "अरे सुन ना! रेत से बनल ई चिप, आ एकरा में AI? चलु, एक छोटा स्विच से पूरा कहानी समझी!"),
    ],
    "ep03-lanes": [
        ("arjun", "कॉपर करंट के आगे बढ़ावै, रबर रास्ता रोकै!"),
        ("nisha", "सिलिकॉन बीच में बा — ना पूरा कंडक्टर, ना इंसुलेटर।"),
    ],
    "ep03-doping": [
        ("arjun", "शुद्ध सिलिकॉन में करंट ठीक से ना बहै, त एही खातिर थोड़ा मसाला मिलावल जाइ — डोपिंग!"),
        ("meera", "एक्स्ट्रा इलेक्ट्रॉन्स वाला एन-टाइप, आ खाली जगह माने होल्स वाला पी-टाइप!"),
    ],
    "ep03-diode": [
        ("meera", "अब पी-टाइप आ एन-टाइप के जोड़ल जाइ — त बन जाइ डायोड!"),
        ("kabir", "ई एक वन-वे गेट बा — करंट खाली एक दिशा में जा सकै!"),
    ],
    "ep03-oneway": [
        ("arjun", "सही दिशा? करंट आराम से बहै।"),
        ("nisha", "उल्टा कइल त? रास्ता बंद — करंट लगभग सुन्न!"),
    ],
    "ep03-led": [
        ("meera", "LED भी एक डायोड बा — करंट मिलते ही बत्ती जरावै!"),
        ("kabir", "ओकरा साथे एक छोटा resistor — ताकि LED सुरक्षित रहै!"),
    ],
    "ep03-transistor": [
        ("arjun", "अब आवै सबसे ज़रूरी हीरो — ट्रांजिस्टर!"),
        ("nisha", "ई अइसन स्विच बा, जे करंट से ना, गेट के वोल्टेज से कंट्रोल होवै!"),
        ("kabir", "गेट पर वोल्टेज देल त — करंट चालू माने ऑन; वोल्टेज हटावल त — बंद!"),
    ],
    "ep03-bits": [
        ("arjun", "ऑन माने वन, ऑफ़ माने ज़ीरो — बस एही कंप्यूटर के भाषा बा!"),
        ("meera", "अरबों अइसन स्विच मिल के फोटो, वीडियो आ AI चलावै!"),
    ],
    "ep03-next": [
        ("meera", "LED उल्टा लगा देल त जलेगी कि ना? कमेंट कर!"),
        ("arjun", "नेक्स्ट: लॉजिक गेट्स — ज़ीरो-वन से फैसला कइसे होवै!"),
    ],
}
MAG_BASE_SPEED = 1.20
MAG_MAX_SPEED = 1.65

# Hindi + English technical terms (same content as the Magahi script).
# This replaces the older shorter `hi` narration inside the builder.
HI_LINES = {
    "ep03-hook": [
        ("meera", "अरे सुनो! रेत से बनी ये चिप, और इसमें AI? चलो, एक छोटे switch से पूरी कहानी समझो!"),
    ],
    "ep03-lanes": [
        ("arjun", "कॉपर current को आगे बढ़ाता है, रबर रास्ता रोकता है!"),
        ("nisha", "सिलिकॉन बीच में है — ना पूरा conductor, ना insulator।"),
    ],
    "ep03-doping": [
        ("arjun", "शुद्ध सिलिकॉन में current ठीक से नहीं बहता, इसलिए थोड़ा मसाला मिलाया जाता है — doping!"),
        ("meera", "extra electrons वाला N-type, और खाली जगह यानी holes वाला P-type!"),
    ],
    "ep03-diode": [
        ("meera", "अब P-type और N-type को जोड़ा जाता है — तो बन जाता है diode!"),
        ("kabir", "ये एक one-way gate है — current सिर्फ़ एक दिशा में जा सकता है!"),
    ],
    "ep03-oneway": [
        ("arjun", "सही दिशा? current आराम से बहता है।"),
        ("nisha", "उल्टा किया तो? रास्ता बंद — current लगभग zero!"),
    ],
    "ep03-led": [
        ("meera", "LED भी एक diode है — current मिलते ही बत्ती जला देता है!"),
        ("kabir", "उसके साथ एक छोटा resistor — ताकि LED safe रहे!"),
    ],
    "ep03-transistor": [
        ("arjun", "अब आता है सबसे ज़रूरी hero — transistor!"),
        ("nisha", "ये ऐसा switch है, जो current से नहीं, gate के voltage से control होता है!"),
        ("kabir", "gate पर voltage दिया तो — current चालू माने ON; voltage हटाया तो — OFF!"),
    ],
    "ep03-bits": [
        ("arjun", "ON माने one, OFF माने zero — बस यही computer की भाषा है!"),
        ("meera", "अरबों ऐसे switches मिलकर photo, video और AI चलाते हैं!"),
    ],
    "ep03-next": [
        ("meera", "LED उल्टा लगा दिया तो जलेगी या नहीं? comment करो!"),
        ("arjun", "Next: logic gates — zero-one से फ़ैसला कैसे होता है!"),
    ],
}
HI_BASE_SPEED = 1.08
HI_MAX_SPEED = 1.40


def build_lang(lang: str):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    tts_holder = {"tts": None}
    scenes = []
    placed_all = []
    scene_starts = []
    total_frames = 0
    txt_rows = [f"Electronics Ep 03 — SAND se AI (77s, revised 2D/3D/2.5D) | voice={lang}",
                "English screen text / 3-language narration", ""]
    prev_out = 0
    for idx, scene_id in enumerate(SCENE_ORDER):
        spec = {"target": SCENE_TARGETS[scene_id]}
        narr = NARR[scene_id]
        target_frames = round(spec["target"] * FPS)
        if abs(target_frames / FPS - spec["target"]) > 1e-6:
            raise SystemExit(f"{scene_id}: target not frame-exact, target={spec['target']}")
        transition = TRANSITIONS.get(scene_id)
        out_frames = round(transition["duration"] * FPS) if transition else 0
        incoming = prev_out
        in_dt = incoming / FPS
        duration = (target_frames + out_frames) / FPS
        scene_start = total_frames / FPS

        mag_lang = lang in ("mag", "bho")
        fit_lang = mag_lang or lang == "hi"
        if mag_lang:
            say_lines = MAG_LINES[scene_id]
            max_speed = MAG_MAX_SPEED
            speed = MAG_BASE_SPEED
        elif lang == "hi":
            say_lines = HI_LINES[scene_id]
            max_speed = HI_MAX_SPEED
            speed = HI_BASE_SPEED
        else:
            say_lines = [(speaker_key, {"hi": hi, "en": en, "bn": bn}[lang])
                         for speaker_key, hi, en, bn in narr["lines"]]
            max_speed = 1.0
            speed = 1.0
        fixed = narr["lead"] + narr["tail"] + narr["gap"] * (len(say_lines) - 1)
        while True:
            lines = []
            for speaker_key, say in say_lines:
                preset = EP03_SPEAKERS[speaker_key]["voice"]
                if fit_lang:
                    arr = synth(lang, say, preset, tts_holder, speed=speed)
                else:
                    # edge-tts voices are selected by gender ("F" / "M")
                    arr = synth(lang, say, "F" if preset.startswith("F") else "M",
                                tts_holder)
                lines.append({"speaker": speaker_key, "say": say, "pcm": arr,
                              "dur": len(arr) / SR})
            content = sum(l["dur"] for l in lines) + narr["gap"] * (len(lines) - 1)
            total_used = narr["lead"] + narr["tail"] + content
            if not fit_lang or total_used <= spec["target"] + 1e-6:
                break
            if speed >= max_speed:
                raise SystemExit(
                    f"{scene_id} [{lang}]: narration {total_used:.2f}s exceeds "
                    f"slot {spec['target']:.2f}s even at speed={speed:.2f}")
            avail = spec["target"] - fixed
            new_speed = min(max_speed,
                            max(speed + 0.04, speed * content / avail + 0.02))
            print(f"  [{lang}] {scene_id}: {total_used:.2f}s > {spec['target']:.1f}s, "
                  f"speed {speed:.2f} -> {new_speed:.2f}", flush=True)
            speed = round(new_speed, 3)
        free = spec["target"] - narr["tail"] - narr["lead"] - content
        offset = max(0.0, free / 2.0)
        if scene_id == "ep03-hook":
            offset = min(offset, HOOK_OFFSET)
        cursor = narr["lead"] + offset
        placed = []
        for i, line in enumerate(lines):
            placed.append({**line, "start": round(cursor, 3),
                           "end": round(cursor + line["dur"], 3)})
            if i < len(lines) - 1:
                cursor += line["dur"] + narr["gap"]
        used = placed[-1]["end"] + narr["tail"]
        if used > spec["target"] + 1e-6:
            raise SystemExit(f"{scene_id} [{lang}]: narration {used:.2f}s exceeds "
                             f"slot {spec['target']:.2f}s")

        times = {"dur": round(max((target_frames - incoming) / FPS, 0.1), 4)}
        for i, line in enumerate(placed, start=1):
            times[f"l{i}"] = line["start"]
            times[f"e{i}"] = line["end"]
        template, extra = BUILDERS[scene_id](times)
        if in_dt:
            shift_times(extra, in_dt)
        scene = {"id": scene_id, "template": template,
                 "duration": round(duration, 4)}
        if transition:
            scene["transition"] = transition
        scene.update(extra)
        scenes.append(scene)
        placed_all.append((scene_start, placed))
        scene_starts.append(scene_start)

        txt_rows.append(f"SCENE {idx + 1} [{scene_start:.2f}s - "
                        f"{scene_start + target_frames / FPS:.2f}s] {scene_id} "
                        f"({template}, cue {target_frames / FPS:.2f}s)")
        for line in placed:
            sp = EP03_SPEAKERS[line["speaker"]]
            txt_rows.append(f"  [{scene_start + line['start']:.2f}s] "
                            f"{sp['say_name']} ({lang}): {line['say']}")
        txt_rows.append("")
        print(f"[{lang}] {idx + 1} {scene_id:<17} slot {spec['target']:.1f}s | "
              f"voice {placed[0]['start']:.2f}-{placed[-1]['end']:.2f} "
              f"(slack {spec['target'] - used:+.2f}s)", flush=True)
        total_frames += target_frames
        prev_out = out_frames

    total_duration = total_frames / FPS
    total_samples = int(round(total_duration * SR))
    narration = np.zeros(total_samples, dtype=np.float32)
    for scene_start, placed in placed_all:
        for line in placed:
            idx = int(round((scene_start + line["start"]) * SR))
            pcm = line["pcm"]
            end = min(total_samples, idx + len(pcm))
            if idx < total_samples and end > idx:
                narration[idx:end] += pcm[:end - idx]
    # same narration soft-limiter as Ep02 final (peak 1.55 -> 0.68 ceiling)
    gain = 1.55 * LANG_GAIN.get(lang, 1.0)
    narration = 0.68 * np.tanh(narration * gain / 0.68)
    ceil, g2 = LANG_POST[lang]
    narration = ceil * np.tanh(narration * g2 / ceil)
    narr_path = OUT_DIR / NARR_NAME.format(lang=lang)
    sf.write(str(narr_path), narration, SR, subtype="PCM_16")
    # 77s stems: extended music + fresh SFX whooshes/accents on the new cues.
    prepare_ep03_audio(OUT_DIR / "audio", ROOT / "projects" / "audio",
                       total_duration=77.0)
    audio = {
        "ducking": {"duck_gain": 0.45, "attack": 0.04, "release": 0.28},
        "tracks": [
            {"role": "music", "wav": f"audio/{MUSIC_NAME}", "gain": LANG_MUSIC[lang]},
            {"role": "narration", "wav": NARR_NAME.format(lang=lang)},
            {"role": "sfx", "wav": f"audio/{SFX_NAME}", "gain": LANG_SFX[lang]},
        ],
    }
    project = {
        "uss_version": "0.1",
        "project": {"name": f"Electronics Ep 03 | SAND se AI ({lang})",
                    "width": 1080, "height": 1920, "fps": FPS,
                    "output": f"electronics_ep03_{lang}.mp4"},
        "brand": {"background": "#FFF6E3", "foreground": INK, "accent": GOLD},
        "scenes": scenes,
        "audio": audio,
    }
    validate_project(project, OUT_DIR)
    draft = json.loads(json.dumps(project))
    draft["project"].update(name=f"Electronics Ep 03 Draft ({lang})", width=540,
                            height=960,
                            output=f"electronics_ep03_{lang}_draft.mp4")
    validate_project(draft, OUT_DIR)
    (OUT_DIR / PROJECT_NAME.format(lang=lang)).write_text(
        json.dumps(project, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT_DIR / DRAFT_NAME.format(lang=lang)).write_text(
        json.dumps(draft, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT_DIR / SCRIPT_NAME.format(lang=lang)).write_text(
        "\n".join(txt_rows).strip() + "\n", encoding="utf-8")
    print(f"[{lang}] TOTAL {total_frames} frames | {total_duration:.2f}s -> "
          f"{PROJECT_NAME.format(lang=lang)}", flush=True)


def main(argv):
    langs = argv or ["hi", "en", "bn", "mag"]
    for lang in langs:
        if lang not in LANG_KEY:
            raise SystemExit(f"unknown language: {lang}")
        build_lang(lang)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))