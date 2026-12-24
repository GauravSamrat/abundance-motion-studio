"""Tests for the C5 episode publishing pipeline (scripts/episode_build.py).

Stdlib only. Positive tests run against the real repo (`episodes/` ->
`docs/promo/` + `episodes/dist/`); negative tests run against a disposable
fixture copy so the canonical content is never touched.
"""
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import episode_build as eb  # noqa: E402

MANIFEST_FILES = (
    "episodes/electronics_ep01.json",
    "projects/electronics_ep01.json",
    "output/electronics_ep01_final/electronics_ep01.report.json",
    "output/electronics_ep01_final/electronics_ep01.mp4",
    "assets/youtube/ep01_shorts_cover.jpg",
    "assets/youtube/ep01_shorts_hi.srt",
    "docs/youtube/ep01_metadata.json",
    "docs/youtube/ep01_upload_kit.md",
)


class RealRepoTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.episodes = eb.load_episodes(ROOT)
        cls.base = eb.DEFAULT_BASE_URL
        cls.files = eb.build_outputs(ROOT, cls.episodes, cls.base)

    def test_bundle_and_promo_are_current(self):
        ep = self.episodes[0]
        self.assertEqual(ep["id"], "electronics-ep01")
        self.assertEqual(eb.compare_targets(ROOT, self.files), [])

        bundle = json.loads(self.files["episodes/dist/web/episodes.json"])
        self.assertEqual(bundle["schema"], 1)
        self.assertEqual(len(bundle["episodes"]), 1)
        item = bundle["episodes"][0]
        self.assertEqual(item["id"], ep["id"])
        self.assertEqual(item["published"], "2026-12-24")
        self.assertEqual(item["duration_iso"], "PT58S")
        self.assertEqual((item["width"], item["height"], item["fps"], item["aspect"]), (1080, 1920, 30, "9:16"))
        self.assertEqual(item["media"]["cover"], "assets/episodes/electronics-ep01/cover.jpg")
        self.assertEqual(item["media"]["video"], "assets/episodes/electronics-ep01/episode.mp4")
        self.assertEqual(item["media"]["captions"], {"hi": "assets/episodes/electronics-ep01/captions-hi.vtt"})
        self.assertEqual(item["links"], {"youtube": ""})
        self.assertEqual((item["media"]["cover_width"], item["media"]["cover_height"]), (2160, 3840))

        # Copied media is byte-identical to the canonical sources.
        self.assertEqual(
            self.files["episodes/dist/web/" + item["media"]["cover"]],
            (ROOT / ep["paths"]["cover"]).read_bytes(),
        )
        self.assertEqual(
            self.files["episodes/dist/web/" + item["media"]["video"]],
            (ROOT / ep["paths"]["video"]).read_bytes(),
        )
        vtt = self.files["episodes/dist/web/" + item["media"]["captions"]["hi"]]
        self.assertIsInstance(vtt, bytes)
        self.assertTrue(vtt.startswith(b"WEBVTT\n\n1\n00:00:00.360 --> 00:00:01.860\n"))
        self.assertEqual(vtt.decode("utf-8").count(" --> "), ep["cues"])
        self.assertEqual(ep["cues"], 18)

    def test_localized_copy_shape(self):
        ep = self.episodes[0]
        site = ep["site"]
        for field in ("series", "title", "summary"):
            self.assertEqual(len(site[field]), 3, field)
            self.assertTrue(all(isinstance(value, str) and value.strip() for value in site[field]), field)
        for field in ("key_points",):
            self.assertEqual(len(site[field]), 3, field)
            self.assertTrue(all(len(row) == 5 for row in site[field]))
        self.assertEqual(len(site["chapters"]), 4)
        self.assertEqual([chapter["at"] for chapter in site["chapters"]], ["0:00", "0:13", "0:24", "0:46"])
        self.assertTrue(all(len(chapter["title"]) == 3 for chapter in site["chapters"]))
        self.assertEqual(len(site["paragraphs"]), 3)
        self.assertTrue(all(len(row) == 2 for row in site["paragraphs"]))
        self.assertEqual(len(site["credits"]), 4)
        self.assertTrue(all(len(row["label"]) == 3 and len(row["value"]) == 3 for row in site["credits"]))

    def test_promo_kit_has_all_channels_and_utm_plan(self):
        kit = json.loads(self.files["docs/promo/electronics-ep01/promo-kit.json"])
        self.assertEqual(kit["episode"], "electronics-ep01")
        self.assertEqual(kit["page"], self.base + "/en/episodes/electronics-ep01/")
        self.assertEqual(set(kit["channels"]), set(eb.PROMO_CHANNELS))
        self.assertEqual(kit["channels"]["instagram"]["placement"], "bio")
        self.assertNotIn("https://", kit["channels"]["instagram"]["text"])
        for channel in ("facebook", "linkedin", "x", "whatsapp", "telegram"):
            entry = kit["channels"][channel]
            self.assertEqual(entry["placement"], "caption")
            self.assertIn(entry["url"], entry["text"])
            self.assertTrue(entry["url"].startswith(self.base + "/en/episodes/electronics-ep01/?"))
            self.assertIn("utm_campaign=electronics-ep01", entry["url"])
            self.assertIn("utm_source=" + channel, entry["url"])
        self.assertEqual(kit["youtube"]["replace_before_publish"], ["[PLAYLIST LINK]"])
        self.assertIn("[PLAYLIST LINK]", kit["youtube"]["description"])
        self.assertIn("utm_source=youtube", kit["youtube"]["description"])
        self.assertEqual(len(kit["youtube"]["tags"]), 26)
        self.assertEqual(kit["youtube"]["chapters"][0]["at"], "0:00")
        self.assertEqual(set(kit["utm"]), {row[0] for row in eb.UTM_ROWS})
        # Windows-safe newlines in generated Markdown / JSON.
        for rel in (
            "docs/promo/electronics-ep01/README.md",
            "docs/promo/electronics-ep01/social.md",
            "docs/promo/electronics-ep01/youtube-shorts.md",
            "docs/promo/electronics-ep01/promo-kit.json",
            "episodes/dist/web/episodes.json",
        ):
            self.assertIn(rel, self.files)
            self.assertNotIn(b"\r\n", eb._as_bytes(self.files[rel]), rel)

    def test_base_url_override_reaches_promo_links_only(self):
        files = eb.build_outputs(ROOT, self.episodes, "https://studio.example")
        kit = json.loads(files["docs/promo/electronics-ep01/promo-kit.json"])
        self.assertTrue(kit["page"].startswith("https://studio.example/en/episodes/electronics-ep01/"))
        self.assertTrue(kit["utm"]["instagram"]["url"].startswith("https://studio.example/"))
        bundle = json.loads(files["episodes/dist/web/episodes.json"])
        self.assertNotIn("studio.example", json.dumps(bundle))
        self.assertEqual(eb.compare_targets(ROOT, files)[0].startswith("changed: docs/promo/"), True)

    def test_build_is_deterministic(self):
        again = eb.build_outputs(ROOT, self.episodes, self.base)
        self.assertEqual(set(again), set(self.files))
        for key in self.files:
            self.assertEqual(eb._as_bytes(again[key]), eb._as_bytes(self.files[key]), key)


class FixtureTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="ams-episode-"))
        for rel in MANIFEST_FILES:
            target = self.tmp / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            if rel.endswith(".mp4"):
                target.write_bytes(b"\x00\x00\x00\x18ftypmp42")  # size only; parser never reads frames
            else:
                shutil.copyfile(ROOT / rel, target)
        self.manifest = self.tmp / "episodes/electronics_ep01.json"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def edit_json(self, rel, mutate):
        path = self.tmp / rel
        data = json.loads(path.read_text(encoding="utf-8"))
        mutate(data)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def assert_invalid(self, fragment):
        with self.assertRaises(eb.EpisodeError) as caught:
            eb.load_episodes(self.tmp)
        self.assertIn(fragment, str(caught.exception))

    def test_failed_report_is_rejected(self):
        self.edit_json("output/electronics_ep01_final/electronics_ep01.report.json", lambda d: d.update(status="FAIL"))
        self.assert_invalid("expected 'PASS'")

    def test_non_vertical_project_is_rejected(self):
        self.edit_json("projects/electronics_ep01.json", lambda d: d["project"].update(width=1000))
        self.assert_invalid("9:16")

    def test_chapter_mismatch_is_rejected(self):
        self.edit_json("episodes/electronics_ep01.json", lambda d: d["site"]["chapters"][1].update(at="0:14"))
        self.assert_invalid("does not match youtube chapter")

    def test_caption_after_video_end_is_rejected(self):
        srt = self.tmp / "assets/youtube/ep01_shorts_hi.srt"
        text = srt.read_text(encoding="utf-8")
        srt.write_text(text.replace("00:00:01,860", "00:01:00,000", 1), encoding="utf-8")
        self.assert_invalid("ends after the video")

    def test_cover_aspect_mismatch_is_rejected(self):
        bad = self.tmp / "assets/bad_cover.png"
        bad.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\x0dIHDR" + b"\x00\x00\x00\x64\x00\x00\x00\x64")
        self.edit_json("episodes/electronics_ep01.json", lambda d: d.update(cover="assets/bad_cover.png"))
        self.assert_invalid("does not match project")

    def test_missing_upload_kit_is_rejected(self):
        (self.tmp / "docs/youtube/ep01_upload_kit.md").unlink()
        self.assert_invalid("file not found")

    def test_x_caption_limit_is_enforced(self):
        self.edit_json("episodes/electronics_ep01.json", lambda d: d["promo"]["captions"].update(x="x" * 260))
        episodes = eb.load_episodes(self.tmp)
        with self.assertRaises(eb.EpisodeError) as caught:
            eb.build_outputs(self.tmp, episodes, eb.DEFAULT_BASE_URL)
        self.assertIn("X caption is too long", str(caught.exception))

    def test_check_mode_reports_drift_and_stale_files(self):
        def run_check():
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = eb.main(["--root", str(self.tmp), "--check"])
            return code, out.getvalue(), err.getvalue()

        self.assertEqual(eb.main(["--root", str(self.tmp)]), 0)
        self.assertEqual(run_check()[0], 0)

        readme = self.tmp / "docs/promo/electronics-ep01/README.md"
        readme.write_text(readme.read_text(encoding="utf-8") + "drift\n", encoding="utf-8")
        code, _out, err = run_check()
        self.assertEqual(code, 1)
        self.assertIn("changed: docs/promo/electronics-ep01/README.md", err)

        stale = self.tmp / "docs/promo/electronics-ep01/old.txt"
        stale.write_text("old\n", encoding="utf-8")
        code, _out, err = run_check()
        self.assertEqual(code, 1)
        self.assertIn("stale (not generated): docs/promo/electronics-ep01/old.txt", err)


if __name__ == "__main__":
    unittest.main()
