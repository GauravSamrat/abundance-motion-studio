"""Build Episode 2 v2 "Bijli ka Safar" — 59.0s, 9 light editorial scenes.

Uses the locked 59s timeline (attached music/SFX cue cuts at
0/5/12/17.5/24.5/29.5/36/44/51/59s), the Supertonic F1/M1 Hindi narration
from the TTS cache, light Pillow plates (assets/images/ep02_light_*.png) and
48 kHz music/SFX stems in projects/audio/.

Writes ONLY v2 files (existing dark Ep02 project untouched):
    projects/electronics_ep02_v2.json          (1080x1920 final)
    projects/electronics_ep02_v2_draft.json    (540x960 draft)
    projects/electronics_ep02_v2_narration.wav
    projects/electronics_ep02_v2_script.txt

Run:
    python scripts/build_ep02_v2.py
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

from build_ep02 import FPS, SPEAKERS, SR, synthesize_line  # noqa: E402
from validator import validate_project  # noqa: E402

OUT_DIR = Path(os.environ.get("AMS_EP02_V2_OUT_DIR", str(ROOT / "projects")))
PROJECT_NAME = "electronics_ep02_v2.json"
DRAFT_NAME = "electronics_ep02_v2_draft.json"
NARR_NAME = "electronics_ep02_v2_narration.wav"
SCRIPT_NAME = "electronics_ep02_v2_script.txt"

# palette anchored to the attached Ep02 thumbnails
INK = "#12264A"
INK_SOFT = "#465C80"
BLUE = "#1677FF"
BLUE_DEEP = "#0D4CB0"
GOLD = "#F5B324"
GOLD_DEEP = "#B36A00"
PEACH = "#D95C45"
MINT = "#16865D"
COPPER_DARK = "#8A5A2B"
WHITE = "#FFFFFF"

SCENES = [
    {
        "id": "ep02-hook",
        "target": 5.0,
        "lead": 0.14, "gap": 0.10, "tail": 0.08,
        "lines": [
            ("meera",
             "क्या एक इलेक्ट्रॉन, स्नेल से भी स्लो हो सकता है?!",
             "Ek electron, snail se bhi slow ho sakta hai?!"),
            ("arjun",
             "फिर बल्ब तुरंत कैसे जलता है?",
             "Phir bulb turant kaise jalta hai?"),
        ],
    },
    {
        "id": "ep02-current",
        "target": 7.0,
        "lead": 0.12, "gap": 0.14, "tail": 0.12,
        "lines": [
            ("meera",
             "कॉपर वायर में इलेक्ट्रॉन्स सिर्फ़ मिलीमीटर पर सेकंड ड्रिफ्ट।",
             "Copper wire mein electrons sirf mm/s drift."),
            ("arjun",
             "पर सिग्नल लाइट स्पीड से — बल्ब तुरंत ऑन!",
             "Par signal light-speed se — bulb turant ON!"),
        ],
    },
    {
        "id": "ep02-direction",
        "target": 5.5,
        "lead": 0.12, "gap": 0.14, "tail": 0.12,
        "lines": [
            ("meera",
             "इलेक्ट्रॉन्स माइनस से प्लस जाते हैं।",
             "Electrons minus se plus jaate hain."),
            ("arjun",
             "कन्वेंशनल करंट प्लस से माइनस माना जाता है!",
             "Conventional current plus se minus maana jaata hai!"),
        ],
    },
    {
        "id": "ep02-voltage",
        "target": 7.0,
        "lead": 0.12, "gap": 0.16, "tail": 0.12,
        "lines": [
            ("arjun",
             "वोल्टेज बैटरी का इलेक्ट्रिकल पुश है — पोटेंशियल डिफ़रेंस।",
             "Voltage battery ka electrical push hai — potential difference."),
            ("meera",
             "डेढ़ वोल्ट सेल, नौ वोल्ट बैटरी, बारह वोल्ट कार बैटरी!",
             "1.5V cell, 9V battery, 12V car battery!"),
        ],
    },
    {
        "id": "ep02-circuit",
        "target": 5.0,
        "lead": 0.12, "gap": 0.24, "tail": 0.12,
        "lines": [
            ("meera",
             "करंट के लिए क्लोज़्ड लूप चाहिए।",
             "Current ke liye closed loop chahiye."),
            ("arjun",
             "स्विच ओपन — सर्किट टूटा, करंट ज़ीरो!",
             "Switch open — circuit broken, current zero!"),
        ],
    },
    {
        "id": "ep02-resistance",
        "target": 6.5,
        "lead": 0.12, "gap": 0.16, "tail": 0.12,
        "lines": [
            ("arjun",
             "रोड नैरो हो जाए — ट्रैफ़िक स्लो हो जाता है।",
             "Road narrow ho jaaye — traffic slow ho jaata hai."),
            ("meera",
             "रेज़िस्टेंस करंट को ओपोज़ करता है। यूनिट: ओम।",
             "Resistance current ko oppose karta hai. Unit: OHM."),
        ],
    },
    {
        "id": "ep02-ohms-law",
        "target": 8.0,
        "lead": 0.12, "gap": 0.16, "tail": 0.20,
        "lines": [
            ("meera",
             "ओम्स लॉ कहता है: वी इक्वल्स आई इनटू आर।",
             "Ohm's Law kehta hai: V equals I into R."),
            ("arjun",
             "वी वोल्टेज, आई करंट, आर रेज़िस्टेंस — तीनों लिंक्ड हैं!",
             "V voltage, I current, R resistance — teeno linked hain!"),
        ],
    },
    {
        "id": "ep02-bulb-chip",
        "target": 7.0,
        "lead": 0.12, "gap": 0.18, "tail": 0.10,
        "lines": [
            ("arjun",
             "बल्ब का फ़िलामेंट रेज़िस्टेंस से हीट होता है, फिर ग्लो करता है।",
             "Bulb ka filament resistance se heat hota hai, phir glow karta hai."),
            ("meera",
             "चिप के अंदर ट्रांज़िस्टर्स करंट कंट्रोल करते हैं!",
             "Chip ke andar transistors current control karte hain!"),
        ],
    },
    {
        "id": "ep02-next",
        "target": 8.0,
        "lead": 0.06, "gap": 0.08, "tail": 0.08,
        "lines": [
            ("meera",
             "करंट फ़्लो, वोल्टेज पुश, रेज़िस्टेंस!",
             "Current flow, voltage push, resistance!"),
            ("arjun",
             "नेक्स्ट एपिसोड थ्री: सेमीकंडक्टर, डायोड, ट्रांजिस्टर!",
             "Next Ep03: Semiconductor, Diode, Transistor!"),
            ("meera",
             "करंट या वोल्टेज? कमेंट करो!",
             "CURRENT ya VOLTAGE? Comment karo!"),
        ],
    },
]

# Outgoing transitions: scene i -> scene i+1 (AMS timeline semantics).
# Frame-exact durations at 30fps; each scene's body is extended by its
# outgoing overlap so every cut lands on the locked cue (5/12/17.5/... s)
# and the rendered total stays exactly 59.0s.
TRANSITIONS = {
    "ep02-hook": {"type": "dissolve", "duration": 0.20},
    "ep02-current": {"type": "slide_left", "duration": 0.2333},
    "ep02-direction": {"type": "dissolve", "duration": 0.20},
    "ep02-voltage": {"type": "wipe", "duration": 0.20},
    "ep02-circuit": {"type": "dissolve", "duration": 0.20},
    "ep02-resistance": {"type": "slide_left", "duration": 0.2333},
    "ep02-ohms-law": {"type": "dissolve", "duration": 0.20},
    "ep02-bulb-chip": {"type": "wipe", "duration": 0.20},
    "ep02-next": None,
}

# paper strip behind ad_scene text? no shapes: text only (ad_scene native)


def shift_times(obj, dt: float):
    """Shift every animation timestamp in a scene-extra tree by dt seconds.

    AMS overlap transitions consume the first \`incoming\` frames of a scene,
    so authored cue-relative times (0 = cut) are offset by the incoming
    transition duration to stay locked to the music/SFX cue map.
    """
    if isinstance(obj, list):
        for item in obj:
            shift_times(item, dt)
        return
    if not isinstance(obj, dict):
        return
    for key, value in obj.items():
        if key in ("start", "end", "in", "out") and isinstance(value, (int, float)):
            obj[key] = round(value + dt, 4)
        elif key == "keyframes" and isinstance(value, dict):
            for frames in value.values():
                if isinstance(frames, list):
                    for pair in frames:
                        if isinstance(pair, list) and len(pair) == 2 and isinstance(pair[0], (int, float)):
                            pair[0] = round(pair[0] + dt, 4)
        elif isinstance(value, (dict, list)):
            shift_times(value, dt)


# ---------------------------------------------------------------- tf helpers
def tf_bg(name: str) -> dict:
    return {
        "kind": "image", "path": f"assets/images/ep02_light_{name}.png",
        "x": 540, "y": 960, "width": 1080, "start": 0, "in": 0.18,
        "glow": False, "bob": 0, "zoom_in": 0.0, "slide": 0, "phase": 0,
    }


def tf_text(text, x=540, y=240, size=100, color=INK, width=980, start=0.10,
            anim="fade", inside=0.42, tracking=0.0, weight="bold",
            align="center", line_height=1.12, slide=24, stagger=0.07,
            word_in=0.30, end=None) -> dict:
    el = {
        "kind": "text", "text": text, "x": x, "y": y, "size": size,
        "color": color, "weight": weight, "align": align, "width": width,
        "line_height": line_height, "anim": anim, "start": start,
        "in": inside, "slide": slide, "tracking": tracking,
        "stagger": stagger, "word_in": word_in,
    }
    if end is not None:
        el["end"] = end
    return el


def tf_chips(items, y=1600, start=1.0, stagger=0.35, size=40,
             max_width=920, gap=14) -> dict:
    return {
        "kind": "chips", "x": 540, "y": y, "start": start,
        "stagger": stagger, "size": size, "height": 2.02, "pad_x": 0.72,
        "gap": gap, "max_width": max_width, "in": 0.28, "out": 0.25,
        "fill": WHITE, "fill_alpha": 0.94,
        "items": [{"text": label, "color": color} for label, color in items],
    }


# ---------------------------------------------------------------- ad helpers
def ad_photo(path, x=0, y=0, width=1080, height=1920, kf=None, zoom=1.0,
             focal_x=0.5, focal_y=0.5, radius=0, grain=0.04, vignette=0.06,
             exposure=1.02, contrast=1.02, saturation=1.01, temperature=0.0,
             start=0.0, end=None, fade_in=0.0, fade_out=0.0) -> dict:
    el = {
        "kind": "photo", "path": path, "x": x, "y": y, "width": width,
        "height": height, "zoom": zoom, "focal_x": focal_x, "focal_y": focal_y,
        "grade": {"exposure": exposure, "contrast": contrast,
                  "saturation": saturation, "temperature": temperature},
        "grain": grain, "vignette": vignette, "radius": radius, "start": start,
    }
    if end is not None:
        el["end"] = end
    if fade_in:
        el["in"] = fade_in
    if fade_out:
        el["out"] = fade_out
    if kf:
        el["keyframes"] = kf
    return el


def ad_text(text, x=540, y=500, size=80, colour=INK, start=0.0, fade=0.28,
            slide_y=22, tracking=0.0, leading=1.06, align="center",
            valign="middle", max_width=None, weight="bold", kf=None,
            end=None, out=0.0) -> dict:
    frames = dict(kf or {})
    if "opacity" not in frames:
        if out and end is not None:
            frames["opacity"] = [[round(start, 3), 0.0],
                                 [round(start + fade, 3), 1.0],
                                 [round(end - out, 3), 1.0],
                                 [round(end, 3), 0.0]]
        else:
            frames["opacity"] = [[round(start, 3), 0.0],
                                 [round(start + fade, 3), 1.0]]
    if slide_y and "y" not in frames:
        frames["y"] = [[round(start, 3), y + slide_y],
                       [round(start + fade, 3), y]]
    el = {
        "kind": "text", "text": text, "x": x, "y": y, "size": size,
        "colour": colour, "weight": weight, "align": align, "valign": valign,
        "leading": leading, "tracking": tracking, "keyframes": frames,
    }
    if max_width:
        el["max_width"] = max_width
    if end is not None:
        el["end"] = end
    if out:
        el["out"] = out
    return el


def pop_kf(ts: float, size: int, overshoot: int, settle: int) -> dict:
    return {
        "opacity": [[round(ts, 3), 0.0], [round(ts + 0.14, 3), 1.0]],
        "size": [[round(ts, 3), 1.0], [round(ts + 0.20, 3), overshoot],
                 [round(ts + 0.36, 3), settle]],
    }


def _font_width(text: str, size: int) -> float:
    font = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", size)
    return float(font.getlength(text))


def formula_positions(tokens, gap=34, center_x=540):
    widths = [_font_width(tok, 150) if tok != "×" else _font_width(tok, 150)
              for tok in tokens]
    total = sum(widths) + gap * (len(tokens) - 1)
    cursor = center_x - total / 2
    xs = []
    for w in widths:
        xs.append(round(cursor + w / 2, 1))
        cursor += w + gap
    return xs


# ------------------------------------------------------------------ scenes
def scene_hook(t):
    dur = t["dur"]
    els = [
        ad_photo("assets/images/ep02_light_hook.png",
                 kf={"zoom": [[0, 1.04], [dur, 1.14]],
                     "focal_y": [[0, 0.50], [dur, 0.56]]},
                 focal_x=0.5, focal_y=0.5, grain=0.05, vignette=0.09),
        ad_text("EP02 · ELECTRONICS + AI", y=192, size=30, colour=BLUE,
                start=0.0, fade=0.24, slide_y=10, tracking=5),
        ad_text("ELECTRON", y=318, size=152, colour=BLUE, start=0.02,
                fade=0.26, slide_y=26),
        ad_text("SNAIL SE BHI", y=470, size=106, colour=INK, start=0.18,
                fade=0.26, slide_y=24),
        ad_text("SLOW?!", y=624, size=176, colour=GOLD_DEEP, start=0.34,
                kf=pop_kf(0.34, 176, 198, 176)),
    ]
    chips = (("CURRENT", BLUE, 270, 2.80), ("VOLTAGE", GOLD_DEEP, 512, 3.36),
             ("RESISTANCE", PEACH, 788, 3.92))
    for label, colour, x, ts in chips:
        els.append(ad_text(label, x=x, y=1600, size=46, colour=colour,
                           start=ts, kf=pop_kf(ts, 46, 56, 46), tracking=1.0))
    return "ad_scene", {
        "background": "#FFF6E3", "background_bottom": "#F8E7C6",
        "seed": 101, "elements": els,
    }


def scene_current(t):
    slow_flow = {
        "kind": "flow", "start": 0.32, "in": 0.50,
        "paths": [{
            "points": [[150, 1184], [730, 1184]], "color": BLUE,
            "count": 6, "speed": 24, "size": 7.5, "trail": 0.10,
            "wobble": 8, "wobble_speed": 1.2, "phase": 0.0, "edge_fade": 0.12,
        }],
    }
    pulse_flow = {
        "kind": "flow", "start": 3.42, "in": 0.05, "end": 4.95, "out": 0.20,
        "paths": [{
            "points": [[760, 1184], [863, 1184], [880, 1040], [882, 915]],
            "color": GOLD, "count": 2, "speed": 900, "size": 12, "trail": 0.28,
            "wobble": 0, "wobble_speed": 0, "phase": 0.0, "edge_fade": 0.03,
        }],
    }
    lit_bulb = {
        "kind": "image", "path": "assets/images/ep02_light_bulb_on.png",
        "x": 882, "y": 905, "width": 420, "start": 3.55, "in": 0.30,
        "glow": False, "bob": 0, "zoom_in": 0.0, "slide": 0, "phase": 0,
    }
    els = [
        tf_bg("current"), slow_flow, pulse_flow, lit_bulb,
        tf_text("EP02 · CURRENT", y=168, size=28, color=BLUE, tracking=5,
                start=0.06, inside=0.35, slide=10),
        tf_text("ELECTRONS SLOW,", y=236, size=88, color=INK,
                start=0.14, inside=0.40),
        tf_text("SIGNAL FAST", y=338, size=122, color=BLUE,
                start=max(0.7, t["l2"] - 0.55), inside=0.38, anim="fade"),
        tf_text("CURRENT = CHARGE FLOW", y=486, size=42, color=GOLD_DEEP,
                tracking=2, anim="words", start=0.85, stagger=0.09,
                word_in=0.28),
        tf_text("SWITCH ON", x=862, y=702, size=30, color=PEACH, tracking=3,
                start=3.46, inside=0.22, slide=10, width=300),
        tf_chips([("COPPER WIRE", BLUE), ("CURRENT", PEACH)],
                 y=1595, start=0.75, stagger=1.05, size=38),
    ]
    return "text_flow", {"elements": els}


def scene_direction(t):
    dur = t["dur"]
    els = [
        ad_photo("assets/images/ep02_light_direction_left.png",
                 x=28, y=716, width=484, height=762, radius=34,
                 kf={"opacity": [[0.02, 0.0], [0.34, 1.0]],
                     "x": [[0.02, -44], [0.36, 28]],
                     "y": [[0.02, 756], [0.36, 716]],
                     "zoom": [[0, 1.0], [dur, 1.045]]},
                 grain=0.03, vignette=0.05, exposure=1.0, contrast=1.02,
                 saturation=1.0, start=0.02, end=dur),
        ad_photo("assets/images/ep02_light_direction_right.png",
                 x=568, y=716, width=484, height=762, radius=34,
                 kf={"opacity": [[0.20, 0.0], [0.52, 1.0]],
                     "x": [[0.20, 1124], [0.56, 568]],
                     "y": [[0.20, 756], [0.56, 716]],
                     "zoom": [[0.20, 1.0], [dur, 1.045]]},
                 grain=0.03, vignette=0.05, exposure=1.0, contrast=1.02,
                 saturation=1.0, start=0.20, end=dur),
        ad_text("TWIST", y=176, size=32, colour=PEACH, start=0.0,
                fade=0.24, slide_y=8, tracking=6),
        ad_text("ULTA\nDIRECTION?", y=260, size=112, colour=INK, start=0.04,
                fade=0.30, slide_y=28, leading=1.02, valign="top",
                max_width=980),
        ad_text("ELECTRONS", x=270, y=662, size=28, colour=BLUE, start=0.26,
                fade=0.22, slide_y=8, tracking=2),
        ad_text("CONVENTIONAL", x=810, y=662, size=28, colour=GOLD_DEEP,
                start=0.44, fade=0.22, slide_y=8, tracking=2),
        ad_text("- TO +", x=270, y=1540, size=68, colour=BLUE, start=0.34,
                kf={"opacity": [[0.34, 0.0], [0.52, 1.0]],
                    "size": [[0.34, 30], [0.54, 76], [0.68, 68]]}),
        ad_text("+ TO -", x=810, y=1540, size=68, colour=GOLD_DEEP,
                start=0.62,
                kf={"opacity": [[0.62, 0.0], [0.80, 1.0]],
                    "size": [[0.62, 30], [0.84, 76], [0.98, 68],
                             [2.95, 68], [3.12, 80], [3.30, 68]]}),
    ]
    return "ad_scene", {
        "background": "#FFFFFF", "background_bottom": "#EEF7FF",
        "seed": 303, "elements": els,
    }


def scene_voltage(t):
    els = [
        tf_bg("voltage"),
        tf_text("BATTERY KA PUSH", y=162, size=30, color=PEACH, tracking=5,
                start=0.06, inside=0.34, slide=10),
        tf_text("VOLTAGE", y=220, size=152, color=INK, start=0.14,
                inside=0.42),
        tf_text("POTENTIAL DIFFERENCE", y=422, size=44, color=BLUE_DEEP,
                tracking=2, anim="words", start=0.58, stagger=0.10,
                word_in=0.28),
        tf_chips([("1.5V", BLUE), ("9V", GOLD_DEEP), ("12V", PEACH)],
                 y=614, start=t["l2"] + 0.06, stagger=0.72, size=44,
                 gap=18),
    ]
    return "text_flow", {"elements": els}


def scene_circuit(t):
    dur = t["dur"]
    els = [
        ad_photo("assets/images/ep02_light_circuit_off.png",
                 kf={"zoom": [[0, 1.02], [dur, 1.08]]},
                 focal_x=0.5, focal_y=0.5, grain=0.03, vignette=0.06,
                 exposure=1.0, contrast=1.02, saturation=1.0),
        ad_photo("assets/images/ep02_light_circuit_on.png",
                 kf={"zoom": [[0, 1.02], [dur, 1.08]],
                     "opacity": [[2.42, 1.0], [2.74, 0.0]]},
                 focal_x=0.5, focal_y=0.5, grain=0.03, vignette=0.06,
                 exposure=1.0, contrast=1.02, saturation=1.0),
        ad_text("SWITCH SE DEKHO", y=172, size=32, colour=MINT, start=0.0,
                fade=0.25, slide_y=10, tracking=5),
        ad_text("CIRCUIT LOOP", y=242, size=108, colour=INK, start=0.04,
                fade=0.28, slide_y=24),
        ad_text("CURRENT = 0!", y=445, size=64, colour=PEACH, start=2.58,
                kf=pop_kf(2.58, 64, 78, 64), max_width=900),
        ad_text("ON = CURRENT", x=268, y=1748, size=36, colour=BLUE,
                start=0.35, fade=0.24, slide_y=14, tracking=1.0),
        ad_text("OFF = NO CURRENT", x=734, y=1748, size=36, colour=PEACH,
                start=2.50, fade=0.24, slide_y=14, tracking=1.0),
    ]
    return "ad_scene", {
        "background": "#EDFFF4", "background_bottom": "#DDF5E6",
        "seed": 505, "elements": els,
    }


def scene_resistance(t):
    els = [
        tf_bg("resistance"),
        tf_text("RUKAVAT", y=162, size=32, color=PEACH, tracking=6,
                start=0.06, inside=0.34, slide=10),
        tf_text("RESISTANCE", y=220, size=128, color=INK, start=0.14,
                inside=0.42),
        tf_text("OPPOSES CURRENT", y=402, size=44, color=BLUE_DEEP,
                tracking=2, anim="words", start=0.55, stagger=0.09,
                word_in=0.28),
        tf_chips([("RESISTOR", COPPER_DARK), ("OHM", GOLD_DEEP)],
                 y=1595, start=t["l2"] + 0.10, stagger=2.10, size=42,
                 gap=18),
    ]
    return "text_flow", {"elements": els}


def scene_ohms_law(t):
    dur = t["dur"]
    tokens = ["V", "=", "I", "×", "R"]
    xs = formula_positions(tokens)
    times = {"V": 0.42, "=": 0.84, "I": 1.26, "×": 1.68, "R": 2.10}
    colors = {"V": BLUE, "=": INK, "I": GOLD_DEEP, "×": INK, "R": PEACH}
    els = [
        ad_photo("assets/images/ep02_light_ohm.png",
                 kf={"zoom": [[0, 1.015], [dur, 1.06]]},
                 focal_x=0.5, focal_y=0.5, grain=0.03, vignette=0.06,
                 exposure=1.0, contrast=1.02, saturation=1.0),
        ad_text("ONE SIMPLE RULE", y=182, size=32, colour=BLUE, start=0.0,
                fade=0.25, slide_y=10, tracking=5),
        ad_text("OHM'S LAW", y=252, size=138, colour=INK, start=0.03,
                fade=0.30, slide_y=26),
    ]
    for tok, x in zip(tokens, xs):
        ts = times[tok]
        els.append(ad_text(tok, x=x, y=1000, size=150, colour=colors[tok],
                           start=ts, kf=pop_kf(ts, 150, 178, 150)))
    units = (("VOLTS", 225, BLUE, 2.85), ("AMPERES", 540, GOLD_DEEP, 3.45),
             ("OHMS", 855, PEACH, 4.05))
    for label, x, col, ts in units:
        els.append(ad_text(label, x=x, y=1372, size=48, colour=col,
                           start=ts, kf=pop_kf(ts, 48, 58, 48),
                           tracking=2))
    return "ad_scene", {
        "background": "#F7FAFF", "background_bottom": "#EDF5FF",
        "seed": 707, "elements": els,
    }


def scene_bulb_chip(t):
    els = [
        tf_bg("bulb_chip"),
        tf_text("SAME ELECTRICITY", y=166, size=30, color=BLUE, tracking=5,
                start=0.06, inside=0.34, slide=10),
        tf_text("BULB TO CHIP", y=224, size=132, color=INK, start=0.14,
                inside=0.42),
        tf_chips([("HEAT + LIGHT", GOLD_DEEP),
                  ("TRANSISTOR CONTROL", BLUE_DEEP)],
                 y=1606, start=1.15,
                 stagger=max(0.6, t["l2"] - 0.08 - 1.15), size=38,
                 max_width=940),
    ]
    return "text_flow", {"elements": els}


def scene_next(t):
    dur = t["dur"]
    l1, l2, l3 = t["l1"], t["l2"], t["l3"]
    e1 = t["e1"]
    # recap cards (blank card sprite + centered text) cascade then clear out
    card_rows = [
        (845, "CURRENT FLOW", BLUE, 68, l1 + 0.08),
        (1010, "VOLTAGE PUSH", GOLD_DEEP, 68, l1 + 0.68),
        (1178, "RESISTANCE OPPOSES", PEACH, 58, l1 + 1.28),
    ]
    fade_out_at = max(e1 + 0.10, l1 + 2.05)
    fade_end = fade_out_at + 0.42
    els = [
        ad_photo("assets/images/ep02_light_recap.png",
                 kf={"zoom": [[0, 1.015], [dur, 1.06]]},
                 focal_x=0.5, focal_y=0.5, grain=0.03, vignette=0.06,
                 exposure=1.0, contrast=1.02, saturation=1.0),
    ]
    for cy, label, colour, size, ts in card_rows:
        els.append(ad_text(
            label, y=cy, size=size, colour=colour, start=ts + 0.08,
            kf={"opacity": [[round(ts + 0.08, 3), 0.0],
                            [round(ts + 0.30, 3), 1.0],
                            [round(fade_out_at, 3), 1.0],
                            [round(fade_end, 3), 0.0]],
                "y": [[round(ts + 0.08, 3), cy + 24],
                      [round(ts + 0.34, 3), cy],
                      [round(fade_out_at, 3), cy],
                      [round(fade_end, 3), cy - 28]]},
        ))
    # final formula lock inside the panel
    fs = fade_end + 0.12
    els.append(ad_photo(
        "assets/images/ep02_light_card.png",
        x=150, y=908, width=780, height=204, radius=34, zoom=1.0,
        grain=0.0, vignette=0.0, exposure=1.0, contrast=1.0, saturation=1.0,
        kf={"opacity": [[round(fs, 3), 0.0], [round(fs + 0.30, 3), 1.0]],
            "y": [[round(fs, 3), 944], [round(fs + 0.32, 3), 908]]},
    ))
    els.append(ad_text(
        "V = I × R", y=1010, size=112, colour=BLUE_DEEP, start=fs + 0.10,
        kf={"opacity": [[round(fs + 0.10, 3), 0.0],
                        [round(fs + 0.26, 3), 1.0]],
            "size": [[round(fs + 0.10, 3), 60],
                     [round(fs + 0.34, 3), 130],
                     [round(fs + 0.48, 3), 112]]},
    ))
    # legend under the formula while Arjun explains V / I / R
    legend = (("V = VOLTAGE", 1200, BLUE, l2 + 0.42),
              ("I = CURRENT", 1266, GOLD_DEEP, l2 + 0.86),
              ("R = RESISTANCE", 1332, PEACH, l2 + 1.30))
    for label, ly, colour, ts in legend:
        els.append(ad_text(label, y=ly, size=44, colour=colour, start=ts,
                           fade=0.26, slide_y=16, tracking=1.5))
    # Ep03 teaser strip (top)
    els += [
        ad_text("NEXT · EP03", y=172, size=32, colour=PEACH, start=l2 - 0.06,
                fade=0.24, slide_y=10, tracking=6),
        ad_text("SEMICONDUCTOR", y=232, size=62, colour=INK, start=l2 + 0.04,
                fade=0.26, slide_y=18),
        ad_text("DIODE · TRANSISTOR", y=306, size=56, colour=INK,
                start=l2 + 0.42, fade=0.26, slide_y=18),
    ]
    # CTA inside the baked speech bubble
    els += [
        ad_text("CURRENT ya VOLTAGE?", y=1592, size=58, colour=INK,
                start=l3 - 0.05, fade=0.26, slide_y=16, max_width=800),
        ad_text("COMMENT KARO →", y=1702, size=74, colour=BLUE,
                start=l3 + 0.26,
                kf={"opacity": [[round(l3 + 0.26, 3), 0.0],
                                [round(l3 + 0.42, 3), 1.0]],
                    "size": [[round(l3 + 0.26, 3), 42],
                             [round(l3 + 0.46, 3), 86],
                             [round(l3 + 0.62, 3), 74]]}),
    ]
    return "ad_scene", {
        "background": "#FFF6E3", "background_bottom": "#FBEBC8",
        "seed": 909, "elements": els,
    }


BUILDERS = {
    "ep02-hook": scene_hook,
    "ep02-current": scene_current,
    "ep02-direction": scene_direction,
    "ep02-voltage": scene_voltage,
    "ep02-circuit": scene_circuit,
    "ep02-resistance": scene_resistance,
    "ep02-ohms-law": scene_ohms_law,
    "ep02-bulb-chip": scene_bulb_chip,
    "ep02-next": scene_next,
}


# -------------------------------------------------------------------- build
def build():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    tts_holder = {"tts": None}
    scenes = []
    placed_all = []
    scene_starts = []
    total_frames = 0
    txt_rows = ["Electronics Ep 02 v2 - Bijli ka Safar (59s, light editorial)",
                "Hindi narration script / Hinglish on-screen text", ""]

    prev_out_frames = 0
    for spec in SCENES:
        incoming_frames = prev_out_frames
        lines = []
        for speaker_key, say, text in spec["lines"]:
            speaker = SPEAKERS[speaker_key]
            pcm = synthesize_line({"say": say, "text": text}, speaker, tts_holder)
            lines.append({"speaker": speaker_key, "text": text,
                          "say": say, "pcm": pcm,
                          "dur": len(pcm) / SR})
        cursor = spec["lead"]
        placed = []
        for index, line in enumerate(lines):
            placed.append({"speaker": line["speaker"], "say": line["say"],
                           "text": line["text"], "pcm": line["pcm"],
                           "start": round(cursor, 3),
                           "end": round(cursor + line["dur"], 3)})
            if index < len(lines) - 1:
                cursor += line["dur"] + spec["gap"]
        used = placed[-1]["end"] + spec["tail"]
        if used > spec["target"] + 1e-6:
            raise SystemExit(f"{spec['id']}: narration {used:.2f}s exceeds "
                             f"locked target {spec['target']:.2f}s")
        target_frames = round(spec["target"] * FPS)
        if abs(target_frames / FPS - spec["target"]) > 1e-6:
            raise SystemExit(f"{spec['id']}: target not frame-exact at {FPS}fps")
        transition = TRANSITIONS.get(spec["id"])
        out_frames = round(transition["duration"] * FPS) if transition else 0
        # Scene counts = cue window + outgoing overlap, so the cut between
        # scenes lands exactly on the locked cue. The renderer sees local time
        # starting \`incoming\` frames before the cue (transition blend), so
        # authored cue-relative timings are shifted by the incoming duration.
        duration = (target_frames + out_frames) / FPS
        in_dt = incoming_frames / FPS
        content_dur = (target_frames - incoming_frames) / FPS
        scene_start = total_frames / FPS
        times = {"dur": round(max(content_dur, 0.1), 4)}
        for i, line in enumerate(placed, start=1):
            times[f"l{i}"] = line["start"]
            times[f"e{i}"] = line["end"]
        template, extra = BUILDERS[spec["id"]](times)
        if in_dt:
            shift_times(extra, in_dt)
        scene = {"id": spec["id"], "template": template,
                 "duration": round(duration, 4)}
        if transition:
            scene["transition"] = transition
        scene.update(extra)
        scenes.append(scene)
        placed_all.append((scene_start, placed))
        scene_starts.append(scene_start)
        txt_rows.append(f"SCENE {len(scenes)} [{scene_start:.2f}s - "
                        f"{scene_start + target_frames / FPS:.2f}s] {spec['id']} "
                        f"({template}, cue {target_frames / FPS:.2f}s + "
                        f"transition {out_frames / FPS:.2f}s)")
        for line in placed:
            sp = SPEAKERS[line["speaker"]]
            txt_rows.append(f"  [{scene_start + line['start']:.2f}s] "
                            f"{sp['say_name']} ({sp['voice']}): {line['say']}")
        txt_rows.append("")
        print(f"scene {len(scenes)} {spec['id']}: cue {spec['target']:.2f}s "
              f"+ out {out_frames / FPS:.2f}s "
              f"(narration {placed[0]['start']:.2f}-{placed[-1]['end']:.2f}, "
              f"slack {spec['target'] - used:+.2f}s)")
        total_frames += target_frames
        prev_out_frames = out_frames

    # narration track aligned to absolute timeline
    total_duration = total_frames / FPS
    total_samples = int(round(total_duration * SR))
    narration = np.zeros(total_samples, dtype=np.float32)
    for scene_start, placed in placed_all:
        for line in placed:
            idx = int(round((scene_start + line["start"]) * SR))
            pcm = line["pcm"]
            end = min(total_samples, idx + len(pcm))
            if idx < total_samples:
                narration[idx:end] += pcm[:end - idx]
    # Gentle soft-limiter master for narration: lifts density (~+3 dB RMS) while
    # capping peaks, so the 3-stem mix lands ~-14.4 LUFS / -1.3 dBTP without
    # clipping where narration + SFX coincide (27.0s switch-off).
    NARR_GAIN, NARR_CEIL = 1.55, 0.68
    peak_in = float(np.max(np.abs(narration))) if total_samples else 0.0
    if total_samples:
        narration = NARR_CEIL * np.tanh(narration * NARR_GAIN / NARR_CEIL)
    peak = float(np.max(np.abs(narration))) if total_samples else 0.0
    sf.write(str(OUT_DIR / NARR_NAME), narration, SR, subtype="PCM_16")

    audio = {
        "ducking": {"duck_gain": 0.30, "attack": 0.05, "release": 0.35},
        "tracks": [
            {"role": "music", "wav": "audio/ep02_music_bed.wav", "gain": 0.76},
            {"role": "narration", "wav": NARR_NAME},
            {"role": "sfx", "wav": "audio/ep02_sfx_stem.wav", "gain": 0.32},
        ],
    }
    project = {
        "uss_version": "0.1",
        "project": {"name": "Electronics Ep 02 | Bijli ka Safar",
                    "width": 1080, "height": 1920, "fps": FPS,
                    "output": "electronics_ep02_v2.mp4"},
        "brand": {"background": "#FFF6E3", "foreground": INK,
                  "accent": GOLD},
        "scenes": scenes,
        "audio": audio,
    }
    validate_project(project, OUT_DIR)
    draft = json.loads(json.dumps(project))
    draft["project"].update(name="Electronics Ep 02 v2 Draft", width=540,
                            height=960, output="electronics_ep02_v2_draft.mp4")
    validate_project(draft, OUT_DIR)

    (OUT_DIR / PROJECT_NAME).write_text(
        json.dumps(project, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT_DIR / DRAFT_NAME).write_text(
        json.dumps(draft, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT_DIR / SCRIPT_NAME).write_text("\n".join(txt_rows).strip() + "\n",
                                       encoding="utf-8")
    print(f"TOTAL: {total_frames} frames | {total_duration:.2f}s | "
          f"narration peak {peak_in:.3f} -> {peak:.3f} (soft-limited)")
    print("wrote:", OUT_DIR / PROJECT_NAME)
    print("wrote:", OUT_DIR / DRAFT_NAME)
    print("wrote:", OUT_DIR / NARR_NAME)
    print("wrote:", OUT_DIR / SCRIPT_NAME)


if __name__ == "__main__":
    build()
