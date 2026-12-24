from __future__ import annotations
import json
from pathlib import Path
from typing import List

from .timeline import Segment


def _srt_time(t: float) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_srt(segments: List[Segment], path: str):
    subs = [s for s in segments if not s.keyword and s.subtitle_hi.strip()]
    lines = []
    for i, s in enumerate(subs, start=1):
        lines.append(str(i))
        lines.append(f"{_srt_time(s.start)} --> {_srt_time(s.end)}")
        lines.append(s.subtitle_hi)
        if s.subtitle_en:
            lines.append(s.subtitle_en.upper())
        lines.append("")
    Path(path).write_text("\n".join(lines), encoding="utf-8")


def write_transcript(segments: List[Segment], path: str):
    lines = []
    for s in segments:
        if s.keyword:
            continue
        lines.append(f"[{s.start:05.2f} – {s.end:05.2f}]  {s.subtitle_hi}")
        if s.subtitle_en:
            lines.append(f"                   {s.subtitle_en.upper()}")
        lines.append("")
    Path(path).write_text("\n".join(lines), encoding="utf-8")


def write_timing(segments: List[Segment], path: str, total_duration: float):
    data = {
        "total_duration": round(total_duration, 4),
        "subtitle_timing": "segment-level from actual TTS durations",
        "segments": [
            {
                "key": s.key,
                "start": round(s.start, 4),
                "end": round(s.end, 4),
                "type": "keyword" if s.keyword else "narration",
                "keyword": s.keyword,
                "keyword_color": s.keyword_color,
                "text_hi": s.subtitle_hi,
                "text_en": s.subtitle_en,
            }
            for s in segments
        ],
    }
    Path(path).write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )