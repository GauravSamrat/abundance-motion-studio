import copy
import json
import sys
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from PIL import Image  # noqa: E402

import ad_scene_editor as editor  # noqa: E402
import studio_ui  # noqa: E402
from validator import validate_project  # noqa: E402

DEMO = ROOT / "projects" / "ad_scene_demo.json"


def load_demo():
    return json.loads(DEMO.read_text(encoding="utf-8"))


def rig_index(scene):
    return next(i for i, e in enumerate(scene["elements"]) if e["kind"] == "rig")


class AdSceneEditorTests(unittest.TestCase):
    def test_catalog_lists_character_poses_and_expressions(self):
        data = editor.catalog()
        characters = {item["id"]: item for item in data["characters"]}
        self.assertIn("chr_sample_01", characters)
        character = characters["chr_sample_01"]
        self.assertEqual(character["poses"], ["neutral", "present", "wave"])
        self.assertEqual(character["expressions"], ["neutral", "smile", "delight"])
        self.assertIn("assets/ad_scene/placeholder_salon.png", data["photos"])
        self.assertEqual(studio_ui.ad_scene_catalog(), data)

    def test_transform_sets_base_or_updates_keyframe_at_playhead(self):
        project = load_demo()
        original = copy.deepcopy(project)
        index = rig_index(project["scenes"][0])

        updated = editor.apply_transform(
            project, 0, index, 2.0, {"x": 700, "y": 1700, "scale": 1.0, "rotation": 5})
        self.assertEqual(project, original)  # input never mutated
        rig = updated["scenes"][0]["elements"][index]
        # x had keyframes, so a key is added at t=2.0 (sorted between existing keys)
        x_frames = rig["keyframes"]["x"]
        self.assertEqual([p[0] for p in x_frames], sorted(p[0] for p in x_frames))
        self.assertIn([2.0, 700.0], x_frames)
        # channels without keyframes are plain base values
        self.assertEqual(rig["y"], 1700.0)
        self.assertEqual(rig["scale"], 1.0)
        self.assertEqual(rig["rotation"], 5.0)
        self.assertNotIn("y", rig.get("keyframes", {}))
        validate_project(updated, DEMO.parent)

        # replacing an existing key at (almost) the same time does not duplicate
        again = editor.apply_transform(updated, 0, index, 2.01, {"x": 720})
        x_frames = again["scenes"][0]["elements"][index]["keyframes"]["x"]
        self.assertEqual(len([p for p in x_frames if abs(p[0] - 2.0) <= 0.03]), 1)
        self.assertEqual(len(x_frames), 3)

        for bad in (
            lambda: editor.apply_transform(project, 0, index, 1.0, {"scale": 0}),
            lambda: editor.apply_transform(project, 0, index, -1.0, {"x": 10}),
            lambda: editor.apply_transform(project, 0, index, 1.0, {"colour": "red"}),
            lambda: editor.apply_transform(project, 0, index, 1.0, {}),
            lambda: editor.apply_transform(project, 0, 99, 1.0, {"x": 10}),
            lambda: editor.apply_transform(project, 0, 0, 1.0, {"rotation": 10}),
        ):
            with self.assertRaises(editor.EditorError):
                bad()

    def test_keyframe_add_replace_remove(self):
        project = load_demo()
        scene = project["scenes"][0]

        updated = editor.upsert_keyframe(project, 0, 0, "zoom", 1.5, 1.25)
        zoom = updated["scenes"][0]["elements"][0]["keyframes"]["zoom"]
        self.assertEqual([p[0] for p in zoom], [0.0, 1.5, 4.0])
        self.assertIn([1.5, 1.25], zoom)

        replaced = editor.upsert_keyframe(updated, 0, 0, "zoom", 1.52, 1.4)
        zoom = replaced["scenes"][0]["elements"][0]["keyframes"]["zoom"]
        self.assertEqual(len(zoom), 3)
        self.assertIn([1.5, 1.4], zoom)

        removed = editor.remove_keyframe(replaced, 0, 0, "zoom", 1.51)
        zoom = removed["scenes"][0]["elements"][0]["keyframes"]["zoom"]
        self.assertEqual(zoom, [[0.0, 1.05], [4.0, 1.16]])

        # removing the only key on a channel removes the channel and empty map
        one_key = editor.upsert_keyframe(project, 0, 0, "grain", 1.0, 0.5)
        self.assertIn("grain", one_key["scenes"][0]["elements"][0]["keyframes"])
        cleared = editor.remove_keyframe(one_key, 0, 0, "grain", 1.0)
        self.assertNotIn("grain", cleared["scenes"][0]["elements"][0]["keyframes"])

        for bad in (
            lambda: editor.upsert_keyframe(project, 0, 0, "rotation", 1.0, 5),
            lambda: editor.upsert_keyframe(project, 0, 0, "opacity", 1.0, 1.5),
            lambda: editor.upsert_keyframe(project, 0, 0, "zoom", 1.0, 0.5),
            lambda: editor.upsert_keyframe(project, 0, 0, "zoom", -0.5, 1.1),
            lambda: editor.upsert_keyframe(project, 0, 0, "zoom", 1.0, "big"),
            lambda: editor.remove_keyframe(project, 0, 0, "grain", 1.0),
            lambda: editor.remove_keyframe(project, 0, 0, "zoom", 2.0),
        ):
            with self.assertRaises(editor.EditorError):
                bad()

    def test_add_and_delete_elements_keep_project_valid(self):
        project = load_demo()
        start = len(project["scenes"][0]["elements"])

        with_text = editor.add_element(project, 0, "text")
        self.assertEqual(len(with_text["scenes"][0]["elements"]), start + 1)
        self.assertEqual(with_text["scenes"][0]["elements"][-1]["kind"], "text")
        validate_project(with_text, DEMO.parent)

        with_rig = editor.add_element(with_text, 0, "rig")
        added_rig = with_rig["scenes"][0]["elements"][-1]
        self.assertEqual(added_rig["asset"], "chr_sample_01")
        self.assertIn(added_rig["pose"], ("neutral", "present", "wave"))
        validate_project(with_rig, DEMO.parent)

        with_photo = editor.add_element(with_rig, 0, "photo")
        self.assertEqual(with_photo["scenes"][0]["elements"][-1]["path"],
                         "assets/ad_scene/placeholder_salon.png")
        validate_project(with_photo, DEMO.parent)

        deleted = editor.delete_element(with_photo, 0, len(with_photo["scenes"][0]["elements"]) - 1)
        self.assertEqual(len(deleted["scenes"][0]["elements"]), start + 2)

        single = copy.deepcopy(project)
        single["scenes"][0]["elements"] = single["scenes"][0]["elements"][:1]
        with self.assertRaises(editor.EditorError):
            editor.delete_element(single, 0, 0)

        with self.assertRaises(editor.EditorError):
            editor.add_element(project, 0, "video")

        electronics = json.loads((ROOT / "projects" / "electronics_ep01.json").read_text(encoding="utf-8"))
        with self.assertRaises(editor.EditorError):
            editor.add_element(electronics, 0, "text")


class StudioApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), studio_ui.Handler)
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def request(self, path, payload=None, raw=False):
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(self.base + path, data=data,
                                         headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                body = response.read()
                return response.status, body if raw else json.loads(body.decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def test_preview_catalog_and_edit_endpoints(self):
        project = load_demo()
        original = copy.deepcopy(project)

        status, catalog = self.request("/api/ad_scene/catalog")
        self.assertEqual(status, 200)
        self.assertIn("chr_sample_01", [c["id"] for c in catalog["characters"]])

        status, listing = self.request("/api/projects")
        self.assertEqual(status, 200)
        paths = [item["path"] for item in listing["items"]]
        self.assertIn("projects/ad_scene_demo.json", paths)
        self.assertIn("projects/electronics_ep01.json", paths)
        self.assertFalse(any("_draft" in path for path in paths))

        status, png = self.request("/api/preview", {"project": project, "scene": 0, "t": 2.0}, raw=True)
        self.assertEqual(status, 200)
        with Image.open(BytesIO(png)) as frame:
            self.assertEqual(frame.size, (540, 960))
            self.assertEqual(frame.mode, "RGB")

        index = rig_index(project["scenes"][0])
        status, edited = self.request("/api/ad_scene/edit", {
            "project": project, "scene": 0, "element": index,
            "op": "transform", "t": 2.0, "values": {"x": 610, "rotation": 3}})
        self.assertEqual(status, 200)
        self.assertTrue(edited["ok"])
        rig = edited["project"]["scenes"][0]["elements"][index]
        self.assertIn([2.0, 610.0], rig["keyframes"]["x"])
        self.assertEqual(rig["rotation"], 3.0)
        self.assertEqual(project, original)  # request payload untouched

        status, keyed = self.request("/api/ad_scene/edit", {
            "project": edited["project"], "scene": 0, "element": 0,
            "op": "keyframe", "property": "vignette", "t": 1.0, "value": 0.6})
        self.assertEqual(status, 200)
        self.assertIn([1.0, 0.6], keyed["project"]["scenes"][0]["elements"][0]["keyframes"]["vignette"])

        status, added = self.request("/api/ad_scene/edit", {
            "project": keyed["project"], "scene": 1, "op": "add_element", "kind": "text"})
        self.assertEqual(status, 200)
        self.assertEqual(added["project"]["scenes"][1]["elements"][-1]["kind"], "text")

        status, validated = self.request("/api/validate", {"project": added["project"]})
        self.assertEqual(status, 200)
        self.assertTrue(validated["ok"])

        status, error = self.request("/api/ad_scene/edit", {
            "project": project, "scene": 0, "element": 0, "op": "explode"})
        self.assertEqual(status, 400)
        self.assertFalse(error["ok"])
        self.assertIn("unknown edit operation", error["error"])

    def test_render_frame_supports_ad_scene(self):
        self.assertIn("ad_scene", studio_ui.RENDERERS)
        project = load_demo()
        frame = studio_ui.render_frame(project, 1, 2.0)
        self.assertEqual(frame.size, (540, 960))
        self.assertEqual(frame.mode, "RGB")


if __name__ == "__main__":
    unittest.main()
