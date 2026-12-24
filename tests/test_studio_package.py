"""Tests for S5 packaging helpers: workspace bootstrap, launcher and worker IO."""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import package_studio  # noqa: E402
import studio_launcher  # noqa: E402
import studio_ui  # noqa: E402
import studio_workspace  # noqa: E402


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class WorkspaceTests(unittest.TestCase):
    def make_bundle(self, root: Path) -> Path:
        bundle = root / "bundle"
        write(bundle / "src" / "engine.py", "# engine v1\n")
        write(bundle / "scripts" / "studio_ui.py", "# ui v1\n")
        write(bundle / "scripts" / "__pycache__" / "x.cpython-311.pyc", "bytecode")
        write(bundle / "ui" / "index.html", "<!doctype html>")
        write(bundle / "scripts" / "notes.txt", "not ignored\n")
        return bundle

    def test_stage_seed_copies_workdirs_and_ignores_pycache(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            bundle = self.make_bundle(base)
            target = base / "seed"
            write(target / "stale.txt", "old")
            count = studio_workspace.stage_workspace(bundle, target)
            self.assertEqual(count, 4)
            self.assertFalse((target / "stale.txt").exists())
            self.assertTrue((target / "src" / "engine.py").is_file())
            self.assertTrue((target / "scripts" / "studio_ui.py").is_file())
            self.assertTrue((target / "ui" / "index.html").is_file())
            self.assertFalse((target / "scripts" / "__pycache__").exists())

    def test_seed_workspace_copies_once_and_refreshes_on_bundle_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            bundle = self.make_bundle(base)
            workspace = base / "ws"
            studio_workspace.seed_workspace(bundle, workspace)
            marker = workspace / ".ams_seed"
            self.assertTrue(marker.is_file())
            self.assertTrue((workspace / "cache").is_dir())
            self.assertTrue((workspace / "output").is_dir())
            self.assertEqual((workspace / "src" / "engine.py").read_text(encoding="utf-8"), "# engine v1\n")
            # A workspace edit survives a second launch with the same seed.
            write(workspace / "src" / "engine.py", "# user edit\n")
            studio_workspace.seed_workspace(bundle, workspace)
            self.assertEqual((workspace / "src" / "engine.py").read_text(encoding="utf-8"), "# user edit\n")
            # Bundle update changes the signature and refreshes seed files.
            write(bundle / "src" / "engine.py", "# engine v2 with new size\n")
            studio_workspace.seed_workspace(bundle, workspace)
            self.assertEqual((workspace / "src" / "engine.py").read_text(encoding="utf-8"), "# engine v2 with new size\n")
            # force=True refreshes even when the signature is unchanged.
            write(workspace / "src" / "engine.py", "# manual\n")
            studio_workspace.seed_workspace(bundle, workspace, force=True)
            self.assertEqual((workspace / "src" / "engine.py").read_text(encoding="utf-8"), "# engine v2 with new size\n")

    def test_default_workspace_honours_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "custom"
            with mock.patch.dict(os.environ, {"AMS_STUDIO_WORKSPACE": str(target)}):
                self.assertEqual(studio_workspace.default_workspace(), target.resolve())

    def test_prepare_workspace_dev_uses_repo_or_override(self):
        env = {k: v for k, v in os.environ.items() if k != "AMS_STUDIO_WORKSPACE"}
        with mock.patch.dict(os.environ, env, clear=True):
            # getattr(sys, "frozen", False) is False under the test runner.
            self.assertEqual(studio_workspace.prepare_workspace(), ROOT)
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "ws"
            with mock.patch.dict(os.environ, {"AMS_STUDIO_WORKSPACE": str(target)}):
                self.assertEqual(studio_workspace.prepare_workspace(), target.resolve())
                self.assertTrue(target.is_dir())

    def test_resolve_root_uses_env_then_script_parent(self):
        env = {k: v for k, v in os.environ.items() if k != "AMS_STUDIO_WORKSPACE"}
        with mock.patch.dict(os.environ, env, clear=True):
            script = ROOT / "scripts" / "studio_ui.py"
            self.assertEqual(studio_workspace.resolve_root(script), ROOT)
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "elsewhere"
            with mock.patch.dict(os.environ, {"AMS_STUDIO_WORKSPACE": str(target)}):
                self.assertEqual(studio_workspace.resolve_root(ROOT / "scripts" / "studio_ui.py"), target.resolve())


class LauncherTests(unittest.TestCase):
    def test_strip_flags(self):
        self.assertEqual(studio_launcher._strip_flags([]), (None, []))
        self.assertEqual(
            studio_launcher._strip_flags(["projects/a.json", "--smoke", "--smoke-report", "r.json"]),
            ("r.json", ["projects/a.json"]),
        )
        report, rest = studio_launcher._strip_flags(["--smoke-report=x.json", "--native"])
        self.assertEqual((report, rest), ("x.json", ["--native"]))
        report, rest = studio_launcher._strip_flags(["--smoke"])
        self.assertEqual((report, rest), ("", []))
        with self.assertRaises(SystemExit):
            studio_launcher._strip_flags(["--smoke-report"])

    def test_worker_command_frozen_and_source(self):
        with mock.patch.object(studio_ui, "ROOT", ROOT):
            with mock.patch.object(sys, "frozen", True, create=True):
                cmd = studio_ui._worker_command("src/engine.py", ["render", "x.json"], Path("C:/tmp/w.log"))
                self.assertEqual(cmd[:3], [sys.executable, "--ams-worker", "src/engine.py"])
                self.assertEqual(cmd[3:5], ["--ams-log", str(Path("C:/tmp/w.log"))])
                self.assertEqual(cmd[5:], ["render", "x.json"])
                plain = studio_ui._worker_command("scripts/make_brand_art.py", ["--only", "mark"])
                self.assertEqual(plain, [sys.executable, "--ams-worker", "scripts/make_brand_art.py", "--only", "mark"])
            with mock.patch.object(sys, "frozen", False, create=True):
                cmd = studio_ui._worker_command("src/engine.py", ["templates"])
                self.assertEqual(cmd, [sys.executable, str(ROOT / "src" / "engine.py"), "templates"])

    def test_iter_worker_lines_streams_growing_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "worker.log"
            script = (
                "import sys, time\n"
                "log = sys.argv[1]\n"
                "with open(log, 'a', encoding='utf-8', buffering=1) as f:\n"
                "    f.write('first line\\n'); f.flush(); time.sleep(0.25)\n"
                "    f.write('second line\\n'); f.flush()\n"
            )
            proc = subprocess.Popen([sys.executable, "-c", script, str(log)])
            lines = list(studio_ui._iter_worker_lines(proc, log))
            self.assertEqual(proc.wait(timeout=10), 0)
            self.assertEqual(lines, ["first line", "second line"])

    def test_launch_worker_runs_engine_in_source_mode(self):
        with mock.patch.object(studio_ui, "ROOT", ROOT):
            proc, log_path = studio_ui._launch_worker("src/engine.py", ["templates"], "unittest")
            try:
                self.assertIsNone(log_path)
                out = list(studio_ui._iter_worker_lines(proc, log_path))
                code = proc.wait(timeout=60)
                if proc.stdout is not None:
                    proc.stdout.close()
            finally:
                studio_ui._cleanup_worker_log(log_path)
            self.assertEqual(code, 0)
            self.assertIn("text_flow", out)
            self.assertIn("ad_scene", out)

    def test_worker_cli_reports_unknown_script(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {k: v for k, v in os.environ.items() if k != "AMS_STUDIO_WORKSPACE"}
            env["AMS_STUDIO_WORKSPACE"] = tmp
            with self.assertRaises(SystemExit) as caught:
                studio_launcher.main(["--ams-worker", "scripts/does_not_exist.py"])
            self.assertIn("not found", str(caught.exception))


class PackageScriptTests(unittest.TestCase):
    def test_hidden_imports_cover_engine_and_workers(self):
        names = package_studio.hidden_imports()
        for expected in ("engine", "compiler", "audio_timeline", "cinematic", "scenes", "scenes.text_flow"):
            self.assertIn(expected, names)
        self.assertNotIn("__init__", names)

    def test_engine_version(self):
        self.assertRegex(package_studio.engine_version(), r"^\d+\.\d+\.\d+$")

    def test_packaging_script_is_stdlib_only(self):
        text = (ROOT / "scripts" / "package_studio.py").read_text(encoding="utf-8")
        for banned in ("import requests", "import numpy", "import PIL", "import torch"):
            self.assertNotIn(banned, text)


if __name__ == "__main__":
    unittest.main()
