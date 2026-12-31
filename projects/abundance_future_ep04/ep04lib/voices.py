"""M2 - generate the 72 spoken lines with Supertonic 3 (lang hi).

Rules implemented (EP04_AUDIO_DIRECTION.md):
  * voices/speeds exactly from EP04_PRODUCTION_SPEC.json; never above 1.20
  * trim the tail only below -50 dBFS and keep at least 250 ms after the last
    sample above that threshold
  * 48 kHz mono PCM WAV for the voice file (dialogue stem centres it in stereo)
  * every line is reported: raw duration, final duration, tail length, pass/fail
  * optional TTS-only pronunciation map (on-screen text is never changed)
"""
from __future__ import annotations

import json
import sys
import time
from array import array
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import BUILD, SR, VOICES, dump_json, load_spec  # noqa: E402

TAIL_THRESHOLD_DBFS = -50.0
TAIL_KEEP_S = 0.250

# TTS-only pronunciation fixes. Keys are line IDs. On-screen text stays unchanged.
TTS_OVERRIDES: dict[str, str] = {
    # The year is read as grouped Hindi words; digits alone can be read as a
    # single large cardinal. S09_04 already spells the groups out, so no change.
}

_VOICE_CACHE = {}


def _engine():
    if "tts" not in _VOICE_CACHE:
        from supertonic import TTS
        tts = TTS(model="supertonic-3", auto_download=False)
        _VOICE_CACHE["tts"] = tts
        _VOICE_CACHE["styles"] = {name: tts.get_voice_style(name)
                                  for name in ("F5", "M1", "M2", "M3", "M4", "M5")}
    return _VOICE_CACHE["tts"], _VOICE_CACHE["styles"]


def to_48k(samples: np.ndarray, rate: int) -> np.ndarray:
    x = np.asarray(samples, dtype=np.float64).reshape(-1)
    if rate != SR:
        g = np.gcd(rate, SR)
        x = resample_poly(x, SR // g, rate // g)
    return x


def trim_tail(x: np.ndarray, sr: int = SR) -> tuple[np.ndarray, dict]:
    """Trim trailing material below -50 dBFS, keeping >= 250 ms after the last
    sample above that threshold. Returns (trimmed, measurements)."""
    raw_len = len(x)
    thr = 10.0 ** (TAIL_THRESHOLD_DBFS / 20.0)
    above = np.flatnonzero(np.abs(x) > thr)
    if len(above) == 0:
        # silent line: never trim, report fail
        return x, {"raw_s": raw_len / sr, "final_s": raw_len / sr, "tail_s": 0.0,
                   "last_above_s": 0.0, "pass": False, "reason": "silent"}
    last = int(above[-1])
    keep = min(raw_len, last + int(round(TAIL_KEEP_S * sr)))
    trimmed = x[:keep].copy()
    final_len = len(trimmed)
    tail_s = (raw_len - final_len) / sr
    ok = final_len >= last + 1 and (final_len - 1 - last) >= int(round(TAIL_KEEP_S * sr)) - 1
    return trimmed, {"raw_s": raw_len / sr, "final_s": final_len / sr,
                     "tail_s": tail_s, "last_above_s": (last + 1) / sr,
                     "pass": bool(ok), "reason": "ok" if ok else "kept less than 250 ms"}


def synthesize_line(tts, styles, text: str, voice: str, speed: float) -> tuple[np.ndarray, int]:
    wav, _dur = tts.synthesize(text, voice_style=styles[voice], lang="hi",
                               speed=float(speed), total_steps=8)
    return np.asarray(wav, dtype=np.float64).reshape(-1), int(tts.sample_rate)


def generate(force: bool = False, only: list[str] | None = None) -> dict:
    spec = load_spec()
    VOICES.mkdir(parents=True, exist_ok=True)
    meta_path = VOICES / "_voices.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}

    voices = spec["voices"]
    lines = spec["lines"]
    tts = None
    t0 = time.time()
    for i, line in enumerate(lines):
        lid = line["id"]
        if only and lid not in only:
            continue
        v = voices[line["speaker"]]
        speed = float(v["speed"])
        if speed > 1.20:
            raise ValueError(f"{lid}: speed {speed} exceeds 1.20")
        say = TTS_OVERRIDES.get(lid, line["text"])
        wav_path = VOICES / f"{lid}.wav"
        if wav_path.exists() and not force and lid in meta and meta[lid].get("say") == say \
                and meta[lid].get("voice") == v["voice"] and meta[lid].get("speed") == speed:
            continue
        if tts is None:
            tts, styles = _engine()
        raw, rate = synthesize_line(tts, styles, say, v["voice"], speed)
        x = to_48k(raw, rate)
        # light DC removal only; no level/spectral shaping
        x = x - float(np.mean(x))
        if float(np.max(np.abs(x))) < 10 ** (-60 / 20):
            raise RuntimeError(f"{lid}: synthesized silence")
        trimmed, m = trim_tail(x)
        # peak-normalise only if clipping risk (speech lines ~ -3 dBFS ceiling)
        peak = float(np.max(np.abs(trimmed))) or 1.0
        if peak > 0.98:
            trimmed = trimmed * (0.98 / peak)
        data = np.clip(trimmed, -1.0, 1.0)
        sf.write(wav_path, data, SR, subtype="PCM_16")
        meta[lid] = {
            "id": lid, "shot": line["shot"], "speaker": line["speaker"],
            "voice": v["voice"], "speed": speed, "text": line["text"], "say": say,
            "pause_after_s": float(line.get("pause_after_s", 0.0)),
            "raw_s": round(m["raw_s"], 4), "final_s": round(m["final_s"], 4),
            "tail_trim_s": round(m["tail_s"], 4),
            "last_above_s": round(m["last_above_s"], 4),
            "tail_pass": m["pass"], "peak": round(float(np.max(np.abs(data))), 4),
            "tail_threshold_dbfs": TAIL_THRESHOLD_DBFS, "tail_keep_ms": int(TAIL_KEEP_S * 1000),
        }
        print(f"[voice] {i+1:02d}/{len(lines)} {lid} {v['voice']}@{speed} "
              f"raw={m['raw_s']:.2f}s final={m['final_s']:.2f}s trim={m['tail_s']:.3f}s "
              f"pass={m['pass']}", flush=True)
        if (i + 1) % 6 == 0:
            dump_json(meta_path, meta)
    dump_json(meta_path, meta)
    # report
    rows = [meta[l["id"]] for l in lines if l["id"] in meta]
    total = sum(r["final_s"] for r in rows)
    report = {
        "engine": "Supertonic 3 (lang=hi, total_steps=8)",
        "line_count": len(rows), "expected_lines": len(lines),
        "total_spoken_s": round(total, 3),
        "tail_threshold_dbfs": TAIL_THRESHOLD_DBFS, "tail_keep_ms": int(TAIL_KEEP_S * 1000),
        "all_tail_pass": all(r["tail_pass"] for r in rows),
        "human_end_word_listen": "NOT RUN (requires a human listener; every line ends with >=250 ms above -50 dBFS kept)",
        "generated_s": round(time.time() - t0, 1),
        "lines": rows,
    }
    dump_json(BUILD / "audio_report.json", report)
    return report


if __name__ == "__main__":
    force = "--force" in sys.argv
    only = [a for a in sys.argv[1:] if not a.startswith("--")] or None
    rep = generate(force=force, only=only)
    print(f"TOTAL spoken {rep['total_spoken_s']:.1f}s over {rep['line_count']}/{rep['expected_lines']} lines; "
          f"all tail pass={rep['all_tail_pass']}")
