import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import cache
from characters import catalog, contract, verified_glb
from creative import validate_creative
from plate_adapter import Plates


def story(name):
    return json.loads((ROOT / "projects" / name).read_text(encoding="utf-8"))


class CharacterTests(unittest.TestCase):
    def test_registration(self):
        entries = catalog()
        for key in ("fox-original", "mage"):
            self.assertTrue(verified_glb(entries[key]).is_file())
        mage = entries["mage"]
        self.assertEqual(mage["character"]["actions"]["idle"], "Idle")
        self.assertEqual(len(mage["character"]["clips"]), 76)
        with self.assertRaisesRegex(ValueError, "checksum"):
            verified_glb(dict(mage, sha256="0" * 64))
        broken = copy.deepcopy(mage)
        broken["character"]["actions"]["idle"] = "Imaginary"
        with self.assertRaises(ValueError):
            contract(broken)

    def test_only_registered_actions_and_cameras(self):
        project = story("encounter.json")
        validate_creative(project)
        shot = project["scenes"][0]["shot"]
        for changes in ({"type": "run"}, {"frames": [13]}, {"type": "Idle"}):
            with self.subTest(changes=changes), patch.dict(shot["action"], changes):
                with self.assertRaises(ValueError):
                    validate_creative(project)
        project["creative"]["entities"][-1]["binding"] = "trail-side"
        with self.assertRaises(ValueError):
            validate_creative(project)

    @patch("creative.checked_source", return_value=Path("fixture.blend"))
    @patch("plate_adapter.subprocess.check_output", return_value="Blender fixture")
    def test_render_dependency_boundary(self, version, checked):
        real_hash = cache.hash_file
        changed = set()

        def hash_with_edit(path):
            value = real_hash(path)
            return "a" * 64 if Path(path).name in changed else value

        def render(source, job, folder):
            for item in job["items"]:
                Image.new("RGB", job["size"], "teal").save(item["output"])
            return {}

        with tempfile.TemporaryDirectory() as folder, patch("cache.hash_file", side_effect=hash_with_edit), \
                patch("plate_adapter.execute", side_effect=render) as execute:
            def count(project):
                plates = Plates(project, "draft", folder)
                plates.load(project["scenes"][0], 0)
                return plates.report["rendered"]

            fox = story("valley_story.json")
            mage = story("encounter.json")
            for project in (fox, mage):
                project["creative"].setdefault("quality", {})["device"] = "cpu"
            self.assertEqual(count(fox), 3)
            self.assertEqual(count(mage), 1)
            fox["scenes"][0]["title"] = "Different"
            self.assertEqual(count(fox), 0)
            fox["audio"]["tracks"][0]["text"] = "New narration"
            self.assertEqual(count(fox), 0)
            self.assertEqual(execute.call_count, 2)
            changed.add("blender_preview.py")
            self.assertEqual(count(fox), 0)  # The baked scene doesn't use the importer.
            self.assertEqual(count(mage), 1)
            changed.add("creative.py")
            self.assertEqual(count(fox), 3)
            self.assertEqual(count(mage), 1)
            changed.add("actors.py")
            self.assertEqual(count(fox), 0)
            self.assertEqual(count(mage), 1)
            mage["scenes"][0]["shot"]["action"]["type"] = "walk"
            self.assertEqual(count(mage), 1)
            self.assertEqual(execute.call_args.args[1]["actor"]["clip"], "Walking_A")
            version.return_value = "Updated Blender"
            self.assertEqual(count(fox), 3)
