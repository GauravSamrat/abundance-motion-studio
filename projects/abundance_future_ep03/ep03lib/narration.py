"""Supertonic 3 narration with protection against clipped last words."""
import hashlib
import json
import os
import wave

import numpy as np

from common import NARRATION, SR, save_json

STEPS, SPEEDS = 8, (1.10, 1.04, 0.98)  # slow down only if the ending looks cut
TAIL_KEEP, TARGET_RMS = 0.22, 0.11


def write_wav(path, x):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def read_wav(path):
    with wave.open(str(path), "rb") as f:
        return np.frombuffer(f.readframes(f.getnframes()), "<i2").astype(np.float64) / 32768


def looks_cut(x, sr):
    """True if the raw model output is still loud in its last 30 ms."""
    tail = x[-int(.03 * sr):]
    return bool(np.sqrt(np.mean(tail ** 2)) > 0.18 * np.sqrt(np.mean(x ** 2)))


def clean(x, sr):
    """Trim only real silence (0.4 % of peak), keep a generous tail, never fade into speech."""
    loud = np.flatnonzero(np.abs(x) > np.abs(x).max() * 0.004)
    x = x[max(0, loud[0] - int(.05 * sr)): loud[-1] + 1]
    x = np.concatenate([x, np.zeros(int(TAIL_KEEP * sr))])
    x = np.interp(np.linspace(0, len(x) - 1, int(round(len(x) * SR / sr))), np.arange(len(x)), x)
    fade = int(.005 * SR)
    x[:fade] *= np.linspace(0, 1, fade)
    voiced = x[np.abs(x) > 0.02 * np.abs(x).max()]
    gain = TARGET_RMS / (np.sqrt(np.mean(voiced ** 2)) + 1e-9)
    return x * min(gain, 0.85 / np.abs(x).max())


def synthesize(shots, force=False):
    """One WAV per spoken shot, cached. Returns {shot_id: {seconds, speed, suspect}}."""
    NARRATION.mkdir(parents=True, exist_ok=True)
    cache_path = NARRATION / "_cache.json"
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
    tts, styles = None, {}
    for shot in shots:
        if not shot["narration"]:
            continue
        sid, voice, text = shot["id"], shot["voice"], shot["narration"].replace("—", ",")
        key = hashlib.sha1(json.dumps([text, voice, SPEEDS, STEPS]).encode()).hexdigest()
        path = NARRATION / f"{sid}.wav"
        if not force and cache.get(sid, {}).get("key") == key and path.exists():
            continue
        if tts is None:
            from supertonic import TTS
            tts = TTS(auto_download=os.environ.get("EP03_TTS_AUTODOWNLOAD") == "1")
        sr = int(tts.sample_rate)
        if voice not in styles:
            styles[voice] = tts.get_voice_style(voice)
        for speed in SPEEDS:
            raw, _ = tts.synthesize(text, voice_style=styles[voice], total_steps=STEPS, speed=speed, lang="hi")
            raw = np.asarray(raw, dtype=np.float64).reshape(-1)
            suspect = looks_cut(raw, sr)
            if not suspect:
                break
        x = clean(raw, sr)
        write_wav(path, x)
        cache[sid] = {"key": key, "seconds": round(len(x) / SR, 3), "speed": speed, "suspect": suspect}
        save_json(cache_path, cache)
        print(f"  {sid} {voice} {len(x) / SR:.2f}s speed {speed}{'  CHECK ENDING' if suspect else ''}")
    return cache
