"""Source-addressed registration for the procedural Blender environment."""

import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = 1
SOURCE_FILES = (
    "assets/catalog.json",
    "assets/characters/fox/Fox.glb",
    "src/blender_preview.py",
    "src/characters.py",
    "src/valley.py",
    "src/world_build.py",
    "renderers/blender/actors.py",
    "renderers/blender/atmosphere.py",
    "renderers/blender/character_motion.py",
    "renderers/blender/civilization.py",
    "renderers/blender/flythrough.py",
    "renderers/blender/grounding.py",
    "renderers/blender/life.py",
    "renderers/blender/living_nature.py",
    "renderers/blender/nature.py",
    "renderers/blender/roundtrip.py",
    "scripts/check_blender.py",
)


def hash_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def fingerprint_inputs(root=ROOT, files=SOURCE_FILES):
    root = Path(root).resolve()
    inputs = {}
    for relative in files:
        path = (root / relative).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError(f"Missing or invalid world-build input: {relative}")
        inputs[Path(relative).as_posix()] = hash_file(path)
    return fingerprint_from_hashes(inputs), inputs


def fingerprint_from_hashes(inputs):
    encoded = json.dumps(inputs, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def build_key(source_fingerprint, blender_version):
    encoded = json.dumps(
        [SCHEMA, source_fingerprint, blender_version],
        separators=(",", ":"),
    ).encode()
    return hashlib.sha256(encoded).hexdigest()


def active_manifest(root=ROOT, expected_fingerprint=None):
    root = Path(root).resolve()
    pointer_path = root / "output/worlds/active.json"
    if not pointer_path.is_file():
        return None
    pointer = json.loads(pointer_path.read_text(encoding="utf-8"))
    key = pointer.get("build_key")
    if (pointer.get("schema") != SCHEMA or not isinstance(key, str)
            or not re.fullmatch(r"[a-f0-9]{64}", key)):
        raise ValueError("Invalid generated-world active pointer")
    relative = Path("output/worlds") / key / "manifest.json"
    if pointer.get("manifest") != relative.as_posix():
        raise ValueError("Invalid generated-world manifest path")
    manifest_path = (root / relative).resolve()
    worlds_root = (root / "output/worlds").resolve()
    if not manifest_path.is_relative_to(worlds_root) or not manifest_path.is_file():
        raise ValueError("Generated-world manifest is missing or outside its registry")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    inputs = manifest.get("inputs")
    if (manifest.get("schema") != SCHEMA or manifest.get("build_key") != key
            or not isinstance(inputs, dict)
            or fingerprint_from_hashes(inputs) != manifest.get("source_fingerprint")
            or build_key(manifest.get("source_fingerprint", ""),
                         manifest.get("blender_version", "")) != key):
        raise ValueError("Invalid generated-world manifest identity")
    if expected_fingerprint is None:
        expected_fingerprint, _ = fingerprint_inputs(root)
    if manifest.get("source_fingerprint") != expected_fingerprint:
        return None
    validate_manifest_files(root, manifest, key)
    return manifest


def validate_manifest_files(root, manifest, key):
    root = Path(root).resolve()
    build_dir = (root / "output/worlds" / key).resolve()
    if not build_dir.is_relative_to((root / "output/worlds").resolve()):
        raise ValueError("Generated-world directory is outside its registry")
    artifacts = manifest.get("artifacts")
    if not isinstance(artifacts, dict) or not artifacts:
        raise ValueError("Generated-world manifest has no artifacts")
    for relative, digest in artifacts.items():
        if not isinstance(relative, str):
            raise ValueError("Generated-world artifact paths must be strings")
        path = (root / relative).resolve()
        if (not path.is_relative_to(build_dir) or not path.is_file()
                or not isinstance(digest, str) or hash_file(path) != digest):
            raise ValueError(f"Generated-world artifact is missing or corrupt: {relative}")
    assets = manifest.get("assets")
    if not isinstance(assets, dict) or set(assets) != {"valley-walk", "fox-journey"}:
        raise ValueError("Generated-world manifest has invalid asset registrations")
    for asset_id, entry in assets.items():
        path_value = entry.get("path") if isinstance(entry, dict) else None
        digest = entry.get("sha256") if isinstance(entry, dict) else None
        if not isinstance(path_value, str):
            raise ValueError(f"Generated asset has no valid path: {asset_id}")
        path = (root / path_value).resolve()
        if (not path.is_relative_to(build_dir) or not path.is_file()
                or not isinstance(digest, str) or hash_file(path) != digest):
            raise ValueError(f"Generated asset is missing or corrupt: {asset_id}")


def activate_manifest(root, key):
    root = Path(root).resolve()
    pointer = {
        "schema": SCHEMA,
        "build_key": key,
        "manifest": (Path("output/worlds") / key / "manifest.json").as_posix(),
    }
    target = root / "output/worlds/active.json"
    temporary = target.with_name(f".active-{key[:12]}.tmp")
    temporary.write_text(json.dumps(pointer, sort_keys=True, indent=2) + "\n",
                         encoding="utf-8")
    temporary.replace(target)
