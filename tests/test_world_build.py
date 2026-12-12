import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import characters
from world_build import (
    active_manifest,
    build_key,
    fingerprint_from_hashes,
    fingerprint_inputs,
)


class WorldBuildTests(unittest.TestCase):
    def test_fingerprint_tracks_only_declared_inputs_and_blender_version(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "generator.py").write_text("first", encoding="utf-8")
            (root / "unrelated.txt").write_text("same", encoding="utf-8")
            initial, _ = fingerprint_inputs(root, ("generator.py",))
            key = build_key(initial, "Blender 4.0.2")
            (root / "unrelated.txt").write_text("changed", encoding="utf-8")
            same, _ = fingerprint_inputs(root, ("generator.py",))
            self.assertEqual(same, initial)
            self.assertEqual(build_key(same, "Blender 4.0.2"), key)
            self.assertNotEqual(build_key(same, "Blender 4.1.0"), key)
            (root / "generator.py").write_text("second", encoding="utf-8")
            changed, _ = fingerprint_inputs(root, ("generator.py",))
            self.assertNotEqual(changed, initial)

    def test_active_manifest_validates_artifacts_and_rejects_stale_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fingerprint = fingerprint_from_hashes({"generator.py": "a" * 64})
            version = "Blender 4.0.2"
            key = build_key(fingerprint, version)
            build_dir = root / "output/worlds" / key
            build_dir.mkdir(parents=True)
            scene = build_dir / "character-journey.blend"
            fox = build_dir / "journey.glb"
            scene.write_bytes(b"scene")
            fox.write_bytes(b"fox")
            scene_rel = scene.relative_to(root).as_posix()
            fox_rel = fox.relative_to(root).as_posix()
            artifacts = {
                scene_rel: hashlib.sha256(scene.read_bytes()).hexdigest(),
                fox_rel: hashlib.sha256(fox.read_bytes()).hexdigest(),
            }
            manifest = {
                "schema": 1,
                "build_key": key,
                "source_fingerprint": fingerprint,
                "inputs": {"generator.py": "a" * 64},
                "blender_version": version,
                "artifacts": artifacts,
                "assets": {
                    "valley-walk": {"path": scene_rel, "sha256": artifacts[scene_rel]},
                    "fox-journey": {"path": fox_rel, "sha256": artifacts[fox_rel]},
                },
            }
            (build_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            (root / "output/worlds/active.json").write_text(json.dumps({
                "schema": 1,
                "build_key": key,
                "manifest": f"output/worlds/{key}/manifest.json",
            }), encoding="utf-8")
            self.assertEqual(active_manifest(root, fingerprint), manifest)
            self.assertIsNone(active_manifest(root, "b" * 64))
            fox.write_bytes(b"corrupt")
            with self.assertRaisesRegex(ValueError, "missing or corrupt"):
                active_manifest(root, fingerprint)

    def test_catalog_merges_generated_assets_without_losing_bindings(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "assets").mkdir()
            (root / "assets/catalog.json").write_bytes(
                (ROOT / "assets/catalog.json").read_bytes()
            )
            generated = {
                "valley-walk": {
                    "path": "output/worlds/key/character-journey.blend",
                    "sha256": "c" * 64,
                },
                "fox-journey": {
                    "kind": "character",
                    "format": "glb",
                    "path": "output/worlds/key/journey.glb",
                    "sha256": "d" * 64,
                },
            }
            manifest = {"assets": generated}
            with patch.object(characters, "ROOT", root), \
                    patch("world_build.fingerprint_inputs", return_value=("b" * 64, {})), \
                    patch("world_build.active_manifest", return_value=manifest):
                entries = characters.catalog()
            self.assertEqual(
                entries["valley-walk"]["bindings"]["mage"]["controller"],
                "Visitor",
            )
            self.assertEqual(entries["valley-walk"]["sha256"], "c" * 64)
            self.assertEqual(entries["fox-journey"]["path"],
                             "output/worlds/key/journey.glb")


if __name__ == "__main__":
    unittest.main()
