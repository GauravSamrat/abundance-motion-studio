from __future__ import annotations
import shutil
import subprocess
from pathlib import Path
from typing import Optional

import numpy as np
import soundfile as sf


def _read_mono(path: str) -> tuple[np.ndarray, int]:
    data, sr = sf.read(path, dtype="float32")
    if data.ndim > 1:
        data = data.mean(axis=1)
    return data, sr


def _resample_linear(data: np.ndarray, sr_in: int, sr_out: int) -> np.ndarray:
    if sr_in == sr_out:
        return data
    n = int(round(len(data) * sr_out / sr_in))
    x_old = np.linspace(0, 1, len(data), endpoint=False)
    x_new = np.linspace(0, 1, n, endpoint=False)
    return np.interp(x_new, x_old, data).astype("float32")


def _generate_ambience(duration: float, sr: int = 48000) -> np.ndarray:
    """原创柔和电气氛围：低频正弦叠加 + 极低噪底。"""
    n = int(duration * sr)
    t = np.linspace(0, duration, n, endpoint=False)
    # 两个极低频正弦，轻微拍频
    hum = 0.5 * np.sin(2 * np.pi * 50 * t) + 0.3 * np.sin(2 * np.pi * 100 * t + 0.3)
    rng = np.random.default_rng(7)
    hiss = rng.normal(0, 0.02, n)
    out = 0.12 * hum + 0.03 * hiss
    # 淡入淡出
    fade = int(0.5 * sr)
    out[:fade] *= np.linspace(0, 1, fade)
    out[-fade:] *= np.linspace(1, 0, fade)
    return out.astype("float32")


def _generate_music(duration: float, sr: int = 48000) -> np.ndarray:
    """原创极低音量氛围音乐：缓慢 pad，避免版权问题。"""
    n = int(duration * sr)
    t = np.linspace(0, duration, n, endpoint=False)
    # 简单的缓慢和弦（A minor 感）
    notes = [110.0, 164.81, 220.0, 261.63]
    out = np.zeros(n, dtype=np.float32)
    for i, f in enumerate(notes):
        out += 0.25 * np.sin(2 * np.pi * f * t + i * 0.8)
    # 缓慢 LFO
    lfo = 0.5 + 0.5 * np.sin(2 * np.pi * 0.07 * t)
    out *= lfo
    fade = int(1.2 * sr)
    out[:fade] *= np.linspace(0, 1, fade)
    out[-fade:] *= np.linspace(1, 0, fade)
    return (out / max(np.max(np.abs(out)), 1e-6) * 0.7).astype("float32")


def mix_audio(
    narration_wav: str,
    total_duration: float,
    out_mix_wav: str,
    music_gain: float = 0.10,
    sfx_gain: float = 0.18,
    narration_gain: float = 1.0,
    duck: bool = True,
) -> str:
    narration, sr_n = _read_mono(narration_wav)
    sr = 48000
    narration = _resample_linear(narration, sr_n, sr)
    n = int(total_duration * sr)
    narration = np.pad(narration, (0, max(0, n - len(narration))))[:n]

    ambience = _generate_ambience(total_duration, sr)
    music = _generate_music(total_duration, sr)
    # 环境声与音乐混合成“氛围层”
    ambience = _resample_linear(ambience, sr, sr)[:n]
    music = _resample_linear(music, sr, sr)[:n]
    bed = 0.55 * ambience + 0.45 * music
    bed *= music_gain

    # Ducking：用 narration 的平滑包络压低 bed
    if duck:
        win = int(0.15 * sr)
        kernel = np.ones(win) / win
        env = np.sqrt(np.convolve(narration ** 2, kernel, mode="same") + 1e-12)
        env = env / max(env.max(), 1e-6)
        # 语音存在时 bed 衰减
        gain = 1.0 - 0.85 * np.clip(env * 4.0, 0, 1)
        bed = bed * gain

    mix = narration * narration_gain + bed
    # 限制峰值
    peak = np.max(np.abs(mix))
    if peak > 0.98:
        mix = mix * (0.98 / peak)

    sf.write(out_mix_wav, mix, sr, subtype="PCM_16")
    return out_mix_wav


def encode_mp4(
    frames_dir: str,
    audio_wav: str,
    out_mp4: str,
    fps: int = 30,
    bitrate: str = "6M",
    srt_path: Optional[str] = None,
):
    """
    使用 FFmpeg 从 PNG 序列 + WAV 编码 H.264/AAC。
    """
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError(
            "未找到 ffmpeg。Windows 可运行：winget install Gyan.FFmpeg，然后重启终端。"
        )

    cmd = [
        ffmpeg,
        "-y",
        "-framerate", str(fps),
        "-i", str(Path(frames_dir) / "frame_%06d.png"),
        "-i", audio_wav,
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-preset", "medium",
        "-b:v", bitrate,
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        "-movflags", "+faststart",
        out_mp4,
    ]
    subprocess.run(cmd, check=True)

    # 可选：将 SRT 作为软字幕封装（不烧录）
    if srt_path and Path(srt_path).exists():
        cmd_soft = [
            ffmpeg,
            "-y",
            "-i", out_mp4,
            "-i", srt_path,
            "-c", "copy",
            "-c:s", "mov_text",
            "-metadata:s:s:0", "language=hin",
            "-movflags", "+faststart",
            str(Path(out_mp4).with_name(Path(out_mp4).stem + "_softsub.mp4")),
        ]
        subprocess.run(cmd_soft, check=True)