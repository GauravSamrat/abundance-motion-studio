"""Re-time the Ep 3 episode from the measured voice clips.

Blueprint timings are targets: voices are generated first, then each clip is
measured and the segment lengths are adjusted so every line fits with a short
breathing tail. Writes ``../episode_timed.json`` (the blueprint ``episode.json``
stays untouched) and prints an overflow report.

Usage:  py -3.11 tools/retime_episode.py
"""
from __future__ import annotations

import json
import math
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EPISODE = ROOT / "episode.json"
SCRIPT = ROOT / "audio" / "voice_script.json"
OUT = ROOT / "episode_timed.json"
TAIL = 0.22
MIN_CAPTION_TAIL = 0.35


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as handle:
        return handle.getnframes() / float(handle.getframerate())


def ceil_tenth(value: float) -> float:
    return math.ceil(round(value * 10.0, 6)) / 10.0


def main() -> int:
    episode = json.loads(EPISODE.read_text(encoding="utf-8"))
    script = json.loads(SCRIPT.read_text(encoding="utf-8"))
    audio_by_id = {seg["segment_id"]: seg.get("audio") or {} for seg in script["segments"]}
    cast = {member["speaker_id"]: member for member in script["cast"]}
    library_audio = ROOT / "audio" / "library" / "audio"

    cursor = 0.0
    total_speech = 0.0
    report = []
    for segment in episode["segments"]:
        blueprint_len = float(segment["end"]) - float(segment["start"])
        last_end = 0.0
        lines = []
        for line in segment.get("dialogue", []):
            audio = audio_by_id.get(line["id"], {})
            filename = audio.get("filename")
            if not filename:
                raise SystemExit(f"line {line['id']} has no generated audio mapping")
            wav_path = library_audio / filename
            duration = wav_duration(wav_path)
            total_speech += duration
            at = float(line["at"])
            end_rel = at + duration
            last_end = max(last_end, end_rel)
            member = cast[line["speaker"]]
            lines.append({
                **line,
                "at": round(at, 3),
                "duration": round(duration, 3),
                "end_rel": round(end_rel, 3),
                "audio_file": str(wav_path),
                "audio_asset_id": audio.get("asset_id"),
                "voice_id": member["voice_id"],
                "speed": line.get("speed", member["speed"]),
            })
        captions = []
        caption_limit = 0.0
        for caption in segment.get("captions", []):
            caption_limit = max(caption_limit, float(caption["at"]) + float(caption["duration"]) + MIN_CAPTION_TAIL)
            captions.append(dict(caption))
        required = max(blueprint_len, last_end + TAIL, caption_limit, 2.0)
        length = ceil_tenth(required)
        start = round(cursor, 3)
        end = round(cursor + length, 3)
        cursor += length
        timed = {
            **segment,
            "blueprint_start": segment["start"],
            "blueprint_end": segment["end"],
            "start": start,
            "end": end,
            "duration": round(length, 3),
            "extended_by": round(length - blueprint_len, 3),
            "dialogue": lines,
            "captions": captions,
        }
        episode["segments"][episode["segments"].index(segment)] = timed
        report.append((segment["id"], blueprint_len, length, last_end, round(length - blueprint_len, 2)))

    episode["retimed"] = {
        "source": "audio/voice_script.json + audio/library/audio",
        "tail_seconds": TAIL,
        "blueprint_duration": round(sum(r[1] for r in report), 2),
        "timed_duration": round(cursor, 2),
        "total_speech_seconds": round(total_speech, 2),
    }
    OUT.write_text(json.dumps(episode, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"{'seg':4s} {'blueprint':>9s} {'timed':>7s} {'last_line':>9s} {'delta':>6s}")
    for seg_id, bp, length, last_end, delta in report:
        flag = "  <- extended" if delta > 0 else ""
        print(f"{seg_id:4s} {bp:9.1f} {length:7.1f} {last_end:9.2f} {delta:+6.2f}{flag}")
    print(f"timed total: {cursor:.2f}s  (blueprint {sum(r[1] for r in report):.2f}s, speech {total_speech:.2f}s)")
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
