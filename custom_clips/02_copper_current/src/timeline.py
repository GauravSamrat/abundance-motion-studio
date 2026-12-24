from __future__ import annotations
from dataclasses import dataclass
from typing import List


@dataclass(frozen=True)
class Segment:
    key: str
    start: float
    end: float
    keyword: str | None = None
    keyword_color: str | None = None  # "gold" | "blue"
    subtitle_hi: str = ""
    subtitle_en: str = ""


def build_timeline(total_duration: float, narration_segments: List[dict]) -> List[Segment]:
    """
    narration_segments: [{"key": "s1", "start": 0.0, "end": 2.8, "text_hi": "...", "text_en": "..."}]
    所有时间段来自实际 TTS 分段时长；不发明词级时间。
    """
    segs: List[Segment] = []
    for s in narration_segments:
        segs.append(
            Segment(
                key=s["key"],
                start=float(s["start"]),
                end=float(s["end"]),
                subtitle_hi=s.get("text_hi", ""),
                subtitle_en=s.get("text_en", ""),
            )
        )
    # 视觉 keyword 叠加（不依赖词级时间，按段级窗口显示）
    keyword_windows = [
        ("copper", 0.8, 3.0, "COPPER", "gold"),
        ("lattice", 3.0, 5.2, "ATOMIC LATTICE", "gold"),
        ("electrons", 5.2, 7.6, "DELOCALIZED ELECTRONS", "blue"),
        ("voltage", 7.6, 9.4, "VOLTAGE", "gold"),
        ("drift", 9.4, 11.4, "ELECTRON DRIFT", "blue"),
        ("current", 11.4, total_duration - 0.6, "ELECTRIC CURRENT", "gold"),
    ]
    for key, a, b, kw, color in keyword_windows:
        segs.append(
            Segment(
                key=f"kw_{key}",
                start=a,
                end=min(b, total_duration),
                keyword=kw,
                keyword_color=color,
            )
        )
    segs.sort(key=lambda x: x.start)
    return segs


def frame_timestamps(duration: float, fps: int) -> List[float]:
    n = int(round(duration * fps))
    return [i / fps for i in range(n)]