"""Generate a soft procedural nature ambience bed: rain, stream, wind, birds.

Run with NumPy + soundfile:
    python scripts/make_ep01_ambience.py
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "projects" / "audio"


def band_noise(rng, n: int, sr: int, low: float, high: float) -> np.ndarray:
    noise = rng.standard_normal(n)
    spectrum = np.fft.rfft(noise)
    freqs = np.fft.rfftfreq(n, 1.0 / sr)
    freqs[0] = 1e-6
    mask = (1.0 / (1.0 + (low / freqs) ** 4)) * (1.0 / (1.0 + (freqs / high) ** 4))
    result = np.fft.irfft(spectrum * mask, n)
    return result / max(1e-12, float(np.max(np.abs(result))))


def make_birds(rng, n: int, sr: int, seconds: float) -> np.ndarray:
    birds = np.zeros(n)
    cursor_time = 1.8
    while cursor_time < seconds - 3.2:
        events = int(rng.integers(2, 5))
        base = float(rng.uniform(2500, 4200))
        direction = float(rng.choice([-1, 1]))
        amp = float(rng.uniform(0.022, 0.05))
        cursor = cursor_time
        for _ in range(events):
            duration = float(rng.uniform(0.09, 0.17))
            m = int(duration * sr)
            if m < 8:
                break
            tau = np.linspace(0.0, 1.0, m, endpoint=False)
            f0 = base * float(rng.uniform(0.92, 1.08))
            f1 = f0 + direction * float(rng.uniform(280, 850))
            freq = (
                f0 + (f1 - f0) * tau
                + float(rng.uniform(70, 190))
                * np.sin(2.0 * np.pi * tau * float(rng.uniform(1.0, 2.2)))
            )
            phase = 2.0 * np.pi * np.cumsum(freq) / sr
            envelope = np.sin(np.pi * tau) ** 1.5
            chirp = (
                np.sin(phase) + 0.25 * np.sin(2.0 * phase)
            ) * envelope * amp * float(rng.uniform(0.65, 1.0))
            start = int(cursor * sr)
            end = min(n, start + m)
            if start < n:
                birds[start:end] += chirp[: end - start]
            cursor += duration + float(rng.uniform(0.07, 0.16))
        cursor_time = cursor + float(rng.uniform(2.8, 5.8))
    return birds


def main() -> None:
    sr = 48000
    seconds = 58.2
    n = int(sr * seconds)
    t = np.arange(n) / sr
    rng = np.random.default_rng(2026)

    wind = band_noise(rng, n, sr, 70, 420)
    wind *= 0.60 + 0.25 * np.sin(2 * np.pi * 0.05 * t + 0.2) + 0.15 * np.sin(2 * np.pi * 0.11 * t + 1.3)
    wind *= 0.085

    rain = band_noise(rng, n, sr, 1500, 6500)
    rain *= 0.82 + 0.18 * np.sin(2 * np.pi * 0.17 * t + 0.7)
    rain *= 0.034
    rain += band_noise(rng, n, sr, 500, 2200) * (
        0.85 + 0.15 * np.sin(2 * np.pi * 0.09 * t + 2.0)
    ) * 0.026

    stream = band_noise(rng, n, sr, 420, 2200)
    stream *= 0.72 + 0.20 * np.sin(2 * np.pi * 0.43 * t + 0.4) + 0.08 * np.sin(2 * np.pi * 1.3 * t)
    stream *= 0.030

    birds = make_birds(rng, n, sr, seconds) * 0.85

    bed = wind + rain + stream + birds
    fade = np.minimum(1.0, t / 2.5) * np.minimum(1.0, (seconds - t) / 3.0)
    bed = np.clip(bed * fade, -1.0, 1.0)
    bed = bed / max(1e-9, float(np.max(np.abs(bed)))) * 0.16

    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / "ep01_nature.wav"
    sf.write(str(target), bed.astype("float32"), sr)
    print("saved:", target, "|", round(len(bed) / sr, 1), "sec | peak", round(float(np.max(np.abs(bed))), 3))


if __name__ == "__main__":
    main()
