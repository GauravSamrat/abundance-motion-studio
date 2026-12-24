import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from compiler import ProjectCompiler
from scene_registry import SCENES
from validator import validate_project

HAS_NUMPY = importlib.util.find_spec("numpy") is not None


def minimal_project():
    return {
        "uss_version": "0.1",
        "project": {
            "name": "Atom test",
            "width": 160,
            "height": 90,
            "fps": 4,
            "output": "atom_test.mp4",
        },
        "brand": {
            "background": "#0B0D10",
            "foreground": "#F2ECE1",
            "accent": "#D4AF37",
        },
        "scenes": [{
            "id": "atom-intro",
            "template": "atom_visual",
            "duration": 0.5,
            "title": "INSIDE AN ATOM",
            "cloud_points": 120,
            "dust_particles": 4,
        }],
    }


class AtomRegistrationTests(unittest.TestCase):
    def test_registry_contains_native_and_atom_visual_scenes(self):
        self.assertIn("atom_model", SCENES)
        self.assertIn("atom_visual", SCENES)
        self.assertIn("cinematic_title", SCENES)
        names = list(SCENES)
        self.assertIn("atom_model", names)
        self.assertIn("atom_visual", names)

    def test_validator_accepts_project_driven_atom_scene(self):
        summary = validate_project(minimal_project())
        self.assertTrue(summary["valid"])
        self.assertEqual(summary["scenes"], 1)
        self.assertEqual(summary["frames"], 2)

    def test_validator_rejects_missing_title_and_bad_atom_fields(self):
        project = minimal_project()
        project["scenes"][0].pop("title")
        with self.assertRaises(ValueError) as context:
            validate_project(project)
        self.assertIn("missing title", str(context.exception))

        project = minimal_project()
        project["scenes"][0]["protons"] = -1
        project["scenes"][0]["show_labels"] = "yes"
        with self.assertRaises(ValueError) as context:
            validate_project(project)
        message = str(context.exception)
        self.assertIn("invalid protons", message)
        self.assertIn("invalid show_labels", message)


@unittest.skipUnless(HAS_NUMPY, "NumPy is required for the Atom renderer")
class AtomRenderTests(unittest.TestCase):
    def setUp(self):
        from scenes import atom as atom_scene
        self.atom_module = atom_scene
        self.scene = {
            "id": "atom-render-test",
            "template": "atom_visual",
            "duration": 4.0,
            "title": "INSIDE AN ATOM",
            "element": "CARBON-12",
            "protons": 6,
            "neutrons": 6,
            "electrons": 6,
            "cloud_points": 900,
            "dust_particles": 18,
            "show_labels": True,
        }
        self.ctx = {
            "width": 320,
            "height": 180,
            "brand": {
                "background": "#0B0D10",
                "foreground": "#F2ECE1",
                "accent": "#D4AF37",
            },
            "draft": True,
            "preview": False,
        }

    def test_frame_size_mode_and_determinism(self):
        renderer = SCENES["atom_visual"]
        first = renderer(copy.deepcopy(self.scene), 2.4, dict(self.ctx))
        second = renderer(copy.deepcopy(self.scene), 2.4, dict(self.ctx))
        self.assertEqual(first.size, (320, 180))
        self.assertEqual(first.mode, "RGBA")
        self.assertEqual(first.tobytes(), second.tobytes())

        earlier = renderer(copy.deepcopy(self.scene), 0.2, dict(self.ctx))
        self.assertNotEqual(first.tobytes(), earlier.tobytes())

    def test_brand_mapping_and_scene_brand_overrides(self):
        self.scene["brand"] = {
            "blue": "#22AAFF",
            "proton": "#FF0000",
            "ignored": "#FFFFFF",
        }
        brand = self.atom_module._atom_brand(self.ctx, self.scene)
        self.assertEqual(brand["background"], "#0B0D10")
        self.assertEqual(brand["text"], "#F2ECE1")
        self.assertEqual(brand["gold"], "#D4AF37")
        self.assertEqual(brand["blue"], "#22AAFF")
        self.assertEqual(brand["proton"], "#FF0000")
        self.assertEqual(brand["neutron"], "#A3ABB4")
        self.assertNotIn("ignored", brand)

    def test_draft_mode_reduces_dense_point_and_dust_counts(self):
        scene = dict(
            self.scene,
            cloud_points=5200,
            dust_particles=110,
        )
        draft = self.atom_module._atom_scene(scene, self.ctx)
        final = self.atom_module._atom_scene(
            scene, dict(self.ctx, draft=False, preview=False)
        )
        self.assertEqual(draft["cloud_points"], 2200)
        self.assertEqual(draft["dust_particles"], 50)
        self.assertEqual(final["cloud_points"], 5200)
        self.assertEqual(final["dust_particles"], 110)

    def test_compiler_render_cached_output_and_invalidation(self):
        project = minimal_project()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            project_path = root / "atom.json"
            output_dir = root / "output"
            cache_dir = root / "cache"
            project_path.write_text(json.dumps(project), encoding="utf-8")

            first = ProjectCompiler(project_path).render_cached(
                output_dir, cache_dir
            )
            self.assertEqual(first["status"], "PASS")
            self.assertEqual(first["cache_misses"], 1)
            self.assertEqual(first["cache_hits"], 0)
            self.assertTrue(all(first["verification"].values()))
            self.assertTrue((output_dir / "atom_test.mp4").is_file())

            second = ProjectCompiler(project_path).render_cached(
                output_dir, cache_dir
            )
            self.assertEqual(second["cache_hits"], 1)
            self.assertEqual(second["cache_misses"], 0)

            changed = copy.deepcopy(project)
            changed["scenes"][0]["cloud_points"] = 121
            project_path.write_text(json.dumps(changed), encoding="utf-8")
            third = ProjectCompiler(project_path).render_cached(
                output_dir, cache_dir
            )
            self.assertEqual(third["cache_misses"], 1)
            self.assertEqual(third["cache_hits"], 0)


if __name__ == "__main__":
    unittest.main()
