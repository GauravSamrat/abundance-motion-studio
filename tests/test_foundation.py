import json
import math
import os
import sys
import unittest
from dataclasses import asdict
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import render_project
from blender_preview import configure_preview
from valley import Valley, VALLEY


class FoundationTests(unittest.TestCase):
    def test_layout_roundtrip(self):
        layout = Valley(**json.loads(json.dumps(asdict(VALLEY))))
        for y in (layout.walk_start, 0, layout.walk_end):
            for side in (-1, 1):
                self.assertAlmostEqual(layout.road_x(y, side),
                                       2.5 * math.sin(y * 0.14) + side * 4.5)
        with self.assertRaises(ValueError):
            layout.road_x(0, 0)

    def test_preview_capabilities(self):
        for enabled in (True, False):
            cycles = SimpleNamespace(with_openimagedenoise=enabled)
            scene = SimpleNamespace(cycles=SimpleNamespace(), render=SimpleNamespace())
            with patch.dict(sys.modules, {"_cycles": cycles}):
                configure_preview(scene)
            self.assertEqual(scene.cycles.use_denoising, enabled)
            self.assertIn(scene.render.threads, (1, 2))

    def test_explicit_cli(self):
        with patch.dict(os.environ, AMS_HYPERFRAMES_BIN=sys.executable):
            self.assertEqual(render_project.hyperframes_command(), [sys.executable])

    @patch("render_project.subprocess.run")
    def test_fresh_preflight(self, run):
        config = dict(renderer="hyperframes", visual="source.mp4",
                      output="source.mp4", soundtrack="missing.wav")
        with self.assertRaises(ValueError):
            render_project.render(config, fresh=True)
        config["output"] = "destination.mp4"
        with self.assertRaises(FileNotFoundError):
            render_project.render(config, fresh=True)
        run.assert_not_called()

    def test_fox_follows_road(self):
        for y in (VALLEY.walk_start, VALLEY.walk_end):
            yaw = VALLEY.fox_heading(y)
            self.assertGreater(-math.cos(yaw), 0)
            slope = (VALLEY.road_x(y + .001) - VALLEY.road_x(y - .001)) / .002
            self.assertAlmostEqual(-math.tan(yaw), slope)

    @patch("render_project.subprocess.run")
    def test_fresh_python_bypasses_caches(self, run):
        render_project.render(dict(renderer="python", project="projects/audio_showcase.json"),
                              fresh=True)
        self.assertIn("--no-cache", run.call_args.args[0])

    @patch("render_project.subprocess.run")
    def test_no_implicit_reuse(self, run):
        config = dict(renderer="hyperframes", visual="README.md",
                      output="test.mp4", soundtrack="README.md")
        with self.assertRaisesRegex(ValueError, "freshness"):
            render_project.render(config)
        run.assert_not_called()

    def test_gsap_staged_offline(self):
        from tempfile import TemporaryDirectory
        source = ROOT / "renderers/hyperframes/templates/bodhloom"
        with TemporaryDirectory() as folder:
            temp = Path(folder)
            js = temp / "dist/vendor/npm/gsap@3.14.2/dist/gsap.min.js"
            js.parent.mkdir(parents=True)
            js.write_text("fixture")
            stage = render_project.stage_composition(source, temp, [str(temp / "bin/hf")])
            self.assertNotIn("cdn.jsdelivr.net", (stage / "index.html").read_text())
            self.assertEqual((stage / "vendor/gsap@3.14.2/dist/gsap.min.js").read_text(),
                             "fixture")
