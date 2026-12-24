import copy
import json
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PIL import Image  # noqa: E402

from scene_registry import SCENES  # noqa: E402
from validator import validate_project  # noqa: E402
import scenes.ad_scene as ad_scene  # noqa: E402

DEMO = ROOT / "projects" / "ad_scene_demo.json"
EXISTING = (
    "electronics_ep01.json",
    "electronics_ep02.json",
    "electronics_ep01_draft.json",
    "electronics_ep02_draft.json",
)


def load_demo():
    return json.loads(DEMO.read_text(encoding="utf-8"))


def draft_ctx(project):
    return {"width": 540, "height": 960, "brand": project["brand"], "draft": True}


class AdSceneTests(unittest.TestCase):
    def test_registry_demo_and_existing_projects_validate(self):
        self.assertIn("ad_scene", SCENES)
        self.assertTrue(callable(SCENES["ad_scene"]))

        project = load_demo()
        summary = validate_project(project, DEMO.parent)
        self.assertTrue(summary["valid"])
        self.assertEqual(summary["scenes"], 2)
        self.assertEqual(summary["frames"], 240)
        self.assertAlmostEqual(summary["duration"], 8.0)

        for name in EXISTING:
            path = ROOT / "projects" / name
            existing = json.loads(path.read_text(encoding="utf-8"))
            self.assertTrue(validate_project(existing, path.parent)["valid"], name)

    def test_element_validation_rejects_bad_input(self):
        project = load_demo()

        def expect_error(mutate, fragment):
            broken = copy.deepcopy(project)
            mutate(broken["scenes"][0])
            with self.assertRaises(ValueError) as caught:
                validate_project(broken, DEMO.parent)
            self.assertIn(fragment, str(caught.exception))

        def set_kind(scene):
            scene["elements"][0]["kind"] = "video"

        def drop_elements(scene):
            scene["elements"] = []

        def missing_asset(scene):
            rig = next(e for e in scene["elements"] if e["kind"] == "rig")
            rig["asset"] = "chr_does_not_exist"

        def missing_photo(scene):
            scene["elements"][0]["path"] = "assets/ad_scene/missing.png"

        def bad_zoom(scene):
            scene["elements"][0]["zoom"] = 0.5

        def bad_grade(scene):
            scene["elements"][0]["grade"]["contrast"] = 99

        def bad_scrim(scene):
            scene["elements"][0]["scrims"][0]["direction"] = "diagonal"

        def bad_colour(scene):
            text = next(e for e in scene["elements"] if e["kind"] == "text")
            text["colour"] = "not-a-colour"

        def empty_text(scene):
            text = next(e for e in scene["elements"] if e["kind"] == "text")
            text["text"] = "   "

        def unordered_keyframes(scene):
            text = next(e for e in scene["elements"] if e["kind"] == "text")
            text["keyframes"]["opacity"] = [[1.0, 0], [0.5, 1]]

        def bad_align(scene):
            text = next(e for e in scene["elements"] if e["kind"] == "text")
            text["align"] = "justify"

        def bad_opacity(scene):
            scene["elements"][0]["opacity"] = 1.5

        expect_error(set_kind, "unknown element kind")
        expect_error(drop_elements, "invalid elements")
        expect_error(missing_asset, "rig asset not found")
        expect_error(missing_photo, "photo not found")
        expect_error(bad_zoom, "zoom must be >= 1")
        expect_error(bad_grade, "grade.contrast out of range")
        expect_error(bad_scrim, "invalid scrim direction")
        expect_error(bad_colour, "invalid colour")
        expect_error(empty_text, "text is required")
        expect_error(unordered_keyframes, "time order")
        expect_error(bad_align, "invalid align")
        expect_error(bad_opacity, "opacity must be a number")

    def test_render_is_deterministic_and_every_kind_matters(self):
        project = load_demo()
        ctx = draft_ctx(project)
        for scene in project["scenes"]:
            first = ad_scene.render(scene, 1.8, ctx)
            second = ad_scene.render(scene, 1.8, ctx)
            self.assertIsInstance(first, Image.Image)
            self.assertEqual(first.mode, "RGB")
            self.assertEqual(first.size, (540, 960))
            self.assertEqual(first.tobytes(), second.tobytes())
            self.assertGreater(len(first.getcolors(maxcolors=1 << 20) or []), 64)
            later = ad_scene.render(scene, 3.4, ctx)
            self.assertNotEqual(first.tobytes(), later.tobytes())

        scene = project["scenes"][0]
        full = ad_scene.render(scene, 2.4, ctx).tobytes()
        for kind in ("rig", "photo", "text"):
            variant = copy.deepcopy(scene)
            variant["elements"] = [e for e in scene["elements"] if e["kind"] != kind]
            self.assertNotEqual(ad_scene.render(variant, 2.4, ctx).tobytes(), full, kind)

        unknown_pose = copy.deepcopy(scene)
        rig = next(e for e in unknown_pose["elements"] if e["kind"] == "rig")
        rig["pose"] = "not-a-pose"
        with self.assertRaises(ValueError):
            ad_scene.render(unknown_pose, 2.4, ctx)

        wide = ad_scene.render(scene, 2.4, {"width": 640, "height": 360, "brand": project["brand"]})
        self.assertEqual(wide.size, (640, 360))

        with self.assertRaises(ValueError):
            ad_scene.render(scene, 1.0, {"width": 0, "height": 360, "brand": project["brand"]})

    def test_draft_frames_render_fast_enough(self):
        project = load_demo()
        ctx = draft_ctx(project)
        frames = [ad_scene.render(project["scenes"][i % 2], 0.6 + 0.7 * i, ctx) for i in range(8)]
        self.assertEqual(len(frames), 8)
        best_cpu = None
        for _ in range(2):
            started = time.process_time()
            for index in range(8):
                ad_scene.render(project["scenes"][index % 2], 0.6 + 0.7 * index, ctx)
            elapsed = time.process_time() - started
            best_cpu = elapsed if best_cpu is None else min(best_cpu, elapsed)
        self.assertLess(best_cpu, 3.0, f"8 draft frames took {best_cpu:.2f}s CPU")


if __name__ == "__main__":
    unittest.main()
