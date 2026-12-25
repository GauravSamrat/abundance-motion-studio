"""Scene data model for AMS Studio v2. Pure Python (no Blender), easy to test."""
import math

SHAPES = {
    "line": {"length": 3.0, "width": 0.15},
    "circle": {"radius": 1.2, "width": 0.15},
    "sphere": {"radius": 1.0},
    "cube": {"size": 1.5},
}
MAX_OBJECTS = 100
MAX_FRAME = 100000
TRANSFORM_KEYS = ("location", "rotation_deg", "scale")


def _num(value, name, low=-1000.0, high=1000.0):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number")
    if not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"{name} must be between {low} and {high}")
    return float(value)


def _int(value, name, low, high):
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be a whole number")
    if not low <= value <= high:
        raise ValueError(f"{name} must be between {low} and {high}")
    return value


def _vec(value, name, default, low=-1000.0, high=1000.0):
    value = default if value is None else value
    if not isinstance(value, list) or len(value) != 3:
        raise ValueError(f"{name} must have 3 numbers")
    return [_num(v, name, low, high) for v in value]


def _transform(src, where):
    return {
        "location": _vec(src.get("location"), f"{where}: location", [0, 0, 0]),
        "rotation_deg": _vec(src.get("rotation_deg"), f"{where}: rotation_deg", [0, 0, 0], -3600.0, 3600.0),
        "scale": _vec(src.get("scale"), f"{where}: scale", [1, 1, 1], 0.01, 1000.0),
    }


def _keys(value, where):
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError(f"{where}: keys must be a list")
    if len(value) > 1000:
        raise ValueError(f"{where}: at most 1000 keyframes")
    out = {}
    for k in value:
        if not isinstance(k, dict):
            raise ValueError(f"{where}: each keyframe must be an object")
        f = _int(k.get("frame"), f"{where}: keyframe frame", 0, MAX_FRAME)
        if f in out:
            raise ValueError(f"{where}: duplicate keyframe at frame {f}")
        item = _transform(k, f"{where}: frame {f}")
        item["frame"] = f
        out[f] = item
    return [out[f] for f in sorted(out)]


def validate(data):
    """Return a clean copy of the scene, or raise ValueError with a clear message."""
    if not isinstance(data, dict) or not isinstance(data.get("objects"), list):
        raise ValueError("scene needs an 'objects' list")
    if len(data["objects"]) > MAX_OBJECTS:
        raise ValueError(f"at most {MAX_OBJECTS} objects")
    fps = _int(data.get("fps", 24), "fps", 1, 240)
    frame = _int(data.get("frame", 0), "frame", 0, MAX_FRAME)
    given_render = data.get("render") or {}
    if not isinstance(given_render, dict):
        raise ValueError("render must be an object")
    render = {
        "width": _int(given_render.get("width", 640), "render.width", 160, 1920),
        "height": _int(given_render.get("height", 360), "render.height", 160, 1920),
    }
    objects = []
    for i, obj in enumerate(data["objects"]):
        where = f"object {i + 1}"
        kind = obj.get("type") if isinstance(obj, dict) else None
        if not isinstance(kind, str) or kind not in SHAPES:
            raise ValueError(f"{where}: type must be one of {', '.join(SHAPES)}")
        given = obj.get("params") or {}
        if not isinstance(given, dict):
            raise ValueError(f"{where}: params must be an object")
        params = {k: _num(given.get(k, d), f"{where}: {k}", 0.01, 100) for k, d in SHAPES[kind].items()}
        item = {
            "id": str(obj.get("id") or f"{kind}{i + 1}")[:40],
            "name": str(obj.get("name") or f"{kind.title()} {i + 1}")[:60],
            "type": kind,
            "params": params,
        }
        item.update(_transform(obj, where))
        item["keys"] = _keys(obj.get("keys"), where)
        objects.append(item)
    return {
        "version": 2,
        "name": str(data.get("name") or "My First 3D Scene")[:80],
        "fps": fps,
        "frame": frame,
        "render": render,
        "objects": objects,
    }


def evaluate_object(obj, frame):
    """Return the transform of one object at a frame (linear interpolation)."""
    keys = obj.get("keys") or []
    if not keys:
        return {k: list(obj[k]) for k in TRANSFORM_KEYS}
    before = None
    after = None
    for k in keys:
        if k["frame"] <= frame:
            before = k
        if k["frame"] >= frame and after is None:
            after = k
    if before is None:
        before = after
    if after is None:
        after = before
    if before["frame"] == after["frame"]:
        return {k: list(after[k]) for k in TRANSFORM_KEYS}
    t = (frame - before["frame"]) / (after["frame"] - before["frame"])
    return {
        k: [before[k][i] + (after[k][i] - before[k][i]) * t for i in range(3)]
        for k in TRANSFORM_KEYS
    }


def evaluated_scene(data, frame=None):
    """Validated copy where every object's transform is evaluated at a frame."""
    data = validate(data)
    f = data["frame"] if frame is None else _int(frame, "frame", 0, MAX_FRAME)
    objects = []
    for obj in data["objects"]:
        item = dict(obj)
        item.update(evaluate_object(obj, f))
        objects.append(item)
    return {**data, "frame": f, "objects": objects}
