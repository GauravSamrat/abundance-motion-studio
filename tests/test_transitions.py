
import sys
import json
import unittest
import tempfile
import copy

from pathlib import Path
from PIL import Image, ImageChops

# Make source modules available to the test runner.
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from transitions import TRANSITIONS, apply_transition
from timeline import plan_timeline
from compiler import ProjectCompiler


class TestTransitions(unittest.TestCase):

    def setUp(self):

        # Load the original project without modifying it.
        self.project = json.loads(
            (ROOT / "projects" / "creative_showcase.json")
            .read_text(encoding="utf-8")
        )

        # Use smaller frames to reduce CPU usage during tests.
        self.project["project"].update({
            "width": 320,
            "height": 180,
            "fps": 12
        })

        for scene in self.project["scenes"]:
            scene["duration"] = 1

        # Add a three-frame overlap between adjacent scenes.
        for scene in self.project["scenes"][:-1]:

            scene["transition"] = {
                "type": "dissolve",
                "duration": 0.25
            }


    def test_transition_endpoints(self):

        # Every transition must begin with A and end with B.
        a = Image.new("RGB", (320, 180), "red")
        b = Image.new("RGB", (320, 180), "blue")

        for kind in TRANSITIONS:

            with self.subTest(kind=kind):

                start = apply_transition(a, b, kind, 0)
                end = apply_transition(a, b, kind, 1)

                self.assertIsNone(
                    ImageChops.difference(start, a).getbbox()
                )

                self.assertIsNone(
                    ImageChops.difference(end, b).getbbox()
                )


    def test_timeline(self):

        # Six scenes contain 72 frames.
        # Five transitions overlap 3 frames each.
        # Final timeline: 72 - 15 = 57 frames.

        plan = plan_timeline(self.project)

        self.assertEqual(plan["frames"], 57)
        self.assertEqual(plan["overlap_frames"], 15)
        self.assertEqual(len(plan["segments"]), 11)


    def test_invalid_transition(self):

        # Reject unknown transitions before expensive rendering.
        project = copy.deepcopy(self.project)

        project["scenes"][0]["transition"]["type"] = "invalid"

        with self.assertRaises(ValueError):
            plan_timeline(project)


    def test_excessive_overlap(self):

        # Incoming and outgoing transitions must leave
        # at least one normal frame inside each scene.

        project = copy.deepcopy(self.project)

        project["scenes"][0]["transition"]["duration"] = 2

        with self.assertRaises(ValueError):
            plan_timeline(project)


    def test_dependency_aware_cache(self):

        # Temporary directories protect real project files.
        with tempfile.TemporaryDirectory() as temp:

            temp = Path(temp)

            path = temp / "project.json"
            output = temp / "output"
            cache = temp / "cache"

            path.write_text(
                json.dumps(self.project),
                encoding="utf-8"
            )

            # Cold cache: render every segment.
            studio = ProjectCompiler(path)
            first = studio.render_cached(output, cache)

            self.assertEqual(first["cache_misses"], 11)

            # Warm cache: reuse every segment.
            second = studio.render_cached(output, cache)

            self.assertEqual(second["cache_hits"], 11)
            self.assertEqual(second["cache_misses"], 0)

            # Change a middle scene.
            # Its body and both neighboring transitions
            # must be rendered again.

            self.project["scenes"][2]["after"] = "FOCUS"

            path.write_text(
                json.dumps(self.project),
                encoding="utf-8"
            )

            third = ProjectCompiler(path).render_cached(
                output, cache
            )

            self.assertEqual(third["cache_hits"], 8)
            self.assertEqual(third["cache_misses"], 3)
            self.assertEqual(third["frames"], 57)
            self.assertEqual(third["status"], "PASS")


if __name__ == "__main__":
    unittest.main()
