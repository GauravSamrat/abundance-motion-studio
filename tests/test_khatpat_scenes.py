"""Two-scene reuse test (Test B + Test C, M3) for the Khatpat workflow.

Scene 1 (lab) and Scene 2 (terrace) must be valid ad_scene projects that point
at the exact same character asset ids, pin the same asset hashes, and use
different backgrounds while sharing the orb prop.
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "scenes"))
sys.path.insert(0, str(ROOT / "src"))

import library  # noqa: E402
from validator import validate_project  # noqa: E402

PROJECT_DIR = ROOT / "projects" / "khatpat_test"
SCENES = ("scene_01_lab.json", "scene_02_terrace.json")
CHARACTERS = ["chr_ratta_01", "chr_khurach_01"]


def _load(name):
    return json.loads((PROJECT_DIR / name).read_text(encoding="utf-8"))


class KhatpatSceneReuseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.projects = {name: _load(name) for name in SCENES}
        cls.lock = _load("assets.lock.json")

    def test_both_scenes_validate_with_expected_settings(self):
        for name, project in self.projects.items():
            summary = validate_project(project, PROJECT_DIR)
            self.assertTrue(summary["valid"], f"{name}: {summary}")
            self.assertEqual(summary["scenes"], 1)
            self.assertEqual(summary["frames"], 120)
            self.assertAlmostEqual(summary["duration"], 5.0)
            settings = project["project"]
            self.assertEqual((settings["width"], settings["height"], settings["fps"]), (720, 1280, 24))
            self.assertEqual(len(project["scenes"][0]["elements"]), 8)

    def test_both_scenes_reference_the_same_character_assets(self):
        for name, project in self.projects.items():
            rigs = [e for e in project["scenes"][0]["elements"] if e["kind"] == "rig"]
            self.assertEqual([r["asset"] for r in rigs], CHARACTERS, name)
            self.assertEqual(len({r["asset"] for r in rigs}), 2, "each character appears once per scene")
            for rig in rigs:
                # no absolute or local asset copies: ids only, resolved from assets/library
                self.assertNotIn("/", rig["asset"])
                self.assertNotIn("\\", rig["asset"])
                library.load_asset(rig["asset"])
        # the two scenes are genuinely different productions
        self.assertNotEqual(self.projects[SCENES[0]]["project"]["output"],
                            self.projects[SCENES[1]]["project"]["output"])
        self.assertNotEqual(self.projects[SCENES[0]]["scenes"][0]["id"],
                            self.projects[SCENES[1]]["scenes"][0]["id"])
        poses_1 = {(r["pose"], r["expression"]) for r in self.projects[SCENES[0]]["scenes"][0]["elements"]
                   if r["kind"] == "rig"}
        poses_2 = {(r["pose"], r["expression"]) for r in self.projects[SCENES[1]]["scenes"][0]["elements"]
                   if r["kind"] == "rig"}
        self.assertNotEqual(poses_1, poses_2)

    def test_lock_file_matches_current_assets(self):
        self.assertEqual(self.lock["schema"], "khatpat.asset_lock/1")
        for asset_id in CHARACTERS + ["env_khatpat_lab_01", "env_khatpat_terrace_02", "prop_khatpat_orb_01"]:
            entry = self.lock["assets"][asset_id]
            asset_dir = library.LIBRARY_ROOT / asset_id
            manifest = library.validate_asset(asset_dir)["manifest"]
            self.assertEqual(entry["version"], manifest["version"])
            self.assertEqual(entry["sha256"], library.asset_hash(asset_dir), asset_id)
            self.assertEqual(entry["type"], manifest["type"])

    def test_different_backgrounds_and_shared_orb_prop(self):
        paths = {}
        for name, project in self.projects.items():
            photos = [e for e in project["scenes"][0]["elements"] if e["kind"] == "photo"]
            for photo in photos:
                self.assertTrue((ROOT / photo["path"]).is_file(), photo["path"])
            paths[name] = [p["path"] for p in photos]
        self.assertIn("assets/library/env_khatpat_lab_01/bg.png", paths[SCENES[0]])
        self.assertIn("assets/library/env_khatpat_terrace_02/bg.png", paths[SCENES[1]])
        self.assertIn("assets/library/prop_khatpat_orb_01/orb.png", paths[SCENES[0]])
        self.assertIn("assets/library/prop_khatpat_orb_01/orb.png", paths[SCENES[1]])
        for asset_id in ("env_khatpat_lab_01", "env_khatpat_terrace_02", "prop_khatpat_orb_01"):
            library.validate_asset(library.LIBRARY_ROOT / asset_id)

    def test_rendered_outputs_when_present(self):
        for name, filename in ((SCENES[0], "scene_01/khatpat_scene_01_lab"),
                               (SCENES[1], "scene_02/khatpat_scene_02_terrace")):
            video = PROJECT_DIR / "output" / (filename + ".mp4")
            report = PROJECT_DIR / "output" / (filename + ".report.json")
            if not video.is_file():
                continue
            self.assertGreater(video.stat().st_size, 100_000, name)
            self.assertTrue(report.is_file(), report)
            data = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual(data["status"], "PASS")
            self.assertEqual(data["frames"], 120)
            self.assertTrue(all(data["verification"].values()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
