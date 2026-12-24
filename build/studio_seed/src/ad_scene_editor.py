"""Editing operations for ``ad_scene`` projects, shared by the Studio editor.

Every operation is pure: it takes a project mapping and returns a modified
deep copy (never mutating the caller's data), so it is easy to test and safe
to call from HTTP handlers.
"""
from __future__ import annotations

import copy
import math
from pathlib import Path

import library

ROOT = Path(__file__).resolve().parents[1]
PLACEHOLDER_PHOTO = "assets/ad_scene/placeholder_salon.png"
KEY_TOLERANCE = 0.03

KEY_PROPS = {
    "rig": ("x", "y", "scale", "rotation", "opacity"),
    "text": ("x", "y", "size", "opacity", "tracking"),
    "photo": ("x", "y", "width", "height", "zoom", "focal_x", "focal_y",
              "opacity", "grain", "vignette", "radius"),
}
TRANSFORM_PROPS = ("x", "y", "scale", "rotation")
POSITIVE_PROPS = ("scale", "size", "width", "height")
MIN_PROPS = {"zoom": 1.0}
UNIT_PROPS = ("opacity", "focal_x", "focal_y", "grain", "vignette")


class EditorError(ValueError):
    """Raised when an editor operation receives invalid input."""


def _number(value, label):
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value)):
        raise EditorError(f"{label} must be a number")
    return float(value)


def _scene(project, scene_index):
    if not isinstance(project, dict):
        raise EditorError("project must be an object")
    scenes = project.get("scenes")
    if not isinstance(scenes, list) or not 0 <= scene_index < len(scenes):
        raise EditorError(f"unknown scene index: {scene_index}")
    scene = scenes[scene_index]
    if not isinstance(scene, dict) or scene.get("template") != "ad_scene":
        raise EditorError("scene is not an ad_scene")
    return scene


def _element(project, scene_index, element_index):
    scene = _scene(project, scene_index)
    elements = scene.get("elements")
    if not isinstance(elements, list) or not 0 <= element_index < len(elements):
        raise EditorError(f"unknown element index: {element_index}")
    element = elements[element_index]
    if not isinstance(element, dict):
        raise EditorError("element must be an object")
    return element


def _find_key(frames, t):
    for index, point in enumerate(frames):
        if abs(float(point[0]) - t) <= KEY_TOLERANCE:
            return index
    return None


def _set_key(frames, t, value):
    index = _find_key(frames, t)
    if index is None:
        frames.append([round(t, 3), value])
    else:
        frames[index][1] = value
    frames.sort(key=lambda point: point[0])


def catalog(library_root=None):
    """Character rigs (poses/expressions) and photo files for editor pickers."""
    root = Path(library_root) if library_root is not None else library.LIBRARY_ROOT
    characters = []
    for manifest in library.list_assets("character", root):
        asset = library.load_asset(manifest["id"], root)
        characters.append({
            "id": manifest["id"],
            "name": manifest["name"],
            "poses": list(asset["poses"]["poses"]),
            "expressions": list(asset["rig"]["expressions"]),
        })
    photos = []
    folder = ROOT / "assets" / "ad_scene"
    if folder.is_dir():
        photos = [file.relative_to(ROOT).as_posix() for file in sorted(folder.glob("*.png"))]
    for manifest in library.list_photos():
        photos.append(f"assets/library/{manifest['id']}/{manifest['files']['photo']}")
    return {"characters": characters, "photos": photos}


def upsert_keyframe(project, scene_index, element_index, prop, t, value):
    updated = copy.deepcopy(project)
    element = _element(updated, scene_index, element_index)
    kind = element.get("kind")
    if prop not in KEY_PROPS.get(kind, ()):
        raise EditorError(f"{kind} elements do not support keyframes on {prop!r}")
    t = _number(t, "time")
    if t < 0:
        raise EditorError("keyframe time must be >= 0")
    value = _number(value, prop)
    if prop in POSITIVE_PROPS and value <= 0:
        raise EditorError(f"{prop} must be positive")
    if prop in MIN_PROPS and value < MIN_PROPS[prop]:
        raise EditorError(f"{prop} must be >= {MIN_PROPS[prop]:g}")
    if prop in UNIT_PROPS and not 0.0 <= value <= 1.0:
        raise EditorError(f"{prop} must be within 0..1")
    frames = element.setdefault("keyframes", {}).setdefault(prop, [])
    _set_key(frames, t, value)
    return updated


def remove_keyframe(project, scene_index, element_index, prop, t):
    updated = copy.deepcopy(project)
    element = _element(updated, scene_index, element_index)
    frames = (element.get("keyframes") or {}).get(prop)
    t = _number(t, "time")
    if not frames:
        raise EditorError(f"no keyframes on {prop!r}")
    index = _find_key(frames, t)
    if index is None:
        raise EditorError(f"no keyframe at {t:g}s on {prop!r}")
    frames.pop(index)
    if not frames:
        del element["keyframes"][prop]
        if not element["keyframes"]:
            del element["keyframes"]
    return updated


def apply_transform(project, scene_index, element_index, t, values):
    """Set x/y/scale/rotation (or keyframe them at ``t`` when channels exist)."""
    updated = copy.deepcopy(project)
    element = _element(updated, scene_index, element_index)
    kind = element.get("kind")
    if not isinstance(values, dict) or not values:
        raise EditorError("values must be a non-empty object")
    t = _number(t, "time")
    if t < 0:
        raise EditorError("time must be >= 0")
    for prop, raw in values.items():
        if prop not in TRANSFORM_PROPS:
            raise EditorError(f"unsupported transform property: {prop!r}")
        if kind == "photo" and prop == "rotation":
            raise EditorError("photo elements do not support rotation")
        value = _number(raw, prop)
        if prop == "scale" and value <= 0:
            raise EditorError("scale must be positive")
        frames = (element.get("keyframes") or {}).get(prop)
        if frames:
            _set_key(frames, t, value)
        else:
            element[prop] = value
    return updated


def add_element(project, scene_index, kind, catalog_data=None):
    updated = copy.deepcopy(project)
    scene = _scene(updated, scene_index)
    elements = scene.setdefault("elements", [])
    if not isinstance(elements, list):
        raise EditorError("scene elements must be a list")
    if kind == "text":
        element = {
            "kind": "text", "text": "New line", "x": 540, "y": 960, "size": 72,
            "family": "sans", "weight": "bold", "colour": "#F5EEDD",
            "align": "center", "valign": "top", "opacity": 1.0,
        }
    elif kind == "rig":
        data = catalog_data if catalog_data is not None else catalog()
        characters = data.get("characters") or []
        if not characters:
            raise EditorError("no character assets in the library")
        character = characters[0]
        element = {
            "kind": "rig", "asset": character["id"],
            "pose": character["poses"][0], "expression": character["expressions"][0],
            "x": 540, "y": 1700, "scale": 1.55, "rotation": 0.0, "opacity": 1.0,
        }
    elif kind == "photo":
        if not (ROOT / PLACEHOLDER_PHOTO).is_file():
            raise EditorError(f"placeholder photo not found: {PLACEHOLDER_PHOTO}")
        element = {
            "kind": "photo", "path": PLACEHOLDER_PHOTO, "x": 140, "y": 360,
            "width": 800, "height": 800, "zoom": 1.0, "focal_x": 0.5,
            "focal_y": 0.5, "radius": 24, "opacity": 1.0,
        }
    else:
        raise EditorError(f"unknown element kind: {kind!r}")
    elements.append(element)
    return updated


def delete_element(project, scene_index, element_index):
    updated = copy.deepcopy(project)
    scene = _scene(updated, scene_index)
    elements = scene.get("elements")
    if not isinstance(elements, list) or not 0 <= element_index < len(elements):
        raise EditorError(f"unknown element index: {element_index}")
    if len(elements) == 1:
        raise EditorError("a scene must keep at least one element")
    elements.pop(element_index)
    return updated
