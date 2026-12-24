"""Build Chip to Atom Scene 01: Hindi narration + Studio project JSON.

Run (repo root, project venv with supertonic + soundfile):
    & "custom_clips\\02_copper_current\\.venv\\Scripts\\python.exe" scripts\\build_chip_to_atom.py

Outputs:
    projects/chip_to_atom_s01_narration.wav
    projects/chip_to_atom_s01.json
    projects/chip_to_atom_s01_draft.json
    projects/chip_to_atom_s01.txt
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from validator import validate_project  # noqa: E402
from voice_audio import decode_voice  # noqa: E402

OUT_DIR = ROOT / "projects"
CACHE_DIR = ROOT / "cache" / "chip_tts"
FPS = 30
SR = 48000
DURATION = 20.0
VOICE = "M1"

# Beats in src/scenes/cinematic_s01.py:
#   0.0 hook text -> 2.0 scan wipe -> 5.8 battery card -> 10.0 wake chip
#   11.0 chip card -> 15.0 push inside -> 16.2 ON/OFF -> 18.6 title -> 20.0 fade
LINES = [
    {
        "start": 0.25,
        "speed": 1.05,
        "say": "आपके फ़ोन के अंदर बिजली आती कहाँ से है?",
        "text": "Aapke phone ke andar bijli aati kahan se hai?",
    },
    {
        "start": 3.0,
        "speed": 1.08,
        "say": "चलिए, फ़ोन खोलकर देखते हैं!",
        "text": "Chaliye, phone kholkar dekhte hain!",
    },
    {
        "start": 5.85,
        "speed": 1.08,
        "say": "पहले बैटरी — यहाँ केमिकल एनर्जी, इलेक्ट्रिक एनर्जी बनती है।",
        "text": "Pehle battery — yahan chemical energy, electric energy banti hai.",
    },
    {
        "start": 10.7,
        "speed": 1.08,
        "say": "फिर आती है चिप — फ़ोन का दिमाग़, जिसमें अरबों ट्रांज़िस्टर हैं।",
        "text": "Phir aati hai chip — phone ka dimaag, jismein arabon transistor hain.",
    },
    {
        "start": 15.05,
        "speed": 1.15,
        "say": "और हर ट्रांज़िस्टर सिर्फ़ एक स्विच है — ऑन या ऑफ़।",
        "text": "Aur har transistor sirf ek switch hai — ON ya OFF.",
    },
    {
        "start": 18.1,
        "speed": 1.3,
        "say": "चिप से एटम तक — अंदर चलते हैं!",
        "text": "Chip se atom tak — andar chalte hain!",
    },
]


def trim_silence(arr, threshold=0.010, pad=0.05):
    idx = np.where(np.abs(arr) > threshold)[0]
    if len(idx) == 0:
        return arr
    a = max(0, int(idx[0]) - int(pad * SR))
    b = min(len(arr), int(idx[-1]) + int(pad * SR))
    return arr[a:b]


def synthesize(line, tts_holder):
    params = f"supertonic3|{VOICE}|hi|steps=14|speed={line['speed']}|{line['say']}"
    key = hashlib.sha1(params.encode("utf-8")).hexdigest()[:16]
    raw = CACHE_DIR / f"{key}_{VOICE}.wav"
    if not raw.is_file():
        if tts_holder.get("tts") is None:
            from supertonic import TTS

            tts_holder["tts"] = TTS(auto_download=False)
        tts = tts_holder["tts"]
        style = tts.get_voice_style(VOICE)
        wav, _dur = tts.synthesize(
            line["say"], voice_style=style, lang="hi",
            total_steps=14, speed=line["speed"],
        )
        tts.save_audio(wav, str(raw))
        print("TTS new :", VOICE, "|", line["text"][:52])
    else:
        print("TTS cache:", VOICE, "|", line["text"][:52])
    pcm = decode_voice(raw, {"eq": True, "compression": True,
                             "normalize": True, "limit": True})
    arr = np.asarray(pcm, dtype=np.float32) / 32768.0
    arr = trim_silence(arr)
    n = min(len(arr) // 2, int(0.012 * SR))
    if n > 0:
        ramp = np.linspace(0.0, 1.0, n, dtype=np.float32)
        arr[:n] *= ramp
        arr[-n:] *= ramp[::-1]
    return arr


def build():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    tts_holder = {"tts": None}
    total_samples = int(round(DURATION * SR))
    narration = np.zeros(total_samples, dtype=np.float32)
    rows = ["Chip to Atom - Scene 01 (Hindi narration, Hinglish on-screen)",
            "20.0 s | 1080x1920 @ 30 fps | voice M1", ""]
    cursor = 0.0
    for line in LINES:
        pcm = synthesize(line, tts_holder)
        dur = len(pcm) / SR
        start = max(float(line["start"]), cursor + 0.12)
        end = start + dur
        idx = int(round(start * SR))
        room = max(0, total_samples - idx)
        if room > 0:
            narration[idx:idx + min(room, len(pcm))] += pcm[:min(room, len(pcm))]
        cursor = end
        rows.append(f"[{start:5.2f}s - {min(end, DURATION):5.2f}s] {line['say']}")
        rows.append(f"                      {line['text']}")
        print(f"line {start:5.2f}-{end:5.2f} ({dur:.2f}s) | {line['text'][:46]}")

    peak = float(np.max(np.abs(narration))) if total_samples else 0.0
    if peak > 0.95:
        narration *= 0.95 / peak
    narration_path = OUT_DIR / "chip_to_atom_s01_narration.wav"
    sf.write(str(narration_path), narration, SR, subtype="PCM_16")
    print(f"narration: {narration_path.name} | last line ends {cursor:.2f}s | peak {peak:.3f}")

    tracks = [
        {"role": "music", "wav": "audio/ep01_nature.wav", "gain": 0.05},
        {"role": "narration", "wav": "chip_to_atom_s01_narration.wav"},
        {"role": "sfx", "wav": "audio/impact.wav", "start": 0.04, "gain": 0.16},
        {"role": "sfx", "wav": "audio/whoosh.wav", "start": 1.7, "gain": 0.12},
        {"role": "sfx", "wav": "audio/whoosh.wav", "start": 5.5, "gain": 0.18},
        {"role": "sfx", "wav": "audio/whoosh.wav", "start": 10.7, "gain": 0.2},
        {"role": "sfx", "wav": "audio/impact.wav", "start": 11.0, "gain": 0.14},
        {"role": "sfx", "wav": "audio/whoosh.wav", "start": 14.95, "gain": 0.24},
        {"role": "sfx", "wav": "audio/whoosh.wav", "start": 18.25, "gain": 0.18},
        {"role": "sfx", "wav": "audio/impact.wav", "start": 18.6, "gain": 0.24},
    ]

    project = {
        "uss_version": "0.1",
        "project": {
            "name": "Chip to Atom | Scene 01 - Hook (16:9)",
            "width": 1920,
            "height": 1080,
            "fps": FPS,
            "output": "chip_to_atom_s01.mp4",
        },
        "brand": {
            "background": "#F2F6FA",
            "foreground": "#0F172A",
            "accent": "#087E9A",
        },
        "scenes": [
            {
                "id": "chip-to-atom-s01",
                "template": "cinematic_s01",
                "duration": DURATION,
                "title": "CHIP SE ATOM TAK",
            }
        ],
        "audio": {
            "ducking": {"duck_gain": 0.35, "attack": 0.06, "release": 0.5},
            "tracks": tracks,
        },
    }
    validate_project(project, OUT_DIR)

    draft = json.loads(json.dumps(project))
    draft["project"].update(
        name="Chip to Atom | Scene 01 Draft (16:9)",
        width=960,
        height=540,
        output="chip_to_atom_s01_draft.mp4",
    )

    (OUT_DIR / "chip_to_atom_s01.json").write_text(
        json.dumps(project, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT_DIR / "chip_to_atom_s01_draft.json").write_text(
        json.dumps(draft, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT_DIR / "chip_to_atom_s01.txt").write_text(
        "\n".join(rows).strip() + "\n", encoding="utf-8")
    print("wrote:", OUT_DIR / "chip_to_atom_s01.json")
    print("wrote:", OUT_DIR / "chip_to_atom_s01_draft.json")
    print("wrote:", OUT_DIR / "chip_to_atom_s01.txt")


if __name__ == "__main__":
    build()
