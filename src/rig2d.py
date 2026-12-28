"""Cutout 2D rig runtime for AMS library characters.

Renders layered PNG parts with affine transforms (parent chain, pivot, pose
rotation, expression slots) using Pillow only. Parts are composited in rig
space first, then placed on the canvas: ``transform["x"], transform["y"]`` is
where the rig root (0, 0) lands, ``scale`` maps rig units to canvas pixels.
"""
from __future__ import annotations

import math

from PIL import Image, ImageDraw, ImageFont

import library

RESAMPLE = Image.Resampling.BICUBIC
DEFAULT_TRANSFORM = {"x": 540.0, "y": 1700.0, "scale": 1.55, "rotation": 0.0, "opacity": 1.0,
                     "flip_x": False}


class RigError(ValueError):
    """Raised for unknown poses, expressions or malformed transforms."""


def _cos_sin(degrees):
    rad = math.radians(degrees)
    return math.cos(rad), math.sin(rad)


def _local_matrix(rotation, pivot, offset):
    """Rotate about pivot, then place the pivot at offset (parent image space)."""
    c, s = _cos_sin(rotation)
    px, py = pivot
    ox, oy = offset
    return (c, -s, ox - c * px + s * py, s, c, oy - s * px - c * py)


def _root_matrix(transform):
    c, s = _cos_sin(transform["rotation"])
    scale = transform["scale"]
    if transform.get("flip_x"):
        # Mirror horizontally around the rig root, then rotate and scale.
        return (-scale * c, -scale * s, transform["x"],
                -scale * s, scale * c, transform["y"])
    return (scale * c, -scale * s, transform["x"],
            scale * s, scale * c, transform["y"])


def _compose(outer, inner):
    """Return outer(inner(point)) for two (a, b, tx, c, d, ty) matrices."""
    a1, b1, tx1, c1, d1, ty1 = outer
    a2, b2, tx2, c2, d2, ty2 = inner
    return (a1 * a2 + b1 * c2, a1 * b2 + b1 * d2, a1 * tx2 + b1 * ty2 + tx1,
            c1 * a2 + d1 * c2, c1 * b2 + d1 * d2, c1 * tx2 + d1 * ty2 + ty1)


def _invert(m):
    a, b, tx, c, d, ty = m
    det = a * d - b * c
    if abs(det) < 1e-9:
        raise RigError("Degenerate transform (zero scale)")
    ia, ib, ic, id_ = d / det, -b / det, -c / det, a / det
    return (ia, ib, -(ia * tx + ib * ty), ic, id_, -(ic * tx + id_ * ty))


def _normalise_transform(transform):
    merged = dict(DEFAULT_TRANSFORM)
    if transform:
        if not isinstance(transform, dict):
            raise RigError("transform must be an object")
        unknown = set(transform) - set(DEFAULT_TRANSFORM)
        if unknown:
            raise RigError(f"Unknown transform keys: {sorted(unknown)}")
        merged.update(transform)
    for key in ("x", "y", "scale", "rotation", "opacity"):
        value = merged[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise RigError(f"transform.{key} must be a number")
    if merged["scale"] <= 0:
        raise RigError("transform.scale must be positive")
    if not 0.0 <= merged["opacity"] <= 1.0:
        raise RigError("transform.opacity must be within 0..1")
    if not isinstance(merged["flip_x"], bool):
        raise RigError("transform.flip_x must be true or false")
    out = {key: float(merged[key]) for key in ("x", "y", "scale", "rotation", "opacity")}
    out["flip_x"] = merged["flip_x"]
    return out


def _entries(asset, pose_name, expression):
    rig, poses = asset["rig"], asset["poses"]["poses"]
    if pose_name not in poses:
        raise RigError(f"Unknown pose {pose_name!r}; available: {sorted(poses)}")
    pose = poses[pose_name]
    expr = expression if expression is not None else pose.get("expression", "neutral")
    if expr not in rig["expressions"]:
        raise RigError(f"Unknown expression {expr!r}; available: {sorted(rig['expressions'])}")
    picks = rig["expressions"][expr]
    channels = pose.get("parts", {})

    items = []
    for index, part in enumerate(rig["parts"]):
        channel = channels.get(part["id"], {})
        shift = channel.get("offset", [0, 0])
        items.append({
            "id": part["id"], "file": part["file"], "parent": part["parent"],
            "pivot": part["pivot"],
            "offset": [part["offset"][0] + shift[0], part["offset"][1] + shift[1]],
            "rotation": channel.get("rotation", 0.0),
            "z": part["z"], "opacity": part.get("opacity", 1.0), "order": index,
        })
    for index, (slot_name, slot) in enumerate(rig.get("slots", {}).items()):
        variant = slot["variants"][picks[slot_name]]
        items.append({
            "id": f"{slot_name}:{picks[slot_name]}", "file": variant["file"],
            "parent": slot["parent"], "pivot": slot["pivot"],
            "offset": list(slot["offset"]), "rotation": 0.0,
            "z": slot["z"], "opacity": slot.get("opacity", 1.0),
            "order": len(rig["parts"]) + index,
        })
    items.sort(key=lambda item: (item["z"], item["order"]))
    return items, pose.get("root", {}).get("rotation", 0.0), expr


_LAYER_CACHE = {}


def _load_layer(path):
    """Decode a layer PNG once per file version; crop to its alpha bounds."""
    stat = path.stat()
    key = (str(path), stat.st_mtime_ns, stat.st_size)
    if key in _LAYER_CACHE:
        return _LAYER_CACHE[key]
    with Image.open(path) as source:
        layer = source.convert("RGBA")
    bbox = layer.getchannel("A").getbbox()
    result = None if bbox is None else (layer.crop(bbox), bbox[0], bbox[1])
    if len(_LAYER_CACHE) > 256:
        _LAYER_CACHE.clear()
    _LAYER_CACHE[key] = result
    return result


def _bounds(matrix, size):
    w, h = size
    a, b, tx, c, d, ty = matrix
    xs = (tx, a * w + tx, b * h + tx, a * w + b * h + tx)
    ys = (ty, c * w + ty, d * h + ty, c * w + d * h + ty)
    return min(xs), min(ys), max(xs), max(ys)


def _pixel_box(bounds, width, height, shift=(0.0, 0.0)):
    x0 = max(0, math.floor(bounds[0] - shift[0]))
    y0 = max(0, math.floor(bounds[1] - shift[1]))
    x1 = min(width, math.ceil(bounds[2] - shift[0]))
    y1 = min(height, math.ceil(bounds[3] - shift[1]))
    if x1 <= x0 or y1 <= y0:
        return None
    return x0, y0, x1, y1


def _draw_region(layer, matrix, box, resample=RESAMPLE):
    x0, y0, x1, y1 = box
    ia, ib, itx, ic, id_, ity = _invert(matrix)
    data = (ia, ib, itx + ia * x0 + ib * y0, ic, id_, ity + ic * x0 + id_ * y0)
    return layer.transform((x1 - x0, y1 - y0), Image.Transform.AFFINE, data, resample=resample)


def _apply_opacity(region, opacity):
    if opacity < 1.0:
        lut = [int(round(i * opacity)) for i in range(256)]
        region.putalpha(region.getchannel("A").point(lut))
    return region


def render(character_dir, pose="neutral", expression=None, transform=None,
           canvas_size=(1080, 1920), background=None):
    """Render one frame of a library character. Returns RGBA (or RGB with background)."""
    asset = library.validate_asset(character_dir)
    items, root_rotation, _ = _entries(asset, pose, expression)
    tf = _normalise_transform(transform)
    by_id = {item["id"]: item for item in items}
    cache = {}
    identity = (1.0, 0.0, 0.0, 0.0, 1.0, 0.0)

    def world(part_id):
        if part_id in cache:
            return cache[part_id]
        if part_id == "root":
            return identity
        item = by_id[part_id]
        parent = item["parent"]
        parent_pivot = (0.0, 0.0) if parent == "root" else tuple(by_id[parent]["pivot"])
        offset = (parent_pivot[0] + item["offset"][0], parent_pivot[1] + item["offset"][1])
        local = _local_matrix(item["rotation"], item["pivot"], offset)
        cache[part_id] = _compose(world(parent), local)
        return cache[part_id]

    # Pass 1: composite the character in rig space (layer pixels).
    layers, matrices, bounds = {}, {}, None
    for item in items:
        loaded = _load_layer(asset["path"] / item["file"])
        if loaded is None:
            continue
        layer, bx, by = loaded
        a, b, tx, c, d, ty = world(item["id"])
        matrix = (a, b, tx + a * bx + b * by, c, d, ty + c * bx + d * by)
        layers[item["id"]] = layer
        matrices[item["id"]] = matrix
        box = _bounds(matrix, layer.size)
        bounds = box if bounds is None else (min(bounds[0], box[0]), min(bounds[1], box[1]),
                                             max(bounds[2], box[2]), max(bounds[3], box[3]))
    ox, oy = math.floor(bounds[0]), math.floor(bounds[1])
    rw, rh = math.ceil(bounds[2]) - ox, math.ceil(bounds[3]) - oy
    rig_canvas = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
    for item in items:
        opacity = tf["opacity"] * item["opacity"]
        if opacity <= 0 or item["id"] not in layers:
            continue
        layer, matrix = layers[item["id"]], matrices[item["id"]]
        a, b, tx, c, d, ty = matrix
        shifted = (a, b, tx - ox, c, d, ty - oy)
        box = _pixel_box(_bounds(shifted, layer.size), rw, rh)
        if box is None:
            continue
        region = _apply_opacity(_draw_region(layer, shifted, box, Image.Resampling.BILINEAR),
                                opacity)
        rig_canvas.alpha_composite(region, dest=(box[0], box[1]))

    # Pass 2: place the rig-space composite on the canvas.
    canvas = Image.new("RGBA", tuple(canvas_size), (0, 0, 0, 0))
    final = _root_matrix({**tf, "rotation": tf["rotation"] + root_rotation})
    a, b, tx, c, d, ty = final
    placed = (a, b, tx + a * ox + b * oy, c, d, ty + c * ox + d * oy)
    box = _pixel_box(_bounds(placed, rig_canvas.size), canvas_size[0], canvas_size[1])
    if box is not None:
        region = _draw_region(rig_canvas, placed, box)
        canvas.alpha_composite(region, dest=(box[0], box[1]))

    if background is None:
        return canvas
    plate = Image.new("RGBA", tuple(canvas_size), tuple(background) + (255,))
    return Image.alpha_composite(plate, canvas).convert("RGB")


def pose_sheet(character_dir, poses, expressions, transform=None, cell=(360, 640),
               background=(238, 228, 208)):
    """Render a rows=poses, cols=expressions contact sheet for visual QA."""
    asset = library.validate_asset(character_dir)
    cw, ch = cell
    if transform is None:
        transform = {"x": cw * 0.42, "y": ch * 0.87, "scale": 0.36 * ch / 640.0}
    sheet = Image.new("RGB", (cw * len(expressions), ch * len(poses)), background)
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 20)
    except OSError:
        font = ImageFont.load_default()
    for row, pose in enumerate(poses):
        for col, expr in enumerate(expressions):
            frame = render(asset["path"], pose=pose, expression=expr,
                           transform=transform, canvas_size=(cw, ch), background=background)
            tile = frame.resize(cell, Image.Resampling.LANCZOS)
            draw = ImageDraw.Draw(tile)
            draw.rectangle((0, ch - 34, cw, ch), fill=(36, 30, 28))
            draw.text((12, ch - 30), f"{pose} / {expr}", fill=(245, 238, 221), font=font)
            sheet.paste(tile, (col * cw, row * ch))
    return sheet
