"""Offline providers return mono 48 kHz PCM for one utterance."""
import os
import subprocess
import tempfile
from functools import lru_cache
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Protocol
from array import array

from cache import hash_file
from voice_audio import decode_voice


class Provider(Protocol):
    languages: dict[str, str]
    def identity(self) -> str: ...
    def synthesize(self, text: str, language: str, voice: str,
                   speed: int, pitch: int) -> array: ...


class Espeak:
    languages = {"english": "en", "hindi": "hi", "bengali": "bn"}

    def identity(self):
        return subprocess.check_output(
            ["espeak-ng", "--version"], text=True, stderr=subprocess.DEVNULL,
            timeout=10).strip()

    def synthesize(self, text, language, voice, speed, pitch):
        variant = {"default": "", "male": "+m3", "female": "+f3"}[voice]
        with tempfile.TemporaryDirectory() as temp:
            raw = Path(temp) / "speech.wav"
            subprocess.run([
                "espeak-ng", "-v", self.languages[language] + variant,
                "-s", str(speed), "-p", str(pitch), "-b", "1", "--stdin",
                "-w", str(raw)
            ], input=text.encode("utf-8"), check=True, timeout=120,
                env={**os.environ, "XDG_CONFIG_HOME": temp})
            return decode_voice(raw)


@lru_cache(maxsize=4)
def _digest(path, size, modified):
    # Har sentence ke liye poori model file dobara nahi padhni hai.
    return hash_file(path)


@lru_cache(maxsize=1)
def _session(model, voices, identity):
    # Neural libraries sirf Kokoro select karne par load hongi.
    import onnxruntime as ort
    from kokoro_onnx import Kokoro
    ort.disable_telemetry_events()
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    session = ort.InferenceSession(str(model), options, providers=["CPUExecutionProvider"])
    return Kokoro.from_session(session, str(voices))


class KokoroCPU:
    languages = {"english": "en-us", "hindi": "hi"}
    voices = {"english": ("af_heart", "am_michael"), "hindi": ("hf_alpha", "hm_omega")}

    voice_ids = {
        "english": (
            "af_heart", "af_bella", "af_nicole",
            "af_sarah", "am_michael", "am_adam",
            "am_echo", "am_onyx"
        ),
        "hindi": (
            "hf_alpha", "hf_beta",
            "hm_omega", "hm_psi"
        )
    }

    def __init__(self):
        root = Path(os.environ.get("AMS_KOKORO_DIR",
                                   Path(__file__).resolve().parents[1] / "cache/kokoro"))
        self.files = (root / "kokoro-v1.0.int8.onnx", root / "voices-v1.0.bin")

    def identity(self):
        try:
            parts = [version(pkg) for pkg in ("kokoro-onnx", "onnxruntime", "espeakng-loader")]
            for path in self.files:
                stat = path.stat()
                parts.append(_digest(path, stat.st_size, stat.st_mtime_ns))
        except (OSError, PackageNotFoundError) as exc:
            raise RuntimeError("Kokoro requires kokoro-onnx and local v1.0 INT8 files. "
                               "See README or select provider espeak-ng.") from exc
        return "v1.0-int8:" + ":".join(parts)

    def synthesize(self, text, language, voice, speed, pitch):
        identity = self.identity()
        try:
            import numpy as np
            engine = _session(*self.files, identity)
            name = (
                voice if voice in self.voice_ids[language]
                else self.voices[language][voice == "male"]
            )
            phonemes = engine.tokenizer.phonemize(text.replace("।", "."), self.languages[language])
            if not phonemes or len(phonemes) > 500:
                raise ValueError("Use shorter spoken sentences (1–500 phonemes)")
            signal, rate = engine.create(phonemes, name, speed=speed / 150, is_phonemes=True)
            if rate != 24000 or not np.isfinite(signal).all():
                raise ValueError("Invalid Kokoro output")
        except Exception as exc:
            raise RuntimeError(f"Kokoro synthesis failed: {exc}") from exc
        with tempfile.TemporaryDirectory() as temp:
            wav = Path(temp) / "speech.wav"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(rate),
                            "-ac", "1", "-i", "pipe:0", "-ar", "48000", str(wav)],
                           input=signal.astype("<f4").tobytes(), check=True, timeout=60)
            from audio import load_wav
            return load_wav(wav)


PROVIDERS: dict[str, Provider] = {"espeak-ng": Espeak(), "kokoro": KokoroCPU()}
