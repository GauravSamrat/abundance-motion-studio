"""AMS asset library: filesystem-first manifests, validation and hashing.

Schema ``ams.asset/1``: one folder per asset under ``assets/library/<id>/``
with ``asset.json`` (identity, provenance, licence, file pointers) and payload
files. Standard library only; Pillow/NumPy are not required here.
"""
from __future__ import annotations

import hashlib
import json
import re
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIBRARY_ROOT = ROOT / "assets" / "library"

SCHEMA = "ams.asset/1"
RIG_SCHEMA = "ams.rig/1"
POSES_SCHEMA = "ams.poses/1"
IDENTITY_SCHEMA = "ams.identity/1"
ASSET_TYPES = ("character", "product", "ingredient", "environment", "look", "scene")
ORIGINS = ("procedural", "ai_generated", "licensed", "captured", "derived")
REQUIRED_FILES = ("identity", "rig", "poses", "layers")
PHOTO_FILES = ("photo",)

_ID_RE = re.compile(r"^[a-z][a-z0-9_]{2,63}$")
_SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")


def _required_files(manifest):
    """Character rigs need identity/rig/poses/layers; photo assets need ``photo``."""
    files = manifest.get("files") if isinstance(manifest, dict) else None
    if isinstance(files, dict) and "photo" in files:
        return PHOTO_FILES
    return REQUIRED_FILES


class AssetError(ValueError):
    """Raised when an asset manifest or payload is missing or invalid."""


def _read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise AssetError(f"Missing file: {path}") from exc
    except json.JSONDecodeError as exc:
        raise AssetError(f"Invalid JSON in {path}: {exc}") from exc


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _point(value, label):
    if (not isinstance(value, list) or len(value) != 2
            or not all(_is_number(v) for v in value)):
        raise AssetError(f"{label} must be [x, y] numbers")


def validate_manifest(manifest, asset_dir=None):
    """Validate an asset.json mapping; returns it unchanged."""
    if not isinstance(manifest, dict):
        raise AssetError("Manifest must be a JSON object")
    if manifest.get("schema") != SCHEMA:
        raise AssetError(f"Expected schema {SCHEMA!r}")
    asset_id = manifest.get("id")
    if not isinstance(asset_id, str) or not _ID_RE.match(asset_id):
        raise AssetError("id must be a lowercase slug like chr_sample_01")
    if manifest.get("type") not in ASSET_TYPES:
        raise AssetError(f"type must be one of {ASSET_TYPES}")
    version = manifest.get("version")
    if not isinstance(version, str) or not _SEMVER_RE.match(version):
        raise AssetError("version must be semver, e.g. 1.0.0")
    if not isinstance(manifest.get("name"), str) or not manifest["name"].strip():
        raise AssetError("name is required")
    tags = manifest.get("tags")
    if not isinstance(tags, list) or not all(isinstance(t, str) and t for t in tags):
        raise AssetError("tags must be a list of non-empty strings")

    provenance = manifest.get("provenance")
    if not isinstance(provenance, dict):
        raise AssetError("provenance is required")
    origin = provenance.get("origin")
    if origin not in ORIGINS:
        raise AssetError(f"provenance.origin must be one of {ORIGINS}")
    if origin == "ai_generated":
        for key in ("model", "prompt"):
            value = provenance.get(key)
            if not isinstance(value, str) or not value.strip():
                raise AssetError(f"ai_generated assets require provenance.{key}")
    if origin in ("licensed", "captured") and not isinstance(provenance.get("source"), str):
        raise AssetError(f"{origin} assets require provenance.source")

    licence = manifest.get("licence")
    if not isinstance(licence, dict):
        raise AssetError("licence is required")
    if not isinstance(licence.get("name"), str) or not licence["name"].strip():
        raise AssetError("licence.name is required")
    if type(licence.get("commercial_use")) is not bool:
        raise AssetError("licence.commercial_use must be true or false")

    files = manifest.get("files")
    if not isinstance(files, dict):
        raise AssetError("files is required")
    for key in _required_files(manifest):
        rel = files.get(key)
        if not isinstance(rel, str) or not rel:
            raise AssetError(f"files.{key} is required")
    if "photo" not in files and files.get("identity") is not None and not isinstance(files.get("identity"), str):
        raise AssetError("files.identity must be a path")

    if asset_dir is not None:
        asset_dir = Path(asset_dir)
        if asset_dir.name != asset_id:
            raise AssetError(f"Folder {asset_dir.name!r} does not match id {asset_id!r}")
        for key in _required_files(manifest):
            if not (asset_dir / files[key]).exists():
                raise AssetError(f"files.{key} not found: {files[key]}")
    return manifest


def _check_file(asset_dir, rel, label):
    if not isinstance(rel, str) or not rel:
        raise AssetError(f"{label} must be a file path")
    if not (asset_dir / rel).is_file():
        raise AssetError(f"{label} not found: {rel}")


def validate_rig(rig, asset_dir):
    if not isinstance(rig, dict) or rig.get("schema") != RIG_SCHEMA:
        raise AssetError(f"rig.json must use schema {RIG_SCHEMA!r}")
    parts = rig.get("parts")
    if not isinstance(parts, list) or not parts:
        raise AssetError("rig.parts must be a non-empty list")
    ids = []
    for part in parts:
        if not isinstance(part, dict) or not isinstance(part.get("id"), str):
            raise AssetError("Every rig part needs a string id")
        pid = part["id"]
        if pid == "root" or pid in ids:
            raise AssetError(f"Duplicate or reserved part id: {pid}")
        ids.append(pid)
        _check_file(asset_dir, part.get("file"), f"part {pid} file")
        _point(part.get("pivot"), f"part {pid} pivot")
        _point(part.get("offset"), f"part {pid} offset")
        if not _is_number(part.get("z")):
            raise AssetError(f"part {pid} z must be a number")
    for part in parts:
        parent = part.get("parent")
        if parent != "root" and parent not in ids:
            raise AssetError(f"part {part['id']} has unknown parent {parent!r}")
        seen, cursor = set(), part
        while cursor.get("parent") != "root":
            if cursor["id"] in seen:
                raise AssetError(f"Cycle in rig parents at {cursor['id']}")
            seen.add(cursor["id"])
            cursor = next(p for p in parts if p["id"] == cursor["parent"])

    slots = rig.get("slots", {})
    if not isinstance(slots, dict):
        raise AssetError("rig.slots must be an object")
    for name, slot in slots.items():
        if not isinstance(slot, dict) or slot.get("parent") not in ids:
            raise AssetError(f"slot {name} needs a parent part")
        _point(slot.get("pivot"), f"slot {name} pivot")
        _point(slot.get("offset"), f"slot {name} offset")
        if not _is_number(slot.get("z")):
            raise AssetError(f"slot {name} z must be a number")
        variants = slot.get("variants")
        if not isinstance(variants, dict) or not variants:
            raise AssetError(f"slot {name} needs variants")
        for variant, spec in variants.items():
            if not isinstance(spec, dict):
                raise AssetError(f"slot {name} variant {variant} must be an object")
            _check_file(asset_dir, spec.get("file"), f"slot {name}.{variant}")

    expressions = rig.get("expressions")
    if not isinstance(expressions, dict) or not expressions:
        raise AssetError("rig.expressions must be a non-empty object")
    for expr, picks in expressions.items():
        if not isinstance(picks, dict):
            raise AssetError(f"expression {expr} must be an object")
        for slot_name, variant in picks.items():
            if slot_name not in slots:
                raise AssetError(f"expression {expr} uses unknown slot {slot_name!r}")
            if variant not in slots[slot_name]["variants"]:
                raise AssetError(f"expression {expr} uses unknown variant {slot_name}.{variant}")
    return rig


def validate_poses(poses, rig):
    if not isinstance(poses, dict) or poses.get("schema") != POSES_SCHEMA:
        raise AssetError(f"poses.json must use schema {POSES_SCHEMA!r}")
    entries = poses.get("poses")
    if not isinstance(entries, dict) or not entries:
        raise AssetError("poses.poses must be a non-empty object")
    part_ids = {part["id"] for part in rig["parts"]}
    for name, pose in entries.items():
        if not isinstance(pose, dict):
            raise AssetError(f"pose {name} must be an object")
        expr = pose.get("expression")
        if expr is not None and expr not in rig["expressions"]:
            raise AssetError(f"pose {name} uses unknown expression {expr!r}")
        parts = pose.get("parts", {})
        if not isinstance(parts, dict):
            raise AssetError(f"pose {name} parts must be an object")
        for pid, channel in parts.items():
            if pid not in part_ids:
                raise AssetError(f"pose {name} uses unknown part {pid!r}")
            if not isinstance(channel, dict) or not _is_number(channel.get("rotation", 0)):
                raise AssetError(f"pose {name}.{pid} rotation must be a number")
            if "offset" in channel:
                _point(channel["offset"], f"pose {name}.{pid} offset")
        root = pose.get("root", {})
        if not isinstance(root, dict) or not _is_number(root.get("rotation", 0)):
            raise AssetError(f"pose {name}.root rotation must be a number")
    return poses


def validate_asset(asset_dir):
    """Load and validate one asset folder; returns its parsed parts."""
    asset_dir = Path(asset_dir)
    if not asset_dir.is_dir():
        raise AssetError(f"Asset folder not found: {asset_dir}")
    manifest = _read_json(asset_dir / "asset.json")
    validate_manifest(manifest, asset_dir)
    files = manifest["files"]
    if "photo" in files:
        photo_path = asset_dir / files["photo"]
        if not photo_path.is_file() or photo_path.stat().st_size == 0:
            raise AssetError(f"files.photo is empty or missing: {files['photo']}")
        identity = None
        if files.get("identity"):
            identity = _read_json(asset_dir / files["identity"])
            if not isinstance(identity, dict) or identity.get("schema") != IDENTITY_SCHEMA:
                raise AssetError(f"identity.json must use schema {IDENTITY_SCHEMA!r}")
        return {
            "path": asset_dir,
            "manifest": manifest,
            "identity": identity,
            "photo": photo_path,
        }
    identity = _read_json(asset_dir / files["identity"])
    if not isinstance(identity, dict) or identity.get("schema") != IDENTITY_SCHEMA:
        raise AssetError(f"identity.json must use schema {IDENTITY_SCHEMA!r}")
    rig = validate_rig(_read_json(asset_dir / files["rig"]), asset_dir)
    poses = validate_poses(_read_json(asset_dir / files["poses"]), rig)
    return {
        "path": asset_dir,
        "manifest": manifest,
        "identity": identity,
        "rig": rig,
        "poses": poses,
    }


def load_asset(asset_id, library_root=LIBRARY_ROOT):
    if not isinstance(asset_id, str) or not _ID_RE.match(asset_id):
        raise AssetError(f"Invalid asset id: {asset_id!r}")
    return validate_asset(Path(library_root) / asset_id)


def list_assets(asset_type=None, library_root=LIBRARY_ROOT):
    """Return validated manifests sorted by id."""
    root = Path(library_root)
    if not root.is_dir():
        return []
    found = []
    for folder in sorted(root.iterdir()):
        if not folder.is_dir() or not (folder / "asset.json").is_file():
            continue
        manifest = validate_asset(folder)["manifest"]
        if asset_type is None or manifest["type"] == asset_type:
            found.append(manifest)
    return found


def list_photos(library_root=LIBRARY_ROOT):
    """Return validated manifests of photo assets (``files.photo``), sorted by id."""
    return [m for m in list_assets(None, library_root) if "photo" in m["files"]]


def write_asset(asset_dir, manifest):
    """Atomically write a validated asset.json into asset_dir."""
    asset_dir = Path(asset_dir)
    validate_manifest(manifest, asset_dir if asset_dir.is_dir() else None)
    asset_dir.mkdir(parents=True, exist_ok=True)
    target = asset_dir / "asset.json"
    text = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="\n",
                                     dir=asset_dir, delete=False,
                                     prefix="asset.", suffix=".tmp") as handle:
        handle.write(text)
        temp_path = Path(handle.name)
    temp_path.replace(target)
    return target


def _hash_tree(digest, path, base):
    if path.is_file():
        digest.update(path.relative_to(base).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    elif path.is_dir():
        for child in sorted(path.rglob("*")):
            if child.is_file():
                _hash_tree(digest, child, base)


def asset_hash(asset_dir):
    """Content hash over asset.json and every declared payload file."""
    asset_dir = Path(asset_dir)
    manifest = validate_manifest(_read_json(asset_dir / "asset.json"), asset_dir)
    digest = hashlib.sha256()
    canonical = json.dumps(manifest, sort_keys=True, ensure_ascii=False,
                           separators=(",", ":")).encode("utf-8")
    digest.update(canonical)
    for key in _required_files(manifest):
        digest.update(key.encode("utf-8"))
        _hash_tree(digest, asset_dir / manifest["files"][key], asset_dir)
    return digest.hexdigest()
