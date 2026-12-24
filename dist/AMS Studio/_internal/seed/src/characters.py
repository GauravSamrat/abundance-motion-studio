"""Catalog contract shared by the host and Blender's bundled Python."""
import hashlib
import json
import math
import os
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[1]


def source_catalog():
    data = json.loads((ROOT / "assets/catalog.json").read_text(encoding="utf-8"))
    if data["version"] != 1:
        raise ValueError("Unsupported asset catalog")
    return data["assets"]


def catalog():
    from world_build import active_manifest, fingerprint_inputs

    assets = source_catalog()
    fingerprint, _ = fingerprint_inputs(ROOT)
    manifest = (None if os.environ.get("AMS_BUILDING_WORLD") == "1"
                else active_manifest(ROOT, fingerprint))
    if manifest is None:
        assets["valley-walk"]["recipe_sha256"] = fingerprint
        return assets
    for asset_id, generated in manifest["assets"].items():
        if asset_id == "valley-walk":
            assets[asset_id].update(generated)
        else:
            if asset_id in assets:
                raise ValueError(f"Generated asset conflicts with source catalog: {asset_id}")
            assets[asset_id] = generated
    return assets


def contract(entry):
    c = entry["character"]
    if (entry["kind"] != "character" or entry["format"] != "glb"
            or not entry["license"] or not entry["attribution"] or not entry["source"]
            or not c["rig"] or not c["bones"] or c["up"] != "+Z"
            or c["forward"] not in ("+Y", "-Y", "+X", "-X")
            or c["root_motion"] not in ("in-place", "baked")
            or not set(c["actions"].values()) <= set(c["clips"])
            or not isinstance(c.get("expressions", []), list)):
        raise ValueError("Invalid character contract")
    for number in (c["meters_per_unit"], c["height_m"] if c["height_m"] is not None else 1):
        if type(number) not in (int, float) or not math.isfinite(number) or number <= 0:
            raise ValueError("Invalid character scale")
    return c


def verified_glb(entry):
    c = contract(entry)
    path = (ROOT / entry["path"]).resolve()
    if not path.is_relative_to(ROOT) or path.suffix.lower() != ".glb":
        raise ValueError("Expected repository GLB")
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
        if digest.hexdigest() != entry["sha256"]:
            raise ValueError("Character checksum changed")
        stream.seek(0)
        magic, version, size, length, chunk = struct.unpack("<4sIII4s", stream.read(20))
        if (magic != b"glTF" or version != 2 or chunk != b"JSON"
                or size != path.stat().st_size or length > min(size - 20, 4 * 1024**2)):
            raise ValueError("Invalid character GLB")
        data = json.loads(stream.read(length))
    if any("uri" in obj for name in ("images", "buffers") for obj in data.get(name, [])):
        raise ValueError("Expected self-contained character")
    if (len(data["skins"]) != 1 or len(data["skins"][0]["joints"]) != c["bones"]
            or [a.get("name") for a in data.get("animations", [])] != c["clips"]
            or [m.get("name") for m in data.get("materials", [])] != c["materials"]
            or [{"storage": "embedded", "mime": i["mimeType"]} for i in data.get("images", [])]
            != c["textures"]):
        raise ValueError("Character metadata does not match the GLB")
    return path


def resolve_actor(assets, environment, actor_id, action, camera):
    binding = environment["bindings"].get(actor_id)
    c = contract(assets[actor_id])
    if (not binding or camera not in binding["cameras"] or not isinstance(action, str)
            or action not in binding["actions"] or action not in c["actions"]):
        raise ValueError("Unsupported character, action or camera for this scene")
    result = {k: v for k, v in binding.items() if k not in ("actions", "cameras")}
    result.update(asset=actor_id, clip=c["actions"][action], camera_object=environment["camera_object"])
    if binding["mode"] == "import":
        if c["root_motion"] != "in-place":
            raise ValueError("Placement requires an in-place clip")
        result.update(sha256=assets[actor_id]["sha256"], character=c)
    return result, binding["actions"][action]
