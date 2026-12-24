from __future__ import annotations
import os
import shutil
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import List, Dict

import numpy as np
import soundfile as sf


@dataclass
class TTSResult:
    wav_path: str
    duration: float
    sample_rate: int
    segments: List[Dict]  # [{"key","start","end","text_hi","text_en"}]


class TTSAdapter(ABC):
    @abstractmethod
    def synthesize_segments(self, script: List[Dict], out_dir: str) -> TTSResult:
        ...


class SupertonicAdapter(TTSAdapter):
    def __init__(
        self,
        language: str = "hi",
        voice: str = "M1",
        total_steps: int = 8,
        speed: float = 1.0,
        auto_download: bool = True,
        cache_dir: str | None = None,
    ):
        self.language = language
        self.voice = voice
        self.total_steps = total_steps
        self.speed = speed
        self.auto_download = auto_download
        self.cache_dir = cache_dir

        try:
            from supertonic import TTS
        except ImportError as e:
            raise RuntimeError(
                "未安装 supertonic。请运行：pip install supertonic。"
                "首次合成会自动下载约 305 MB 模型到 ~/.cache/supertonic/。"
            ) from e

        self._tts = TTS(auto_download=auto_download)
        self._style = self._tts.get_voice_style(voice_name=voice)

        # 显式检查 Hindi 支持（Supertonic 3 支持 31 种语言，包含 hi）
        supported = getattr(self._tts, "supported_languages", None)
        if supported is not None and language not in supported:
            raise RuntimeError(
                f"当前 Supertonic 模型不支持语言 '{language}'。"
                f"支持列表：{sorted(supported)}"
            )

    def _synthesize_one(self, text: str, out_path: str) -> float:
        wav, duration = self._tts.synthesize(
            text,
            voice_style=self._style,
            lang=self.language,
            total_steps=self.total_steps,
            speed=self.speed,
        )
        self._tts.save_audio(wav, out_path)
        return float(duration)

    def synthesize_segments(self, script: List[Dict], out_dir: str) -> TTSResult:
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)

        seg_paths: List[str] = []
        seg_durations: List[float] = []
        seg_texts: List[Dict] = []

        for i, item in enumerate(script):
            text_hi = item["text_hi"].strip()
            seg_path = str(out / f"seg_{i:02d}.wav")
            dur = self._synthesize_one(text_hi, seg_path)
            seg_paths.append(seg_path)
            seg_durations.append(dur)
            seg_texts.append(
                {
                    "key": item.get("key", f"s{i}"),
                    "text_hi": text_hi,
                    "text_en": item.get("text_en", ""),
                }
            )

        # 拼接，保留每段精确时长
        sr = None
        frames = []
        for p in seg_paths:
            data, sr_ = sf.read(p, dtype="float32")
            sr = sr_
            frames.append(data)
        concatenated = np.concatenate(frames, axis=0)
        master_path = str(out / "narration.wav")
        sf.write(master_path, concatenated, sr)

        # 用实际时长构造段级时间轴
        t = 0.0
        segments = []
        for st, dur in zip(seg_texts, seg_durations):
            segments.append(
                {
                    "key": st["key"],
                    "start": round(t, 4),
                    "end": round(t + dur, 4),
                    "text_hi": st["text_hi"],
                    "text_en": st["text_en"],
                }
            )
            t += dur

        return TTSResult(
            wav_path=master_path,
            duration=round(t, 4),
            sample_rate=sr,
            segments=segments,
        )


class DummyAdapter(TTSAdapter):
    """用于无声测试渲染管线；不下载模型。"""

    def synthesize_segments(self, script: List[Dict], out_dir: str) -> TTSResult:
        from pathlib import Path
        import numpy as np
        import soundfile as sf

        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        sr = 24000
        segments = []
        t = 0.0
        for i, item in enumerate(script):
            dur = max(1.5, len(item["text_hi"]) / 18.0)
            t0 = t
            t += dur
            segments.append(
                {
                    "key": item.get("key", f"s{i}"),
                    "start": round(t0, 3),
                    "end": round(t, 3),
                    "text_hi": item["text_hi"],
                    "text_en": item.get("text_en", ""),
                }
            )
        silence = np.zeros(int(t * sr), dtype="float32")
        master = str(out / "narration.wav")
        sf.write(master, silence, sr)
        return TTSResult(master, round(t, 3), sr, segments)