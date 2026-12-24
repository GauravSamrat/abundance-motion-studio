"""Rebuild or reuse the source-keyed procedural valley using Blender."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from characters import source_catalog, verified_glb
from world_build import (
    SCHEMA,
    activate_manifest,
    build_key,
    fingerprint_inputs,
    fingerprint_from_hashes,
    hash_file,
    validate_manifest_files,
)

STAGES = ROOT / "renderers/blender"
ARTIFACTS = (
    "first-world.blend",
    "world-journey.blend",
    "living-world.blend",
    "first-village.blend",
    "atmosphere/sunset.blend",
    "first-wildlife.blend",
    "character-journey.blend",
    "journey.glb",
    "journey.json",
)


def _blender_version():
    return subprocess.check_output(
        ["blender", "--version"], text=True, timeout=10
    ).splitlines()[0]


def _generated_assets(root, output_dir, final_dir, source_assets):
    environment_path = output_dir / "character-journey.blend"
    journey_path = output_dir / "journey.glb"
    fox = source_assets["fox-original"]
    environment = {
        "path": (final_dir / "character-journey.blend").relative_to(root).as_posix(),
        "sha256": hash_file(environment_path),
    }
    generated_fox = {
        "kind": "character",
        "format": "glb",
        "path": (final_dir / "journey.glb").relative_to(root).as_posix(),
        "sha256": hash_file(journey_path),
        "source": "renderers/blender/roundtrip.py",
        "license": "NOASSERTION",
        "dependencies": ["fox-original"],
        "changes": "Single baked walk with travel. Preserve upstream attribution.",
        "character": {
            "rig": fox["character"]["rig"],
            "bones": fox["character"]["bones"],
            "clips": ["Scene"],
            "actions": {"walk": "Scene"},
            "meters_per_unit": fox["character"]["meters_per_unit"],
            "height_m": None,
            "forward": "+Y",
            "up": "+Z",
            "root_motion": "baked",
            "materials": fox["character"]["materials"],
            "textures": fox["character"]["textures"],
            "expressions": [],
            "attachments": [],
        },
        "attribution": fox["attribution"],
    }
    return {"valley-walk": environment, "fox-journey": generated_fox}


def _manifest(root, output_dir, key, fingerprint, inputs, blender_version, source_assets):
    final_dir = root / "output/worlds" / key
    artifacts = {}
    for relative in ARTIFACTS:
        source = output_dir / relative
        if not source.is_file() or source.stat().st_size == 0:
            raise RuntimeError(f"World build did not produce {relative}")
        artifacts[(final_dir / relative).relative_to(root).as_posix()] = hash_file(source)
    assets = _generated_assets(root, output_dir, final_dir, source_assets)
    return {
        "schema": SCHEMA,
        "build_key": key,
        "source_fingerprint": fingerprint,
        "inputs": inputs,
        "blender_version": blender_version,
        "assets": assets,
        "artifacts": artifacts,
    }


def _reuse_or_error(root, output_dir, key, fingerprint, blender_version):
    manifest_path = output_dir / "manifest.json"
    if not manifest_path.is_file():
        raise FileExistsError(
            f"Recipe-keyed output exists without a manifest: {output_dir}"
        )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if (manifest.get("schema") != SCHEMA or manifest.get("build_key") != key
            or manifest.get("source_fingerprint") != fingerprint
            or fingerprint_from_hashes(manifest.get("inputs", {})) != fingerprint
            or manifest.get("blender_version") != blender_version):
        raise ValueError(f"Existing world build has incompatible inputs: {output_dir}")
    validate_manifest_files(root, manifest, key)
    activate_manifest(root, key)
    print(f"WORLD REUSED: {output_dir}", flush=True)


def run():
    source_assets = source_catalog()
    for entry in source_assets.values():
        if entry.get("kind") == "character":
            verified_glb(entry)

    blender_version = _blender_version()
    fingerprint, inputs = fingerprint_inputs(ROOT)
    key = build_key(fingerprint, blender_version)
    worlds = ROOT / "output/worlds"
    worlds.mkdir(parents=True, exist_ok=True)
    output_dir = worlds / key
    if output_dir.exists():
        _reuse_or_error(ROOT, output_dir, key, fingerprint, blender_version)
        return output_dir

    staging = Path(tempfile.mkdtemp(prefix=f".staging-{key[:12]}-", dir=worlds))
    env = dict(os.environ, AMS_BLENDER_OUTPUT=str(staging),
               AMS_SKIP_PREVIEWS="1", AMS_BUILDING_WORLD="1")
    sources = [
        ("nature", None),
        ("flythrough", "first-world"),
        ("living_nature", "world-journey"),
        ("civilization", "living-world"),
        ("atmosphere", "first-village"),
        ("life", "atmosphere/sunset"),
        ("character_motion", "first-wildlife"),
        ("roundtrip", "character-journey"),
    ]
    for name, source in sources:
        cmd = ["blender", "-b", "--factory-startup", "--disable-autoexec", "-noaudio"]
        if source:
            cmd.append(str(staging / (source + ".blend")))
        cmd.extend(["-t", "2", "--python-exit-code", "1", "-P", str(STAGES / (name + ".py"))])
        print(f"BUILD {name}", flush=True)
        result = subprocess.run(
            cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, timeout=60,
        )
        if result.returncode:
            raise RuntimeError(f"Blender {name} failed:\n{result.stdout[-3000:]}")

    manifest = _manifest(ROOT, staging, key, fingerprint, inputs, blender_version, source_assets)
    generated_fox = dict(manifest["assets"]["fox-journey"])
    generated_fox["path"] = (staging / "journey.glb").relative_to(ROOT).as_posix()
    verified_glb(generated_fox)
    (staging / "manifest.json").write_text(
        json.dumps(manifest, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    staging.rename(output_dir)
    activate_manifest(ROOT, key)
    print(f"WORLD BUILT: {output_dir}", flush=True)
    print(f"WORLD KEY: {key}", flush=True)
    return output_dir


if __name__ == "__main__":
    run()
