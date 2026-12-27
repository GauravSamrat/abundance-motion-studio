"""Character schema, validation and defaults for the AMS human generator.

Pure Python (no bpy, no third-party packages) so presets can be validated on a
normal Python interpreter as well as inside Blender.

All body and face numbers are normalised to 0..1, where 0.5 is the master
neutral value.  Face shape, hair, facial hair, clothing and accessories are
enumerations.  See README.md for the physical mapping used by geometry.py.
"""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path

SCHEMA_VERSION = 1
NAME_RE = re.compile(r"^[a-z][a-z0-9_]{1,47}$")
HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")

BODY_PARAMS = (
    "height", "width", "weight", "shoulder_width", "chest_size", "waist_size",
    "arm_length", "leg_length", "hand_size", "foot_size", "neck_thickness",
)

FACE_NUMERIC = (
    "forehead_height", "forehead_width", "jaw_width", "jaw_shape",
    "chin_size", "chin_shape", "cheekbone_prominence",
    "nose_length", "nose_width", "nose_bridge", "nose_tip",
    "eye_size", "eye_shape", "eye_spacing", "eye_position",
    "eyebrow_shape", "ear_size", "ear_position",
    "mouth_width", "lip_fullness", "lip_shape",
)

FACE_SHAPES = ("oval", "round", "square", "long", "heart")
HAIR_STYLES = ("victorian", "side_part", "slick_back", "tousled", "receding")
FACIAL_HAIR_STYLES = (
    "none", "moustache", "handlebar", "full_beard", "mutton_chops", "goatee",
)
CLOTHING_STYLES = ("frock_coat", "tweed_suit", "waistcoat_shirt", "overcoat")
ACCESSORY_IDS = ("flat_cap", "round_spectacles", "pocket_watch", "cravat_pin", "cane")
PALETTE_KEYS = ("jacket", "lapel", "waistcoat", "shirt", "cravat", "trousers",
                "boots", "accent", "hat")

# sRGB hex palettes.  "accessories" colours are fixed by material name.
SKIN_TONES = {
    "porcelain": "#f3d8c4",
    "fair": "#edc6a8",
    "light": "#e3b690",
    "ruddy": "#dca27f",
    "tan": "#c98f67",
    "olive": "#b98a61",
    "brown": "#8b5c3d",
    "deep": "#5f3b2a",
}

HAIR_COLOURS = {
    "black": "#211a1c",
    "dark_brown": "#33211b",
    "chestnut": "#5a3121",
    "auburn": "#7c3b25",
    "sandy": "#9b6c40",
    "grey": "#716e76",
    "silver": "#c2beb8",
    "white": "#e7e0d4",
}

EYE_COLOURS = {
    "dark_brown": "#3a241b",
    "hazel": "#6f5730",
    "green": "#3f6653",
    "steel_blue": "#3c6686",
    "grey": "#6d7480",
}

# Outfit defaults: cloth palette per clothing style.  A preset may override any
# of these through appearance.colours.
OUTFIT_PALETTES = {
    "frock_coat": {
        "jacket": "#4c2c43", "lapel": "#683c58", "waistcoat": "#b7843f",
        "shirt": "#eee3cc", "cravat": "#7e2f3b", "trousers": "#322d3d",
        "boots": "#3b2823", "accent": "#d8a54c", "hat": "#3c2a35",
    },
    "tweed_suit": {
        "jacket": "#566251", "lapel": "#6d7a63", "waistcoat": "#a3794c",
        "shirt": "#efe4cf", "cravat": "#8f3d34", "trousers": "#423c3a",
        "boots": "#3d2b24", "accent": "#d6a24a", "hat": "#58624f",
    },
    "waistcoat_shirt": {
        "jacket": "#355c5a", "lapel": "#487371", "waistcoat": "#355c5a",
        "shirt": "#eadcc0", "cravat": "#b7833f", "trousers": "#3c3742",
        "boots": "#392722", "accent": "#d8a54c", "hat": "#3c4e4c",
    },
    "overcoat": {
        "jacket": "#7a4934", "lapel": "#955d43", "waistcoat": "#5f6651",
        "shirt": "#efe4cf", "cravat": "#3d5d67", "trousers": "#3a3540",
        "boots": "#34251f", "accent": "#d4a24c", "hat": "#774632",
    },
}

DEFAULT_PRESET = {
    "schema": SCHEMA_VERSION,
    "name": "master_human",
    "label": "Master Human",
    "description": "Neutral master base for the AMS procedural human generator.",
    "body": {
        "height": 0.5, "width": 0.5, "weight": 0.5, "shoulder_width": 0.5,
        "chest_size": 0.5, "waist_size": 0.5, "arm_length": 0.5,
        "leg_length": 0.5, "hand_size": 0.5, "foot_size": 0.5,
        "neck_thickness": 0.5,
    },
    "face": {
        "shape": "oval",
        "forehead_height": 0.5, "forehead_width": 0.5,
        "jaw_width": 0.5, "jaw_shape": 0.5, "chin_size": 0.5, "chin_shape": 0.5,
        "cheekbone_prominence": 0.5,
        "nose_length": 0.5, "nose_width": 0.5, "nose_bridge": 0.5, "nose_tip": 0.5,
        "eye_size": 0.5, "eye_shape": 0.5, "eye_spacing": 0.5, "eye_position": 0.5,
        "eyebrow_shape": 0.5, "ear_size": 0.5, "ear_position": 0.5,
        "mouth_width": 0.5, "lip_fullness": 0.5, "lip_shape": 0.5,
    },
    "appearance": {
        "skin_tone": "light",
        "hair": "victorian",
        "hair_colour": "dark_brown",
        "facial_hair": "none",
        "eye_colour": "dark_brown",
        "age": 0.35,
        "clothing": "frock_coat",
        "colours": {},
        "accessories": [],
    },
}


class PresetError(ValueError):
    """Raised when a character preset does not match the schema."""


def _number(section: str, key: str, value) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise PresetError(f"{section}.{key} must be a number in 0..1, got {value!r}")
    value = float(value)
    if not 0.0 <= value <= 1.0:
        raise PresetError(f"{section}.{key} must be in 0..1, got {value}")
    return round(value, 6)


def _choice(section: str, key: str, value, choices) -> str:
    if not isinstance(value, str) or value not in choices:
        raise PresetError(
            f"{section}.{key} must be one of {', '.join(choices)}; got {value!r}"
        )
    return value


def colour_value(section: str, key: str, value, named: dict) -> str:
    """Resolve a palette name or '#rrggbb' string."""
    if isinstance(value, str):
        if value in named:
            return named[value]
        if HEX_RE.match(value):
            return value.lower()
    raise PresetError(f"{section}.{key} must be a palette name or #rrggbb, got {value!r}")


def validate_preset(data: dict, *, allow_extra: bool = False) -> dict:
    """Validate a raw preset dict and return a fully populated copy."""
    if not isinstance(data, dict):
        raise PresetError("preset must be a JSON object")
    out = copy.deepcopy(DEFAULT_PRESET)

    name = data.get("name")
    if not isinstance(name, str) or not NAME_RE.match(name):
        raise PresetError("name must match ^[a-z][a-z0-9_]{1,47}$")
    out["name"] = name

    allowed_top = {"schema", "name", "label", "description", "body", "face", "appearance"}
    unknown = set(data) - allowed_top
    if unknown and not allow_extra:
        raise PresetError(f"unknown top-level keys: {', '.join(sorted(unknown))}")
    if "schema" in data and data["schema"] != SCHEMA_VERSION:
        raise PresetError(f"schema must be {SCHEMA_VERSION}")
    if "label" in data:
        if not isinstance(data["label"], str) or not data["label"].strip():
            raise PresetError("label must be a non-empty string")
        out["label"] = data["label"].strip()
    if "description" in data:
        if not isinstance(data["description"], str):
            raise PresetError("description must be a string")
        out["description"] = data["description"].strip()

    body = data.get("body", {})
    if not isinstance(body, dict):
        raise PresetError("body must be an object")
    extra = set(body) - set(BODY_PARAMS)
    if extra and not allow_extra:
        raise PresetError(f"unknown body parameters: {', '.join(sorted(extra))}")
    for key in BODY_PARAMS:
        if key in body:
            out["body"][key] = _number("body", key, body[key])

    face = data.get("face", {})
    if not isinstance(face, dict):
        raise PresetError("face must be an object")
    allowed_face = {"shape", *FACE_NUMERIC}
    extra = set(face) - allowed_face
    if extra and not allow_extra:
        raise PresetError(f"unknown face parameters: {', '.join(sorted(extra))}")
    if "shape" in face:
        out["face"]["shape"] = _choice("face", "shape", face["shape"], FACE_SHAPES)
    for key in FACE_NUMERIC:
        if key in face:
            out["face"][key] = _number("face", key, face[key])

    app = data.get("appearance", {})
    if not isinstance(app, dict):
        raise PresetError("appearance must be an object")
    allowed_app = {
        "skin_tone", "hair", "hair_colour", "facial_hair", "eye_colour",
        "age", "clothing", "colours", "accessories",
    }
    extra = set(app) - allowed_app
    if extra and not allow_extra:
        raise PresetError(f"unknown appearance parameters: {', '.join(sorted(extra))}")
    if "skin_tone" in app:
        out["appearance"]["skin_tone"] = colour_value("appearance", "skin_tone", app["skin_tone"], SKIN_TONES)
    if "hair_colour" in app:
        out["appearance"]["hair_colour"] = colour_value("appearance", "hair_colour", app["hair_colour"], HAIR_COLOURS)
    if "eye_colour" in app:
        out["appearance"]["eye_colour"] = colour_value("appearance", "eye_colour", app["eye_colour"], EYE_COLOURS)
    if "hair" in app:
        out["appearance"]["hair"] = _choice("appearance", "hair", app["hair"], HAIR_STYLES)
    if "facial_hair" in app:
        out["appearance"]["facial_hair"] = _choice("appearance", "facial_hair", app["facial_hair"], FACIAL_HAIR_STYLES)
    if "clothing" in app:
        out["appearance"]["clothing"] = _choice("appearance", "clothing", app["clothing"], CLOTHING_STYLES)
    if "age" in app:
        out["appearance"]["age"] = _number("appearance", "age", app["age"])
    if "colours" in app:
        colours = app["colours"]
        if not isinstance(colours, dict):
            raise PresetError("appearance.colours must be an object")
        extra = set(colours) - set(PALETTE_KEYS)
        if extra:
            raise PresetError(f"unknown colour keys: {', '.join(sorted(extra))}")
        for key, value in colours.items():
            if not isinstance(value, str) or not HEX_RE.match(value):
                raise PresetError(f"appearance.colours.{key} must be #rrggbb")
            out["appearance"]["colours"][key] = value.lower()
    if "accessories" in app:
        acc = app["accessories"]
        if not isinstance(acc, list):
            raise PresetError("appearance.accessories must be a list")
        cleaned = []
        for item in acc:
            if item not in ACCESSORY_IDS:
                raise PresetError(f"unknown accessory {item!r}; choose from {', '.join(ACCESSORY_IDS)}")
            if item not in cleaned:
                cleaned.append(item)
        out["appearance"]["accessories"] = cleaned
    return out


def load_preset(path) -> dict:
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PresetError(f"cannot read preset {path}: {exc}") from exc
    return validate_preset(data)


def save_preset(preset: dict, path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(preset, indent=2, ensure_ascii=True) + "\n", encoding="utf-8", newline="\n")


def outfit_colours(preset: dict) -> dict:
    """Return the resolved outfit palette for a validated preset."""
    style = preset["appearance"]["clothing"]
    colours = dict(OUTFIT_PALETTES[style])
    colours.update(preset["appearance"].get("colours", {}))
    return colours
