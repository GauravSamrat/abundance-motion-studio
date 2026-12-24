from __future__ import annotations
import argparse
import json
import shutil
import sys
import time
from pathlib import Path

import yaml
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))

from src.config import load_config
from src.timeline import build_timeline, frame_timestamps
from src.tts_adapter import SupertonicAdapter, DummyAdapter
from src.visuals import render_frame
from src.subtitles import write_srt, write_transcript, write_timing
from src.audio_mixer import mix_audio, encode_mp4


NARRATION_SCRIPT = [
    {
        "key": "s1",
        "text_hi": "Ab socho, ek copper wire ke andar actually kya hota hai.",
        "text_en": "What actually happens inside a copper wire?",
    },
    {
        "key": "s2",
        "text_hi": "Copper ke atoms ek regular structure mein arranged hote hain.",
        "text_en": "Copper atoms form a regular lattice.",
    },
    {
        "key": "s3",
        "text_hi": "Inke kuch electrons kisi ek atom se tightly bound nahi rehte. "
                   "Ye delocalized electrons metal ke andar move kar sakte hain.",
        "text_en": "Some electrons are delocalized and free to move.",
    },
    {
        "key": "s4",
        "text_hi": "Jab wire ke across voltage apply hota hai, electrons ki random motion "
                   "ke saath ek net drift develop hota hai.",
        "text_en": "Voltage creates a net drift on top of random motion.",
    },
    {
        "key": "s5",
        "text_hi": "Isi organized net movement se electric current produce hota hai.",
        "text_en": "This net movement is electric current.",
    },
    {
        "key": "s6",
        "text_hi": "Yaad rakho, electron flow aur conventional current ki direction opposite hoti hai.",
        "text_en": "Electron flow is opposite to conventional current.",
    },
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--draft", action="store_true")
    parser.add_argument("--tts", choices=["supertonic", "dummy"], default=None)
    parser.add_argument("--no-render", action="store_true", help="只生成音频/字幕，不渲染帧")
    args = parser.parse_args()

    cfg = load_config(args.config)
    if args.draft:
        cfg["render"]["draft"] = True
        cfg["video"]["fps"] = 15
        cfg["video"]["duration_sec"] = 8.0
        cfg["video"]["bitrate"] = "2M"
    tts_engine = args.tts or cfg["tts"]["engine"]

    out_dir = Path(cfg["paths"]["output_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)
    frames_dir = Path(cfg["render"]["frame_cache_dir"])
    frames_dir.mkdir(parents=True, exist_ok=True)

    # ---------- 1. TTS ----------
    tts_cache = Path(cfg["tts"]["cache_dir"])
    tts_cache.mkdir(parents=True, exist_ok=True)
    narration_wav = tts_cache / "narration.wav"
    segments_cache = tts_cache / "segments.json"

    if tts_engine == "dummy":
        adapter = DummyAdapter()
    else:
        adapter = SupertonicAdapter(
            language=cfg["tts"]["language"],
            voice=cfg["tts"]["voice"],
            total_steps=cfg["tts"]["total_steps"],
            speed=cfg["tts"]["speed"],
            auto_download=cfg["tts"]["auto_download"],
            cache_dir=str(tts_cache),
        )

    # 简单缓存：如果 narration 已存在且非 draft，复用
    if narration_wav.exists() and segments_cache.exists() and not args.draft:
        tts_result = json.loads(segments_cache.read_text(encoding="utf-8"))
        print(f"[tts] 复用缓存：{narration_wav}")
    else:
        print(f"[tts] 使用引擎：{tts_engine}，语言：{cfg['tts']['language']}")
        res = adapter.synthesize_segments(NARRATION_SCRIPT, str(tts_cache))
        tts_result = {
            "wav_path": res.wav_path,
            "duration": res.duration,
            "sample_rate": res.sample_rate,
            "segments": res.segments,
        }
        segments_cache.write_text(
            json.dumps(tts_result, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    total_duration = float(tts_result["duration"])
    # 确保不低于目标下限，但不人为拉伸语音
    total_duration = max(total_duration, 8.0)
    print(f"[timeline] 实际音频时长：{total_duration:.2f}s")

    # ---------- 2. 时间线 + 字幕 ----------
    segments = build_timeline(total_duration, tts_result["segments"])
    write_srt(segments, str(out_dir / "subtitles.srt"))
    write_transcript(segments, str(out_dir / "transcript.txt"))
    write_timing(segments, str(out_dir / "timing.json"), total_duration)

    # ---------- 3. 渲染帧 ----------
    fps = cfg["video"]["fps"]
    timestamps = frame_timestamps(total_duration, fps)
    if not args.no_render:
        print(f"[render] {len(timestamps)} 帧 @ {fps} fps，draft={cfg['render']['draft']}")
        t0 = time.time()
        for i, ts in enumerate(timestamps):
            img = render_frame(
                timestamp=ts,
                total_duration=total_duration,
                segments=segments,
                width=cfg["video"]["width"],
                height=cfg["video"]["height"],
                draft=cfg["render"]["draft"],
            )
            img.save(frames_dir / f"frame_{i:06d}.png", optimize=False)
            if i % 60 == 0:
                print(f"  帧 {i}/{len(timestamps)}  渲染时间 {time.time()-t0:.1f}s")
        print(f"[render] 完成，耗时 {time.time()-t0:.1f}s")

        # 高质量静帧
        still_t = min(cfg["paths"]["still_frame_time"], total_duration - 0.5)
        still_img = render_frame(
            timestamp=still_t,
            total_duration=total_duration,
            segments=segments,
            width=cfg["video"]["width"],
            height=cfg["video"]["height"],
            draft=False,
        )
        still_path = out_dir / "still.png"
        still_img.save(still_path, optimize=True)
        print(f"[still] {still_path} @ t={still_t:.2f}s")

    # ---------- 4. 混音 ----------
    mix_wav = out_dir / "mix.wav"
    mix_audio(
        narration_wav=str(narration_wav),
        total_duration=total_duration,
        out_mix_wav=str(mix_wav),
        music_gain=cfg["audio"]["music_gain"],
        sfx_gain=cfg["audio"]["sfx_gain"],
        narration_gain=cfg["audio"]["narration_gain"],
        duck=cfg["audio"]["duck_music_under_speech"],
    )
    print(f"[audio] 混合完成：{mix_wav}")

    # ---------- 5. 编码 ----------
    if not args.no_render:
        out_mp4 = out_dir / "final.mp4"
        encode_mp4(
            frames_dir=str(frames_dir),
            audio_wav=str(mix_wav),
            out_mp4=str(out_mp4),
            fps=fps,
            bitrate=cfg["video"]["bitrate"],
            srt_path=str(out_dir / "subtitles.srt"),
        )
        print(f"[encode] {out_mp4}")

    print("[done] 输出目录：", out_dir.resolve())


if __name__ == "__main__":
    main()