"""Validation and render tests for the Khatpat library characters.

Covers Test A of the Khatpat workflow: Ratta (chr_ratta_01) and Khurach
(chr_khurach_01) must be valid ams.asset/1 cutout rigs whose poses and
expressions all render, differ visibly, and stay inside the frame.
"""
import hashlib
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PIL import Image, ImageOps  # noqa: E402

import library  # noqa: E402
import rig2d  # noqa: E402

RATTA = "chr_ratta_01"
KHURACH = "chr_khurach_01"
CANVAS = (420, 480)
TRANSFORM = {"x": 210, "y": 430, "scale": 0.72}


def _digest(image):
    return hashlib.sha256(image.tobytes()).hexdigest()


def _size(path):
    with Image.open(path) as image:
        return image.size


def _alpha_stats(image):
    alpha = image.getchannel("A")
    return alpha.getbbox(), sum(1 for value in alpha.getdata() if value > 16)


class KhatpatCharacterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assets = {name: library.load_asset(name) for name in (RATTA, KHURACH)}
        cls.hashes_before = {name: library.asset_hash(library.LIBRARY_ROOT / name)
                             for name in (RATTA, KHURACH)}

    def test_manifests_identity_and_generator_provenance(self):
        for name, label in ((RATTA, "Ratta"), (KHURACH, "Khurach")):
            manifest = self.assets[name]["manifest"]
            self.assertEqual(manifest["schema"], library.SCHEMA)
            self.assertEqual(manifest["type"], "character")
            self.assertEqual(manifest["version"], "1.0.0")
            self.assertEqual(manifest["name"], label)
            self.assertEqual(manifest["provenance"]["origin"], "procedural")
            self.assertEqual(manifest["provenance"]["generator"], "scripts/make_khatpat_characters.py")
            self.assertTrue(manifest["licence"]["commercial_use"])
            self.assertIn("khatpat", manifest["tags"])
            identity = self.assets[name]["identity"]
            self.assertEqual(identity["schema"], library.IDENTITY_SCHEMA)
            self.assertEqual(identity["character_id"], name)
            self.assertGreaterEqual(len(identity["invariants"]), 4)

    def test_ratta_is_three_floating_slate_tiers(self):
        asset = self.assets[RATTA]
        rig, poses, identity = asset["rig"], asset["poses"], asset["identity"]
        self.assertEqual([p["id"] for p in rig["parts"]], ["tier_bottom", "tier_mid", "tier_top"])
        self.assertTrue(all(p["parent"] == "root" for p in rig["parts"]))
        self.assertEqual(rig["parts"], sorted(rig["parts"], key=lambda p: p["z"]))
        widths = [_size(asset["path"] / p["file"])[0] for p in rig["parts"]]
        self.assertEqual(widths, sorted(widths, reverse=True))
        # every tier floats: the only root-level offsets are the gaps between tiers
        self.assertEqual(rig["parts"][0]["offset"], [0, 0])
        self.assertLess(rig["parts"][1]["offset"][1], 0)
        self.assertLess(rig["parts"][2]["offset"][1], 0)

        self.assertEqual(set(rig["slots"]), {"eyes", "mouth", "core"})
        self.assertEqual(set(rig["expressions"]),
                         {"neutral", "curious", "confident", "thinking", "surprised", "delighted"})
        self.assertEqual(set(poses["poses"]),
                         {"neutral", "curious", "lecture", "think", "startled", "cheer"})
        for expression, picks in rig["expressions"].items():
            self.assertEqual(set(picks), {"eyes", "mouth", "core"}, expression)

        palette = identity["palette"]
        self.assertEqual(palette["indigo"], "#2C2C7A")
        self.assertEqual(palette["cream"], "#F5E5C3")
        self.assertEqual(palette["cyan"], "#3CE9F4")

    def test_khurach_is_original_species_not_a_familiar_animal(self):
        asset = self.assets[KHURACH]
        rig, poses = asset["rig"], asset["poses"]
        parts = {p["id"]: p for p in rig["parts"]}
        self.assertEqual(set(parts), {"foot_l", "foot_r", "tail_base", "tail_mid", "tail_tip",
                                      "body", "claw_l", "claw_r"})
        self.assertEqual(parts["tail_base"]["parent"], "body")
        self.assertEqual(parts["tail_mid"]["parent"], "tail_base")
        self.assertEqual(parts["tail_tip"]["parent"], "tail_mid")
        self.assertEqual(parts["claw_l"]["parent"], "body")
        self.assertEqual(parts["claw_r"]["parent"], "body")
        # claws in front of body, tail behind it
        self.assertGreater(parts["claw_l"]["z"], parts["body"]["z"])
        self.assertGreater(parts["claw_r"]["z"], parts["body"]["z"])
        self.assertLess(parts["tail_base"]["z"], parts["body"]["z"])
        # oversized front claws: each claw layer is larger than a foot layer
        foot = _size(asset["path"] / parts["foot_l"]["file"])
        for claw in ("claw_l", "claw_r"):
            size = _size(asset["path"] / parts[claw]["file"])
            self.assertGreater(size[0], foot[0] * 2)
            self.assertGreater(size[1], foot[1] * 4)
        # no animal-ear / snout / whisker / fur vocabulary in the rig
        forbidden = ("ear", "snout", "nose", "whisker", "fur", "muzzle")
        for name in list(parts) + list(rig["slots"]):
            for word in forbidden:
                self.assertNotIn(word, name.lower())
        self.assertEqual(set(rig["slots"]), {"eyes"})
        self.assertEqual(set(rig["expressions"]),
                         {"open", "curious", "happy", "focus", "surprised", "sly"})
        self.assertEqual(set(poses["poses"]),
                         {"neutral", "curious", "tinker", "excited", "sneaky", "startled"})
        # the dark mask slot carries every expression's eyes
        self.assertEqual(rig["expressions"]["focus"], {"eyes": "squint"})
        for expression, picks in rig["expressions"].items():
            self.assertEqual(set(picks), {"eyes"}, expression)
            self.assertIn(picks["eyes"], rig["slots"]["eyes"]["variants"], expression)

    def test_khurach_right_claw_is_mirror_of_left(self):
        asset = self.assets[KHURACH]
        parts = {p["id"]: p for p in asset["rig"]["parts"]}
        with Image.open(asset["path"] / parts["claw_l"]["file"]) as raw:
            left = raw.convert("RGBA")
        with Image.open(asset["path"] / parts["claw_r"]["file"]) as raw:
            right = raw.convert("RGBA")
        self.assertEqual(left.size, right.size)
        mirrored = ImageOps.mirror(left)
        self.assertEqual(mirrored.tobytes(), right.tobytes())
        self.assertEqual(parts["claw_l"]["pivot"][0] + parts["claw_r"]["pivot"][0], left.width)
        self.assertEqual(parts["claw_l"]["pivot"][1], parts["claw_r"]["pivot"][1])
        self.assertEqual(parts["claw_l"]["offset"][0], -parts["claw_r"]["offset"][0])
        self.assertEqual(parts["claw_l"]["offset"][1], parts["claw_r"]["offset"][1])
        # tail layers share one design space so zero rotations rebuild the curl
        tail_sizes = {_size(asset["path"] / parts[name]["file"])
                      for name in ("tail_base", "tail_mid", "tail_tip")}
        self.assertEqual(len(tail_sizes), 1)

    def test_pose_sheets_exist(self):
        for name in (RATTA, KHURACH):
            sheet = library.LIBRARY_ROOT / name / "renders" / "pose_sheet.png"
            self.assertTrue(sheet.is_file(), sheet)
            with Image.open(sheet) as image:
                self.assertEqual(image.size, (460 * 6, 560 * 6))
                self.assertEqual(image.mode, "RGB")

    def test_every_pose_and_expression_renders_inside_frame(self):
        started = time.perf_counter()
        total = 0
        for name in (RATTA, KHURACH):
            asset = self.assets[name]
            asset_dir = asset["path"]
            poses = list(asset["poses"]["poses"])
            expressions = list(asset["rig"]["expressions"])

            pose_hashes = {}
            for pose in poses:
                image = rig2d.render(asset_dir, pose=pose, transform=TRANSFORM, canvas_size=CANVAS)
                self.assertEqual(image.mode, "RGBA")
                box, opaque = _alpha_stats(image)
                self.assertIsNotNone(box, f"{name}:{pose} rendered empty")
                self.assertGreater(opaque, 8000, f"{name}:{pose} too small")
                x0, y0, x1, y1 = box
                self.assertGreaterEqual(x0, 4, f"{name}:{pose} clipped left")
                self.assertGreaterEqual(y0, 4, f"{name}:{pose} clipped top")
                self.assertLessEqual(x1, CANVAS[0] - 4, f"{name}:{pose} clipped right")
                self.assertLessEqual(y1, CANVAS[1] - 4, f"{name}:{pose} clipped bottom")
                pose_hashes[pose] = _digest(image)
                total += 1
            self.assertEqual(len(set(pose_hashes.values())), len(poses),
                             f"{name}: poses must look different")

            expression_hashes = {}
            for expression in expressions:
                image = rig2d.render(asset_dir, pose="neutral", expression=expression,
                                     transform=TRANSFORM, canvas_size=CANVAS)
                box, opaque = _alpha_stats(image)
                self.assertIsNotNone(box, f"{name}:{expression} rendered empty")
                expression_hashes[expression] = _digest(image)
                total += 1
            self.assertEqual(len(set(expression_hashes.values())), len(expressions),
                             f"{name}: expressions must look different")
        self.assertLess(time.perf_counter() - started, 60.0, "rig renders became unexpectedly slow")

    def test_rendering_and_validation_never_modify_asset_files(self):
        for name in (RATTA, KHURACH):
            asset_dir = library.LIBRARY_ROOT / name
            rig2d.render(asset_dir, pose="neutral", transform=TRANSFORM, canvas_size=CANVAS)
            library.validate_asset(asset_dir)
            self.assertEqual(library.asset_hash(asset_dir), self.hashes_before[name])


if __name__ == "__main__":
    unittest.main(verbosity=2)
