"""Tests for S4 live edit + file watcher (studio_ui code API, /api/watch, hot reload)."""
import json
import sys
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import studio_recipe  # noqa: E402
import studio_ui as ui  # noqa: E402

PROBE = ROOT / "scripts" / "_unittest_live_probe.py"
SAVE_PY = ROOT / "scripts" / "_unittest_live_save.py"
SAVE_JSON = ROOT / "projects" / "_unittest_live_save.json"
PROBE_PROJECT = ROOT / "projects" / "_unittest_live_probe.json"
THREAD_PROBE = ROOT / "scripts" / "_unittest_live_thread.py"
TEXT_FLOW = ROOT / "src" / "scenes" / "text_flow.py"


def cleanup(*paths):
    for path in paths:
        try:
            Path(path).unlink()
        except FileNotFoundError:
            pass


def reset_watch():
    with ui.WATCH_LOCK:
        ui.WATCH["snapshot"] = ui._watch_files()
        ui.WATCH["events"] = []
        ui.WATCH["seq"] = 0
        ui.WATCH["last_reload"] = None
        ui.WATCH["last_error"] = ""


def external_write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class CodePathPolicyTests(unittest.TestCase):
    def test_allowed_sources(self):
        for rel, kind in (
            ("projects/electronics_ep01.json", "project"),
            ("projects/ad_scene_demo.json", "project"),
            ("src/scenes/text_flow.py", "code"),
            ("src/cinematic.py", "code"),
            ("scripts/make_brand_art.py", "code"),
            ("tests/test_studio_live.py", "code"),
        ):
            target, relpath = ui._safe_code_path(rel)
            self.assertEqual(relpath, rel)
            self.assertEqual(target, (ROOT / rel).resolve())
            self.assertEqual(ui._code_kind(relpath), kind)
        target, relpath = ui._safe_code_path("scripts\\make_brand_art.py")
        self.assertEqual(relpath, "scripts/make_brand_art.py")
        self.assertTrue(target.is_file())
        ui._safe_code_path("ui/index.html")
        self.assertEqual(ui._code_kind("ui/index.html"), "ui")

    def test_rejects_unsafe_or_generated_paths(self):
        for bad in (
            "", "   ", "../outside.py", "scripts/../assets/x.py", "scripts/../../x.py",
            "C:/Windows/win.ini", "/etc/passwd", "\\\\server\\share\\x.py",
            "projects/foo_draft.json", "projects/sub/nested.json",
            "assets/youtube/ep01_shorts_cover.png", "assets/brand/logo_gold.png",
            "ui/other.html", "ui/script.js", "src/notes.txt", "projects/notes.txt",
            "scripts/data.json", "output/test.mp4", "cache/gallery_thumbs/x.png",
            "src/__pycache__/x.pyc", "ui/index.html.bak",
        ):
            with self.subTest(path=bad):
                with self.assertRaises(ValueError):
                    ui._safe_code_path(bad)

    def test_missing_allowed_file_raises_file_not_found(self):
        with self.assertRaises(FileNotFoundError):
            ui._safe_code_path("scripts/_unittest_live_missing.py")
        with self.assertRaises(FileNotFoundError):
            ui._safe_code_path("projects/_unittest_live_missing.json")

    def test_read_code_returns_text_and_metadata(self):
        data = ui.read_code("src/scenes/text_flow.py")
        self.assertTrue(data["ok"])
        self.assertEqual(data["kind"], "code")
        self.assertEqual(data["path"], "src/scenes/text_flow.py")
        raw = TEXT_FLOW.read_bytes().decode("utf-8-sig")
        self.assertEqual(data["text"], raw)
        self.assertEqual(data["line_count"], len(raw.splitlines()))
        self.assertEqual(data["mtime_ns"], str(TEXT_FLOW.stat().st_mtime_ns))
        self.assertEqual(data["size"], TEXT_FLOW.stat().st_size)

        project = ui.read_code("projects/electronics_ep01.json")
        self.assertEqual(project["kind"], "project")
        self.assertIn("electronics_ep01", project["text"])
        index = ui.read_code("ui/index.html")
        self.assertEqual(index["kind"], "ui")
        self.assertIn("How it's made", index["text"])
        self.assertFalse(index["text"].startswith("\ufeff"))


class CodeSaveTests(unittest.TestCase):
    def setUp(self):
        self.orig_job = ui.JOB["running"]
        self.orig_art = ui.ART_JOB["running"]
        cleanup(PROBE, SAVE_PY, SAVE_JSON)
        ui.JOB["running"] = False
        ui.ART_JOB["running"] = False

    def tearDown(self):
        cleanup(PROBE, SAVE_PY, SAVE_JSON)
        ui.JOB["running"] = self.orig_job
        ui.ART_JOB["running"] = self.orig_art
        studio_recipe.clear_source_cache()
        reset_watch()

    def test_python_save_validates_conflicts_and_tracks_own_write(self):
        external_write(SAVE_PY, "def alpha():\n    return 1\n")
        reset_watch()
        opened = ui.read_code("scripts/_unittest_live_save.py")
        old_mtime = opened["mtime_ns"]
        self.assertEqual(studio_recipe.anchor("scripts/_unittest_live_save.py", symbol="alpha")["line"], 1)

        new_text = "\n\ndef alpha():\n    return 2\n"
        result = ui.save_code({"path": "scripts/_unittest_live_save.py", "text": new_text,
                               "mtime_ns": old_mtime})
        self.assertTrue(result["ok"])
        self.assertEqual(result["kind"], "code")
        self.assertEqual(result["line_count"], 4)
        self.assertEqual(result["warning"], "")
        self.assertTrue(result["reload"]["ok"])
        self.assertEqual(SAVE_PY.read_text(encoding="utf-8"), new_text)
        self.assertNotEqual(result["mtime_ns"], old_mtime)

        # own save is pushed as an own-event and is NOT re-detected by the next scan
        state = ui.watch_state(0)
        own = state["events"][-1]
        self.assertEqual(own["kind"], "code")
        self.assertEqual(own["action"], "saved")
        self.assertTrue(own["own"])
        self.assertTrue(own["ok"])
        self.assertEqual(own["path"], "scripts/_unittest_live_save.py")
        self.assertEqual(ui.scan_watches(), [])
        self.assertEqual(ui.watch_state(0)["last_reload"]["ok"], True)

        # recipe anchors follow the saved line numbers without restarting anything
        studio_recipe.clear_source_cache()
        anchor = studio_recipe.anchor("scripts/_unittest_live_save.py", symbol="alpha")
        self.assertEqual(anchor["line"], 3)

        # stale mtime is a conflict
        with self.assertRaises(ui.ConflictError):
            ui.save_code({"path": "scripts/_unittest_live_save.py", "text": "X = 1\n",
                          "mtime_ns": old_mtime})
        self.assertEqual(SAVE_PY.read_text(encoding="utf-8"), new_text)

        # syntax errors never reach disk
        current = ui.read_code("scripts/_unittest_live_save.py")
        with self.assertRaises(ValueError) as ctx:
            ui.save_code({"path": "scripts/_unittest_live_save.py", "text": "def broken(:\n",
                          "mtime_ns": current["mtime_ns"]})
        self.assertIn("syntax error", str(ctx.exception).lower())
        self.assertEqual(SAVE_PY.read_text(encoding="utf-8"), new_text)
        self.assertEqual(str(SAVE_PY.stat().st_mtime_ns), current["mtime_ns"])

        # editing is refused while a render or art job is running
        ui.JOB["running"] = True
        with self.assertRaises(ui.BusyError):
            ui.save_code({"path": "scripts/_unittest_live_save.py", "text": "Y = 2\n",
                          "mtime_ns": current["mtime_ns"]})
        ui.JOB["running"] = False
        ui.ART_JOB["running"] = True
        with self.assertRaises(ui.BusyError):
            ui.save_code({"path": "scripts/_unittest_live_save.py", "text": "Y = 2\n",
                          "mtime_ns": current["mtime_ns"]})
        ui.ART_JOB["running"] = False
        self.assertEqual(SAVE_PY.read_text(encoding="utf-8"), new_text)

        # non-text payloads are rejected
        with self.assertRaises(ValueError):
            ui.save_code({"path": "scripts/_unittest_live_save.py", "text": 123,
                          "mtime_ns": current["mtime_ns"]})
        with self.assertRaises(ValueError):
            ui.save_code({"path": "scripts/_unittest_live_save.py", "text": "Z = 3\n",
                          "mtime_ns": "not-a-number"})
        with self.assertRaises(ValueError):
            ui.save_code({"path": "assets/x.png", "text": "boom"})

        # string mtime round-trips exactly (browser / JSON safe) and int mtime still works
        latest = ui.read_code("scripts/_unittest_live_save.py")
        self.assertIsInstance(latest["mtime_ns"], str)
        as_string = ui.save_code({"path": "scripts/_unittest_live_save.py", "text": "import os\n",
                                  "mtime_ns": latest["mtime_ns"]})
        self.assertTrue(as_string["ok"])
        latest = ui.read_code("scripts/_unittest_live_save.py")
        as_int = ui.save_code({"path": "scripts/_unittest_live_save.py", "text": "import sys\n",
                               "mtime_ns": int(latest["mtime_ns"])})
        self.assertTrue(as_int["ok"])
        self.assertEqual(SAVE_PY.read_text(encoding="utf-8"), "import sys\n")
        with self.assertRaises(ui.ConflictError):
            ui.save_code({"path": "scripts/_unittest_live_save.py", "text": "import re\n",
                          "mtime_ns": latest["mtime_ns"]})
        self.assertEqual(SAVE_PY.read_text(encoding="utf-8"), "import sys\n")

    def test_json_project_save_validates_shape(self):
        external_write(SAVE_JSON, "{}\n")
        reset_watch()
        opened = ui.read_code("projects/_unittest_live_save.json")
        self.assertEqual(opened["kind"], "project")

        with self.assertRaises(ValueError) as ctx:
            ui.save_code({"path": "projects/_unittest_live_save.json", "text": "{not json",
                          "mtime_ns": opened["mtime_ns"]})
        self.assertIn("JSON error", str(ctx.exception))
        with self.assertRaises(ValueError):
            ui.save_code({"path": "projects/_unittest_live_save.json", "text": "[]",
                          "mtime_ns": opened["mtime_ns"]})
        with self.assertRaises(ValueError):
            ui.save_code({"path": "projects/_unittest_live_save.json",
                          "text": '{"scenes": "nope"}', "mtime_ns": opened["mtime_ns"]})
        self.assertEqual(SAVE_JSON.read_text(encoding="utf-8"), "{}\n")

        payload = json.dumps({"project": {"name": "probe"}, "scenes": []}, indent=2) + "\n"
        result = ui.save_code({"path": "projects/_unittest_live_save.json", "text": payload,
                               "mtime_ns": opened["mtime_ns"]})
        self.assertTrue(result["ok"])
        self.assertEqual(result["kind"], "project")
        self.assertEqual(SAVE_JSON.read_text(encoding="utf-8"), payload)
        self.assertEqual(ui.scan_watches(), [])
        own = ui.watch_state(0)["events"][-1]
        self.assertEqual(own["kind"], "project")
        self.assertEqual(own["action"], "saved")
        self.assertTrue(own["own"])

    def test_save_preserves_crlf_and_bom(self):
        external_write(SAVE_PY, "")
        SAVE_PY.write_bytes(b"\xef\xbb\xbfdef one():\r\n    return 1\r\n")
        reset_watch()
        opened = ui.read_code("scripts/_unittest_live_save.py")
        self.assertEqual(opened["text"], "def one():\r\n    return 1\r\n")
        self.assertEqual(opened["line_count"], 2)
        result = ui.save_code({"path": "scripts/_unittest_live_save.py",
                               "text": "def one():\n    return 2\n",
                               "mtime_ns": opened["mtime_ns"]})
        self.assertTrue(result["ok"])
        self.assertEqual(SAVE_PY.read_bytes(), b"\xef\xbb\xbfdef one():\r\n    return 2\r\n")
        again = ui.read_code("scripts/_unittest_live_save.py")
        self.assertEqual(again["text"], "def one():\r\n    return 2\r\n")
        self.assertEqual(again["mtime_ns"], result["mtime_ns"])
        # BOM sent back inside the text is not duplicated
        result = ui.save_code({"path": "scripts/_unittest_live_save.py",
                               "text": "\ufeffdef one():\n    return 3\n",
                               "mtime_ns": again["mtime_ns"]})
        self.assertTrue(result["ok"])
        self.assertEqual(SAVE_PY.read_bytes(), b"\xef\xbb\xbfdef one():\r\n    return 3\r\n")
        self.assertEqual(SAVE_PY.read_bytes().count(b"\xef\xbb\xbf"), 1)
        self.assertFalse(ui.scan_watches())

    def test_open_code_in_editor_rejects_bad_paths_before_launch(self):
        with self.assertRaises(ValueError):
            ui.open_code_in_editor("assets/brand/logo_gold.png", 1)
        with self.assertRaises(ValueError):
            ui.open_code_in_editor("../escape.py", 1)
        with self.assertRaises(FileNotFoundError):
            ui.open_code_in_editor("scripts/_unittest_live_missing.py", 1)


class HttpApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ui.configure_project(ui.ROOT / "projects" / "electronics_ep01.json")
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), ui.Handler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def request(self, path, payload=None, raw=False):
        data = None
        headers = {}
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(self.base + path, data=data, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as response:
                body = response.read()
                return response.status, (body if raw else json.loads(body.decode("utf-8")))
        except urllib.error.HTTPError as exc:
            body = exc.read()
            return exc.code, json.loads(body.decode("utf-8") or "{}")

    def setUp(self):
        self.orig_job = ui.JOB["running"]
        self.orig_art = ui.ART_JOB["running"]
        ui.JOB["running"] = False
        ui.ART_JOB["running"] = False
        cleanup(PROBE, SAVE_PY, THREAD_PROBE)
        reset_watch()

    def tearDown(self):
        cleanup(PROBE, SAVE_PY, THREAD_PROBE)
        ui.JOB["running"] = self.orig_job
        ui.ART_JOB["running"] = self.orig_art
        reset_watch()

    def test_recipe_get_and_post(self):
        status, data = self.request("/api/recipe?scene=0&t=2")
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"])
        self.assertEqual(data["kind"], "scene")
        self.assertEqual(data["scene"], 0)
        self.assertEqual(data["t"], 2.0)
        self.assertEqual(data["preview"], {"width": 540, "height": 960})
        self.assertTrue(data["steps"])
        self.assertTrue(all(step["found"] for step in data["steps"]))
        self.assertTrue(data["pipeline_text"])
        self.assertTrue(data["stamp"])

        status, data = self.request("/api/recipe?kind=cover")
        self.assertEqual(status, 200)
        self.assertEqual(data["kind"], "cover")
        self.assertIn("2160×3840", data["title"])
        self.assertTrue(all(step["found"] for step in data["steps"]))

        status, data = self.request("/api/recipe?kind=plate&name=salon_hair_ritual")
        self.assertEqual(status, 200)
        self.assertEqual(data["entry"]["symbol"], "hair_ritual")

        status, err = self.request("/api/recipe?kind=bogus")
        self.assertEqual(status, 400)
        self.assertFalse(err["ok"])
        status, err = self.request("/api/recipe?scene=99&t=1")
        self.assertEqual(status, 400)
        self.assertFalse(err["ok"])

        status, data = self.request("/api/recipe", {"scene": 5, "t": 2.0})
        self.assertEqual(status, 200)
        self.assertEqual(data["template"], "atom_visual")
        self.assertTrue(data["vertical"])
        demo = json.loads((ROOT / "projects" / "ad_scene_demo.json").read_text(encoding="utf-8"))
        status, data = self.request("/api/recipe", {"project": demo, "scene": 0, "t": 1.0})
        self.assertEqual(status, 200)
        self.assertEqual(data["template"], "ad_scene")
        self.assertTrue(all(step["found"] for step in data["steps"]))

    def test_code_get_post_and_error_codes(self):
        query = urllib.parse.urlencode({"path": "src/scenes/text_flow.py", "line": 959})
        status, data = self.request("/api/code?" + query)
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"])
        self.assertEqual(data["kind"], "code")
        self.assertEqual(data["line"], 959)
        lines = data["text"].splitlines()
        self.assertIn("def render(", lines[958])

        status, data = self.request("/api/code?" + urllib.parse.urlencode({"path": "ui/index.html"}))
        self.assertEqual(status, 200)
        self.assertEqual(data["kind"], "ui")

        status, err = self.request("/api/code?" + urllib.parse.urlencode(
            {"path": "../projects/electronics_ep01.json"}))
        self.assertEqual(status, 400)
        self.assertFalse(err["ok"])
        status, err = self.request("/api/code?" + urllib.parse.urlencode(
            {"path": "assets/youtube/ep01_shorts_cover.png"}))
        self.assertEqual(status, 400)
        status, err = self.request("/api/code?" + urllib.parse.urlencode(
            {"path": "scripts/_unittest_live_missing.py"}))
        self.assertEqual(status, 404)
        self.assertFalse(err["ok"])

        external_write(SAVE_PY, "def one():\n    return 1\n")
        reset_watch()
        status, saved = self.request("/api/code", {"path": "scripts/_unittest_live_save.py",
                                                   "text": "def one():\n    return 2\n",
                                                   "mtime_ns": SAVE_PY.stat().st_mtime_ns})
        self.assertEqual(status, 200)
        self.assertTrue(saved["ok"])
        self.assertTrue(saved["reload"]["ok"])

        # the mtime from GET /api/code round-trips through JSON as an exact string
        status, opened = self.request("/api/code?path=scripts/_unittest_live_save.py")
        self.assertEqual(status, 200)
        self.assertIsInstance(opened["mtime_ns"], str)
        self.assertEqual(opened["mtime_ns"], saved["mtime_ns"])
        status, resaved = self.request("/api/code", {
            "path": "scripts/_unittest_live_save.py",
            "text": "def one():\n    return 3\n", "mtime_ns": opened["mtime_ns"]})
        self.assertEqual(status, 200)
        self.assertTrue(resaved["ok"])
        self.assertNotEqual(resaved["mtime_ns"], opened["mtime_ns"])

        # stale mtime → 409, bad syntax → 400, busy → 409
        status, err = self.request("/api/code", {"path": "scripts/_unittest_live_save.py",
                                                 "text": "X = 1\n", "mtime_ns": 123})
        self.assertEqual(status, 409)
        self.assertFalse(err["ok"])
        status, err = self.request("/api/code", {"path": "scripts/_unittest_live_save.py",
                                                 "text": "def (:\n",
                                                 "mtime_ns": SAVE_PY.stat().st_mtime_ns})
        self.assertEqual(status, 400)
        self.assertIn("syntax error", err["error"].lower())
        ui.JOB["running"] = True
        status, err = self.request("/api/code", {"path": "scripts/_unittest_live_save.py",
                                                 "text": "X = 1\n",
                                                 "mtime_ns": SAVE_PY.stat().st_mtime_ns})
        self.assertEqual(status, 409)
        ui.JOB["running"] = False
        status, err = self.request("/api/code", {"path": "projects/electronics_ep01.json",
                                                 "text": "{}", "mtime_ns": 1})
        self.assertEqual(status, 409)
        status, err = self.request("/api/code", {"path": "assets/x.png", "text": "x"})
        self.assertEqual(status, 400)

        status, err = self.request("/api/open_code", {"path": "../escape.py", "line": 1})
        self.assertEqual(status, 400)
        self.assertFalse(err["ok"])
        status, err = self.request("/api/open_code", {"path": "ui/other.html", "line": 1})
        self.assertEqual(status, 400)

    def test_watch_get_scan_and_reset(self):
        status, state = self.request("/api/watch?since=0")
        self.assertEqual(status, 200)
        self.assertTrue(state["ok"])
        for key in ("running", "seq", "events", "files", "interval", "last_scan", "last_reload"):
            self.assertIn(key, state)
        self.assertGreater(state["files"], 0)

        external_write(PROBE, "VALUE = 1\n")
        status, scanned = self.request("/api/watch", {"action": "scan"})
        self.assertEqual(status, 200)
        paths = {(ev["kind"], ev["path"], ev["action"]) for ev in scanned["scan"]}
        self.assertIn(("script", "scripts/_unittest_live_probe.py", "added"), paths)
        since = 0
        status, state = self.request(f"/api/watch?since={since}")
        self.assertIn("scripts/_unittest_live_probe.py",
                      [ev["path"] for ev in state["events"]])
        seq = state["seq"]
        status, later = self.request(f"/api/watch?since={seq}")
        self.assertEqual(later["events"], [])

        status, reset = self.request("/api/watch", {"action": "reset"})
        self.assertEqual(status, 200)
        status, again = self.request("/api/watch", {"action": "scan"})
        self.assertEqual(again["scan"], [])
        status, err = self.request("/api/watch", {"action": "explode"})
        self.assertEqual(status, 400)


class UiMarkerTests(unittest.TestCase):
    def test_index_has_recipe_drawer_and_watch_wiring(self):
        text = (ROOT / "ui" / "index.html").read_text(encoding="utf-8-sig")
        for marker in (
            'id="tabRecipe"', 'id="recipePanel"', 'id="recipe"', 'id="drawer"',
            'id="drawerBody"', 'id="drawerFoot"', 'id="codeArea"', 'id="watchPill"',
            'id="watchText"', 'id="reloadUi"', 'id="artRecipeBtn"',
            "How it's made", "function switchInspector(", "function loadRecipe(",
            "function queueRecipe(", "function renderRecipe(", "function renderDrawer(",
            "function openCodeDrawer(", "function saveDrawerCode(", "function openArtifactRecipe(",
            "function artifactRecipeForItem(", "function initWatch(", "function pollWatch(",
            "function handleWatchEvent(", "function reloadProjectFromDisk(",
            "function openInEditor(", "function toast(",
            "/api/recipe", "/api/code", "/api/watch", "/api/open_code",
            "artifactRecipeForItem(item)", "initWatch();", "queueRecipe(true);",
            "switchInspector(\"recipe\")",
        ):
            self.assertIn(marker, text, marker)
        self.assertNotIn("\ufffd", text)


class WatcherHotReloadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ui.configure_project(ui.ROOT / "projects" / "electronics_ep01.json")

    def setUp(self):
        self.orig_job = ui.JOB["running"]
        self.orig_art = ui.ART_JOB["running"]
        ui.JOB["running"] = False
        ui.ART_JOB["running"] = False
        cleanup(PROBE, PROBE_PROJECT, SAVE_PY)
        reset_watch()

    def tearDown(self):
        cleanup(PROBE, PROBE_PROJECT, SAVE_PY)
        ui.JOB["running"] = self.orig_job
        ui.ART_JOB["running"] = self.orig_art
        studio_recipe.clear_source_cache()
        reset_watch()

    def test_own_writes_are_suppressed_and_external_changes_emit_events(self):
        # _write_tracked is what /api/save, /api/code and /api/render use
        ui._write_tracked(PROBE, "VALUE = 1\n")
        self.assertEqual(ui.scan_watches(), [])

        time.sleep(0.02)
        external_write(PROBE, "VALUE = 22\n")
        events = ui.scan_watches()
        self.assertEqual(len(events), 1)
        ev = events[0]
        self.assertEqual(ev["kind"], "script")
        self.assertEqual(ev["path"], "scripts/_unittest_live_probe.py")
        self.assertEqual(ev["action"], "changed")
        self.assertFalse(ev["own"])
        self.assertEqual(ev["seq"], 1)
        self.assertEqual(ui.scan_watches(), [])

        # project JSON: own write silent, external edit → project event
        ui._write_tracked(PROBE_PROJECT, '{}\n')
        self.assertEqual(ui.scan_watches(), [])
        time.sleep(0.02)
        external_write(PROBE_PROJECT, '{"scenes": []}\n')
        events = ui.scan_watches()
        self.assertEqual([(e["kind"], e["action"]) for e in events], [("project", "changed")])
        self.assertEqual(events[0]["path"], "projects/_unittest_live_probe.json")

        # deleting a watched file emits a removed event
        PROBE.unlink()
        events = ui.scan_watches()
        self.assertEqual([(e["kind"], e["path"], e["action"]) for e in events],
                         [("script", "scripts/_unittest_live_probe.py", "removed")])

        state = ui.watch_state(0)
        self.assertEqual([e["seq"] for e in state["events"]], [1, 2, 3])
        self.assertEqual(len(ui.watch_state(2)["events"]), 1)

    def test_real_text_flow_change_hot_reloads_then_rolls_back_on_error(self):
        original = TEXT_FLOW.read_bytes()
        marker = "\n_UNITTEST_HOT_MARKER = 4242\n"
        try:
            # 1) external valid edit → modules reload, marker visible, frame renders
            TEXT_FLOW.write_bytes(original + marker.encode("utf-8"))
            events = ui.scan_watches()
            self.assertEqual(len(events), 1)
            ev = events[0]
            self.assertEqual(ev["kind"], "code")
            self.assertTrue(ev["ok"], ev.get("error"))
            self.assertEqual(ev["path"], "src/scenes/text_flow.py")
            self.assertFalse(ev["own"])
            self.assertIn("scenes.text_flow", ev["reload"]["reloaded"])
            self.assertIn("scenes.atom", ev["reload"]["reloaded"])
            self.assertTrue(ev["reload"]["ok"])
            self.assertEqual(ui.watch_state(0)["last_reload"]["ok"], True)
            module = sys.modules["scenes.text_flow"]
            self.assertEqual(getattr(module, "_UNITTEST_HOT_MARKER", None), 4242)
            self.assertEqual(ui.RENDERERS["text_flow"].__module__, "scenes.text_flow")
            self.assertIs(ui.RENDERERS["text_flow"], module.render)
            self.assertIs(ui.RENDERERS["atom_visual"], sys.modules["scenes.atom"].render)
            self.assertIs(ui.RENDERERS["ad_scene"], sys.modules["scenes.ad_scene"].render)
            frame = ui.render_frame(ui.load_project(), 0, 1.0)
            self.assertEqual(frame.size, (540, 960))
            self.assertIn(frame.mode, ("RGB", "RGBA"))
            self.assertEqual(ui.scan_watches(), [])

            # 2) external broken edit → reload fails, old renderer keeps working
            TEXT_FLOW.write_bytes(original + b"\nraise RuntimeError('unittest reload boom')\n")
            events = ui.scan_watches()
            self.assertEqual(len(events), 1)
            bad = events[0]
            self.assertEqual(bad["kind"], "code")
            self.assertFalse(bad["ok"])
            self.assertFalse(bad["reload"]["ok"])
            self.assertIn("unittest reload boom", bad["error"])
            self.assertEqual(bad["failed"], "scenes.text_flow")
            last = ui.watch_state(0)["last_reload"]
            self.assertFalse(last["ok"])
            self.assertIn("unittest reload boom", last["error"])
            self.assertEqual(last["path"], "src/scenes/text_flow.py")
            frame = ui.render_frame(ui.load_project(), 0, 1.0)
            self.assertEqual(frame.size, (540, 960))
        finally:
            TEXT_FLOW.write_bytes(original)

        # 3) restoring the original file hot reloads cleanly again
        events = ui.scan_watches()
        self.assertEqual(len(events), 1)
        restored = events[0]
        self.assertEqual(restored["kind"], "code")
        self.assertTrue(restored["ok"], restored.get("error"))
        module = sys.modules["scenes.text_flow"]
        self.assertNotIn("_UNITTEST_HOT_MARKER", TEXT_FLOW.read_text(encoding="utf-8"))
        self.assertTrue(restored["reload"]["ok"])
        self.assertIn("scenes.text_flow", restored["reload"]["reloaded"])
        self.assertEqual(ui.RENDERERS["text_flow"], module.render)
        frame = ui.render_frame(ui.load_project(), 0, 1.0)
        self.assertEqual(frame.size, (540, 960))
        self.assertEqual(ui.scan_watches(), [])

    def test_non_render_script_change_is_not_a_code_event(self):
        ui._write_tracked(PROBE, "A = 1\n")
        self.assertEqual(ui.scan_watches(), [])
        time.sleep(0.02)
        external_write(PROBE, "A = 2\n")
        events = ui.scan_watches()
        self.assertEqual([(e["kind"], e["action"], e["ok"]) for e in events],
                         [("script", "changed", True)])
        self.assertEqual(ui.watch_state(0)["last_reload"], None)
        self.assertIs(ui.RENDERERS["text_flow"], sys.modules["scenes.text_flow"].render)

    def test_module_reload_keeps_recipe_builder_alive(self):
        before = ui.scene_recipe(ui.load_project(), 0, 1.0)
        marker = "\n# unittest recipe reload\n"
        original = TEXT_FLOW.read_bytes()
        try:
            TEXT_FLOW.write_bytes(original + marker.encode("utf-8"))
            events = ui.scan_watches()
            self.assertTrue(events[0]["ok"], events[0].get("error"))
            after = ui.scene_recipe(ui.load_project(), 0, 1.0)
            self.assertTrue(after["ok"])
            self.assertEqual(after["pipeline_text"], before["pipeline_text"])
            self.assertTrue(all(step["found"] for step in after["steps"]))
        finally:
            TEXT_FLOW.write_bytes(original)
            ui.scan_watches()
            reset_watch()


class ZWatcherThreadTests(unittest.TestCase):
    def test_background_thread_scans_and_pushes_events(self):
        cleanup(THREAD_PROBE)
        reset_watch()
        thread = ui.start_watcher(0.05)
        self.assertTrue(thread.is_alive())
        self.assertTrue(ui.WATCH["started"])
        self.assertIs(ui.start_watcher(0.05), thread)  # idempotent

        try:
            since = ui.watch_state(0)["seq"]
            external_write(THREAD_PROBE, "X = 1\n")
            seen = []
            deadline = time.time() + 6
            while time.time() < deadline and not seen:
                state = ui.watch_state(since)
                seen = [ev for ev in state["events"]
                        if ev.get("path") == "scripts/_unittest_live_thread.py"]
                time.sleep(0.05)
            self.assertTrue(seen, "watcher thread did not report the new file")
            self.assertTrue(state["running"])
            self.assertEqual(seen[0]["kind"], "script")
            self.assertEqual(seen[0]["action"], "added")
            self.assertTrue(seen[0]["own"] is False)
            self.assertGreaterEqual(state["last_scan"], 0)

            THREAD_PROBE.unlink()
            removed = []
            deadline = time.time() + 6
            while time.time() < deadline and not removed:
                state = ui.watch_state(0)
                removed = [ev for ev in state["events"]
                           if ev.get("path") == "scripts/_unittest_live_thread.py"
                           and ev.get("action") == "removed"]
                time.sleep(0.05)
            self.assertTrue(removed, "watcher thread did not report the removed file")
        finally:
            cleanup(THREAD_PROBE)
            ui.WATCH_INTERVAL = 0.5
            deadline = time.time() + 3
            while time.time() < deadline and "scripts/_unittest_live_thread.py" in (
                    ui.WATCH.get("snapshot") or {}):
                time.sleep(0.05)
            reset_watch()


if __name__ == "__main__":
    unittest.main()
