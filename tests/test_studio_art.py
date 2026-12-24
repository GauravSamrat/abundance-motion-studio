"""Tests for the Brand & Cover Studio API (studio_ui S2 / C1)."""
import json
import sys
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import make_brand_art as brand_art  # noqa: E402
import studio_ui  # noqa: E402


class ArtSpecTests(unittest.TestCase):
    def test_defaults_exposed_to_studio(self):
        defaults = studio_ui.art_defaults()
        self.assertEqual(defaults["cover"]["badge"], "EP 1")
        self.assertEqual(defaults["cover"]["stem"], "ep01_shorts_cover")
        self.assertFalse(defaults["cover"]["overwrite"])
        self.assertEqual(defaults["banner"]["word"], brand_art.BANNER_DEFAULTS["word"])
        self.assertTrue(defaults["banner"]["overwrite"])
        self.assertEqual(defaults["limits"]["line2"], 20)
        for kind in studio_ui.ART_KINDS:
            self.assertIn(kind, defaults["sizes"])

    def test_cover_spec_validation(self):
        kind, spec = studio_ui.normalize_art_request("cover", {
            "badge": "EP 2", "line1": "टेस्ट लाइन", "line2": "", "stem": "ep02_shorts_cover",
            "accent": "#FF7A59", "highlight": "#22D3EE", "overwrite": True,
        })
        self.assertEqual(kind, "cover")
        self.assertEqual(spec["accent"], "#FF7A59")
        self.assertEqual(spec["stem"], "ep02_shorts_cover")
        self.assertTrue(spec["overwrite"])
        self.assertEqual(spec["line2"], "")
        for bad in ({"stem": "../escape"}, {"stem": "a/b"}, {"stem": ""},
                    {"line1": "x" * 21}, {"badge": "y" * 13},
                    {"accent": "red"}, {"highlight": "#12"}, {"overwrite": False, "line2": "z" * 21}):
            with self.assertRaises(ValueError):
                studio_ui.normalize_art_request("cover", bad)

    def test_banner_and_brand_spec_validation(self):
        kind, spec = studio_ui.normalize_art_request("banner", {
            "word": "ABUNDANCE MAKEOVER STUDIO", "tagline": "Naya din, naya nikhar", "stem": "makeover_banner",
        })
        self.assertEqual(kind, "banner")
        self.assertEqual(spec["stem"], "makeover_banner")
        self.assertTrue(spec["overwrite"])  # banner default overwrites canonical file
        _, brand = studio_ui.normalize_art_request("brand", {"word": "AMS", "tagline": ""})
        self.assertEqual(brand["word"], "AMS")
        for bad in ({"word": ""}, {"word": "x" * 37}, {"tagline": "t" * 65}, {"stem": "bad name"}):
            with self.assertRaises(ValueError):
                studio_ui.normalize_art_request("banner", bad)
        with self.assertRaises(ValueError):
            studio_ui.normalize_art_request("poster", {})
        with self.assertRaises(ValueError):
            studio_ui.normalize_art_request("cover", None) if False else studio_ui.normalize_art_request("banner", [])

    def test_precheck_protects_existing_cover_and_allows_overwrite(self):
        existing = ROOT / "assets" / "youtube" / "ep01_shorts_cover.png"
        if not existing.is_file():
            self.skipTest("default cover not generated yet")
        with self.assertRaises(FileExistsError) as ctx:
            studio_ui.art_precheck("cover", brand_art.normalize_cover_spec({}))
        self.assertIn("already exists", str(ctx.exception))
        studio_ui.art_precheck("cover", brand_art.normalize_cover_spec({"overwrite": True}))
        studio_ui.art_precheck("cover", brand_art.normalize_cover_spec({"stem": "unittest_new_cover"}))
        studio_ui.art_precheck("banner", brand_art.normalize_banner_spec({}))
        with self.assertRaises(FileExistsError):
            studio_ui.art_precheck("banner", brand_art.normalize_banner_spec(
                {"stem": "wordmark_banner", "overwrite": False}))

    def test_output_rels(self):
        cover = studio_ui.art_output_rels("cover", {"stem": "ep09_shorts_cover"})
        self.assertEqual(cover, ["assets/youtube/ep09_shorts_cover.png", "assets/youtube/ep09_shorts_cover.jpg"])
        banner = studio_ui.art_output_rels("banner", {"stem": "brand_banner"})
        self.assertEqual(banner, ["assets/brand/brand_banner.png"])
        brand = studio_ui.art_output_rels("brand", {"stem": "brand_banner"})
        self.assertEqual(len(brand), len(studio_ui.BRAND_MARK_FILES) + 1)
        self.assertEqual(brand[-1], "assets/brand/brand_banner.png")


class ArtJobTests(unittest.TestCase):
    def test_banner_job_generates_file_and_reports_outputs(self):
        stem = "unittest_banner_tmp"
        target = ROOT / "assets" / "brand" / f"{stem}.png"
        kind, spec = studio_ui.normalize_art_request("banner", {
            "word": "ABUNDANCE UNIT TEST", "tagline": "checking the Studio art job", "stem": stem, "overwrite": True,
        })
        studio_ui.ART_JOB.update(running=True, ok=None, kind=kind, log=[], started=0.0, outputs=[], error="")
        try:
            studio_ui.run_art_job(kind, spec)
            status = studio_ui._art_status()
            self.assertFalse(status["running"])
            self.assertTrue(status["ok"], status.get("error") or status.get("log"))
            self.assertEqual(status["error"], "")
            self.assertTrue(target.is_file())
            paths = [item["path"] for item in status["outputs"]]
            self.assertEqual(paths, [f"assets/brand/{stem}.png"])
            item = status["outputs"][0]
            self.assertEqual(item["group"], "brand")
            self.assertEqual((item.get("width"), item.get("height")), (2560, 1440))
            self.assertTrue(any("wrote" in line for line in status["log"]))
        finally:
            studio_ui.ART_JOB.update(running=False, ok=None, kind=None, log=[], outputs=[], error="")
            if target.exists():
                target.unlink()

    def test_failed_job_is_reported(self):
        kind, spec = studio_ui.normalize_art_request("banner", {"word": "X", "stem": "unittest_missing_dir"})
        # existing banner without overwrite fails inside the generator as well
        target = ROOT / "assets" / "brand" / "unittest_missing_dir.png"
        with studio_ui.ART_LOCK:
            studio_ui.ART_JOB.update(running=True, ok=None, kind=kind, log=[], outputs=[], error="")
        old = studio_ui.art_output_rels
        try:
            studio_ui.art_output_rels = lambda k, s: ["assets/brand/__does_not_exist__.png"]
            studio_ui.run_art_job(kind, spec)
            status = studio_ui._art_status()
            self.assertFalse(status["running"])
            self.assertFalse(status["ok"])
            self.assertIn("missing output", status["error"])
        finally:
            studio_ui.art_output_rels = old
            studio_ui.ART_JOB.update(running=False, ok=None, kind=None, log=[], outputs=[], error="")
            if target.exists():
                target.unlink()


class ArtHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), studio_ui.Handler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def get(self, path):
        return urllib.request.urlopen(self.base + path, timeout=20)

    def post(self, path, payload):
        request = urllib.request.Request(
            self.base + path, data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def test_state_endpoint(self):
        with self.get("/api/art/state") as response:
            data = json.loads(response.read().decode("utf-8"))
        self.assertIn("defaults", data)
        self.assertIn("job", data)
        self.assertIn("cover", data["defaults"])
        self.assertIn("running", data["job"])
        with self.get("/api/art/status") as response:
            status = json.loads(response.read().decode("utf-8"))
        self.assertIn("outputs", status)

    def test_generate_rejects_bad_payloads(self):
        code, data = self.post("/api/art/generate", {"kind": "poster", "spec": {}})
        self.assertEqual(code, 400)
        self.assertFalse(data["ok"])
        code, data = self.post("/api/art/generate", {"kind": "cover", "spec": {"stem": "../evil"}})
        self.assertEqual(code, 400)
        self.assertIn("stem", data["error"])
        code, data = self.post("/api/art/generate", {"kind": "cover", "spec": {"accent": "blue"}})
        self.assertEqual(code, 400)
        self.assertIn("colour", data["error"])
        if (ROOT / "assets" / "youtube" / "ep01_shorts_cover.png").is_file():
            code, data = self.post("/api/art/generate", {"kind": "cover", "spec": {}})
            self.assertEqual(code, 400)
            self.assertIn("already exists", data["error"])

    def test_busy_guards_between_art_and_render(self):
        with studio_ui.ART_LOCK:
            studio_ui.ART_JOB.update(running=True, ok=None, kind="banner", log=[], outputs=[], error="")
        try:
            code, data = self.post("/api/art/generate", {"kind": "banner", "spec": {"stem": "whatever_tmp", "overwrite": True}})
            self.assertEqual(code, 409)
            self.assertIn("already running", data["error"])
            project = json.loads((ROOT / "projects" / "electronics_ep01.json").read_text(encoding="utf-8"))
            code, data = self.post("/api/render", {"project": project, "mode": "draft"})
            self.assertEqual(code, 409)
            self.assertIn("art generation", data["error"])
        finally:
            with studio_ui.ART_LOCK:
                studio_ui.ART_JOB.update(running=False, ok=None, kind=None, log=[], outputs=[], error="")

    def test_ui_contains_art_view(self):
        with self.get("/") as response:
            html = response.read().decode("utf-8")
        markers = ('id="viewArt"', 'id="artView"', 'id="artForm"', 'id="artGo"', 'loadArtState', "function switchView")
        missing = [marker for marker in markers if marker not in html]
        self.assertEqual(missing, [], "missing Art view markers in ui/index.html")


if __name__ == "__main__":
    unittest.main()
