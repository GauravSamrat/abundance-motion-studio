import base64
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from PIL import Image  # noqa: E402

import imagegen  # noqa: E402
import library  # noqa: E402
import make_salon_images as cli  # noqa: E402

BRIEF = ROOT / "assets" / "ad_scene" / "salon_edit_brief.json"
SCRIPT = ROOT / "scripts" / "make_salon_images.py"


def png_bytes(size=(64, 96), colour=(214, 168, 78)):
    buffer = BytesIO()
    Image.new("RGB", size, colour).save(buffer, format="PNG")
    return buffer.getvalue()


PNG_A = png_bytes()
PNG_B = png_bytes((48, 48), (20, 17, 16))


class FakeOpenRouter(BaseHTTPRequestHandler):
    """Tiny OpenRouter Image API stand-in for offline tests."""

    def log_message(self, *args):
        pass

    def _send(self, code, body, content_type="application/json", headers=None):
        if not isinstance(body, (bytes, bytearray)):
            body = json.dumps(body).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.server.calls.append(("GET", self.path, None, self.headers.get("Authorization")))
        if self.path == "/api/v1/images/models":
            self._send(200, {"data": [{"id": "fake/model-a"}, {"id": "fake/model-b:free"}]})
        elif self.path == "/files/img.png":
            self._send(200, PNG_A, "image/png")
        else:
            self._send(404, {"error": {"message": "not found"}})

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        auth = self.headers.get("Authorization")
        self.server.calls.append(("POST", self.path, payload, auth))
        if self.path != "/api/v1/images":
            self._send(404, {"error": {"message": "not found"}})
            return
        if auth != "Bearer test-key":
            self._send(401, {"error": {"message": "No auth credentials found"}})
            return
        prompt = payload.get("prompt", "")
        if prompt.startswith("b64"):
            self._send(200, {
                "data": [{"b64_json": base64.b64encode(PNG_A).decode("ascii"),
                          "media_type": "image/png"}],
                "usage": {"cost": 0.05},
            }, headers={"X-Generation-Id": "gen-123", "X-Provider-Name": "fake-provider"})
        elif prompt.startswith("url"):
            base = f"http://127.0.0.1:{self.server.server_address[1]}"
            self._send(200, {"data": [{"url": base + "/files/img.png", "media_type": "image/png"}]},
                       headers={"X-Generation-Id": "gen-url"})
        elif prompt.startswith("empty"):
            self._send(200, {"data": []})
        elif prompt.startswith("nourl"):
            self._send(200, {"data": [{}]})
        elif prompt.startswith("badb64"):
            self._send(200, {"data": [{"b64_json": "a"}]})
        elif prompt.startswith("broke"):
            self._send(402, {"error": {"message": "Insufficient credits"}})
        else:
            self._send(400, {"error": {"message": "unknown fake prompt"}})


class ImageGenClientTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), FakeOpenRouter)
        cls.server.calls = []
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}/api/v1"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def test_generate_base64_and_url_responses(self):
        result = imagegen.generate_image(
            "b64 warm salon portrait", model="fake/model-a", aspect_ratio="9:16",
            resolution="2K", key="test-key", base_url=self.base)
        self.assertEqual(result["bytes"], PNG_A)
        self.assertEqual(result["media_type"], "image/png")
        self.assertEqual(result["generation_id"], "gen-123")
        self.assertEqual(result["provider"], "fake-provider")
        self.assertEqual(result["usage"], {"cost": 0.05})
        self.assertEqual(result["sha256"], hashlib.sha256(PNG_A).hexdigest())
        self.assertEqual(result["payload"]["model"], "fake/model-a")
        self.assertEqual(result["payload"]["aspect_ratio"], "9:16")
        self.assertEqual(result["payload"]["resolution"], "2K")
        self.assertEqual(result["payload"]["output_format"], "png")
        self.assertEqual(result["payload"]["response_format"], "b64_json")
        method, path, payload, auth = self.server.calls[-1]
        self.assertEqual((method, path, auth), ("POST", "/api/v1/images", "Bearer test-key"))
        self.assertEqual(payload["prompt"], "b64 warm salon portrait")

        via_url = imagegen.generate_image("url shot", key="test-key", base_url=self.base,
                                          response_format="url")
        self.assertEqual(via_url["bytes"], PNG_A)
        self.assertEqual(via_url["generation_id"], "gen-url")
        self.assertEqual(via_url["payload"]["response_format"], "url")

        self.assertEqual(imagegen.list_image_models(key="test-key", base_url=self.base),
                         ["fake/model-a", "fake/model-b:free"])

    def test_generate_errors_are_readable(self):
        cases = [
            ("empty shot", "test-key", "no image data"),
            ("nourl shot", "test-key", "neither b64_json nor url"),
            ("badb64 shot", "test-key", "invalid base64"),
            ("broke shot", "test-key", "HTTP 402"),
            ("b64 shot", "wrong-key", "HTTP 401"),
        ]
        for prompt, key, fragment in cases:
            with self.subTest(prompt=prompt):
                with self.assertRaises(imagegen.ImageGenError) as caught:
                    imagegen.generate_image(prompt, key=key, base_url=self.base)
                self.assertIn(fragment, str(caught.exception))
        with self.assertRaises(imagegen.ImageGenError) as caught:
            imagegen.generate_image("b64 shot", key="wrong-key", base_url=self.base)
        self.assertIn("No auth credentials found", str(caught.exception))

        saved = os.environ.pop("OPENROUTER_API_KEY", None)
        try:
            with self.assertRaises(imagegen.ImageGenError) as caught:
                imagegen.api_key()
            self.assertIn("OPENROUTER_API_KEY", str(caught.exception))
            with self.assertRaises(imagegen.ImageGenError):
                imagegen.generate_image("b64 shot", base_url=self.base)
        finally:
            if saved is not None:
                os.environ["OPENROUTER_API_KEY"] = saved

        with self.assertRaises(imagegen.ImageGenError):
            imagegen.build_payload({"prompt": "  "})

    def test_photo_manifest_and_registration(self):
        shot = {
            "id": "salon_hero", "asset_id": "ph_test_hero", "asset_type": "look",
            "name": "Test hero", "tags": ["salon", "test"], "prompt": "b64 portrait",
            "aspect_ratio": "9:16", "resolution": "2K",
            "licence": {"name": "test licence", "commercial_use": True},
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "library"
            manifest = imagegen.photo_manifest(
                shot, model="fake/model-a", provider="fake-provider",
                generation_id="gen-123", usage={"cost": 0.05},
                sha256=hashlib.sha256(PNG_A).hexdigest())
            self.assertEqual(manifest["files"], {"photo": "photo.png"})
            self.assertEqual(manifest["provenance"]["origin"], "ai_generated")
            self.assertEqual(manifest["provenance"]["model"], "fake/model-a")
            self.assertEqual(manifest["provenance"]["prompt"], "b64 portrait")

            target = imagegen.write_photo_asset(root, manifest, PNG_A)
            self.assertEqual(target, root / "ph_test_hero")
            self.assertEqual((target / "photo.png").read_bytes(), PNG_A)
            loaded = library.validate_asset(target)
            self.assertEqual(loaded["photo"], target / "photo.png")
            self.assertIsNone(loaded["identity"])
            self.assertEqual([m["id"] for m in library.list_photos(root)], ["ph_test_hero"])
            self.assertEqual([m["id"] for m in library.list_assets("look", root)], ["ph_test_hero"])
            digest = library.asset_hash(target)
            self.assertEqual(len(digest), 64)
            self.assertEqual(digest, library.asset_hash(target))

            with self.assertRaises(imagegen.ImageGenError):
                imagegen.write_photo_asset(root, manifest, PNG_A)
            with self.assertRaises(imagegen.ImageGenError):
                imagegen.write_photo_asset(root, manifest, b"")

            other = dict(shot, id="salon_other", asset_id="ph_test_other")
            other_manifest = imagegen.photo_manifest(other, model="fake/model-a")
            other_target = imagegen.write_photo_asset(root, other_manifest, PNG_B)
            self.assertNotEqual(digest, library.asset_hash(other_target))

            # a manifest pointing at a missing / empty photo is rejected
            broken = root / "ph_broken"
            broken.mkdir()
            bad_manifest = dict(manifest, id="ph_broken")
            (broken / "asset.json").write_text(json.dumps(bad_manifest), encoding="utf-8")
            with self.assertRaises(library.AssetError):
                library.validate_asset(broken)
            (broken / "photo.png").write_bytes(b"")
            with self.assertRaises(library.AssetError):
                library.validate_asset(broken)
            with self.assertRaises(imagegen.ImageGenError):
                imagegen.photo_manifest({"id": "x", "prompt": ""})

            # the existing character asset keeps its M0 contract + hash
            character = library.load_asset("chr_sample_01")
            self.assertEqual(character["manifest"]["type"], "character")
            self.assertEqual(
                library.asset_hash(ROOT / "assets" / "library" / "chr_sample_01"),
                "7df41494c1291cf0c9aadedf6c86e3f7c6372e04b6b0ac399b52b18f88060e53")
            self.assertNotIn("ph_test_hero", [m["id"] for m in library.list_photos()])


class SalonPipelineCliTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), FakeOpenRouter)
        cls.server.calls = []
        cls.api_base = f"http://127.0.0.1:{cls.server.server_address[1]}/api/v1"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def run_cli(self, *args, key="test-key"):
        env = dict(os.environ, PYTHONUTF8="1")
        if key is None:
            env.pop("OPENROUTER_API_KEY", None)
        else:
            env["OPENROUTER_API_KEY"] = key
        return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=str(ROOT), env=env,
                              capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=120)

    def temp_brief(self, folder, shots):
        path = Path(folder) / "brief.json"
        path.write_text(json.dumps({"schema": "ams.image_brief/1", "campaign": "Test Campaign",
                                    "model": "fake/model-a", "shots": shots}), encoding="utf-8")
        return path

    def test_real_brief_and_dry_run(self):
        brief = cli.load_brief(BRIEF)
        self.assertEqual(brief["schema"], "ams.image_brief/1")
        ids = [shot["id"] for shot in brief["shots"]]
        self.assertEqual(len(ids), 5)
        self.assertEqual(len(set(ids)), 5)
        for shot in brief["shots"]:
            self.assertTrue(shot["asset_id"].startswith("ph_salon_"))
            self.assertIn("no text, no logos", shot["prompt"])
        resolved = cli.resolve_shot(brief, brief["shots"][0])
        self.assertEqual(resolved["model"], brief["model"])
        self.assertIn("aspect_ratio", resolved)

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            result = self.run_cli("--dry-run", "--out", str(out), key=None)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("no network calls", result.stdout)
            for shot_id in ids:
                self.assertIn(f"[dry-run] {shot_id}", result.stdout)
            self.assertFalse(out.exists())

        with self.assertRaises(imagegen.ImageGenError):
            cli.load_brief(ROOT / "projects" / "ad_scene_demo.json")

    def test_cli_generates_registers_skips_and_forces(self):
        shots = [
            {"id": "salon_hero", "asset_id": "ph_test_hero", "asset_type": "look",
             "name": "Hero", "tags": ["test"], "aspect_ratio": "9:16", "resolution": "2K",
             "prompt": "b64 hero portrait"},
            {"id": "salon_hair", "asset_id": "ph_test_hair", "asset_type": "look",
             "name": "Hair", "tags": ["test"], "aspect_ratio": "4:5", "resolution": "2K",
             "prompt": "url hair ritual"},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            brief = self.temp_brief(tmp, shots)
            out, lib = Path(tmp) / "out", Path(tmp) / "library"
            base_args = ["--brief", str(brief), "--out", str(out), "--library", str(lib),
                         "--api-base", self.api_base]

            self.server.calls.clear()
            first = self.run_cli(*base_args)
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertIn("[ok] salon_hero", first.stdout)
            self.assertIn("[ok] salon_hair", first.stdout)
            self.assertIn("[ok] ph_test_hero", first.stdout)
            self.assertEqual((out / "salon_hero.png").read_bytes(), PNG_A)
            self.assertEqual((out / "salon_hair.png").read_bytes(), PNG_A)
            sidecar = json.loads((out / "salon_hero.json").read_text(encoding="utf-8"))
            self.assertEqual(sidecar["generation_id"], "gen-123")
            self.assertEqual(sidecar["provider"], "fake-provider")
            self.assertEqual(sidecar["model"], "fake/model-a")
            self.assertEqual(sidecar["sha256"], hashlib.sha256(PNG_A).hexdigest())
            self.assertEqual(sidecar["size"], [64, 96])
            self.assertEqual(sidecar["request"]["aspect_ratio"], "9:16")

            hero = library.load_asset("ph_test_hero", lib)
            self.assertEqual(hero["manifest"]["provenance"]["model"], "fake/model-a")
            self.assertEqual(hero["manifest"]["provenance"]["generation_id"], "gen-123")
            self.assertEqual(hero["manifest"]["provenance"]["provider"], "fake-provider")
            self.assertEqual(hero["manifest"]["provenance"]["usage"], {"cost": 0.05})
            self.assertEqual(hero["photo"].name, "photo.png")
            hair = library.load_asset("ph_test_hair", lib)
            self.assertEqual(hair["manifest"]["provenance"]["generation_id"], "gen-url")
            posts = [c for c in self.server.calls if c[0] == "POST"]
            self.assertEqual(len(posts), 2)
            self.assertEqual(posts[1][2]["aspect_ratio"], "4:5")

            # second run without --force: skipped, no network calls
            self.server.calls.clear()
            second = self.run_cli(*base_args)
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertIn("[skip] salon_hero", second.stdout)
            self.assertIn("[skip] salon_hair", second.stdout)
            self.assertEqual([c for c in self.server.calls if c[0] == "POST"], [])

            # --only + --force regenerates just that shot
            self.server.calls.clear()
            third = self.run_cli(*base_args, "--only", "salon_hero", "--force")
            self.assertEqual(third.returncode, 0, third.stderr)
            self.assertEqual(len([c for c in self.server.calls if c[0] == "POST"]), 1)
            library.validate_asset(lib / "ph_test_hero")

            # --no-register saves the photo but creates no library asset
            out2, lib2 = Path(tmp) / "out2", Path(tmp) / "library2"
            fourth = self.run_cli("--brief", str(brief), "--out", str(out2), "--library", str(lib2),
                                  "--api-base", self.api_base, "--only", "salon_hair",
                                  "--no-register")
            self.assertEqual(fourth.returncode, 0, fourth.stderr)
            self.assertTrue((out2 / "salon_hair.png").is_file())
            self.assertFalse((lib2 / "ph_test_hair").exists())

    def test_cli_register_only_and_failures(self):
        shots = [
            {"id": "salon_hero", "asset_id": "ph_test_hero", "asset_type": "look",
             "name": "Hero", "tags": ["test"], "prompt": "local file portrait"},
            {"id": "salon_missing", "asset_id": "ph_test_missing", "asset_type": "look",
             "name": "Missing", "tags": ["test"], "prompt": "local file missing"},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            brief = self.temp_brief(tmp, shots)
            src, out, lib = Path(tmp) / "src", Path(tmp) / "out", Path(tmp) / "library"
            src.mkdir()
            (src / "salon_hero.png").write_bytes(PNG_B)
            result = self.run_cli("--brief", str(brief), "--out", str(out), "--library", str(lib),
                                  "--register-only", "--source-dir", str(src),
                                  "--tool", "opencode/muse-image-2.0", key=None)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("[ok] salon_hero", result.stdout)
            self.assertIn("[skip] salon_missing", result.stdout)
            manifest = library.load_asset("ph_test_hero", lib)["manifest"]
            self.assertEqual(manifest["provenance"]["model"], "opencode/muse-image-2.0")
            self.assertEqual(manifest["provenance"]["provider"], "opencode/muse-image-2.0")
            self.assertEqual(manifest["provenance"]["sha256"], hashlib.sha256(PNG_B).hexdigest())
            self.assertEqual((lib / "ph_test_hero" / "photo.png").read_bytes(), PNG_B)

            again = self.run_cli("--brief", str(brief), "--out", str(out), "--library", str(lib),
                                 "--register-only", "--source-dir", str(src), key=None)
            self.assertEqual(again.returncode, 0, again.stderr)
            self.assertIn("[skip] ph_test_hero", again.stdout)

            # API failures are reported per shot and exit 1
            bad = self.temp_brief(tmp, [{"id": "salon_broke", "prompt": "broke shot"}])
            fail = self.run_cli("--brief", str(bad), "--out", str(Path(tmp) / "o2"),
                                "--library", str(Path(tmp) / "l2"), "--api-base", self.api_base)
            self.assertEqual(fail.returncode, 1)
            self.assertIn("[fail] salon_broke", fail.stderr)
            self.assertIn("HTTP 402", fail.stderr)
            self.assertFalse((Path(tmp) / "o2").exists())

            no_key = self.run_cli("--brief", str(bad), "--out", str(Path(tmp) / "o3"),
                                  "--library", str(Path(tmp) / "l3"), "--api-base", self.api_base,
                                  key=None)
            self.assertEqual(no_key.returncode, 1)
            self.assertIn("OPENROUTER_API_KEY", no_key.stderr)

            unknown = self.run_cli("--brief", str(brief), "--dry-run", "--only", "nope")
            self.assertEqual(unknown.returncode, 2)
            self.assertIn("unknown shot id", unknown.stderr)


if __name__ == "__main__":
    unittest.main()
