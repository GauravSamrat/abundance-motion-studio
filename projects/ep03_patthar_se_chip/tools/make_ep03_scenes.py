"""Build the Ep 3 "Patthar se Chip?" Motion Studio project from episode_timed.json.

Reads  projects/ep03_patthar_se_chip/episode_timed.json  (voice-measured timings)
Writes projects/ep03_patthar_se_chip/episode_project.json (one 12-scene ad_scene
       project: 720x1280 @ 24 fps preview; design space 1080x1920)

Layout rules from the blueprint: keep faces and captions out of the bottom
380 px and the right 150 px; dialogue captions sit around y 1350-1450; Roman
dialogue is burned in as captions. Ratta/Khurach always reference the shared
library ids chr_ratta_01 / chr_khurach_01.

Usage:  py -3.11 projects/ep03_patthar_se_chip/tools/make_ep03_scenes.py
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PROJECT_DIR = ROOT / "projects" / "ep03_patthar_se_chip"
sys.path.insert(0, str(ROOT / "src"))

import library  # noqa: E402
from validator import validate_project  # noqa: E402

TIMED = PROJECT_DIR / "episode_timed.json"
OUT = PROJECT_DIR / "episode_project.json"
LOCK = PROJECT_DIR / "assets.lock.json"

W, H = 1080, 1920
RATTA = "chr_ratta_01"
KHURACH = "chr_khurach_01"

# asset id -> (file name, width, height) for every Ep 3 photo/prop used below.
PROP = {
    "remote": ("prop_ep03_remote_01", "remote.png", 420, 640),
    "chip": ("prop_ep03_chip_01", "chip.png", 320, 240),
    "battery": ("prop_ep03_battery_01", "battery.png", 380, 230),
    "sand": ("prop_ep03_sand_01", "sand.png", 440, 270),
    "quartz": ("prop_ep03_quartz_01", "quartz.png", 320, 320),
    "flowerpot": ("prop_ep03_flowerpot_01", "flowerpot.png", 440, 340),
    "lattice": ("prop_ep03_lattice_01", "lattice.png", 760, 760),
    "lump": ("prop_ep03_silicon_lump_01", "silicon_lump.png", 340, 260),
    "wafer": ("prop_ep03_wafer_01", "wafer.png", 560, 420),
    "copper": ("prop_ep03_copper_wire_01", "copper_wire.png", 620, 440),
    "caption_plate": ("prop_ep03_caption_plate_01", "caption_plate.png", 980, 140),
    "card_plate": ("prop_ep03_card_plate_01", "card_plate.png", 980, 300),
    "glass": ("prop_ep03_glass_01", "glass.png", 286, 572),
    "rail": ("prop_ep03_factory_rail_01", "rail.png", 1080, 170),
    "scanline": ("prop_ep03_scanline_01", "scanline.png", 260, 22),
}

ENV = {
    "lab": ("env_khatpat_lab_01", "#0B252B", "#16474C", "#3CE9F4"),
    "terrace": ("env_khatpat_terrace_02", "#070B26", "#2A2550", "#FFD9A0"),
    "quartz": ("env_ep03_inside_quartz_01", "#050A24", "#0E2460", "#8FD3FF"),
    "factory": ("env_ep03_factory_01", "#1A0E2C", "#4A2238", "#FFC46A"),
    "cleanroom": ("env_ep03_cleanroom_01", "#DCEEF4", "#B7D6E4", "#0E4F68"),
}

GRADES = {
    "lab": {"exposure": 1.0, "contrast": 1.04, "saturation": 1.04, "temperature": 0.02},
    "terrace": {"exposure": 1.0, "contrast": 1.03, "saturation": 1.05, "temperature": -0.02},
    "quartz": {"exposure": 1.02, "contrast": 1.05, "saturation": 1.08, "temperature": -0.05},
    "factory": {"exposure": 1.0, "contrast": 1.05, "saturation": 1.06, "temperature": 0.07},
    "cleanroom": {"exposure": 1.0, "contrast": 1.0, "saturation": 0.96, "temperature": -0.03},
}


# --------------------------------------------------------------------------- element helpers
def bg(kind: str, zoom, focal_x=0.5, focal_y=0.5, seed=11, x_frames=None):
    asset_id, _top, _bottom, _accent = ENV[kind]
    element = {
        "kind": "photo", "path": f"assets/library/{asset_id}/bg.png",
        "x": 0, "y": 0, "width": W, "height": H, "focal_x": focal_x, "focal_y": focal_y,
        "keyframes": {"zoom": zoom}, "grade": GRADES[kind],
        "grain": 0.03, "vignette": 0.22, "seed": seed,
    }
    if x_frames:
        element["keyframes"]["x"] = x_frames
    return element


def prop(name: str, x, y, width, height=None, **extra):
    asset_id, file_name, pw, ph = PROP[name]
    if height is None:
        height = round(width * ph / pw, 1)
    element = {
        "kind": "photo", "path": f"assets/library/{asset_id}/{file_name}",
        "x": x, "y": y, "width": width, "height": height,
        "focal_x": 0.5, "focal_y": 0.5, "grain": 0.0, "vignette": 0.0,
    }
    element.update(extra)
    return element


def rig(asset, pose, expression, x, y, scale, facing="right", **extra):
    element = {
        "kind": "rig", "asset": asset, "pose": pose, "expression": expression,
        "x": x, "y": y, "scale": scale, "flip_x": facing == "left",
    }
    element.update(extra)
    return element


def text(body, x, y, size, colour, family="sans", weight="bold", align="left",
         max_width=None, tracking=0.0, leading=1.16, **extra):
    element = {
        "kind": "text", "text": body, "x": x, "y": y, "size": size, "family": family,
        "weight": weight, "colour": colour, "align": align,
    }
    if max_width is not None:
        element["max_width"] = max_width
    if tracking:
        element["tracking"] = tracking
    if family == "serif" or leading != 1.16:
        element["leading"] = leading
    element.update(extra)
    return element


def kicker(colour, dur):
    return text("ABUNDANCE FUTURE  \u00b7  EP 03", 84, 88, 26, colour,
                tracking=5, max_width=820, start=0.05, end=dur, **{"in": 0.35})


def jitter(start, end, base, amp, period=0.2):
    frames = [[round(start, 3), base]]
    t = start + period
    sign = 1
    while t < end - 0.02:
        frames.append([round(t, 3), round(base + amp * sign, 2)])
        sign = -sign
        t += period
    frames.append([round(end, 3), base])
    return frames


# Blueprint safe area: nothing important inside the right 150 px or bottom 380 px.
# Captions/notes/card are centred at x=465 so a 900-930 px plate still ends by ~x=930.
SAFE_CX = 465.0


def text_height(text_body, size, max_width=820.0):
    approx = len(text_body) * size * 0.56
    lines = max(1, math.ceil(approx / max_width))
    return lines * size * 1.1


def caption_elements(seg, D, note_colour="#FFE9B8", dialogue_colour="#F8F1DF"):
    """Burn Roman dialogue captions in the y 1350-1450 safe band.

    Short lines get a compact plate so props/characters at the edges stay
    visible; long lines wrap to two lines on a full-width plate. Blueprint
    "note" captions (accuracy notes) sit in a small top band under the kicker so
    they never collide with dialogue captions."""
    dur = seg["duration"]
    lines = seg["dialogue"]
    elements = []
    for index, line in enumerate(lines):
        start = float(line["at"])
        natural_end = start + float(line["duration"]) + 0.18
        limit = float(lines[index + 1]["at"]) - 0.03 if index + 1 < len(lines) else dur
        end = min(dur, natural_end, limit)
        if end - start < 0.35:
            continue
        body = line["roman"]
        size = 42 if text_height(body, 42) <= 92 else 38
        block = text_height(body, size)
        approx_w = len(body) * size * 0.56
        lines_needed = max(1, math.ceil(approx_w / 820.0))
        plate_w = round(min(900.0, max(260.0, approx_w + 96.0))) if lines_needed == 1 else 900
        top = 1338 + max(0.0, (140 - block) / 2.0 - 6)
        elements.append(prop("caption_plate", round(SAFE_CX - plate_w / 2.0), 1330, plate_w, 140,
                             start=round(start - 0.06, 3), end=round(end, 3), **{"in": 0.1, "out": 0.08}))
        elements.append(text(body, SAFE_CX, round(top, 1), size, dialogue_colour, weight="bold",
                             align="center", max_width=820, leading=1.1,
                             start=round(start, 3), end=round(end, 3), **{"in": 0.1, "out": 0.08}))
    for note in seg.get("captions", []):
        if note.get("kind") != "note":
            continue
        start = float(note["at"])
        end = min(dur, start + float(note["duration"]))
        approx_w = len(note["text"]) * 34 * 0.56
        plate_w = round(min(860.0, max(300.0, approx_w + 90.0)))
        elements.append(prop("caption_plate", round(SAFE_CX - plate_w / 2.0), 150, plate_w, 92,
                             start=round(start - 0.08, 3), end=round(end, 3), **{"in": 0.2, "out": 0.2}))
        elements.append(text(note["text"], SAFE_CX, 176, 34, note_colour, weight="bold", align="center",
                             max_width=820, start=round(start, 3), end=round(end, 3),
                             **{"in": 0.2, "out": 0.2}))
    return elements


# --------------------------------------------------------------------------- scenes
def s01(seg, D):
    dur = seg["duration"]
    return [
        bg("lab", [[0, 1.0], [dur, 1.06]], 0.5, 0.55, seed=101,
           x_frames=[[0, 0], [0.62, 0], [0.68, 6], [0.74, -5], [0.80, 4], [0.86, -3], [0.92, 0], [dur, 0]]),
        rig(KHURACH, "tinker", "focus", 680, 1430, 1.28, "left", start=0.0, **{"in": 0.15}, ease="linear",
            keyframes={"y": jitter(0.0, min(dur, 1.4), 1430, -18, 0.18),
                       "x": jitter(0.0, dur, 680, 6, 0.24),
                       "rotation": jitter(0.0, dur, 1.5, 2.0, 0.28)}),
        prop("remote", 500, 1230, 300, 457, start=0.0, **{"in": 0.2}),
        rig(RATTA, "startled", "surprised", 310, 1160, 1.24, "right", start=0.0, **{"in": 0.15},
            keyframes={"y": [[0, 1160], [0.3, 1106], [0.9, 1150], [1.5, 1110], [2.1, 1150],
                             [2.7, 1114], [dur, 1132]],
                       "rotation": [[0, -3], [0.5, 3], [1.0, -2], [1.6, 2.5], [2.2, -2], [dur, 0]]}),
        prop("chip", 630, 1260, 60, 45, start=0.22, end=1.12, **{"in": 0.04, "out": 0.08},
             keyframes={"x": [[0.22, 630], [0.45, 612], [0.75, 520], [0.95, 360], [1.12, 200]],
                        "y": [[0.22, 1260], [0.45, 1230], [0.75, 1080], [0.95, 800], [1.12, 540]],
                        "width": [[0.22, 60], [0.45, 82], [0.75, 250], [0.95, 610], [1.12, 880]],
                        "height": [[0.22, 45], [0.45, 62], [0.75, 188], [0.95, 458], [1.12, 660]]}),
        kicker("#3CE9F4", dur),
        *caption_elements(seg, D),
    ]


def s02(seg, D):
    dur = seg["duration"]
    k1 = D["K1"]["at"]
    return [
        bg("lab", [[0, 1.0], [dur, 1.06]], 0.5, 0.55, seed=102),
        rig(KHURACH, "curious", "curious", 680, 1410, 1.28, "left", start=0.0, **{"in": 0.3},
            keyframes={"y": [[0, 1410], [1.0, 1400], [2.0, 1410], [3.0, 1398], [4.6, 1410], [7.0, 1402], [dur, 1410]],
                       "rotation": [[0, 0], [max(0.3, k1 + 0.3), 5.0], [max(0.9, k1 + 0.9), -1.0], [4.0, 0], [dur, 0]]}),
        prop("remote", 380, 1250, 220, 335, start=0.0, **{"in": 0.3}),
        prop("battery", 790, 1540, 150, 91, start=0.2, **{"in": 0.3}),
        rig(RATTA, "lecture", "confident", 320, 1120, 1.24, "right", start=0.2, **{"in": 0.4},
            keyframes={"y": [[0.2, 1150], [1.4, 1126], [2.6, 1090], [4.2, 1098], [6.0, 1088], [7.4, 1126], [dur, 1150]],
                       "rotation": [[0.2, -2], [3.0, 1.5], [6.0, -1.5], [dur, 2]]}),
        prop("chip", 210, 1180, 180, 135, start=0.0, end=dur, **{"in": 0.05},
             keyframes={"x": [[0, 480], [0.55, 262], [0.8, 210], [dur, 210]],
                        "y": [[0, 640], [0.55, 1110], [0.8, 1180], [2.0, 1168], [3.4, 1180], [dur, 1174]],
                        "width": [[0, 180], [0.55, 110], [0.8, 96], [dur, 96]],
                        "height": [[0, 135], [0.55, 82], [0.8, 72], [dur, 72]]}),
        kicker("#3CE9F4", dur),
        *caption_elements(seg, D),
    ]


def s03(seg, D):
    dur = seg["duration"]
    r3, k3, r4 = D["R3"]["at"], D["K3"]["at"], D["R4"]["at"]
    return [
        bg("lab", [[0, 1.06], [dur, 1.0]], 0.5, 0.52, seed=103),
        rig(KHURACH, "curious", "curious", 660, 1400, 1.4, "left", start=0.0, **{"in": 0.35},
            keyframes={"rotation": [[0, 0], [0.9, 5.5], [1.8, 5.5], [2.6, 0], [4.4, 0], [5.2, 4.5],
                                    [6.0, -1.0], [min(dur, r4 + 0.4), 0], [dur, 0]],
                       "y": [[0, 1400], [2.6, 1392], [dur, 1396]]}),
        prop("chip", 560, 1612, 110, 82, start=0.2, **{"in": 0.3}),
        # Ratta thinks, brightens for R3 ("Easy. Silica se!"), then is stuck again.
        rig(RATTA, "think", "thinking", 350, 1080, 1.3, "right", start=0.0, end=round(max(0.1, r3 - 0.05), 3),
            **{"in": 0.35, "out": 0.12}),
        rig(RATTA, "lecture", "confident", 350, 1080, 1.3, "right", start=round(r3, 3),
            end=round(min(dur, max(r3 + 0.4, k3 + 0.25)), 3), **{"in": 0.12, "out": 0.12},
            keyframes={"y": [[r3, 1090], [r3 + 0.6, 1058], [k3 + 0.25, 1082]]}),
        rig(RATTA, "think", "thinking", 350, 1080, 1.3, "right", start=round(max(0.1, k3 + 0.3), 3),
            end=dur, **{"in": 0.12, "out": 0.0}),
        text("\u2022 \u2022 \u2022", 400, 906, 72, "#3CE9F4", align="center", start=round(max(0.1, r4 - 1.7), 3),
             end=round(r4 - 0.05, 3), **{"in": 0.25, "out": 0.15}),
        kicker("#3CE9F4", dur),
        *caption_elements(seg, D),
    ]


def s04(seg, D):
    dur = seg["duration"]
    return [
        bg("terrace", [[0, 1.02], [dur, 1.06]], 0.5, 0.45, seed=104),
        rig(RATTA, "cheer", "delighted", 715, 1120, 1.22, "left", start=0.1, **{"in": 0.35},
            keyframes={"y": [[0.1, 1150], [0.7, 1088], [1.3, 1140], [3.2, 1100], [4.8, 1146],
                             [6.4, 1100], [8.0, 1144], [dur, 1124]],
                       "rotation": [[0.1, 2], [2.5, -2], [5, 2], [dur, -1]]}),
        rig(KHURACH, "excited", "happy", 350, 1440, 1.26, "right", start=0.15, **{"in": 0.35},
            keyframes={"y": [[0.15, 1440], [0.5, 1394], [0.85, 1440], [1.6, 1440], [1.95, 1390],
                             [2.3, 1440], [4.0, 1430], [6.0, 1440], [dur, 1436]],
                       "rotation": [[0.15, -2], [1.95, 2], [4.2, -1.5], [dur, 0]]}),
        prop("sand", 500, 1280, 320, 196, start=0.45, **{"in": 0.12},
             keyframes={"y": [[0.45, 1236], [0.62, 1295], [0.78, 1274], [0.95, 1280], [dur, 1280]],
                        "width": [[0.45, 278], [0.62, 342], [0.78, 312], [0.95, 320], [dur, 320]],
                        "height": [[0.45, 170], [0.62, 210], [0.78, 191], [0.95, 196], [dur, 196]]}),
        kicker("#FFD9A0", dur),
        *caption_elements(seg, D),
    ]


def s05(seg, D):
    dur = seg["duration"]
    k4 = D["K4"]["at"]
    return [
        bg("terrace", [[0, 1.0], [dur, 1.2]], 0.5, 0.5, seed=105),
        rig(KHURACH, "tinker", "focus", 390, 1440, 1.3, "right", start=0.0, **{"in": 0.3}, ease="linear",
            keyframes={"x": jitter(0.0, 3.6, 390, 7, 0.2) + [[dur, 390]],
                       "rotation": jitter(0.0, 3.6, 1.5, 2.6, 0.24) + [[dur, 1.5]],
                       "y": [[0, 1440], [0.9, 1436], [1.3, 1444], [3.4, 1440], [dur, 1440]]}),
        # Squeezed sand heap stays on the terrace floor.
        prop("sand", 180, 1320, 330, 203, start=0.0, **{"in": 0.25},
             keyframes={"width": [[0, 330], [0.8, 330], [1.15, 262], [3.4, 238], [dur, 238]],
                        "height": [[0, 203], [0.8, 203], [1.15, 161], [3.4, 146], [dur, 146]],
                        "x": [[0, 180], [0.8, 180], [1.15, 190], [3.4, 196], [dur, 196]],
                        "y": [[0, 1330], [0.8, 1326], [1.15, 1348], [3.4, 1356], [dur, 1356]]}),
        # Sand-burst sprite (0.6 s).
        prop("sand", 220, 1280, 240, 147, start=0.92, end=1.95, **{"in": 0.05, "out": 0.55},
             keyframes={"x": [[0.92, 160], [1.2, 280], [1.95, 400]],
                        "y": [[0.92, 1260], [1.2, 1040], [1.95, 850]],
                        "width": [[0.92, 220], [1.2, 460], [1.6, 540]],
                        "height": [[0.92, 135], [1.2, 282], [1.6, 331]]}),
        # Ratta: startled, drops 60 px, settles with a bounce; grains stick.
        rig(RATTA, "startled", "surprised", 715, 1120, 1.24, "left", start=0.0, end=round(k4 + 0.1, 3),
            **{"in": 0.3, "out": 0.25},
            keyframes={"y": [[0, 1110], [0.9, 1110], [1.15, 1180], [1.32, 1150], [1.48, 1172],
                             [1.62, 1160], [k4 + 0.1, 1160]],
                       "rotation": [[0, 0], [0.95, 0], [1.2, -5], [1.6, 3], [2.2, 0], [k4 + 0.1, 0]]}),
        rig(RATTA, "think", "thinking", 715, 1120, 1.24, "left", start=round(k4 + 0.15, 3), end=dur,
            **{"in": 0.3, "out": 0.0},
            keyframes={"y": [[k4 + 0.15, 1160], [k4 + 1.0, 1164], [dur, 1160]]}),
        kicker("#FFD9A0", dur),
        *caption_elements(seg, D),
    ]


def s06(seg, D):
    dur = seg["duration"]
    k5, r7 = D["K5"]["at"], D["R7"]["at"]
    return [
        bg("terrace", [[0, 1.08], [dur, 1.02]], 0.5, 0.42, seed=106),
        prop("flowerpot", 150, 1500, 300, 232, start=0.0, **{"in": 0.3}),
        rig(KHURACH, "excited", "happy", 380, 1260, 1.3, "right", start=0.0, **{"in": 0.35},
            keyframes={"y": [[0, 1330], [0.6, 1300], [1.3, 1250], [2.0, 1230], [4.5, 1240], [6.0, 1232], [dur, 1240]],
                       "rotation": [[0, 6], [1.0, 2], [2.0, -3], [4.4, -3], [6.0, 0], [dur, 0]]}),
        (quartz := prop("quartz", 400, 960, 210, 210, start=1.15, **{"in": 0.2},
                        keyframes={"y": [[1.15, 1150], [2.0, 960], [2.4, 942], [3.2, 956], [4.6, 940],
                                         [6.0, 954], [8.0, 944], [dur, 952]],
                                   "x": [[1.15, 380], [2.0, 400], [dur, 400]],
                                   "zoom": [[1.15, 1.0], [r7 + 0.3, 1.06], [r7 + 1.0, 1.0], [dur, 1.03]]})),
        prop("scanline", 392, 900, 236, 20, start=max(0.2, r7 - 0.4), end=min(dur, r7 + 2.4),
             **{"in": 0.15, "out": 0.25},
             keyframes={"y": [[max(0.2, r7 - 0.4), 880], [min(dur, r7 + 2.4), 1230]]}),
        # Ratta: curious, then delighted wonder while explaining.
        rig(RATTA, "curious", "curious", 725, 1140, 1.22, "left", start=0.1, end=round(max(0.5, r7 + 0.05), 3),
            **{"in": 0.35, "out": 0.12},
            keyframes={"y": [[0.1, 1140], [1.2, 1126], [2.2, 1136], [r7 + 0.05, 1128]]}),
        rig(RATTA, "cheer", "delighted", 725, 1140, 1.22, "left", start=round(max(0.2, r7 + 0.1), 3), end=dur,
            **{"in": 0.12, "out": 0.0},
            keyframes={"y": [[r7 + 0.1, 1140], [r7 + 0.7, 1100], [r7 + 1.3, 1138], [r7 + 2.5, 1122],
                             [r7 + 4.0, 1138], [dur, 1128]],
                       "rotation": [[r7 + 0.1, 0], [r7 + 1.0, -2], [r7 + 3.0, 2], [dur, -1]]}),
        kicker("#FFD9A0", dur),
        *caption_elements(seg, D),
    ]


def s07(seg, D):
    dur = seg["duration"]
    k6 = D["K6"]["at"]
    return [
        bg("quartz", [[0, 1.0], [dur, 1.08]], 0.5, 0.5, seed=107),
        prop("lattice", 180, 560, 720, 720, start=0.3, **{"in": 0.5},
             keyframes={"x": [[0.3, 180], [k6, 180], [k6 + 0.3, 168], [k6 + 0.6, 192], [k6 + 0.9, 176],
                              [k6 + 1.3, 180], [dur, 180]],
                        "width": [[0.3, 720], [k6, 720], [k6 + 0.3, 736], [k6 + 0.9, 706],
                                  [k6 + 1.3, 720], [dur, 722]],
                        "height": [[0.3, 720], [k6, 720], [k6 + 0.3, 736], [k6 + 0.9, 706],
                                   [k6 + 1.3, 720], [dur, 722]]}),
        rig(RATTA, "lecture", "confident", 735, 1060, 1.12, "left", start=0.2, **{"in": 0.4},
            keyframes={"y": [[0.2, 1070], [1.6, 1052], [3.4, 1068], [5.2, 1050], [6.6, 1066],
                             [8.4, 1054], [9.8, 1068], [dur, 1060]],
                       "rotation": [[0.2, -2], [2.5, 1.5], [5, -1.5], [8.5, 2], [dur, -1]]}),
        rig(KHURACH, "tinker", "focus", 240, 1335, 1.15, "right", start=0.2, **{"in": 0.4},
            keyframes={"x": [[0.2, 240], [k6 - 0.15, 240], [k6 + 0.15, 208], [k6 + 0.45, 250],
                             [k6 + 0.75, 214], [k6 + 1.05, 246], [k6 + 1.5, 240], [dur, 240]],
                       "rotation": [[0.2, 1], [k6 - 0.15, 1], [k6 + 0.15, 6], [k6 + 0.45, -3],
                                    [k6 + 0.75, 5], [k6 + 1.5, 1], [dur, 1]],
                       "y": [[0.2, 1335], [k6, 1335], [k6 + 0.15, 1323], [k6 + 0.75, 1327], [k6 + 1.5, 1335], [dur, 1335]]}),
        kicker("#8FD3FF", dur),
        *caption_elements(seg, D),
    ]


def s08(seg, D):
    dur = seg["duration"]
    return [
        bg("factory", [[0, 1.0], [dur, 1.07]], 0.5, 0.45, seed=108),
        # Quartz chunk drops from the left chute into the furnace window.
        prop("quartz", 150, 420, 120, 120, start=0.4, end=2.4, **{"in": 0.15, "out": 0.45},
             keyframes={"x": [[0.4, 130], [1.6, 300], [2.2, 380]],
                        "y": [[0.4, 390], [1.6, 590], [2.2, 700]],
                        "width": [[0.4, 120], [2.2, 84]], "height": [[0.4, 120], [2.2, 84]]}),
        # Resulting silicon collects inside the glowing window (simplified).
        prop("lump", 470, 830, 150, 115, start=5.4, **{"in": 0.7},
             keyframes={"zoom": [[5.4, 1.0], [7.4, 1.08], [9.0, 1.0], [dur, 1.04]]}),
        rig(KHURACH, "curious", "curious", 262, 1290, 0.95, "right", start=0.0, **{"in": 0.4},
            keyframes={"y": [[0, 1290], [1.5, 1282], [3.0, 1290], [dur, 1288]],
                       "rotation": [[0, 0], [2.4, 4], [5.0, -2], [8.0, 2], [dur, 0]]}),
        rig(RATTA, "lecture", "confident", 765, 1100, 0.95, "left", start=0.0, **{"in": 0.4},
            keyframes={"y": [[0, 1100], [2.0, 1082], [4.0, 1100], [6.0, 1080], [8.0, 1098], [dur, 1090]],
                       "rotation": [[0, -2], [3, 2], [6, -1.5], [dur, 1]]}),
        # Safety rail overlay in front of the characters (they stay behind it).
        prop("rail", 0, 1470, 1080, 170, start=0.0, **{"in": 0.3}),
        kicker("#FFC46A", dur),
        *caption_elements(seg, D),
    ]


def s09(seg, D):
    dur = seg["duration"]
    return [
        bg("factory", [[0, 1.06], [dur, 1.13]], 0.5, 0.55, seed=109),
        prop("lump", 470, 1040, 200, 153, start=0.0, **{"in": 0.2},
             keyframes={"x": jitter(1.0, 1.7, 470, 11, 0.1) + [[dur, 470]],
                        "y": jitter(1.0, 1.7, 1040, -3, 0.1) + [[dur, 1040]]}),
        rig(KHURACH, "tinker", "focus", 350, 1310, 1.22, "right", start=0.0, **{"in": 0.3},
            keyframes={"x": [[0, 350], [0.9, 340], [1.05, 360], [1.2, 338], [1.35, 358], [1.5, 344],
                             [1.7, 352], [2.2, 350], [dur, 350]],
                       "rotation": [[0, 3], [1.1, -2], [1.3, 3], [1.7, 0], [dur, 2]],
                       "y": [[0, 1310], [1.0, 1302], [1.4, 1312], [2.2, 1310], [dur, 1306]]}),
        rig(RATTA, "lecture", "confident", 720, 1120, 1.22, "left", start=1.2, **{"in": 0.25},
            keyframes={"x": [[1.2, 800], [1.85, 676], [2.4, 700], [dur, 696]],
                       "y": [[1.2, 1120], [1.85, 1112], [3.4, 1100], [5.0, 1114], [7.0, 1098], [dur, 1110]],
                       "rotation": [[1.2, -3], [2.4, 0], [4.0, 2], [dur, -1]]}),
        kicker("#FFC46A", dur),
        *caption_elements(seg, D),
    ]


def s10(seg, D):
    dur = seg["duration"]
    return [
        bg("cleanroom", [[0, 1.0], [dur, 1.05]], 0.5, 0.5, seed=110),
        # Khurach peeks from behind the observation glass on the left.
        rig(KHURACH, "sneaky", "sly", 176, 1130, 1.05, "right", start=0.2, **{"in": 0.5},
            keyframes={"y": [[0.2, 1130], [3.4, 1122], [6.4, 1130], [9.0, 1118], [dur, 1126]],
                       "x": [[0.2, 176], [3.4, 184], [6.4, 176], [dur, 180]]}),
        prop("glass", 58, 654, 286, 572, start=0.0, **{"in": 0.3}),
        # Wafer discs rise, shimmer and fan out.
        prop("wafer", 280, 640, 440, 330, start=0.8, **{"in": 0.5},
             keyframes={"y": [[0.8, 700], [1.8, 620], [3.4, 620], [5.0, 628], [6.6, 616], [8.0, 624], [dur, 620]],
                        "x": [[0.8, 290], [1.8, 280], [dur, 280]],
                        "zoom": [[0.8, 1.0], [2.0, 1.09], [3.2, 1.0], [4.4, 1.1], [5.6, 1.0],
                                 [6.8, 1.08], [8.0, 1.02], [dur, 1.06]],
                        "width": [[0.8, 440], [5.0, 440], [dur, 440]],
                        "height": [[0.8, 330], [5.0, 330], [dur, 330]]}),
        rig(RATTA, "lecture", "confident", 725, 1120, 1.18, "left", start=0.1, **{"in": 0.4},
            keyframes={"y": [[0.1, 1124], [1.5, 1108], [3.0, 1120], [4.6, 1104], [6.0, 1118],
                             [7.7, 1102], [9.0, 1114], [dur, 1108]],
                       "rotation": [[0.1, -2], [2.5, 2], [5, -1.5], [7.5, 2], [dur, -1]]}),
        # Step labels flash across the top: wafer -> patterns -> cut -> package.
        text("1  WAFER", 100, 286, 32, "#0E4F68", tracking=4, start=2.2, **{"in": 0.3}),
        text("2  PATTERNS", 318, 286, 32, "#0E4F68", tracking=4, start=3.6, **{"in": 0.3}),
        text("3  CUT", 620, 286, 32, "#0E4F68", tracking=4, start=5.0, **{"in": 0.3}),
        text("4  PACKAGE", 752, 286, 32, "#0E4F68", tracking=4, start=6.4, **{"in": 0.3}),
        kicker("#0E4F68", dur),
        *caption_elements(seg, D, dialogue_colour="#F8F1DF"),
    ]


def s11(seg, D):
    dur = seg["duration"]
    return [
        bg("terrace", [[0, 1.0], [dur, 1.06]], 0.5, 0.45, seed=111),
        rig(KHURACH, "excited", "happy", 350, 1420, 1.28, "right", start=0.0, **{"in": 0.4},
            keyframes={"y": [[0, 1420], [1.2, 1408], [2.4, 1420], [4.2, 1406], [6.0, 1420], [dur, 1414]],
                       "rotation": [[0, -1.5], [2, 1.5], [4.2, -1.5], [6.4, 1.5], [dur, 0]]}),
        rig(RATTA, "cheer", "delighted", 715, 1120, 1.22, "left", start=0.1, **{"in": 0.4},
            keyframes={"y": [[0.1, 1130], [1.4, 1104], [2.8, 1124], [4.2, 1102], [5.8, 1120],
                             [7.2, 1106], [dur, 1114]],
                       "rotation": [[0.1, 1.5], [2.2, -1.5], [4.4, 1.5], [6.6, -1.2], [dur, 0]]}),
        prop("quartz", 200, 1150, 180, 180, start=0.2, **{"in": 0.4},
             keyframes={"y": [[0.2, 1156], [2.2, 1144], [4.2, 1154], [6.2, 1142], [dur, 1150]],
                        "zoom": [[0.2, 1.0], [1.4, 1.06], [2.6, 1.0], [4.6, 1.05], [dur, 1.02]]}),
        prop("chip", 770, 1210, 140, 105, start=0.35, **{"in": 0.4},
             keyframes={"y": [[0.35, 1216], [2.6, 1200], [4.8, 1210], [6.8, 1198], [dur, 1206]],
                        "zoom": [[0.35, 1.0], [2.0, 1.08], [3.6, 1.0], [5.4, 1.07], [dur, 1.02]]}),
        kicker("#FFD9A0", dur),
        *caption_elements(seg, D),
    ]


def s12(seg, D):
    dur = seg["duration"]
    k9, r14 = D["K9"]["at"], D["R14"]["at"]
    card_at = round(max(r14 + 0.1, dur - 3.0), 2)
    card_end = round(min(dur, card_at + 3.0), 2)
    return [
        bg("terrace", [[0, 1.04], [dur, 1.0]], 0.5, 0.46, seed=112),
        rig(KHURACH, "sneaky", "sly", 350, 1420, 1.28, "right", start=0.0, **{"in": 0.4},
            keyframes={"y": [[0, 1420], [1.4, 1408], [2.8, 1420], [4.2, 1408], [5.4, 1420], [dur, 1412]],
                       "rotation": [[0, -2], [1.5, 2], [3, -2], [4.6, 2], [6, -1.5], [dur, 1]]}),
        # Ratta: proud -> thinking when the copper wire appears.
        rig(RATTA, "lecture", "confident", 715, 1120, 1.22, "left", start=0.0, end=round(max(0.2, k9 - 0.05), 3),
            **{"in": 0.4, "out": 0.12},
            keyframes={"y": [[0, 1130], [1.3, 1106], [k9 - 0.05, 1122]]}),
        rig(RATTA, "think", "thinking", 715, 1120, 1.22, "left", start=round(max(0.1, k9 + 0.05), 3), end=dur,
            **{"in": 0.12, "out": 0.0},
            keyframes={"y": [[k9 + 0.05, 1122], [k9 + 0.6, 1136], [r14, 1136], [r14 + 0.6, 1112],
                             [r14 + 2.2, 1126], [card_at, 1118], [dur, 1120]],
                       "rotation": [[k9 + 0.05, 0], [k9 + 0.7, 3], [r14, 3], [r14 + 0.7, -2], [dur, 0]]}),
        # Copper wire enters from below and boings into frame.
        prop("copper", 330, 1470, 420, 298, start=0.35, **{"in": 0.3},
             keyframes={"y": [[0.35, 1760], [0.95, 1436], [1.2, 1492], [1.45, 1458], [2.2, 1474],
                              [3.5, 1466], [5.0, 1476], [dur, 1470]],
                        "x": [[0.35, 330], [dur, 330]],
                        "width": [[0.35, 420], [dur, 420]],
                        "height": [[0.35, 298], [dur, 298]]}),
        kicker("#FFD9A0", dur),
        *caption_elements(seg, D),
        # End card "SILICON hi kyun?" over the last 3 seconds.
        prop("card_plate", 25, 884, 880, 300, start=card_at, end=card_end, **{"in": 0.3, "out": 0.25}),
        text("SILICON hi kyun?", SAFE_CX, 916, 86, "#F5E5C3", family="serif", weight="bold", align="center",
             max_width=800, leading=1.05, start=round(card_at + 0.05, 2), end=card_end,
             **{"in": 0.35, "out": 0.25}),
        text("Agla sawaal: COPPER se kya banega?", SAFE_CX, 1064, 33, "#CFE7E3", weight="regular",
             align="center", max_width=800, start=round(card_at + 0.45, 2), end=card_end,
             **{"in": 0.35, "out": 0.25}),
    ]


BUILDERS = {
    "S1": s01, "S2": s02, "S3": s03, "S4": s04, "S5": s05, "S6": s06,
    "S7": s07, "S8": s08, "S9": s09, "S10": s10, "S11": s11, "S12": s12,
}


def main() -> int:
    timed = json.loads(TIMED.read_text(encoding="utf-8"))
    scenes = []
    lookup_by_scene = {}
    for index, seg in enumerate(timed["segments"], 1):
        D = {line["id"]: line for line in seg["dialogue"]}
        lookup_by_scene[seg["id"]] = D
        env_kind = {
            "lab": "lab", "terrace": "terrace", "inside_quartz": "quartz",
            "factory": "factory", "cleanroom": "cleanroom",
        }[seg["scene"]]
        _asset_id, top, bottom, _accent = ENV[env_kind]
        builder = BUILDERS[seg["id"]]
        elements = builder(seg, D)
        scenes.append({
            "id": f"ep03_{seg['id'].lower()}_{seg['title'].lower().replace(' ', '_').replace('?', '').replace('!', '').replace(',', '').replace(':', '')[:24]}",
            "template": "ad_scene",
            "duration": round(seg["duration"], 3),
            "background": top,
            "background_bottom": bottom,
            "seed": 100 + index,
            "elements": elements,
        })

    project = {
        "uss_version": "0.1",
        "project": {
            "name": "Abundance Future | Ep 03 - Patthar se Chip?",
            "width": 720, "height": 1280, "fps": 24,
            "output": "ep03_patthar_se_chip_preview.mp4",
        },
        "brand": {"background": "#0B252B", "foreground": "#F5EEDD", "accent": "#3CE9F4"},
        "scenes": scenes,
    }
    summary = validate_project(project, PROJECT_DIR)
    if not summary.get("valid"):
        raise SystemExit(f"episode project invalid: {json.dumps(summary, indent=2)[:2000]}")
    OUT.write_text(json.dumps(project, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {OUT}")
    print(f"scenes={len(scenes)} frames={summary.get('frames')} duration={summary.get('duration')}")

    # Asset lock for everything referenced by the episode.
    locked = set()
    for scene in scenes:
        for element in scene["elements"]:
            if element["kind"] == "rig":
                locked.add(element["asset"])
            elif element["kind"] == "photo":
                locked.add(element["path"].split("/")[2])
    lock = {"schema": "khatpat.asset_lock/1", "created": "2026-12-29",
            "generator": "projects/ep03_patthar_se_chip/tools/make_ep03_scenes.py", "assets": {}}
    for asset_id in sorted(locked):
        asset_dir = library.LIBRARY_ROOT / asset_id
        manifest = library.validate_asset(asset_dir)["manifest"]
        lock["assets"][asset_id] = {"type": manifest["type"], "version": manifest["version"],
                                    "sha256": library.asset_hash(asset_dir)}
    LOCK.write_text(json.dumps(lock, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"lock: {LOCK} ({len(locked)} assets)")
    for scene in scenes:
        print(f"  {scene['id']:42s} dur={scene['duration']:5.2f}s elements={len(scene['elements'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
