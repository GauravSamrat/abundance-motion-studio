"""Assemble every modular Part for a character preset."""
from __future__ import annotations

from model_accessories import make_accessories
from model_body import make_body
from model_clothes import make_boots, make_coat, make_neckwear, make_sleeves, make_trousers
from model_face import make_age_lines, make_ear, make_mouth
from model_hair import make_facial_hair, make_hair
from model_head import make_face_core


def build_parts(preset):
    """Return (parts_by_name, meta).  Pure Python; no bpy required."""
    info, parts = make_face_core(preset)
    m = info["m"]
    parts["Body"] = make_body(preset)
    for side, suffix in ((-1, "L"), (1, "R")):
        parts[f"Ear_{suffix}"] = make_ear(info, side)
    parts["Mouth"] = make_mouth(info)
    age_lines = make_age_lines(info)
    if age_lines is not None:
        parts["AgeLines"] = age_lines
    parts["Hair"] = make_hair(info, preset)
    facial_hair = make_facial_hair(info, preset)
    if facial_hair is not None:
        parts["FacialHair"] = facial_hair

    style = preset["appearance"]["clothing"]
    colours = None  # colours are resolved on the Blender side from preset + outfit
    coat, coat_info = make_coat(m, style, preset, colours)
    parts["Coat"] = coat
    for part in make_sleeves(m, style, preset):
        parts[part.name] = part
    parts["Neckwear"] = make_neckwear(m, style, colours)
    parts["Trousers"] = make_trousers(m)
    parts["Boots"] = make_boots(m)
    parts.update(make_accessories(preset, info))
    meta = {"info": info, "coat": coat_info, "metrics": m}
    return parts, meta
