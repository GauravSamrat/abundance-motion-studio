"""Episode 02 narration: Supertonic 3, Episode 01 voice/settings, one WAV per segment.

Cached by (spoken text, voice, speed, lang, steps) in audio/narration/_cache.json.
`pause_after` is NOT part of the TTS text; it becomes silence in the mix.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
import wave
from pathlib import Path

import numpy as np

from config import DEFAULT_SPEED, NARRATION_DIR, SR, TTS_LANG, TTS_STEPS, VOICE

# TTS-only pronunciation map (screen text is never changed here).
SAY_MAP = {
    "टाइम ट्रैवलर": "टाइम ट्रैवलर",
}


def say_map(text: str) -> str:
    for k, v in SAY_MAP.items():
        text = text.replace(k, v)
    return text


def write_wav(path: Path, x: np.ndarray, sr: int = SR) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(sr)
        f.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def resample_linear(x: np.ndarray, sr_in: int, sr_out: int) -> np.ndarray:
    if sr_in == sr_out:
        return x
    n_out = int(round(len(x) * sr_out / sr_in))
    return np.interp(np.linspace(0, len(x) - 1, n_out), np.arange(len(x)), x)


def narrate(items, force: bool = False) -> dict:
    """items: [{id, say, voice, speed}] -> {id: speech_seconds}."""
    NARRATION_DIR.mkdir(parents=True, exist_ok=True)
    cache_path = NARRATION_DIR / "_cache.json"
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
    tts = None
    styles = {}
    out = {}
    for s in items:
        say = (s.get("say") or "").strip()
        if not say:
            out[s["id"]] = 0.0
            continue
        voice = s.get("voice", VOICE)
        speed = float(s.get("speed", DEFAULT_SPEED))
        key = hashlib.sha1(json.dumps([say, voice, round(speed, 3), TTS_LANG, TTS_STEPS]).encode("utf-8")).hexdigest()
        wav_path = NARRATION_DIR / f"{s['id']}.wav"
        if not force and cache.get(s["id"], {}).get("key") == key and wav_path.exists():
            out[s["id"]] = cache[s["id"]]["speech"]
            print(f"  narration {s['id']}: cached {out[s['id']]:.2f}s")
            continue
        if tts is None:
            from supertonic import TTS
            # Local runs use the already-cached Supertonic 3 model; on a fresh
            # machine (e.g. Colab) set EP02_TTS_AUTODOWNLOAD=1 to fetch it.
            auto = os.environ.get("EP02_TTS_AUTODOWNLOAD", "0") == "1"
            tts = TTS(auto_download=auto)
        sr_native = int(tts.sample_rate)
        if voice not in styles:
            styles[voice] = tts.get_voice_style(voice)
        started = time.time()
        wav, _rep = tts.synthesize(say, voice_style=styles[voice], total_steps=TTS_STEPS,
                                   speed=speed, lang=TTS_LANG)
        x = np.asarray(wav, dtype=np.float32).reshape(-1).astype(np.float64)
        peak = float(np.abs(x).max()) or 1.0
        idx = np.flatnonzero(np.abs(x) > max(peak * 0.02, 0.0015))
        if len(idx):
            a = max(0, idx[0] - int(0.05 * sr_native))
            b = min(len(x), idx[-1] + int(0.08 * sr_native))
            x = x[a:b]
        x = x / (np.abs(x).max() or 1.0) * 0.88
        y = resample_linear(x, sr_native, SR)
        f = int(0.012 * SR)
        if len(y) > 2 * f:
            y[:f] *= np.linspace(0, 1, f)
            y[-f:] *= np.linspace(1, 0, f)
        write_wav(wav_path, y)
        out[s["id"]] = round(len(y) / SR, 3)
        cache[s["id"]] = {"key": key, "speech": out[s["id"]], "voice": voice, "say": say,
                          "speed": round(speed, 3), "lang": TTS_LANG, "steps": TTS_STEPS}
        cache_path.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"  narration {s['id']}: {voice} {out[s['id']]:.2f}s ({time.time() - started:.1f}s synth)")
    return out
