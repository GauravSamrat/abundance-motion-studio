"""Voice audition for the Hindi 'Wireless Charging' Short (single narrator).

Synthesizes the full Hindi narration with every open-voice candidate we can run
inside Colab, one voice at a time (never mixed), so the narrator can be picked
by ear before the 60s cut is assembled:

    Kokoro (Apache-2.0, CPU/light):
        hm_omega, hm_psi  (male)
        hf_alpha, hf_beta (female)
    Supertonic (current AMS default):
        M5 (Kabir), M1 (Arjun)

Each candidate speaks exactly the same locked 9-scene script. Latin tech words are
transliterated to Devanagari only for Kokoro, because Kokoro's Hindi phonemizer
is eSpeak-based and reads Latin words unreliably.

Run on Colab (after the Kokoro setup in VOICE.md, i.e. cache/kokoro files exist):

    python scripts/wireless_voice_audition.py kokoro
    python scripts/wireless_voice_audition.py supertonic
    python scripts/wireless_voice_audition.py all

Outputs under cache/voice_audition/wireless/ (not committed):
    <voice_id>/scene_1.wav ... scene_9.wav
    full_<voice_id>.wav      (all 9 lines, 0.35s gaps)
    report.txt               (durations vs locked scene slots, RMS, peaks)
"""
from __future__ import annotations

import os
import re
import sys
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

SR = 48000
OUT = Path(os.environ.get("AMS_AUDITION_OUT", str(ROOT / "cache" / "voice_audition" / "wireless")))

# (scene_id, scene_slot_seconds, narration line)
# Same lines as projects/wireless_hi_script.txt once the full cut is built.
SCENE_LINES: list[tuple[int, float, str]] = [
    (1, 3.0, "Paper बीच में है। फिर भी phone charge?"),
    (2, 6.0, "Twist ये है, pad तो plug से connected है। फिर phone तक power बिना wire कैसे पहुँचती है?"),
    (3, 7.0, "Pad में copper coil है। इसमें AC current तेज़ी से दिशा बदलता रहता है।"),
    (4, 7.0, "Current बदलता है, तो आसपास magnetic field भी बदलता है। दिखता नहीं, पर यही असली तरीका है।"),
    (5, 7.0, "Phone में दूसरी coil है। बदलता magnetic field उसमें AC current बनाता है। यही induction है!"),
    (6, 7.0, "एक myth clear करें। Wi-Fi नहीं, Bluetooth नहीं। बिजली हवा में नहीं उड़ रही। ये magnetic field का काम है।"),
    (7, 7.0, "Coil में AC बनती है, पर battery को DC चाहिए। Phone का circuit AC को DC में बदल देता है।"),
    (8, 7.0, "Coils सही align हों, तो charging बेहतर होती है। Phone खिसके, तो charging घट सकती है। कुछ energy heat बनती है।"),
    (9, 9.0, "तो ये है इंडक्शन! आपका charger कौन सा — तार वाला 1, बिना तार 2? पसंद आई तो like करो, subscribe करो! अगली video जल्दी आ रही है!"),
]

# ------------------------------------------------------------------ candidates
KOKORO_VOICES = {
    "kokoro_hm_omega": "hm_omega",
    "kokoro_hm_psi": "hm_psi",
    "kokoro_hf_alpha": "hf_alpha",
    "kokoro_hf_beta": "hf_beta",
}
SUPERTONIC_VOICES = {
    "supertonic_m5": "M5",
    "supertonic_m1": "M1",
}

# Latin tech words -> Devanagari for Kokoro's eSpeak Hindi phonemizer.
# Longest keys first so "charger" wins over "charge" and "coils" over "coil".
_KOKORO_WORDS = {
    "Bluetooth": "ब्लूटूथ",
    "induction": "इंडक्शन",
    "connected": "कनेक्टेड",
    "Magnetic": "मैग्नेटिक",
    "magnetic": "मैग्नेटिक",
    "charging": "चार्जिंग",
    "charger": "चार्जर",
    "battery": "बैटरी",
    "circuit": "सर्किट",
    "current": "करंट",
    "Current": "करंट",
    "copper": "कॉपर",
    "energy": "एनर्जी",
    "charge": "चार्ज",
    "Phone": "फोन",
    "phone": "फोन",
    "field": "फील्ड",
    "Coils": "कॉइल्स",
    "coils": "कॉइल्स",
    "coil": "कॉइल",
    "Coil": "कॉइल",
    "Wi-Fi": "वाई-फाई",
    "Paper": "पेपर",
    "Twist": "ट्विस्ट",
    "clear": "क्लियर",
    "align": "अलाइन",
    "power": "पावर",
    "myth": "मिथ",
    "heat": "हीट",
    "subscribe": "सब्सक्राइब",
    "video": "वीडियो",
    "Like": "लाइक",
    "like": "लाइक",
    "Pad": "पैड",
    "pad": "पैड",
    "AC": "एसी",
    "DC": "डीसी",
}
_KOKORO_RE = re.compile(r"\b(" + "|".join(
    re.escape(k) for k in sorted(_KOKORO_WORDS, key=len, reverse=True)) + r")\b")


def kokoro_text(say: str) -> str:
    """Latin tech words -> Devanagari, digits -> words, dash -> comma pause."""
    out = _KOKORO_RE.sub(lambda m: _KOKORO_WORDS[m.group(1)], say)
    out = out.replace("2 ", "दो ").replace("—", ", ").replace("--", ", ")
    out = re.sub(r"\b1\b", "एक", out)
    out = re.sub(r"\b2\b", "दो", out)
    return out


# --------------------------------------------------------------------- helpers
def trim_edges(arr: np.ndarray, thresh: float = 0.004, pad: float = 0.03) -> np.ndarray:
    if not len(arr):
        return arr
    loud = np.flatnonzero(np.abs(arr) > thresh)
    if not len(loud):
        return arr
    p = int(pad * SR)
    return arr[max(0, loud[0] - p):min(len(arr), loud[-1] + p + 1)]


def write_wav(path: Path, arr: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = np.clip(np.round(arr * 32767.0), -32768, 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def level_normalize(arr: np.ndarray, target_peak: float = 0.89) -> np.ndarray:
    peak = float(np.max(np.abs(arr))) if len(arr) else 0.0
    if peak > 1e-6:
        arr = arr * (target_peak / peak)
    return arr


# ------------------------------------------------------------------ synthesis
def synth_kokoro(text: str, voice: str, holder: dict) -> np.ndarray:
    from tts import KokoroCPU
    if holder.get("kokoro") is None:
        holder["kokoro"] = KokoroCPU()
    raw = holder["kokoro"].synthesize(text, "hindi", voice, 150, 50)
    arr = np.asarray(raw, dtype=np.float32) / 32768.0
    return trim_edges(arr)


def synth_supertonic(text: str, voice: str, holder: dict) -> np.ndarray:
    from ep03_tts_probe import synth
    arr = synth("hi", text, voice, holder, speed=1.05)
    return trim_edges(np.asarray(arr, dtype=np.float32))


def run_voice(voice_id: str, provider: str, voice: str, report: list[str]) -> None:
    holder: dict = {"tts": None, "kokoro": None}
    out_dir = OUT / voice_id
    full = np.zeros(int(0.2 * SR), dtype=np.float32)
    total_speech = 0.0
    print(f"\n=== {voice_id} ({provider} / {voice}) ===", flush=True)
    report.append(f"\n[{voice_id}] provider={provider} voice={voice}")
    for scene_no, slot, say in SCENE_LINES:
        text = kokoro_text(say) if provider == "kokoro" else say
        arr = synth_kokoro(text, voice, holder) if provider == "kokoro" \
            else synth_supertonic(text, voice, holder)
        arr = level_normalize(arr)
        write_wav(out_dir / f"scene_{scene_no}.wav", arr)
        dur = len(arr) / SR
        total_speech += dur
        rms = float(np.sqrt(np.mean(arr ** 2))) if len(arr) else 0.0
        # Kokoro speaks the Devanagari transliteration, so show it once here.
        report.append(
            f"  S{scene_no} {dur:5.2f}s / slot {slot:4.1f}s  rms={rms:.3f}  "
            f"{'OVER' if dur > slot - 0.25 else 'ok  '} | {text}")
        print(f"  S{scene_no} {dur:5.2f}s (slot {slot:.1f}s) {'OVER' if dur > slot - 0.25 else 'ok'}",
              flush=True)
        full = np.concatenate([full, arr, np.zeros(int(0.35 * SR), dtype=np.float32)])
    write_wav(OUT / f"full_{voice_id}.wav", full)
    report.append(f"  speech total {total_speech:.2f}s, full clip {len(full) / SR:.2f}s, "
                  f"locked script")


def main(argv: list[str]) -> int:
    which = (argv[0] if argv else "all").lower()
    if which not in ("all", "kokoro", "supertonic"):
        raise SystemExit("usage: wireless_voice_audition.py [all|kokoro|supertonic]")
    OUT.mkdir(parents=True, exist_ok=True)
    report: list[str] = [
        "Wireless Charging Hindi - single-narrator voice audition",
        "Script: same locked lines for every voice.",
        "Listen to full_<voice>.wav; scene_N.wav are the per-scene takes.",
    ]
    if which in ("all", "kokoro"):
        for vid, v in KOKORO_VOICES.items():
            run_voice(vid, "kokoro", v, report)
    if which in ("all", "supertonic"):
        for vid, v in SUPERTONIC_VOICES.items():
            run_voice(vid, "supertonic", v, report)
    (OUT / "report.txt").write_text("\n".join(report) + "\n", encoding="utf-8")
    print(f"\nwritten: {OUT / 'report.txt'}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
