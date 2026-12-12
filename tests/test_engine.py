
import unittest
import sys
import json
import copy
import tempfile

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(ROOT / "src"))

from animation import clamp, lerp, ease_out
from validator import validate_project
from compiler import ProjectCompiler
from cache import SceneCache, hash_data


class TestAnimation(unittest.TestCase):

    def test_clamp(self):
        self.assertEqual(clamp(-1), 0)
        self.assertEqual(clamp(2), 1)
        self.assertEqual(clamp(0.5), 0.5)

    def test_lerp(self):
        self.assertEqual(lerp(0, 100, 0.5), 50)

    def test_easing(self):
        self.assertEqual(ease_out(0), 0)
        self.assertEqual(ease_out(1), 1)


class TestProject(unittest.TestCase):

    def setUp(self):

        self.path = (
            ROOT / "projects" /
            "creative_showcase.json"
        )

        self.project = json.loads(
            self.path.read_text(encoding="utf-8")
        )

    def test_valid_project(self):

        result = validate_project(self.project)

        self.assertTrue(result["valid"])
        self.assertEqual(result["frames"], 432)
        self.assertEqual(result["duration"], 18)

    def test_invalid_fps(self):

        self.project["project"]["fps"] = 0

        with self.assertRaises(ValueError):
            validate_project(self.project)

    def test_duplicate_scene(self):

        self.project["scenes"].append(
            copy.deepcopy(
                self.project["scenes"][0]
            )
        )

        with self.assertRaises(ValueError):
            validate_project(self.project)

    def test_unknown_template(self):

        self.project["scenes"][0]["template"] = (
            "unknown"
        )

        with self.assertRaises(ValueError):
            validate_project(self.project)

    def test_preview(self):

        studio = ProjectCompiler(self.path)

        preview = studio.preview()

        self.assertEqual(preview.size, (960, 360))


class TestCache(unittest.TestCase):

    def test_stable_hash(self):

        self.assertEqual(
            hash_data({"a": 1, "b": 2}),
            hash_data({"b": 2, "a": 1})
        )

    def test_changed_hash(self):

        self.assertNotEqual(
            hash_data({"title": "Hello"}),
            hash_data({"title": "World"})
        )

    def test_prune(self):

        with tempfile.TemporaryDirectory() as temp:

            cache = SceneCache(temp)

            for i in range(3):

                path = (
                    cache.directory /
                    f"test_{i}.mp4"
                )

                path.write_bytes(
                    b"0" * 1024 * 1024
                )

                path.with_suffix(".sha256").write_text(
                    "test"
                )

            result = cache.prune(max_mb=1)

            self.assertEqual(
                result["removed_scenes"], 2
            )

            self.assertEqual(
                cache.info()["cached_scenes"], 1
            )

    def test_incremental_rendering(self):

        with tempfile.TemporaryDirectory() as temp:

            temp = Path(temp)

            project = json.loads(
                (
                    ROOT / "projects" /
                    "creative_showcase.json"
                ).read_text(encoding="utf-8")
            )

            # Lightweight regression project
            project["project"]["width"] = 320
            project["project"]["height"] = 180
            project["project"]["fps"] = 12

            for scene in project["scenes"]:
                scene["duration"] = 1

            path = temp / "project.json"

            path.write_text(
                json.dumps(project),
                encoding="utf-8"
            )

            cache_dir = temp / "cache"
            output = temp / "output"

            studio = ProjectCompiler(path)

            first = studio.render_cached(
                output, cache_dir
            )

            self.assertEqual(first["cache_misses"], 6)
            self.assertEqual(first["cache_hits"], 0)

            second = studio.render_cached(
                output, cache_dir
            )

            self.assertEqual(second["cache_hits"], 6)
            self.assertEqual(second["cache_misses"], 0)

            project["scenes"][0]["title"] = "NEW TITLE"

            path.write_text(
                json.dumps(project),
                encoding="utf-8"
            )

            third = ProjectCompiler(path).render_cached(
                output, cache_dir
            )

            self.assertEqual(third["cache_hits"], 5)
            self.assertEqual(third["cache_misses"], 1)

            self.assertEqual(third["frames"], 72)
            self.assertEqual(third["status"], "PASS")

            # Corrupted cache recovery
            key = third["scenes"][0]["fingerprint"]

            clip = cache_dir / f"{key}.mp4"

            clip.write_bytes(b"corrupted video")

            fourth = ProjectCompiler(path).render_cached(
                output, cache_dir
            )

            self.assertEqual(fourth["cache_hits"], 5)
            self.assertEqual(fourth["cache_misses"], 1)
            self.assertEqual(fourth["status"], "PASS")


if __name__ == "__main__":
    unittest.main()
