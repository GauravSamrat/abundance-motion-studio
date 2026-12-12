import json
import os
import subprocess
import sys
import tempfile
import unittest
from array import array
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from audio import SAMPLE_RATE, generate_tone, load_wav, save_wav
from audio_timeline import render_audio, validate_audio
from compiler import ProjectCompiler
from narration import generate_narration, validate_narration
from tts import PROVIDERS
from voice_audio import decode_voice


class TestVoice(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.out = self.root / "out.wav"

    def test_settings(self):
        for settings in [{"voice": "missing"}, {"provider": "cloud"},
                         {"provider": "kokoro", "language": "bengali"},
                         {"provider": "kokoro", "pitch": 75}, {"segment": 1},
                         {"pause": float("inf")}, {"pause": -1}]:
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                validate_narration("Test", **settings)
        for processing in [{"limit": "yes"}, {"filter": "invalid"}, None]:
            with self.assertRaises(ValueError):
                validate_audio({"tracks": [{"role": "narration", "text": "hi",
                                            "processing": processing}]}, self.root)

    def test_cache_keys_segmentation_and_repair(self):
        engine = PROVIDERS["espeak-ng"]
        text = "Hello! नमस्ते। Two."
        def speak(**options):
            return generate_narration(text, self.out, segment=True, pause=0.01,
                                      cache_dir=self.root / "cache", **options)
        with patch.object(engine, "identity", return_value="1") as version, \
             patch.object(engine, "synthesize", return_value=array("h", [100])) as synth:
            self.assertFalse(speak()["cache_hit"])
            self.assertEqual([c.args[0] for c in synth.call_args_list],
                             ["Hello!", "नमस्ते।", "Two."])
            self.assertEqual(len(load_wav(self.out)), 963)
            self.assertTrue(speak()["cache_hit"])
            self.assertEqual(synth.call_count, 3)
            next((self.root / "cache").glob("*.wav")).write_bytes(b"broken")
            self.assertFalse(speak()["cache_hit"])
            self.assertFalse(speak(voice="female")["cache_hit"])
            self.assertFalse(speak(speed=140)["cache_hit"])
            version.return_value = "2"
            self.assertFalse(speak()["cache_hit"])

    def test_missing_kokoro(self):
        with patch.object(PROVIDERS["kokoro"], "files", (self.root / "missing",)):
            with self.assertRaisesRegex(RuntimeError, "Kokoro requires"):
                generate_narration("Test", self.out, provider="kokoro")
        self.assertFalse(self.out.exists())

    def test_recordings_and_processing(self):
        source = self.root / "source.wav"
        save_wav(generate_tone(duration=1, volume=1), source)
        limited = decode_voice(source, {"limit": True})
        self.assertLessEqual(max(map(abs, limited)), 29206)
        self.assertEqual(len(limited), SAMPLE_RATE)
        for kind in ("wav", "mp3"):
            recorded = self.root / ("take." + kind)
            subprocess.run(["ffmpeg", "-v", "error", "-i", str(source), "-ac", "2",
                            "-ar", "44100", str(recorded)], check=True)
            track = {"role": "narration", kind: recorded.name, "start": 0.1,
                     "processing": {"eq": True, "compression": True,
                                    "normalize": True, "limit": True}}
            settings = {"tracks": [track]}
            validate_audio(settings, self.root)
            render_audio(settings, self.root, 1.5, self.out)
            pcm = load_wav(self.out)
            self.assertEqual(len(pcm), 72000)
            self.assertFalse(any(pcm[:4800]))
            self.assertTrue(any(pcm[4800:52800]))
            self.assertFalse(any(pcm[53000:]))
            recorded.write_bytes(b"broken")
            with self.assertRaises(ValueError):
                validate_audio(settings, self.root)

    def test_cached_voice_and_visual_sync(self):
        project = json.loads((ROOT / "projects/audio_showcase.json").read_text())
        project["project"].update(width=320, height=180, fps=12)
        project["scenes"] = [project["scenes"][-1]]
        project["scenes"][0]["duration"] = 1
        track = {"role": "narration", "text": "Orbit."}
        project["audio"] = {"tracks": [track]}
        path = self.root / "project.json"
        def render():
            path.write_text(json.dumps(project))
            return ProjectCompiler(path).render_cached(self.root, self.root / "cache")
        with patch.object(PROVIDERS["espeak-ng"], "identity", return_value="test"), \
             patch.object(PROVIDERS["espeak-ng"], "synthesize",
                          return_value=generate_tone(duration=0.5)) as synth:
            self.assertEqual(render()["cache_misses"], 1)
            track.update(gain=0.5, processing={"eq": True}, start=0.1)
            report = render()
            self.assertEqual(report["cache_hits"], 1)
            self.assertEqual(report["audio"]["frames"], 12)
            self.assertLessEqual(report["audio"]["sync_error_ms"], 1)
            self.assertEqual(synth.call_count, 1)
            track["text"] = "Orbit again."
            self.assertEqual(render()["cache_hits"], 1)
            self.assertEqual(synth.call_count, 2)

    @unittest.skipUnless(os.getenv("AMS_TEST_KOKORO") == "1", "optional neural model")
    def test_real_kokoro(self):
        for lang, voice, text in [("english", "male", "A new day is here."),
                                  ("hindi", "female", "आज एक नया दिन है।")]:
            with self.subTest(language=lang):
                result = generate_narration(text, self.out, lang, provider="kokoro",
                                            voice=voice, speed=140)
                self.assertGreater(result["duration"], 0.25)
                self.assertTrue(any(load_wav(self.out)))
