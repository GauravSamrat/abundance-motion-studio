"""Tests for the Outputs Gallery API (studio_ui S1)."""
import json
import sys
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import studio_ui  # noqa: E402


class GalleryManifestTests(unittest.TestCase):
    def test_gallery_lists_saved_outputs_and_skips_non_media(self):
        data = studio_ui.build_gallery()
        groups = {g["id"]: g for g in data["groups"]}
        self.assertEqual(set(groups), {"covers", "brand", "plates", "episodes", "renders"})
        self.assertEqual(data["total"], sum(g["count"] for g in data["groups"]))
        for group in groups.values():
            for item in group["items"]:
                self.assertIn(item["kind"], ("image", "video"))
                self.assertTrue((ROOT / item["path"]).is_file())
                self.assertEqual(item["group"], group["id"])
        names = {item["name"] for item in groups["covers"]["items"]}
        self.assertIn("ep01_shorts_cover.png", names)
        self.assertFalse(any(name.endswith(".md") for name in names))

    def test_safe_path_rejects_traversal_and_unknown_folders(self):
        with self.assertRaises(ValueError):
            studio_ui._safe_gallery_path("../projects/electronics_ep01.json")
        with self.assertRaises(ValueError):
            studio_ui._safe_gallery_path("projects/electronics_ep01.json")
        with self.assertRaises(ValueError):
            studio_ui._safe_gallery_path("")
        with self.assertRaises(FileNotFoundError):
            studio_ui._safe_gallery_path("assets/brand/does_not_exist.png")

    def test_make_thumb_builds_png_for_image_and_video(self):
        data = studio_ui.build_gallery()
        groups = {g["id"]: g for g in data["groups"]}
        for group_id in ("covers", "renders"):
            items = groups[group_id]["items"]
            if not items:
                continue
            thumb = studio_ui.make_thumb(items[0]["path"], 320)
            self.assertTrue(thumb.is_file())
            self.assertEqual(thumb.suffix, ".png")
            self.assertLessEqual(thumb.stat().st_size, 2_000_000)


class GalleryHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from http.server import ThreadingHTTPServer
        import threading

        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), studio_ui.Handler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def get(self, path, headers=None):
        request = urllib.request.Request(self.base + path, headers=headers or {})
        return urllib.request.urlopen(request, timeout=20)

    def test_outputs_endpoint_returns_manifest(self):
        with self.get("/api/outputs") as response:
            self.assertEqual(response.status, 200)
            data = json.loads(response.read().decode("utf-8"))
        self.assertGreater(data["total"], 0)
        self.assertIn("groups", data)

    def test_thumb_and_file_endpoints(self):
        data = studio_ui.build_gallery()
        cover = next(i for g in data["groups"] if g["id"] == "covers" for i in g["items"]
                     if i["name"] == "ep01_shorts_cover.png")
        query = urllib.parse.urlencode({"path": cover["path"], "w": 240})
        with self.get("/api/thumb?" + query) as response:
            self.assertEqual(response.headers["Content-Type"], "image/png")
            body = response.read()
            self.assertTrue(body.startswith(b"\x89PNG"))
        with self.get("/api/file?" + urllib.parse.urlencode({"path": cover["path"]})) as response:
            self.assertEqual(response.headers["Content-Type"], "image/png")
            self.assertEqual(len(response.read()), cover["size"])

    def test_file_endpoint_supports_range_for_video(self):
        data = studio_ui.build_gallery()
        video = next((i for g in data["groups"] if g["id"] == "renders" for i in g["items"]), None)
        if video is None:
            self.skipTest("no rendered videos yet")
        query = urllib.parse.urlencode({"path": video["path"]})
        with self.get("/api/file?" + query, {"Range": "bytes=0-15"}) as response:
            self.assertEqual(response.status, 206)
            self.assertEqual(len(response.read()), 16)
            self.assertTrue(response.headers["Content-Range"].startswith("bytes 0-15/"))

    def test_file_endpoint_rejects_paths_outside_gallery(self):
        query = urllib.parse.urlencode({"path": "../projects/electronics_ep01.json"})
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.get("/api/file?" + query)
        self.assertEqual(ctx.exception.code, 400)


if __name__ == "__main__":
    unittest.main()
