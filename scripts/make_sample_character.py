"""Procedurally build the chr_sample_01 stylised editorial cutout character.

Run from the repo root:
    custom_clips/02_copper_current/.venv/Scripts/python.exe scripts/make_sample_character.py

Writes only inside assets/library/chr_sample_01/. Deterministic (no randomness).
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import library  # noqa: E402
import rig2d  # noqa: E402

S = 2  # supersampling factor
ASSET_ID = "chr_sample_01"
ASSET_DIR = library.LIBRARY_ROOT / ASSET_ID
LAYERS = ASSET_DIR / "layers"

SKIN = (226, 170, 132, 255)
SKIN_SHADE = (204, 146, 110, 255)
HAIR = (44, 34, 34, 255)
HAIR_HI = (82, 60, 54, 255)
TOP = (196, 98, 68, 255)
TOP_SHADE = (166, 78, 54, 255)
GOLD = (214, 168, 78, 255)
LIP = (170, 74, 68, 255)
LIP_DARK = (124, 50, 48, 255)
INK = (36, 30, 28, 255)
IVORY = (245, 238, 221, 255)
CLEAR = (0, 0, 0, 0)


def new_canvas(w, h):
    return Image.new("RGBA", (w * S, h * S), CLEAR)


def save_layer(im, name):
    out = im.resize((im.width // S, im.height // S), Image.Resampling.LANCZOS)
    out.save(LAYERS / name, optimize=False)


def ell(draw, box, fill):
    draw.ellipse([v * S for v in box], fill=fill)


def capsule(draw, p0, p1, r, fill):
    draw.line([p0[0] * S, p0[1] * S, p1[0] * S, p1[1] * S], fill=fill, width=int(2 * r * S))
    for x, y in (p0, p1):
        draw.ellipse([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], fill=fill)


def arc(draw, box, start, end, width, fill):
    draw.arc([v * S for v in box], start=start, end=end, fill=fill, width=int(width * S))


def poly(draw, pts, fill):
    draw.polygon([(x * S, y * S) for x, y in pts], fill=fill)


def ring(draw, box, width, fill):
    draw.ellipse([v * S for v in box], outline=fill, width=int(width * S))


# --------------------------------------------------------------------------- head
def build_head():
    # hair behind the face: shoulder-length bob mass
    im = new_canvas(300, 340)
    d = ImageDraw.Draw(im)
    ell(d, (22, 12, 278, 312), HAIR)
    ell(d, (40, 210, 260, 330), HAIR)
    save_layer(im, "hair_back.png")

    # base head: neck, ears, face, gold hoops
    im = new_canvas(300, 340)
    d = ImageDraw.Draw(im)
    d.rectangle([123 * S, 228 * S, 177 * S, 340 * S], fill=SKIN)
    ell(d, (118, 232, 182, 262), SKIN_SHADE)
    ell(d, (46, 142, 72, 188), SKIN)
    ell(d, (228, 142, 254, 188), SKIN)
    ell(d, (58, 38, 242, 262), SKIN)
    ring(d, (48, 180, 70, 202), 3.5, GOLD)
    ring(d, (230, 180, 252, 202), 3.5, GOLD)
    save_layer(im, "head.png")

    # front hair: cap with a centre hole plus a side-swept fringe
    im = new_canvas(300, 340)
    d = ImageDraw.Draw(im)
    ell(d, (26, 12, 274, 236), HAIR)
    ell(d, (62, 74, 238, 330), CLEAR)
    poly(d, [(98, 34), (150, 18), (230, 56), (242, 130), (214, 98),
             (162, 66), (106, 62)], HAIR)
    arc(d, (70, 28, 232, 172), 200, 300, 5, HAIR_HI)
    save_layer(im, "hair_front.png")

    # eyebrows
    for name, dy in (("neutral", 0), ("relaxed", 2), ("raised", -6)):
        im = new_canvas(300, 340)
        d = ImageDraw.Draw(im)
        capsule(d, (98, 108 + dy), (128, 103 + dy), 4, INK)
        capsule(d, (172, 103 + dy), (202, 108 + dy), 4, INK)
        save_layer(im, f"brows_{name}.png")

    # eyes: open, closed, happy
    im = new_canvas(300, 340)
    d = ImageDraw.Draw(im)
    for cx in (111, 189):
        ell(d, (cx - 19, 124, cx + 19, 146), INK)
        ell(d, (cx - 9, 128, cx - 1, 136), IVORY)
        capsule(d, (cx - 16, 124), (cx + 16, 124), 3, INK)
    save_layer(im, "eyes_open.png")

    im = new_canvas(300, 340)
    d = ImageDraw.Draw(im)
    for cx in (111, 189):
        arc(d, (cx - 19, 124, cx + 19, 150), 20, 160, 5, INK)
    save_layer(im, "eyes_closed.png")

    im = new_canvas(300, 340)
    d = ImageDraw.Draw(im)
    for cx in (111, 189):
        arc(d, (cx - 19, 126, cx + 19, 150), 200, 340, 5, INK)
    save_layer(im, "eyes_happy.png")

    # mouths
    im = new_canvas(300, 340)
    d = ImageDraw.Draw(im)
    capsule(d, (139, 220), (161, 220), 3, LIP)
    save_layer(im, "mouth_neutral.png")

    im = new_canvas(300, 340)
    d = ImageDraw.Draw(im)
    arc(d, (124, 198, 176, 236), 25, 155, 6, LIP)
    save_layer(im, "mouth_smile.png")

    im = new_canvas(300, 340)
    d = ImageDraw.Draw(im)
    ell(d, (130, 208, 170, 230), LIP)
    ell(d, (139, 216, 161, 226), LIP_DARK)
    capsule(d, (126, 210), (134, 214), 2, LIP)
    capsule(d, (166, 214), (174, 210), 2, LIP)
    save_layer(im, "mouth_open.png")


# --------------------------------------------------------------------------- body
def build_body():
    im = new_canvas(320, 440)
    d = ImageDraw.Draw(im)
    ell(d, (38, 6, 282, 130), TOP)
    poly(d, [(56, 70), (264, 70), (238, 436), (82, 436)], TOP)
    ell(d, (82, 390, 238, 440), TOP)
    poly(d, [(132, 6), (188, 6), (160, 92)], SKIN)
    capsule(d, (132, 10), (160, 96), 3, IVORY)
    capsule(d, (188, 10), (160, 96), 3, IVORY)
    capsule(d, (100, 418), (220, 418), 17, TOP_SHADE)
    save_layer(im, "torso.png")

    im = new_canvas(96, 300)
    d = ImageDraw.Draw(im)
    capsule(d, (48, 32), (48, 250), 27, SKIN)
    capsule(d, (48, 32), (48, 162), 31, TOP)
    save_layer(im, "upper_arm.png")

    im = new_canvas(84, 310)
    d = ImageDraw.Draw(im)
    capsule(d, (42, 26), (42, 206), 23, SKIN)
    ell(d, (14, 196, 70, 270), SKIN)
    ell(d, (54, 206, 82, 240), SKIN)
    save_layer(im, "forearm.png")


# --------------------------------------------------------------------------- json
def head_frame(part_id, file, parent, z, pivot=(150, 330), offset=(0, 0)):
    return {"id": part_id, "file": file, "parent": parent,
            "pivot": list(pivot), "offset": list(offset), "z": z}


def build_documents():
    rig = {
        "schema": library.RIG_SCHEMA,
        "space": {"units": "rig_px", "origin": "root at torso bottom centre"},
        "parts": [
            {"id": "torso", "file": "layers/torso.png", "parent": "root",
             "pivot": [160, 440], "offset": [0, 0], "z": 20},
            head_frame("head", "layers/head.png", "torso", 30, offset=(0, -410)),
            head_frame("hair_back", "layers/hair_back.png", "head", 5),
            head_frame("hair_front", "layers/hair_front.png", "head", 36),
            {"id": "upper_arm_l", "file": "layers/upper_arm.png", "parent": "torso",
             "pivot": [48, 32], "offset": [-118, -378], "z": 8},
            {"id": "forearm_l", "file": "layers/forearm.png", "parent": "upper_arm_l",
             "pivot": [42, 26], "offset": [0, 212], "z": 9},
            {"id": "upper_arm_r", "file": "layers/upper_arm.png", "parent": "torso",
             "pivot": [48, 32], "offset": [118, -378], "z": 40},
            {"id": "forearm_r", "file": "layers/forearm.png", "parent": "upper_arm_r",
             "pivot": [42, 26], "offset": [0, 212], "z": 41},
        ],
        "slots": {
            "brows": {
                "parent": "head", "pivot": [150, 330], "offset": [0, 0], "z": 32,
                "variants": {
                    "neutral": {"file": "layers/brows_neutral.png"},
                    "relaxed": {"file": "layers/brows_relaxed.png"},
                    "raised": {"file": "layers/brows_raised.png"},
                },
            },
            "eyes": {
                "parent": "head", "pivot": [150, 330], "offset": [0, 0], "z": 33,
                "variants": {
                    "open": {"file": "layers/eyes_open.png"},
                    "closed": {"file": "layers/eyes_closed.png"},
                    "happy": {"file": "layers/eyes_happy.png"},
                },
            },
            "mouth": {
                "parent": "head", "pivot": [150, 330], "offset": [0, 0], "z": 34,
                "variants": {
                    "neutral": {"file": "layers/mouth_neutral.png"},
                    "smile": {"file": "layers/mouth_smile.png"},
                    "open": {"file": "layers/mouth_open.png"},
                },
            },
        },
        "expressions": {
            "neutral": {"brows": "neutral", "eyes": "open", "mouth": "neutral"},
            "smile": {"brows": "relaxed", "eyes": "open", "mouth": "smile"},
            "delight": {"brows": "raised", "eyes": "happy", "mouth": "open"},
        },
    }

    poses = {
        "schema": library.POSES_SCHEMA,
        "poses": {
            "neutral": {"expression": "neutral", "root": {"rotation": 0.0}, "parts": {}},
            "present": {
                "expression": "smile", "root": {"rotation": -1.5},
                "parts": {
                    "head": {"rotation": -3.0},
                    "upper_arm_r": {"rotation": -58.0}, "forearm_r": {"rotation": -34.0},
                    "upper_arm_l": {"rotation": 8.0}, "forearm_l": {"rotation": -10.0},
                },
            },
            "wave": {
                "expression": "delight", "root": {"rotation": 1.5},
                "parts": {
                    "head": {"rotation": 3.0},
                    "upper_arm_r": {"rotation": -138.0}, "forearm_r": {"rotation": -28.0},
                    "upper_arm_l": {"rotation": 6.0}, "forearm_l": {"rotation": -8.0},
                },
            },
        },
    }

    identity = {
        "schema": library.IDENTITY_SCHEMA,
        "character_id": ASSET_ID,
        "summary": "Stylised editorial cutout: espresso bob, terracotta blouse, gold hoops.",
        "traits": {
            "skin_tone": "#E2AA84", "hair_colour": "#2C2222",
            "hair_style": "espresso bob with side-swept fringe",
            "eye_colour": "#241E1C", "build": "editorial, long neck, slim shoulders",
        },
        "palette": {"skin": "#E2AA84", "skin_shade": "#CC926E", "hair": "#2C2222",
                    "top": "#C46244", "top_shade": "#A64E36", "gold": "#D6A84E",
                    "lip": "#AA4A44", "ink": "#241E1C", "ivory": "#F5EEDD"},
        "proportions": {"head_height_units": 224, "shoulder_width_units": 236,
                        "upper_arm_units": 212, "forearm_units": 180},
        "invariants": ["hair colour and cut", "skin tone", "terracotta blouse",
                       "gold hoop earrings", "facial proportions"],
    }

    manifest = {
        "schema": library.SCHEMA,
        "id": ASSET_ID,
        "type": "character",
        "version": "1.0.0",
        "name": "Sample Character 01",
        "tags": ["character", "stylised", "editorial", "cutout", "placeholder"],
        "asset_class": "rigged_2d_cutout",
        "provenance": {
            "origin": "procedural",
            "generator": "scripts/make_sample_character.py",
            "model": None, "prompt": None, "seed": None, "source": None,
            "created": "2026-12-23",
        },
        "licence": {
            "name": "AMS Original (internal placeholder)",
            "commercial_use": True,
            "attribution_required": False,
            "notes": "Drawn procedurally inside AMS; no third-party assets.",
        },
        "files": {"identity": "identity.json", "rig": "rig.json",
                  "poses": "poses.json", "layers": "layers"},
    }
    return manifest, identity, rig, poses


def main():
    LAYERS.mkdir(parents=True, exist_ok=True)
    (ASSET_DIR / "renders").mkdir(parents=True, exist_ok=True)
    build_head()
    build_body()
    manifest, identity, rig, poses = build_documents()
    import json
    for name, data in (("identity.json", identity), ("rig.json", rig), ("poses.json", poses)):
        (ASSET_DIR / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                                      encoding="utf-8", newline="\n")
    library.write_asset(ASSET_DIR, manifest)
    asset = library.validate_asset(ASSET_DIR)
    sheet = rig2d.pose_sheet(asset["path"], ["neutral", "present", "wave"],
                             ["neutral", "smile", "delight"])
    sheet.save(ASSET_DIR / "renders" / "pose_sheet.png", optimize=False)
    print("asset:", ASSET_DIR)
    print("hash:", library.asset_hash(ASSET_DIR))
    print("sheet:", ASSET_DIR / "renders" / "pose_sheet.png", sheet.size)


if __name__ == "__main__":
    main()
