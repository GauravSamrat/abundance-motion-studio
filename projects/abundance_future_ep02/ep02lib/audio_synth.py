"""Episode 02 sound stems (original, synthesised - no third-party audio):
audio/music.wav, audio/ambience.wav, audio/sfx.wav (48 kHz mono 16-bit).

Narration is one WAV per segment in audio/narration (see narration.py).
All stems are written relative to the project's audio/ folder.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from config import AUDIO_DIR, SR
from narration import write_wav


def _box(x: np.ndarray, k: int) -> np.ndarray:
    if k <= 1:
        return x
    c = np.concatenate(([0.0], np.cumsum(x)))
    n = len(x)
    i = np.arange(n)
    lo = np.maximum(0, i - k // 2)
    hi = np.minimum(n, i + k // 2 + 1)
    return (c[hi] - c[lo]) / (hi - lo)


def _put(buf: np.ndarray, x: np.ndarray, at: float) -> None:
    i = int(round(at * SR))
    n = len(buf)
    if i >= n or i + len(x) <= 0:
        return
    a = max(0, i)
    b = min(n, i + len(x))
    buf[a:b] += x[a - i:b - i]


def _section(sid: str) -> str:
    if sid in ("b00", "t00"):
        return "intro"
    if sid.startswith("END"):
        return "END"
    return sid.split("_")[0]


def _smoothed_gate(timeline, n, key_fn):
    """Per-sample gate from scene windows with ~0.4 s ramps."""
    g = np.zeros(n, dtype=np.float64)
    for s in timeline:
        a = int(s["start"] * SR)
        b = min(n, int((s["start"] + s["duration"]) * SR))
        if b > a:
            g[a:b] = np.maximum(g[a:b], key_fn(s))
    # smooth
    g = _box(g, int(0.35 * SR))
    return np.clip(g, 0, 1)


def _piano_note(freq, dur=1.8, amp=0.12):
    m = int(dur * SR)
    tt = np.arange(m) / SR
    env = np.exp(-2.6 * tt) * np.minimum(1.0, tt / 0.012)
    tone = (np.sin(2 * np.pi * freq * tt) + 0.35 * np.sin(2 * np.pi * 2 * freq * tt)
            + 0.12 * np.sin(2 * np.pi * 3 * freq * tt))
    return tone * env * amp


def _bell(freq, dur=1.6, amp=0.16, decay=2.2):
    m = int(dur * SR)
    tt = np.arange(m) / SR
    env = np.exp(-decay * tt) * np.minimum(1.0, tt / 0.006)
    return (np.sin(2 * np.pi * freq * tt) + 0.45 * np.sin(2 * np.pi * 2.01 * freq * tt)
            + 0.2 * np.sin(2 * np.pi * 3.0 * freq * tt)) * env * amp


def _click(amp=0.08, dur=0.05, freq=1800.0):
    m = int(dur * SR)
    tt = np.arange(m) / SR
    return (np.sin(2 * np.pi * freq * tt) + 0.5 * np.sin(2 * np.pi * freq * 0.5 * tt)) * np.exp(-70 * tt) * amp


def build_stems(timeline, total: float) -> None:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(202)
    n = int(round(total * SR))
    t = np.arange(n) / SR

    # ----------------------------------------------------------- section gates
    base = _smoothed_gate(timeline, n, lambda s: 1.0)
    sec = {name: _smoothed_gate(timeline, n, lambda s, k=name: 1.0 if _section(s["id"]) == k else 0.0)
           for name in ("intro", "S1", "S2", "S3", "S4", "S5", "END")}
    music_gain = _smoothed_gate(timeline, n, lambda s: s.get("music", 0.7))
    amb_gain = _smoothed_gate(timeline, n, lambda s: s.get("amb", 0.7))

    # ----------------------------------------------------------- music layers
    music = np.zeros(n, dtype=np.float64)
    # low pad shared by intro / S1 / S5 / END
    pad = sum(np.sin(2 * np.pi * f * t) + 0.18 * np.sin(4 * np.pi * f * t)
              for f in (98.0, 146.83, 196.0)) / 3.0
    pad *= 0.085 * (0.82 + 0.18 * np.sin(2 * np.pi * t / 9.0))
    low = sec["intro"] * 0.55 + sec["S1"] * 0.6 + sec["S5"] * 0.55
    music += pad * low * base

    # intro / S1: one soft piano motif, repeating gently
    motif = [(0.0, 261.63), (0.9, 329.63), (1.8, 392.00), (2.7, 329.63), (3.6, 293.66)]
    gate_s1 = np.clip(sec["intro"] + sec["S1"], 0, 1)
    for rep in range(int(total // 5.2) + 1):
        for off, f in motif:
            at = 0.6 + rep * 5.2 + off
            if at < total - 1:
                _put(music, _piano_note(f, 1.9, 0.11) * 1.0, at)
    music *= 1.0
    # apply S1/intro gate to the notes only (pad already gated)
    music = np.where(gate_s1 > 0.01, music, pad * low * base)

    # S2 / S3: light curious pulse
    pulse = np.zeros(n, dtype=np.float64)
    step = 0.5
    seq = [196.0, 246.94, 220.0, 293.66]
    for i in range(int(total / step) + 1):
        at = i * step
        f = seq[i % len(seq)]
        m = int(0.35 * SR)
        tt = np.arange(m) / SR
        env = np.exp(-11 * tt) * np.minimum(1.0, tt / 0.01)
        note = (np.sin(2 * np.pi * f * tt) + 0.25 * np.sin(2 * np.pi * 2 * f * tt)) * env * 0.055
        _put(pulse, note, at)
    music += pulse * np.clip(sec["S2"] + sec["S3"], 0, 1) * base

    # S4: thinner, uncertain - sparse high notes
    sparse = np.zeros(n, dtype=np.float64)
    for i, at in enumerate(np.arange(0.4, total, 2.3)):
        f = (329.63, 392.0, 277.18, 440.0)[i % 4]
        _put(sparse, _piano_note(f, 2.4, 0.075), float(at))
    music += sparse * sec["S4"] * base

    # S5: slow build - rising pad layer + rising filtered noise swell
    rise_env = np.clip((t - min((s["start"] for s in timeline if _section(s["id"]) == "S5"), default=0.0)) / 22.0, 0, 1)
    rise = (0.5 * np.sin(2 * np.pi * 65.41 * t) + 0.5 * np.sin(2 * np.pi * 130.81 * t)
            + 0.35 * np.sin(2 * np.pi * 196.0 * t + 0.6 * np.sin(2 * np.pi * t / 7.0)))
    rise *= 0.085 * (0.55 + 0.65 * rise_env)
    music += rise * sec["S5"] * base

    # END: suspense pad, faint high shimmer
    end_pad = (0.6 * np.sin(2 * np.pi * 73.42 * t) + 0.5 * np.sin(2 * np.pi * 110.0 * t)
               + 0.25 * np.sin(2 * np.pi * 146.83 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * t / 6.0)))
    end_pad *= 0.095
    shimmer = (np.sin(2 * np.pi * 587.33 * t) + 0.6 * np.sin(2 * np.pi * 880.0 * t)) * 0.012
    shimmer *= 0.6 + 0.4 * np.sin(2 * np.pi * t / 3.1)
    music += (end_pad + shimmer) * sec["END"] * base

    # global music gain per scene
    music *= music_gain

    # ----------------------------------------------------------- ambience
    amb = np.zeros(n, dtype=np.float64)
    # firebed: low-passed noise + random crackles
    white = rng.normal(0, 1, n)
    firebed = _box(white, 220) * 1.9
    firebed *= 0.085
    for at in np.sort(rng.uniform(0, total, int(total * 4.5))):
        m = int(rng.uniform(0.004, 0.018) * SR)
        crack = rng.normal(0, 1, m) * np.exp(-np.linspace(0, 6, m)) * rng.uniform(0.03, 0.13)
        _put(amb, crack, float(at))
    amb += firebed * np.clip(sec["intro"] + sec["S1"] + 0.7 * sec["S4"], 0, 1)

    # room tone for S2 / S3
    tone = _box(rng.normal(0, 1, n), 900) * 3.0 * 0.045
    amb += tone * np.clip(sec["S2"] + sec["S3"], 0, 1)

    # clock ticks: faint (intro, S4) / slightly forward (S5)
    ticks = np.zeros(n, dtype=np.float64)
    for i, at in enumerate(np.arange(0.2, total, 1.0)):
        a = 0.035 if i % 2 == 0 else 0.026
        _put(ticks, _click(a, 0.045, 2200.0 if i % 2 == 0 else 1650.0), float(at))
    amb += ticks * np.clip(0.35 * sec["intro"] + 0.5 * sec["S4"] + 1.0 * sec["S5"], 0, 1)

    # AFTER END: near silence
    amb += 0.008 * _box(rng.normal(0, 1, n), 600) * 1.5 * sec["END"]
    # slightly forward clock in S5
    amb *= amb_gain

    # near-silence window 0.8 s before the END_05 hook, and END fade-out
    end05 = next((s for s in timeline if s["id"] == "END_05"), None)
    kill = np.zeros(n, dtype=np.float64)
    if end05:
        a = max(0, int((end05["start"] - 0.8) * SR))
        b = min(n, int(end05["start"] * SR))
        kill[a:b] = 1.0
        kill = _box(kill, int(0.05 * SR))
        music *= (1.0 - kill)
        amb *= (1.0 - kill)
    end06 = next((s for s in timeline if s["id"] == "END_06"), None)
    if end06:
        a = int(end06["start"] * SR)
        ramp = np.ones(n)
        ramp[a:] = np.clip(np.linspace(1.0, 0.0, n - a) * 1.6, 0, 1) ** 1.5
        music *= ramp
        amb *= ramp

    # ----------------------------------------------------------- SFX
    sfx = np.zeros(n, dtype=np.float64)
    for s in timeline:
        for kind, at in s.get("sfx", []):
            when = s["start"] + float(at)
            if kind == "swell":          # intro brand swell
                m = int(2.4 * SR)
                tt = np.arange(m) / SR
                env = np.minimum(1.0, tt / 0.5) * np.exp(-np.maximum(0, tt - 0.7) * 2.4)
                breath = _box(rng.normal(0, 1, m), 500) * 5.0
                lowt = 0.55 * np.sin(2 * np.pi * 55 * tt) + 0.25 * np.sin(2 * np.pi * 82.5 * tt)
                _put(sfx, (breath + lowt) * env * 0.075, when)
            elif kind == "page":         # intro title page turn
                m = int(0.6 * SR)
                x = np.diff(rng.normal(0, 1, m + 1)) * np.sin(np.linspace(0, math.pi, m)) ** 2 * 0.05
                _put(sfx, x, when)
            elif kind == "chime":        # S1_05 soft clock chime
                _put(sfx, _bell(880.0, 1.8, 0.12, 2.0), when)
                _put(sfx, _bell(1318.5, 1.4, 0.05, 2.6), when + 0.06)
            elif kind == "tick":         # S2_07 three gentle ticks
                _put(sfx, _click(0.11, 0.05, 1700.0), when)
            elif kind == "pencil":       # S3_02 pencil on paper (three light strokes)
                for k in range(3):
                    m = int(0.22 * SR)
                    tt = np.arange(m) / SR
                    nz = _box(rng.normal(0, 1, m), 6)
                    env = np.sin(np.linspace(0, math.pi, m)) ** 2
                    stroke = nz * env * 0.055 * (0.8 + 0.2 * np.sin(2 * np.pi * 46 * tt))
                    _put(sfx, stroke, when + k * 0.26)
            elif kind == "creak":        # S5_04 drawer creak
                m = int(0.65 * SR)
                tt = np.arange(m) / SR
                freq = 190 + 130 * (tt / 0.65) + 18 * np.sin(2 * np.pi * 11 * tt)
                phase = 2 * np.pi * np.cumsum(freq) / SR
                env = np.sin(np.linspace(0, math.pi, m)) ** 1.4
                creak = (np.sin(phase) * 0.5 + 0.3 * np.sin(2 * phase) + 0.15 * _box(rng.normal(0, 1, m), 12))
                _put(sfx, creak * env * 0.07, when)
            elif kind == "shimmer":      # S5_05 low shimmer
                m = int(2.6 * SR)
                tt = np.arange(m) / SR
                env = np.minimum(1.0, tt / 0.6) * np.exp(-np.maximum(0, tt - 1.0) * 1.8)
                sh = (np.sin(2 * np.pi * 220 * tt) + 0.6 * np.sin(2 * np.pi * 329.63 * tt)
                      + 0.35 * np.sin(2 * np.pi * 440 * tt)) * (0.75 + 0.25 * np.sin(2 * np.pi * 5.5 * tt))
                _put(sfx, sh * env * 0.055, when)
            elif kind == "rustle":       # END_04 cloth rustle
                m = int(0.7 * SR)
                nz = _box(rng.normal(0, 1, m), 10)
                env = np.sin(np.linspace(0, math.pi, m)) ** 1.6 * (0.7 + 0.3 * np.sin(np.linspace(0, 18, m)))
                _put(sfx, nz * env * 0.10, when)
            elif kind == "ring":         # END_04 one small metal ring
                _put(sfx, _bell(1568.0, 1.5, 0.09, 2.4), when)
                _put(sfx, _bell(2349.0, 1.0, 0.04, 3.0), when + 0.03)

    # gentle global fades at the very start/end of the whole mix stems
    fade = np.ones(n)
    k = int(0.6 * SR)
    fade[:k] = np.linspace(0, 1, k)
    fade[-int(1.2 * SR):] = np.linspace(1, 0, int(1.2 * SR))
    music *= fade
    amb *= fade
    sfx *= fade

    def norm(x, peak):
        p = float(np.abs(x).max()) or 1.0
        return x * (min(1.0, peak / p))

    write_wav(AUDIO_DIR / "music.wav", norm(music, 0.72))
    write_wav(AUDIO_DIR / "ambience.wav", norm(amb, 0.55))
    write_wav(AUDIO_DIR / "sfx.wav", norm(sfx, 0.80))
    (AUDIO_DIR / "stems").mkdir(parents=True, exist_ok=True)
    # keep copies by role name for clarity (the engine reads audio/music.wav etc.)
    for role in ("music", "ambience", "sfx"):
        src = AUDIO_DIR / f"{role}.wav"
        (AUDIO_DIR / "stems" / f"{role}.wav").write_bytes(src.read_bytes())
