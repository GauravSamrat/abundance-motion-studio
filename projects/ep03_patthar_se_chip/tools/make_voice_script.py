"""Build the Ep 3 voice_script.json for Abundance Sound Studio V4.

Reads dialogue lines from ../episode.json and writes a valid V4 voice script
(``script_version: 1``) with two Hindi cast members:

* Ratta  -> Supertonic "M1" (brightest male audition), speed 1.05
* Khurach -> Supertonic "M4" (distinct male timbre; a light +3 semitone FX is
  applied later in the audio mix, see make_ep03_audio.py)

Usage:  py -3.11 tools/make_voice_script.py
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EPISODE = ROOT / "episode.json"
OUT = ROOT / "audio" / "voice_script.json"

CAST = [
    {
        "speaker_id": "spk_ratta",
        "name": "Ratta",
        "gender": "male",
        "language": "hi",
        "provider_id": "supertonic",
        "voice_id": "M1",
        "speed": 1.05,
        "pitch_hz": 0,
        "volume_percent": 0,
    },
    {
        "speaker_id": "spk_khurach",
        "name": "Khurach",
        "gender": "male",
        "language": "hi",
        "provider_id": "supertonic",
        "voice_id": "M4",
        "speed": 1.0,
        "pitch_hz": 0,
        "volume_percent": 0,
    },
]


def main() -> int:
    episode = json.loads(EPISODE.read_text(encoding="utf-8"))
    segments = []
    for segment in episode["segments"]:
        for line in segment.get("dialogue", []):
            segments.append(
                {
                    "segment_id": line["id"],
                    "speaker_id": line["speaker"],
                    "text": line["devanagari"],
                    "language": "hi",
                    "speed": line.get("speed"),  # absolute override; None uses the cast default
                    "pitch_hz": None,
                    "volume_percent": None,
                    "emotion": None,
                    "audio": None,
                }
            )
    script = {
        "script_version": 1,
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "cast": CAST,
        "segments": segments,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(script, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"voice script: {OUT} ({len(segments)} segments, {len(CAST)} speakers)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
