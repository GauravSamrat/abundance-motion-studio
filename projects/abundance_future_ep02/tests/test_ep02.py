"""Episode 02 required checks (stdlib unittest; run from the repo root or here):

  python -m unittest discover -s projects/abundance_future_ep02/tests -v
"""
from __future__ import annotations

import json
import subprocess
import sys
import unicodedata
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
REPO = PROJECT.parents[1]
sys.path.insert(0, str(PROJECT / "ep02lib"))

import config  # noqa: E402
from assets import AssetError, AssetResolver  # noqa: E402

DEVANAGARI = lambda ch: "\u0900" <= ch <= "\u097f"  # noqa: E731
ALLOWED_LATIN = "Abundance Future"


def load(rel):
    return json.loads((PROJECT / rel).read_text(encoding="utf-8"))


def is_screen_text_devanagari(text: str) -> bool:
    """Brand name 'Abundance Future' is the only Latin allowed on screen."""
    rest = text.replace(ALLOWED_LATIN, "")
    bad = []
    for ch in rest:
        if DEVANAGARI(ch) or not ch.isalpha():
            continue
        bad.append(ch)
    return not bad


class ConfigTests(unittest.TestCase):
    def test_json_files_parse(self):
        for rel in ("config/scene_timeline.json", "config/asset_manifest.json",
                    "timeline.json", "build_report.json", "ams_project_draft.json",
                    "ams_project_final.json", "ams_smoke_s1.json",
                    "assets/text_specs.json", "assets/text_layout.json"):
            with self.subTest(rel=rel):
                self.assertIsInstance(load(rel), dict)

    def test_segment_ids_unique_and_complete(self):
        tl = load("config/scene_timeline.json")
        ids = [s["id"] for s in tl["segments"]]
        self.assertEqual(len(ids), 33)
        self.assertEqual(len(set(ids)), 33, "segment IDs must be unique")
        self.assertEqual(ids[0], "S1_01")
        self.assertEqual(ids[-1], "END_06")
        for i in range(1, 6):
            self.assertIn(f"S{i}_01", ids)
        for i in range(1, 7):
            self.assertIn(f"END_0{i}", ids)
        self.assertIsNone(tl["segments"][-1]["narration"])

    def test_project_scene_ids_match(self):
        tl = load("config/scene_timeline.json")
        ids = [s["id"] for s in tl["segments"]]
        for name in ("ams_project_draft.json", "ams_project_final.json"):
            proj = load(name)
            scene_ids = [s["id"] for s in proj["scenes"]]
            self.assertEqual(scene_ids[:2], ["b00", "t00"])
            self.assertEqual(scene_ids[2:], ids, name)

    def test_screen_text_devanagari(self):
        tl = load("config/scene_timeline.json")
        for s in tl["segments"]:
            with self.subTest(segment=s["id"]):
                self.assertTrue(s["screen_text"].strip())
                self.assertTrue(is_screen_text_devanagari(s["screen_text"]),
                                f"non-Devanagari screen text: {s['screen_text']!r}")
        # intro: brand card is the allowed exception, title card is Devanagari
        self.assertEqual(load("assets/text_specs.json")["b00"]["n_lines"], 2)
        self.assertTrue(is_screen_text_devanagari("Abundance Future\n" + tl["title"]))
        self.assertTrue(all(DEVANAGARI(c) for c in tl["title"] if c.isalpha()))

    def test_tts_speed_never_above_1_20(self):
        tl = load("config/scene_timeline.json")
        self.assertLessEqual(float(tl["tts_speed"]), 1.20)
        for s in tl["segments"]:
            self.assertLessEqual(float(s.get("speed", tl["tts_speed"])), 1.20, s["id"])
        cache = json.loads((PROJECT / "audio/narration/_cache.json").read_text(encoding="utf-8")) \
            if (PROJECT / "audio/narration/_cache.json").exists() else {}
        for sid, entry in cache.items():
            self.assertLessEqual(float(entry.get("speed", 0) or 0), 1.20, sid)
        # rendered text must never be 3+ lines on a segment (max 2 at a time)
        specs = load("assets/text_specs.json")
        for s in tl["segments"]:
            sp = specs[s["id"]]
            self.assertLessEqual(sp["n_lines"], 2, s["id"])
            for ch in sp["chunks"]:
                self.assertLessEqual(ch["b"] - ch["a"], 2, s["id"])


class AssetTests(unittest.TestCase):
    def test_manifest_ids_and_paths(self):
        manifest = load("config/asset_manifest.json")
        self.assertGreaterEqual(len(manifest["assets"]), 19)
        resolver = AssetResolver()
        report = resolver.check_all()
        for a in manifest["assets"]:
            self.assertTrue((REPO / a["path"]).is_file(), a["id"])
            for vname, vpath in (a.get("variants") or {}).items():
                self.assertTrue((REPO / vpath).is_file(), f"{a['id']}:{vname}")
        self.assertEqual(len(report), len(manifest["assets"]))

    def test_every_shot_asset_in_manifest_and_resolves(self):
        from visuals import SHOTS
        resolver = AssetResolver()
        manifest = load("config/asset_manifest.json")
        known = {a["id"] for a in manifest["assets"]} | set(config.INTRO_REUSE)
        tl = load("config/scene_timeline.json")
        expected = {"b00", "t00"} | {s["id"] for s in tl["segments"]}
        self.assertEqual(set(SHOTS), expected)
        for sid, shot in SHOTS.items():
            vis = shot["visual"]
            if vis["mode"] == "direct":
                ids = [(vis["asset"], vis.get("variant"))]
            else:
                ids = []
                if vis["base"][0] != "helper":
                    ids.append((vis["base"][1], vis["base"][2]))
                ids += [(l["asset"], l.get("variant")) for l in vis.get("static", [])]
            ids += [(f["asset"], f.get("variant")) for f in shot.get("fg", [])]
            for aid, var in ids:
                with self.subTest(shot=sid, asset=aid, variant=var):
                    self.assertIn(aid, known, f"{sid}: {aid} not in manifest")
                    p = resolver.resolve(aid, var)
                    self.assertTrue(Path(p).is_file(), f"{sid}: missing file {p}")

    def test_missing_asset_fails_loudly(self):
        resolver = AssetResolver()
        with self.assertRaises(AssetError):
            resolver.resolve("char.does_not_exist")
        with self.assertRaises(AssetError):
            resolver.resolve("fx.axes3", "no_such_variant")

    def test_manifest_references_cover_timeline_visuals(self):
        # validate_asset_references over any manifest 'visuals' entries in timeline
        tl = load("config/scene_timeline.json")
        config.validate_asset_references(tl, load("config/asset_manifest.json"))


class ProjectTests(unittest.TestCase):
    def test_draft_final_specs(self):
        for name, w, h, out in (("ams_project_draft.json", 540, 960, "abundance_future_ep02_draft.mp4"),
                                ("ams_project_final.json", 1080, 1920, "abundance_future_ep02_final.mp4")):
            proj = load(name)
            self.assertEqual((proj["project"]["width"], proj["project"]["height"]), (w, h))
            self.assertEqual(proj["project"]["fps"], 30)
            self.assertEqual(proj["project"]["output"], out)
            self.assertEqual(len(proj["scenes"]), 35)
            self.assertNotIn("transition", proj["scenes"][-1])
            roles = {t["role"] for t in proj["audio"]["tracks"]}
            self.assertTrue(roles <= {"music", "narration", "sfx"}, roles)
            self.assertIn("narration", roles)
        draft, final = load("ams_project_draft.json"), load("ams_project_final.json")
        self.assertEqual(len(draft["scenes"]), len(final["scenes"]))
        for a, b in zip(draft["scenes"], final["scenes"]):
            self.assertEqual(a["elements"], b["elements"], "same design coordinates at both sizes")

    def test_smoke_project_is_s1_only(self):
        smoke = load("ams_smoke_s1.json")
        self.assertEqual([s["id"] for s in smoke["scenes"]],
                         ["S1_01", "S1_02", "S1_03", "S1_04", "S1_05"])
        self.assertEqual((smoke["project"]["width"], smoke["project"]["height"]), (540, 960))
        self.assertNotIn("transition", smoke["scenes"][-1])

    def test_narration_tracks_and_pause_as_silence(self):
        tl = load("config/scene_timeline.json")
        proj = load("ams_project_final.json")
        narr = [t for t in proj["audio"]["tracks"] if t["role"] == "narration"]
        narr_ids = [Path(t["wav"]).stem for t in narr]
        expected = [s["id"] for s in tl["segments"] if s["narration"]]
        self.assertEqual(narr_ids, ["t00"] + expected)
        self.assertNotIn("END_06", narr_ids)
        d = {Path(t["wav"]).stem: t for t in narr}
        self.assertIn("t00", d)

    def test_narration_wavs_are_one_per_segment_48k_mono(self):
        import wave
        narr_dir = PROJECT / "audio/narration"
        if not narr_dir.exists():
            self.skipTest("narration WAVs not generated yet (run make_episode.py --stage narration)")
        tl = load("config/scene_timeline.json")
        for s in tl["segments"]:
            sid = s["id"]
            p = narr_dir / f"{sid}.wav"
            if not s["narration"]:
                self.assertFalse(p.exists(), "silent END_06 must have no narration WAV")
                continue
            with wave.open(str(p), "rb") as w:
                self.assertEqual(w.getframerate(), 48000, sid)
                self.assertEqual(w.getnchannels(), 1, sid)
                self.assertGreater(w.getnframes(), 0, sid)

    def test_audio_stems_exist(self):
        for name in ("music.wav", "ambience.wav", "sfx.wav"):
            p = PROJECT / "audio" / name
            if not p.exists():
                self.skipTest("stems not generated yet")
            self.assertGreater(p.stat().st_size, 1000, name)

    def test_sfx_plan(self):
        r = load("timeline.json")
        sfx = {s["id"]: s for s in r["timeline"]}
        # cues required by the audio plan are present in the stem plan
        for sid in ("S1_05", "S2_07", "S3_02", "S5_04", "S5_05", "END_04"):
            self.assertIn(sid, sfx)
        # END_06 silent
        self.assertEqual(sfx["END_06"]["speech"], 0.0)

    def test_contact_sheet_one_still_per_segment(self):
        frames = PROJECT / "previews/draft_frames"
        sheet = PROJECT / "previews/contact_sheet.jpg"
        if not sheet.exists():
            self.skipTest("contact sheet not generated yet (run make_contact_sheet.py)")
        from PIL import Image
        tl = load("config/scene_timeline.json")
        ids = ["b00", "t00"] + [s["id"] for s in tl["segments"]]
        for sid in ids:
            p = frames / f"{sid}.png"
            with self.subTest(segment=sid):
                self.assertTrue(p.is_file())
                with Image.open(p) as im:
                    self.assertEqual(im.size, (540, 960))
        with Image.open(sheet) as im:
            self.assertGreaterEqual(im.size[0], 270 * 7)


class SafetyTests(unittest.TestCase):
    def _git(self, *args):
        return subprocess.run(["git", *args], cwd=str(REPO), capture_output=True, text=True,
                              encoding="utf-8", errors="replace")

    def test_no_ep01_changes(self):
        if not (REPO / ".git").exists():
            self.skipTest("not a git checkout")
        diff = self._git("diff", "--name-only")
        self.assertEqual(diff.returncode, 0, diff.stderr)
        changed = [l for l in diff.stdout.splitlines() if l.strip()]
        ep01 = [p for p in changed if "magic_of_words_ep01" in p.replace("\\", "/")]
        self.assertEqual(ep01, [], f"Episode 01 files changed: {ep01}")
        self.assertEqual(self._git("diff", "--stat").stdout.strip(), "",
                         "tracked files changed (expected only new Ep02 files)")

    def test_outputs_stay_in_ep02(self):
        import render_episode
        src = (PROJECT / "render_episode.py").read_text(encoding="utf-8")
        self.assertIn("projects/abundance_future_ep02/output/", src)
        self.assertNotIn("output/final", src.replace("{PROJECT_REL}/output/final", ""))
        self.assertTrue(render_episode.PROJECT_REL.endswith("projects/abundance_future_ep02"))

    def test_config_points_at_ep02_art_only(self):
        self.assertTrue(str(config.ART_DIR).endswith("abundance_future_ep02\\art\\ep02") or
                        str(config.ART_DIR).endswith("abundance_future_ep02/art/ep02"))
        self.assertNotIn("magic_of_words_ep01_dialogue\\art\\ep02", str(config.ART_DIR))


if __name__ == "__main__":
    unittest.main(verbosity=2)
