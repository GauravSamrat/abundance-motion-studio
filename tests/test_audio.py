import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave
from array import array
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from audio import SAMPLE_RATE, duck_music, generate_tone, load_wav, mix_tracks, save_wav
from audio_timeline import render_audio, validate_audio
from compiler import ProjectCompiler
from encoder import probe_video
from muxer import mux_audio
from narration import generate_narration


class AudioTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.wav = self.root / "test.wav"

    def test_sine_fades_and_wav(self):
        tone = generate_tone(1000, 0.1, 1, 0.01)
        self.assertEqual(len(tone), 4800)
        self.assertEqual(tone[492], 32767)
        self.assertEqual((tone[0], tone[-1]), (0, 0))
        self.assertLess(abs(tone[12]), 1000)
        self.assertLess(abs(tone[-12]), 1000)
        save_wav(tone, self.wav)
        with wave.open(str(self.wav)) as source:
            self.assertEqual(source.getparams()[:3], (1, 2, 48000))
        self.assertEqual(load_wav(self.wav), tone)
        self.wav.write_bytes(b"invalid")
        with self.assertRaises(ValueError):
            load_wav(self.wav)

    def test_mix(self):
        tracks = [{"samples": [1000, -2000], "gain": 0.5},
                  {"samples": [400, 500], "start": 1 / SAMPLE_RATE}]
        self.assertEqual(list(mix_tracks(tracks, 4 / SAMPLE_RATE)), [500, -600, 500, 0])
        loud = [{"samples": [30000, -15000, 1]}] * 2
        self.assertEqual(list(mix_tracks(loud, 2 / SAMPLE_RATE)), [32767, -16384])

    def test_duck_attack_release_and_lengths(self):
        music = array("h", [10000]) * 9601
        voice = music[:4800]
        result = duck_music(music, voice, attack=0.02, release=0.02)
        self.assertEqual(len(result), len(music))
        self.assertLess(result[4799], 2600)
        self.assertGreater(result[-1], 9900)
        self.assertLess(max(abs(a-b) for a, b in zip(result, result[1:])), 10)
        self.assertEqual(duck_music(voice, music), duck_music(voice, voice))
        self.assertEqual(duck_music(music, []), music)

    def test_delayed_wav_ducks_only_music(self):
        save_wav([10000] * 4800, self.wav)
        save_wav([2000] * 1920, self.root / "voice.wav")
        settings = {"tracks": [
            {"role": "music", "wav": "test.wav"},
            {"role": "narration", "wav": "voice.wav", "start": 0.04},
            {"role": "sfx", "wav": "test.wav", "gain": 0.1}
        ], "ducking": {"attack": 0.001}}
        out = self.root / "mix.wav"
        render_audio(settings, self.root, 0.1, out)
        self.assertEqual(load_wav(out)[0], 11000)
        self.assertEqual(load_wav(out)[3839], 5500)
        settings["ducking"] = False
        render_audio(settings, self.root, 0.1, out)
        self.assertEqual(load_wav(out)[3839], 13000)

    def test_normalize_after_combining_roles(self):
        save_wav([30000, 0], self.wav)
        save_wav([0, 30000], self.root / "fx.wav")
        settings = {"tracks": [
            {"role": "music", "wav": "test.wav", "gain": 2},
            {"role": "narration", "wav": "test.wav", "gain": 0},
            {"role": "sfx", "wav": "fx.wav"}
        ]}
        out = self.root / "mix.wav"
        render_audio(settings, self.root, 2 / SAMPLE_RATE, out)
        self.assertEqual(list(load_wav(out)), [32767, 16384])

    def test_invalid_settings(self):
        for track in [
            {"role": "music", "wav": "missing.wav"},
            {"role": "music", "tone": {"frequency": 24000}},
            {"role": "sfx", "tone": {}, "start": -1},
            {"role": "sfx", "tone": {}, "gain": float("nan")},
            {"role": "narration", "text": "hello", "speed": True},
            {"role": "narration", "text": "hello", "language": "invalid"},
            {"role": "narration", "text": "hello", "pitch": 100}
        ]:
            with self.subTest(track=track), self.assertRaises(ValueError):
                validate_audio({"tracks": [track]}, self.root)
        with self.assertRaises(ValueError):
            duck_music([], [], release=0)

    def test_missing_tools(self):
        for missing in ("espeak-ng", "ffmpeg"):
            with patch("narration.shutil.which", lambda tool: None if tool == missing else tool):
                with self.assertRaisesRegex(RuntimeError, missing):
                    generate_narration("Hello", self.wav)
                self.assertFalse(self.wav.exists())

    @unittest.skipUnless(shutil.which("espeak-ng"), "optional eSpeak NG missing")
    def test_languages(self):
        for language, text in [("english", "Hello"), ("hindi", "नमस्ते"),
                               ("bengali", "নমস্কার")]:
            with self.subTest(language=language):
                generate_narration(text, self.wav, language, speed=135, pitch=42)
                self.assertTrue(any(load_wav(self.wav)))

    def studio(self, audio=None):
        project = json.loads((ROOT / "projects/audio_showcase.json").read_text())
        project["project"].update(width=320, height=180, fps=12)
        project["scenes"] = project["scenes"][:2]
        for scene in project["scenes"]:
            scene["duration"] = 0.75
        del project["scenes"][-1]["transition"]
        del project["audio"]
        if audio:
            project["audio"] = audio
        path = self.root / "project.json"
        path.write_text(json.dumps(project))
        return ProjectCompiler(path)

    def stream(self, path, kind):
        return subprocess.check_output([
            "ffmpeg", "-v", "error", "-i", str(path), "-map", f"0:{kind}:0",
            "-c", "copy", "-f", "hash", "-"
        ])

    def test_cache_and_audio_edit(self):
        save_wav(generate_tone(duration=0.5), self.wav)
        track = {"role": "music", "wav": self.wav.name}
        settings = {"tracks": [track]}
        cache = self.root / "cache"
        output = self.root / "orbit.mp4"
        cold = self.studio(settings).render_cached(self.root, cache)
        self.assertEqual(cold["cache_misses"], 3)
        self.assertEqual(cold["audio"]["frames"], 12)
        video, sound = self.stream(output, "v"), self.stream(output, "a")
        with patch("compiler.render_segment", side_effect=AssertionError):
            warm = self.studio(settings).render_cached(self.root, cache)
            self.assertEqual(warm["cache_hits"], 3)
            track["gain"] = 0.1
            edited = self.studio(settings).render_cached(self.root, cache)
            self.assertEqual(edited["cache_misses"], 0)
        self.assertEqual(video, self.stream(output, "v"))
        self.assertNotEqual(sound, self.stream(output, "a"))
        full = self.studio(settings).render(self.root)
        self.assertEqual(full["audio"]["video_duration"], 1)

    def test_mux_pad_trim_and_silent_project(self):
        video = self.studio().render(self.root)["output"]
        self.assertEqual(len(probe_video(video)["streams"]), 1)
        out = self.root / "mux.mp4"
        for duration in (0.25, 2):
            save_wav(generate_tone(duration=duration), self.wav)
            report = mux_audio(video, self.wav, out)
            self.assertEqual(report["frames"], 12)
            self.assertLessEqual(report["sync_error_ms"], 1)
            self.assertEqual(self.stream(video, "v"), self.stream(out, "v"))
            data = subprocess.check_output([
                "ffmpeg", "-v", "error", "-i", str(out), "-f", "s16le", "-"
            ])
            tail = array("h", data)[36000:44000]
            self.assertEqual(len(tail), 8000)
            self.assertEqual(any(tail), duration > 1)
