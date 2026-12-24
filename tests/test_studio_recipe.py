"""Tests for the 'How it's made' recipe engine (studio_recipe, S3)."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

import studio_recipe as recipe  # noqa: E402


def load(name):
    return json.loads((ROOT / "projects" / name).read_text(encoding="utf-8"))


def source_lines(rel):
    return (ROOT / rel).read_text(encoding="utf-8-sig").splitlines()


class SceneRecipeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ep01 = load("electronics_ep01.json")

    def test_every_ep01_scene_resolves_all_pipeline_anchors(self):
        for index, scene in enumerate(self.ep01["scenes"]):
            data = recipe.build_scene_recipe(self.ep01, index, 2.0, 540, 960)
            self.assertTrue(data["ok"])
            self.assertEqual(data["kind"], "scene")
            self.assertEqual(data["scene"], index)
            self.assertEqual(data["scene_id"], scene["id"])
            self.assertEqual(data["duration"], scene["duration"])
            self.assertEqual(data["t"], 2.0)
            expected_first = "bg" if scene["template"] == "text_flow" else "adapter"
            self.assertEqual(data["steps"][0]["id"], expected_first)
            self.assertEqual(data["steps"][-1]["id"], "frame")
            self.assertEqual([s["n"] for s in data["steps"]],
                             list(range(1, len(data["steps"]) + 1)))
            for step in data["steps"]:
                self.assertTrue(step["found"], (index, step["id"], step["file"]))
                lines = source_lines(step["file"])
                self.assertTrue(1 <= step["line"] <= len(lines), (step["file"], step["line"]))
                if step["symbol"]:
                    self.assertIn(step["symbol"], lines[step["line"] - 1],
                                  (index, step["id"], step["file"], step["line"]))
                self.assertIn(step["state"], ("active", "done", "pending", "skip"))
            live = [s["label"] for s in data["steps"] if s["state"] != "skip"]
            self.assertEqual(data["pipeline_text"], " → ".join(live))
            self.assertTrue(data["sources"])
            self.assertTrue(all(s["exists"] for s in data["sources"]))
            self.assertTrue(data["summary"])
            self.assertEqual(len(data["elements"]),
                             len(scene["elements"]) if "elements" in scene else 1)
            for el in data["elements"]:
                origin = el["origin"]
                self.assertTrue(origin["found"], (index, el["index"], origin["file"]))
                lines = source_lines(origin["file"])
                self.assertTrue(1 <= origin["line"] <= len(lines))
                if origin.get("symbol"):
                    self.assertIn(origin["symbol"], lines[origin["line"] - 1])
                self.assertIn(el["state"], ("active", "pending"))
                self.assertEqual(el["active"], el["state"] == "active")
                self.assertTrue(el["params"])
                if el["active"]:
                    self.assertIsNotNone(el["progress"])
                    self.assertGreaterEqual(el["progress"], 0.0)
                    self.assertLessEqual(el["progress"], 1.0)

    def test_text_flow_frame_states_follow_time(self):
        scene_index = next(i for i, s in enumerate(self.ep01["scenes"])
                           if s["template"] == "text_flow" and s.get("fx"))
        early = recipe.build_scene_recipe(self.ep01, scene_index, 0.0, 540, 960)
        later = recipe.build_scene_recipe(self.ep01, scene_index, 2.0, 540, 960)
        self.assertEqual(early["fx"]["on"], True)
        self.assertEqual(early["fx"]["preset"], self.ep01["scenes"][scene_index]["fx"])
        self.assertEqual(early["fx"]["seed"], self.ep01["scenes"][scene_index].get("fx_seed", 0))
        self.assertEqual(early["live_elements"], [])
        self.assertEqual(early["elements"][0]["state"], "pending")
        self.assertGreater(len(later["live_elements"]), 0)
        self.assertEqual(len(later["elements"]), len(early["elements"]))
        step_by_id = {s["id"]: s for s in later["steps"]}
        for el in later["elements"]:
            self.assertEqual(step_by_id[f"el-{el['index']}"]["state"], el["state"])
        self.assertEqual(later["fx"]["on"], True)
        self.assertEqual(later["steps"][0]["state"], "done")
        self.assertEqual(later["steps"][1]["state"], "active")
        self.assertEqual(later["steps"][-1]["state"], "done")
        # fx details come from the shared preset table and carry a code anchor
        self.assertIn(later["fx"]["preset"], recipe.FX_DETAILS)
        fx_lines = source_lines(later["fx"]["file"])
        self.assertIn("_draw_fx", fx_lines[later["fx"]["line"] - 1])

        # the return frame reports how many elements are live at t
        tail = later["steps"][-1]
        self.assertIn(f"{len(later['live_elements'])}/{len(later['elements'])}", tail["detail"])
        self.assertIn("t=2.00s", tail["detail"])

    def test_atom_visual_recipe_uses_vertical_timeline(self):
        index = next(i for i, s in enumerate(self.ep01["scenes"]) if s["template"] == "atom_visual")
        data = recipe.build_scene_recipe(self.ep01, index, 2.0, 540, 960)
        self.assertEqual(data["template"], "atom_visual")
        self.assertTrue(data["vertical"])
        self.assertIsInstance(data["normalized_tl"], float)
        self.assertGreater(data["normalized_tl"], 0.0)
        self.assertLessEqual(data["normalized_tl"], data["duration"])
        later = recipe.build_scene_recipe(self.ep01, index, 5.0, 540, 960)
        self.assertGreater(later["normalized_tl"], data["normalized_tl"])
        ids = [s["id"] for s in data["steps"]]
        self.assertEqual(ids, ["adapter", "background", "dust", "cloud", "nucleus",
                               "titles", "cards", "frame"])
        self.assertTrue(all(s["found"] for s in data["steps"]))
        self.assertEqual(data["steps"][0]["file"], "src/scenes/atom.py")
        self.assertEqual(data["steps"][-1]["file"], "src/scenes/atom_vertical.py")
        consts = {c["name"]: c for c in data["constants"]}
        self.assertIn("CENTER", consts)
        self.assertIn("_DRAFT_CLOUD_POINTS", consts)
        self.assertIn("_DRAFT_DUST_PARTICLES", consts)
        self.assertTrue(all(c["found"] for c in consts.values()))
        self.assertEqual(len(data["elements"]), 1)
        self.assertEqual(data["elements"][0]["kind"], "atom_model")
        self.assertTrue(data["elements"][0]["choreography"])
        origin = data["elements"][0]["origin"]
        self.assertEqual(origin["file"], "src/scenes/atom_vertical.py")
        self.assertIn("render_frame", source_lines(origin["file"])[origin["line"] - 1])
        self.assertTrue(any(s["file"] == "src/scenes/atom_renderer.py" for s in data["sources"]))

    def test_ad_scene_recipe_and_unknown_template(self):
        demo = load("ad_scene_demo.json")
        data = recipe.build_scene_recipe(demo, 0, 2.0, 540, 960)
        self.assertTrue(data["ok"])
        self.assertEqual(data["template"], "ad_scene")
        self.assertTrue(all(s["found"] for s in data["steps"]))
        self.assertEqual(len(data["elements"]), len(demo["scenes"][0]["elements"]))
        self.assertIn("ad_scene", data["summary"].lower() + data["template"])
        self.assertTrue(any("ad_scene" in s["file"] for s in data["sources"]))

        legacy = load("valley_story.json")
        with self.assertRaises(ValueError):
            recipe.build_scene_recipe(legacy, 0, 1.0, 540, 960)
        with self.assertRaises(ValueError):
            recipe.build_scene_recipe(demo, 99, 1.0, 540, 960)

    def test_text_flow_constants_have_values_and_lines(self):
        data = recipe.build_scene_recipe(self.ep01, 0, 1.0, 540, 960)
        consts = {c["name"]: c for c in data["constants"]}
        self.assertEqual(consts["DESIGN_W"]["value"], "1080")
        self.assertEqual(consts["DESIGN_H"]["value"], "1920")
        self.assertTrue(consts["_FONT_CANDIDATES"]["value"])
        for c in consts.values():
            self.assertIn(c["name"], source_lines(c["file"])[c["line"] - 1])


class ArtifactRecipeTests(unittest.TestCase):
    def check_steps(self, data, expected_min=3):
        self.assertTrue(data["ok"])
        self.assertGreaterEqual(len(data["steps"]), expected_min)
        self.assertEqual([s["n"] for s in data["steps"]],
                         list(range(1, len(data["steps"]) + 1)))
        for step in data["steps"]:
            self.assertTrue(step["found"], (data["kind"], step["id"], step["file"]))
            lines = source_lines(step["file"])
            self.assertTrue(1 <= step["line"] <= len(lines))
            if step["symbol"]:
                self.assertIn(step["symbol"], lines[step["line"] - 1])
            self.assertEqual(step["state"], "done")
        self.assertEqual(data["pipeline_text"],
                         " → ".join(s["label"] for s in data["steps"]))
        for c in data["constants"]:
            self.assertTrue(c["found"], c["name"])
            self.assertIn(c["name"], source_lines(c["file"])[c["line"] - 1])
        for s in data["sources"]:
            self.assertTrue(s["exists"], s["file"])
            self.assertIsNone(s["parse_error"], s["file"])

    def test_output_recipe_kinds(self):
        self.assertEqual(list(recipe.output_recipe_kinds()),
                         ["cover", "banner", "brand", "render", "plate", "episode"])
        with self.assertRaises(ValueError):
            recipe.build_output_recipe("nonsense")
        with self.assertRaises(ValueError):
            recipe.build_output_recipe("")

    def test_cover_recipe(self):
        data = recipe.build_output_recipe("cover")
        self.check_steps(data, 10)
        self.assertEqual(data["kind"], "cover")
        self.assertIn("2160×3840", data["title"])
        self.assertEqual(data["entry"]["symbol"], "make_cover")
        ids = [s["id"] for s in data["steps"]]
        for expected in ("bg", "traces", "metal", "screen", "chip", "bolt",
                         "assemble", "badge", "headline", "highlight", "finish", "save"):
            self.assertIn(expected, ids)
        consts = {c["name"]: c for c in data["constants"]}
        self.assertEqual(consts["DEFAULT_ACCENT"]["value"], "(86, 196, 245)")
        self.assertEqual(consts["DEFAULT_HIGHLIGHT"]["value"], "(255, 212, 108)")
        self.assertIn("EP 1", consts["COVER_DEFAULTS"]["value"])
        self.assertEqual(data["steps"][0]["file"], "scripts/make_brand_art.py")
        self.assertIn("Shorts cover", data["summary"])

    def test_banner_and_brand_recipes(self):
        banner = recipe.build_output_recipe("banner")
        self.check_steps(banner, 7)
        self.assertEqual(banner["entry"]["symbol"], "make_banner")
        self.assertIn("2560×1440", banner["title"])
        self.assertEqual([s["id"] for s in banner["steps"]],
                         ["paper", "ribbons", "sparkles", "mark", "wordmark", "tagline", "save"])
        self.assertIn("ABUNDANCE INDIA STUDIO", banner["constants"][0]["value"])

        brand = recipe.build_output_recipe("brand")
        self.check_steps(brand, 5)
        self.assertEqual(brand["entry"]["symbol"], "make_mark_assets")
        self.assertEqual([s["id"] for s in brand["steps"]],
                         ["mask", "shade", "marks", "banner", "save"])
        self.assertEqual(brand["constants"][0]["name"], "CREAM")

    def test_render_recipe_points_at_cinematic_profiles(self):
        data = recipe.build_output_recipe("render")
        self.check_steps(data, 7)
        self.assertEqual(data["entry"]["symbol"], "render_cached")
        self.assertEqual(data["entry"]["file"], "src/compiler.py")
        self.assertEqual(data["entry"]["line"], 252)
        files = {s["file"] for s in data["steps"]}
        for expected in ("src/validator.py", "src/timeline.py", "src/compiler.py",
                         "src/encoder.py", "src/muxer.py"):
            self.assertIn(expected, files)
        prof = data["constants"][0]
        self.assertEqual(prof["name"], "PROFILES")
        self.assertEqual(prof["file"], "src/cinematic.py")
        self.assertIn("PROFILES", source_lines(prof["file"])[prof["line"] - 1])
        self.assertIn("items", prof["value"])
        self.assertEqual(prof["note"], "draft/final render profiles")

    def test_plate_recipes_by_name(self):
        hero = recipe.build_output_recipe("plate", "salon_hero_portrait")
        self.check_steps(hero, 4)
        self.assertEqual(hero["entry"]["symbol"], "hero_portrait")
        self.assertEqual(hero["entry"]["file"], "scripts/make_salon_art.py")
        subject = next(s for s in hero["steps"] if s["id"] == "subject")
        self.assertEqual(subject["symbol"], "hero_portrait")
        self.assertIn("hero_portrait", subject["label"])

        hair = recipe.build_output_recipe("plate", "salon_hair_ritual")
        subject = next(s for s in hair["steps"] if s["id"] == "subject")
        self.assertEqual(subject["symbol"], "hair_ritual")
        self.assertIn("hair_ritual", subject["label"])

        fallback = recipe.build_output_recipe("plate", "salon_unknown")
        self.check_steps(fallback, 4)
        subject = next(s for s in fallback["steps"] if s["id"] == "subject")
        self.assertEqual(subject["label"], "Plate composition")
        self.assertEqual(subject["symbol"], "")
        self.assertTrue(subject["found"])

    def test_episode_recipes_match_generators(self):
        phone = recipe.build_output_recipe("episode", "ep01_phone")
        self.check_steps(phone, 3)
        self.assertEqual(phone["title"], "Episode art · ep01_phone")
        self.assertEqual(phone["entry"]["symbol"], "make_phone")
        self.assertEqual(phone["entry"]["file"], "scripts/make_ep01_assets.py")
        self.assertEqual([s["id"] for s in phone["steps"]], ["canvas", "subject", "save"])
        self.assertIn(phone["steps"][0]["symbol"], ("gradient", "sc", "new_canvas"))
        self.assertTrue(phone["steps"][2]["found"])

        chip = recipe.build_output_recipe("episode", "ep01_chip")
        self.assertEqual(chip["entry"]["symbol"], "make_chip")
        self.assertTrue(all(s["found"] for s in chip["steps"]))

        second = recipe.build_output_recipe("episode", "ep02_meera_smile")
        self.check_steps(second, 3)
        self.assertEqual(second["entry"]["file"], "scripts/make_ep02_visuals.py")
        self.assertEqual(len(second["constants"]), 8)

        nucleus = recipe.build_output_recipe("episode", "ep01_nucleus")
        self.assertEqual(nucleus["entry"]["symbol"], "make_nucleus")
        self.assertEqual(nucleus["entry"]["file"], "scripts/make_ep01_visuals.py")
        self.assertTrue(all(s["found"] for s in nucleus["steps"]))

        unknown = recipe.build_output_recipe("episode", "weird_image")
        self.check_steps(unknown, 4)
        self.assertEqual(unknown["title"], "Episode art · procedural PNG kit")
        self.assertEqual([s["id"] for s in unknown["steps"]],
                         ["make_ep01_assets", "make_ep01_visuals", "make_ep02_visuals", "use"])
        self.assertEqual(unknown["entry"]["file"], "src/scenes/text_flow.py")


class AnchorUnitTests(unittest.TestCase):
    def test_anchor_and_cache_track_file_edits(self):
        rel = "scripts/_unittest_recipe_probe.py"
        target = (ROOT / rel).resolve()
        self.assertFalse(target.exists())
        try:
            target.write_text("def alpha():\n    return 1\n", encoding="utf-8")
            a = recipe.anchor(rel, symbol="alpha")
            self.assertTrue(a["found"])
            self.assertEqual(a["line"], 1)
            self.assertEqual(a["end"], 2)

            target.write_text("# shifted down\n\n\ndef alpha():\n    return 2\n", encoding="utf-8")
            b = recipe.anchor(rel, symbol="alpha")
            self.assertTrue(b["found"])
            self.assertEqual(b["line"], 4)
            recipe.clear_source_cache()
            self.assertEqual(recipe.anchor(rel, symbol="alpha")["line"], 4)
        finally:
            target.unlink(missing_ok=True)
            recipe.clear_source_cache()
        missing = recipe.anchor(rel, symbol="alpha")
        self.assertFalse(missing["found"])
        self.assertEqual(missing["line"], 1)


if __name__ == "__main__":
    unittest.main()
