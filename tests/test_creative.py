import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

from creative import compile_shots
from inspect_asset import audit, inspect_binary
from plan_story import propose
from plate_adapter import Plates, profile
from validator import validate_project


class CreativeTests(unittest.TestCase):
    def setUp(self):
        self.story = json.loads((ROOT / "projects/valley_story.json").read_text())
        self.scene = self.story["scenes"][0]
        self.shot = self.scene["shot"]

    def plan(self, quality="draft"):
        settings = profile(quality, 640, 360, (2, 8 * 1024**3))
        return compile_shots(self.story, settings, "test")

    def test_repeated_and_reordered_entities(self):
        first = propose(self.story)
        self.story["creative"]["entities"].reverse()
        self.assertEqual(propose(self.story), first)
        self.assertEqual(first["shots"]["dawn"]["character"], first["shots"]["close"]["character"])

    def test_reject_invalid_proposals(self):
        for obj, key, bad in [
            (self.story["creative"], "version", True),
            (self.scene, "script", "run()"),
            (self.shot, "camera", "ember"),
            (self.shot["action"], "id", "tracker"),
            (self.shot["action"], "frames", [0, 10]),
            (self.shot["state"], "visible", "false"),
            (self.story["creative"]["entities"][0], "asset", "../other.blend"),
            (self.story["audio"]["tracks"][0], "wav", "/tmp/data.wav"),
        ]:
            with self.subTest(key=key), patch.dict(obj, {key: bad}), self.assertRaises(ValueError):
                propose(self.story)

    def test_legacy_project_separate_from_proposals(self):
        project = json.loads((ROOT / "projects/audio_showcase.json").read_text())
        self.assertTrue(validate_project(project)["valid"])
        with self.assertRaises(ValueError):
            propose(project)
        del self.story["creative"]
        with self.assertRaises(ValueError):
            validate_project(self.story)

    def test_dependencies(self):
        original = self.plan()
        self.scene["title"] = "Another caption"
        self.story["audio"]["tracks"][0]["text"] = "A new line."
        self.assertEqual(original, self.plan())
        self.shot["state"]["visible"] = False
        changed = self.plan()
        self.assertNotEqual(original["dawn"]["samples"], changed["dawn"]["samples"])
        self.assertEqual(original["close"], changed["close"])
        self.assertNotEqual(changed, self.plan("final"))


    def test_cinematic_controls_change_only_the_dependent_plate(self):
        from cinematic import CAMERAS

        original = self.plan()
        self.shot["lighting"] = "sunset"
        lit = self.plan()
        self.assertNotEqual(original["dawn"]["samples"], lit["dawn"]["samples"])
        self.assertEqual(original["close"], lit["close"])
        camera = next(entity for entity in self.story["creative"]["entities"]
                      if entity["id"] == self.shot["camera"])
        for preset in CAMERAS.keys() - {"over-the-shoulder"}:
            with self.subTest(preset=preset), patch.dict(camera, {"preset": preset, "aperture": 5.6}):
                plan = propose(self.story)["shots"]
                self.assertEqual(plan["dawn"]["framing"]["preset"], preset)
                self.assertNotEqual(plan["dawn"]["samples"], lit["dawn"]["samples"])

        with patch.dict(camera, {"preset": "slow-push-in"}):
            frames = self.shot["action"]["frames"]
            first = self.plan()["dawn"]["samples"]
            self.shot["action"]["frames"] = frames[:-1]
            second = self.plan()["dawn"]["samples"]
            self.assertNotEqual(first[0]["key"], second[0]["key"])
            self.assertNotEqual(first[1]["key"], second[1]["key"])

    def test_cinematic_quality_controls_and_validation(self):
        self.story["creative"]["quality"] = {"size": [720, 400], "seconds": 120}
        planned = propose(self.story, "cinematic")
        self.assertEqual(planned["options"]["size"], [720, 400])
        self.assertGreater(planned["options"]["samples"], 32)
        self.story["creative"]["quality"]["seconds"] = 180
        self.assertEqual(planned["shots"], propose(self.story, "cinematic")["shots"])
        self.story["creative"]["quality"]["samples"] = 48
        self.assertNotEqual(planned["shots"], propose(self.story, "cinematic")["shots"])
        with patch.dict(self.story["creative"]["quality"], {"adaptive": "false"}), self.assertRaises(ValueError):
            propose(self.story)
        camera = next(entity for entity in self.story["creative"]["entities"]
                      if entity["id"] == self.shot["camera"])
        for controls in ({"target": "actor"}, {"preset": "medium", "target": "pair"},
                         {"preset": "medium", "aperture": float("nan")}, {"preset": "unknown"}):
            with self.subTest(controls=controls), patch.dict(camera, controls), self.assertRaises(ValueError):
                propose(self.story)

    def test_elevation_rekeys_and_balanced_preserves_explicit_overrides(self):
        self.shot["lighting"] = "trail-sunset"
        camera = next(entity for entity in self.story["creative"]["entities"]
                      if entity["id"] == self.shot["camera"])
        camera.update(preset="medium", azimuth=126, elevation=3)
        low = propose(self.story, "balanced")
        self.assertEqual(low["shots"]["dawn"]["framing"]["elevation"], 3)
        self.assertTrue(low["options"]["guided_denoise"])
        self.assertEqual(low["options"]["size"], [640, 360])
        self.assertEqual(low["options"]["seconds"], 60)
        with patch.dict(camera, {"elevation": 9}):
            high = propose(self.story, "balanced")
            self.assertNotEqual(low["shots"]["dawn"]["samples"], high["shots"]["dawn"]["samples"])
        with patch.dict(camera, {"elevation": -6}), self.assertRaises(ValueError):
            propose(self.story)
        self.story["creative"]["quality"] = {"samples": 32, "threshold": .055, "denoise": False}
        override = propose(self.story, "balanced")["options"]
        self.assertEqual((override["samples"], override["threshold"], override["denoise"]),
                         (32, .055, False))

    def test_hardware_limits(self):
        low = profile("draft", 1280, 720, (1, 0))
        self.assertEqual((low["threads"], low["size"]), (1, [320, 180]))
        high = profile("final", 1280, 720, (16, 16 * 1024**3))
        self.assertEqual(high["size"], [1280, 720])
        self.assertLessEqual(high["threads"], 4)
        self.assertGreater(high["samples"], low["samples"])

    def test_fox_and_vrm_header(self):
        self.assertEqual(audit("fox-original")["interchange"]["clips"], ["Survey", "Walk", "Run"])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.vrm"
            data = json.dumps({"extensions": {"VRMC_vrm": {"meta": {"name": "Fixture"}}}}).encode()
            data += b" " * (-len(data) % 4)
            path.write_bytes(struct.pack("<4sIII4s", b"glTF", 2, 20 + len(data), len(data), b"JSON") + data)
            self.assertEqual(inspect_binary(path)["avatar_metadata"]["name"], "Fixture")
            path.write_bytes(b"bad")
            with self.assertRaises(ValueError):
                inspect_binary(path)

    @patch("plate_adapter.subprocess.check_output", return_value="Blender fixture")
    @patch("creative.checked_source", return_value=Path("fixture.blend"))
    @patch("plate_adapter.execute")
    def test_plate_cache_repair(self, execute, source, version):
        def draw(scene, job, directory):
            for item in job["items"]:
                Image.new("RGB", job["size"], "orange").save(item["output"])
            return {}
        execute.side_effect = draw
        self.story["creative"].setdefault("quality", {})["device"] = "cpu"
        with tempfile.TemporaryDirectory() as directory:
            first = Plates(self.story, "draft", directory)
            first.load(self.scene, 0)
            self.assertEqual(first.report["rendered"], 3)
            one = first.ready[first.keys(self.scene)[0]]
            one.write_bytes(b"corrupted")
            second = Plates(self.story, "draft", directory)
            second.load(self.scene, 0)
            self.assertEqual((second.report["rendered"], second.report["reused"]), (1, 2))
            self.assertEqual(len(execute.call_args.args[1]["items"]), 1)
