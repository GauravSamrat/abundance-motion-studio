"""Original 60s lo-fi desi music bed + cue-matched SFX stem for the Hindi
'Wireless Charging' Short (Aangan Science).

Everything is synthesized with numpy + stdlib only, so Windows and Colab make
identical stems at build time (no tracked WAV samples, no external loops).

Music: 104 BPM -> 26 bars of 2.3077s = exactly 60.000s. Dholak (keherwa-ish
folk groove with a fill every 4th bar), ektara-style plucks in D, tanpura-ish
D/A drone, soft sub bass and shaker. Low-passed, slightly wobbling and glued
with a short room echo for a warm daylight-aangan feel. The last four bars
(50.77s -> 60s, the vote/next scene) get a small lift.

SFX: whoosh / impact / pop / blip / twinkle / riser placed on the exact
narration + animation cues passed by build_wireless.py (times are seconds on
the final timeline; whoosh/riser are aligned so their peak lands on the cue).
"""
from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

SR = 48000
BPM = 104.0
BEAT = 60.0 / BPM
BAR = 4.0 * BEAT
MUSIC_NAME = "wireless_music_60.wav"
SFX_NAME = "wireless_sfx_60.wav"


# ------------------------------------------------------------------ utilities
def _write_wav(path: Path, samples: np.ndarray) -> None:
    peak = float(np.max(np.abs(samples))) if len(samples) else 0.0
    if peak > 0.97:
        samples = samples * (0.97 / peak)
    pcm = np.clip(np.round(samples * 32767.0), -32768, 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def _norm(x: np.ndarray, peak: float = 1.0) -> np.ndarray:
    m = float(np.max(np.abs(x)))
    return (x * (peak / m) if m > 1e-9 else x).astype(np.float32)


def _fade_edges(a: np.ndarray, fade_in: float = 0.05, fade_out: float = 0.4) -> np.ndarray:
    out = a.astype(np.float32).copy()
    fi, fo = min(len(out), int(fade_in * SR)), min(len(out), int(fade_out * SR))
    if fi:
        out[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    if fo:
        out[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
    return out


def _fft_lowpass(x: np.ndarray, fc: float, order: int = 2) -> np.ndarray:
    n = len(x)
    spec = np.fft.rfft(x.astype(np.float64))
    freq = np.fft.rfftfreq(n, 1.0 / SR)
    gain = 1.0 / np.sqrt(1.0 + (freq / fc) ** (2 * order))
    return np.fft.irfft(spec * gain, n).astype(np.float32)


def _room(x: np.ndarray, delays=(0.031, 0.047, 0.064), wet: float = 0.16, reps: int = 2) -> np.ndarray:
    n = len(x)
    out = x.astype(np.float32).copy()
    for d in delays:
        k = int(d * SR)
        for r in range(1, reps + 1):
            shift = k * r
            if shift >= n:
                break
            out[shift:] += x[:n - shift] * (wet * (0.5 ** (r - 1)))
    return out


# ------------------------------------------------------------ instrument voices
def _pluck(freq: float, dur: float = 0.95, t60: float = 0.85, bright: float = 0.55,
           seed: int = 0) -> np.ndarray:
    """Karplus-Strong plucked string (ektara-ish, rounded attack)."""
    n = int(dur * SR)
    period = max(2, int(round(SR / freq)))
    rng = np.random.default_rng(seed)
    buf = rng.uniform(-1.0, 1.0, period)
    for _ in range(int(round((1.0 - bright) * 8))):
        buf = 0.5 * (buf + np.roll(buf, 1))
    decay = 0.5 ** (1.0 / (freq * t60))
    out = np.empty(n)
    idx = 0
    while idx < n:
        m = min(period, n - idx)
        out[idx:idx + m] = buf[:m]
        buf = decay * 0.5 * (buf + np.roll(buf, 1))
        idx += m
    tail = min(n, int(0.04 * SR))
    out[-tail:] *= np.linspace(1.0, 0.0, tail)
    return _norm(out)


def _dholak_bass(f0: float = 118.0, f1: float = 64.0, dur: float = 0.36,
                 tau: float = 0.085, click: float = 0.45, seed: int = 0) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-t / 0.035)
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t / tau)
    body += 0.35 * np.sin(2.05 * ph + 0.4) * np.exp(-t / (tau * 0.4))
    rng = np.random.default_rng(seed)
    body += click * rng.uniform(-1.0, 1.0, n) * np.exp(-t / 0.006)
    body *= 1.0 - np.exp(-t / 0.0015)
    tail = int(0.03 * SR)
    body[-tail:] *= np.linspace(1.0, 0.0, tail)
    return _norm(body)


def _dholak_high(freq: float = 360.0, tau: float = 0.03, dur: float = 0.17,
                 seed: int = 0) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(seed)
    y = np.sin(2 * np.pi * freq * t) * np.exp(-t / tau)
    y += 0.6 * np.sin(2 * np.pi * freq * 1.58 * t + 0.7) * np.exp(-t / (tau * 0.7))
    y += 0.35 * np.sin(2 * np.pi * freq * 0.5 * t) * np.exp(-t / (tau * 1.5))
    y = y * (1.0 - np.exp(-t / 0.001))
    y += 0.3 * rng.uniform(-1.0, 1.0, n) * np.exp(-t / 0.006)
    tail = int(0.02 * SR)
    y[-tail:] *= np.linspace(1.0, 0.0, tail)
    return _norm(y)


def _shaker(dur: float = 0.07, seed: int = 0) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(seed)
    nz = rng.uniform(-1.0, 1.0, n)
    hp = np.diff(nz, prepend=0.0)
    env = np.exp(-t / 0.014) * (1.0 - np.exp(-t / 0.001))
    return _norm(hp * env)


def _bass(freq: float, dur: float = 0.52) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    y = np.sin(2 * np.pi * freq * t) + 0.25 * np.sin(2 * np.pi * 2 * freq * t)
    env = (1.0 - np.exp(-t / 0.012)) * np.exp(-t / 0.22)
    tail = int(0.03 * SR)
    env[-tail:] *= np.linspace(1.0, 0.0, tail)
    return (y * env / 1.25).astype(np.float32)


# ------------------------------------------------------------------ music bed
def synth_music(total_duration: float = 60.0) -> np.ndarray:
    n_total = int(round(total_duration * SR))
    mix = np.zeros(n_total, dtype=np.float32)
    n_bars = int(round(total_duration / BAR))

    def add(sig: np.ndarray, t: float, gain: float) -> None:
        i0 = int(round(t * SR))
        if i0 >= n_total:
            return
        if i0 < 0:
            sig = sig[-i0:]
            i0 = 0
        m = min(len(sig), n_total - i0)
        if m > 0:
            mix[i0:i0 + m] += sig[:m] * gain

    # ---- voices
    D3, FS3, A3, B3, D4, E4 = 146.83, 185.00, 220.00, 246.94, 293.66, 329.63
    mel = {"D3": D3, "FS3": FS3, "A3": A3, "B3": B3, "D4": D4, "E4": E4}
    notes = {k: _pluck(f, 0.95, 0.80, 0.55, seed=11 + i) for i, (k, f) in enumerate(mel.items())}
    notes_hi = {k: _pluck(f * 2.0, 0.80, 0.55, 0.62, seed=41 + i) for i, (k, f) in enumerate(mel.items())}
    drone_d = _pluck(73.42, 2.7, 2.4, 0.30, seed=31)
    drone_a = _pluck(110.00, 2.5, 2.2, 0.30, seed=32)
    dha = _dholak_bass(118.0, 64.0, 0.36, 0.085, 0.42, seed=1)
    dha_soft = _dholak_bass(104.0, 60.0, 0.34, 0.075, 0.25, seed=2)
    na = _dholak_high(365.0, 0.026, 0.16, seed=3)
    tin = _dholak_high(520.0, 0.045, 0.20, seed=4)
    shk = _shaker(0.07, seed=5)
    bass_d, bass_a = _bass(73.42), _bass(110.0)

    # ---- 4-bar ektara phrases, steps in 8th notes within the bar (0..7.5)
    phrases = [
        [(0.0, "D3"), (1.5, "A3"), (3.0, "D4"), (4.0, "B3"), (6.0, "A3")],
        [(0.0, "D3"), (1.5, "FS3"), (3.0, "A3"), (4.5, "D4"), (6.0, "A3")],
        [(0.0, "A3"), (1.0, "D4"), (2.5, "B3"), (4.0, "A3"), (5.5, "FS3"), (6.5, "D3")],
        [(0.0, "D3"), (1.5, "A3"), (3.0, "B3"), (4.0, "D4"), (5.0, "E4"), (6.0, "D4")],
    ]
    # dholak: (8th-step, kind, gain)
    groove = [(0.0, "dha", 0.92), (1.0, "na", 0.30), (2.0, "na", 0.56),
              (4.0, "dha_s", 0.62), (5.0, "na", 0.42), (6.0, "dha", 0.72), (7.0, "na", 0.34)]
    shk_gains = [0.85, 0.5, 0.8, 0.5, 0.85, 0.5, 0.8, 0.62]
    kit = {"dha": dha, "dha_s": dha_soft, "na": na, "tin": tin}

    for b in range(n_bars):
        tb = b * BAR
        if b == 0:
            drum_g, ekt_g, bass_g, shk_g = 0.74, 0.85, 0.6, 0.45
        elif b == 1:
            drum_g, ekt_g, bass_g, shk_g = 0.92, 0.95, 0.85, 0.8
        elif b >= max(0, n_bars - 4):          # the "vote / next" lift
            drum_g, ekt_g, bass_g, shk_g = 1.12, 1.0, 1.0, 1.0
        else:
            drum_g, ekt_g, bass_g, shk_g = 1.0, 0.95, 0.95, 0.9

        # dholak groove (+ 16th grace/ending fill every 4th bar)
        for step, kind, g in groove:
            add(kit[kind], tb + step * 0.5 * BEAT, 0.42 * g * drum_g)
        if b % 2 == 1:
            add(tin, tb + 7.0 * 0.5 * BEAT, 0.42 * 0.42 * drum_g)
        if b % 4 == 3:
            add(na, tb + 6.5 * 0.5 * BEAT, 0.42 * 0.42 * drum_g)
            add(na, tb + 7.25 * 0.5 * BEAT, 0.42 * 0.46 * drum_g)
            add(tin, tb + 7.75 * 0.5 * BEAT, 0.42 * 0.40 * drum_g)

        # shaker ticks on the 8th grid
        for step, g in enumerate(shk_gains):
            add(shk, tb + step * 0.5 * BEAT, 0.085 * g * shk_g)

        # sub bass: D then A every bar
        add(bass_d, tb, 0.42 * bass_g)
        add(bass_a, tb + 2.0 * BEAT, 0.34 * bass_g)

        # tanpura-ish drone plucks (alternating, soft)
        add(drone_d if b % 2 == 0 else drone_a, tb + (0.0 if b % 2 == 0 else 2.0 * BEAT),
            0.20 * (0.9 + 0.1 * drum_g))

        # ektara phrase
        if b == 0:
            phrase = [(0.0, "D3"), (4.0, "A3"), (6.0, "D4")]
        elif b == 1:
            phrase = phrases[1][:4]
        else:
            phrase = phrases[(b - 2) % 4]
        for step, name in phrase:
            add(notes[name], tb + step * 0.5 * BEAT, 0.36 * ekt_g)
            if b >= max(0, n_bars - 4):         # octave shimmer on the lift
                add(notes_hi[name], tb + step * 0.5 * BEAT, 0.12 * ekt_g)

    # ---- lo-fi glue: saturation -> gentle low-pass -> short room -> wobble
    mix = np.tanh(mix * 1.25).astype(np.float32)
    mix = _fft_lowpass(mix, 5200.0, order=2)
    mix = _room(mix, wet=0.15)
    t = np.arange(n_total) / SR
    wobble = 1.0 + 0.028 * np.sin(2 * np.pi * 0.21 * t) + 0.016 * np.sin(2 * np.pi * 0.34 * t + 1.1)
    mix = (mix * wobble.astype(np.float32)).astype(np.float32)
    mix = _fade_edges(mix, 0.06, 0.45)
    return _norm(mix, 0.86)


# --------------------------------------------------------------------- sfx kit
def _whoosh(dur: float = 0.55, seed: int = 0) -> np.ndarray:
    """Air sweep whose swell peaks at 78% of the clip and falls fast."""
    n = int(dur * SR)
    u = np.linspace(0.0, 1.0, n)
    rng = np.random.default_rng(seed)
    nz = rng.uniform(-1.0, 1.0, n)
    env = np.where(u < 0.78, (u / 0.78) ** 2.2, np.exp(-((u - 0.78) / 0.085) ** 2))
    # swept band emphasis: mix of slow and fast one-pole tracking
    slow = np.empty(n)
    acc = 0.0
    for i in range(n):
        fc = 350.0 + 2600.0 * env[i]
        k = 1.0 - np.exp(-2.0 * np.pi * fc / SR)
        acc += k * (nz[i] - acc)
        slow[i] = acc
    y = (slow - 0.55 * np.cumsum(nz) / np.arange(1, n + 1)) * env
    tail = int(0.02 * SR)
    y[-tail:] *= np.linspace(1.0, 0.0, tail)
    return _norm(y)


def _impact(seed: int = 0, f0: float = 132.0, f1: float = 46.0,
            dur: float = 0.42, tau: float = 0.11) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-t / 0.045)
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = np.sin(ph) * np.exp(-t / tau) * (1.0 - np.exp(-t / 0.002))
    y += 0.3 * np.sin(2 * ph + 0.5) * np.exp(-t / 0.035)
    rng = np.random.default_rng(seed)
    y += 0.2 * rng.uniform(-1.0, 1.0, n) * np.exp(-t / 0.006)
    tail = int(0.03 * SR)
    y[-tail:] *= np.linspace(1.0, 0.0, tail)
    return _norm(y)


def _blip(f0: float = 880.0, f1: float = 1320.0, dur: float = 0.15) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = f0 + (f1 - f0) * (t / dur) ** 0.7
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = (np.sin(ph) + 0.3 * np.sin(2 * ph)) * np.exp(-t / 0.035) * (1.0 - np.exp(-t / 0.002))
    tail = int(0.02 * SR)
    y[-tail:] *= np.linspace(1.0, 0.0, tail)
    return _norm(y)


def _twinkle(dur: float = 1.1) -> np.ndarray:
    n = int(dur * SR)
    y = np.zeros(n)
    for f, dt, g in ((1174.66, 0.0, 0.9), (880.0, 0.03, 0.45), (1760.0, 0.075, 0.8),
                     (2349.32, 0.15, 0.7)):
        n0 = int(dt * SR)
        t = np.arange(n - n0) / SR
        y[n0:] += g * (np.sin(2 * np.pi * f * t) + 0.25 * np.sin(4 * np.pi * f * t)) \
            * np.exp(-t / 0.24) * (1.0 - np.exp(-t / 0.003))
    tail = int(0.05 * SR)
    y[-tail:] *= np.linspace(1.0, 0.0, tail)
    return _norm(y)


def _riser(dur: float = 0.9, seed: int = 0) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    u = t / dur
    rng = np.random.default_rng(seed)
    f = 180.0 + 520.0 * u ** 2
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = 0.4 * np.sin(ph) + 0.16 * np.sin(2 * ph) + 0.22 * rng.uniform(-1.0, 1.0, n) * (u ** 2)
    y *= u ** 2.0
    tail = int(0.03 * SR)
    y[-tail:] *= np.linspace(1.0, 0.0, tail)
    return _norm(y)


def synth_sfx(total_duration: float, cues: dict) -> np.ndarray:
    n_total = int(round(total_duration * SR))
    out = np.zeros(n_total, dtype=np.float32)
    # kind: (signal, peak position as fraction of its length, base gain)
    kits = {
        "whoosh": (None, 0.78, 0.80),
        "impact": (_impact(seed=5), 0.0, 0.92),
        "pop": (_impact(seed=6, f0=210.0, f1=95.0, dur=0.18, tau=0.04), 0.0, 0.72),
        "blip": (_blip(), 0.0, 0.5),
        "twinkle": (_twinkle(), 0.0, 0.56),
        "riser": (_riser(), 1.0, 0.55),
    }
    for kind, rows in (cues or {}).items():
        if kind not in kits:
            continue
        sig, peak_at, base = kits[kind]
        for i, row in enumerate(rows):
            t_peak, gain = (row[0], row[1]) if isinstance(row, (list, tuple)) else (row, 1.0)
            one = _whoosh(seed=17 + i) if kind == "whoosh" else sig
            i0 = int(round(t_peak * SR - peak_at * len(one)))
            j0 = max(0, -i0)
            i0 = max(0, i0)
            m = min(len(one) - j0, n_total - i0)
            if m > 0:
                out[i0:i0 + m] += one[j0:j0 + m] * (base * float(gain))
    out = _fade_edges(out, 0.01, 0.3)
    return _norm(out, 0.86)


def prepare_wireless_audio(audio_dir, total_duration: float = 60.0, cues: dict | None = None):
    """Write the 60s music bed + SFX stem into audio_dir; return both paths."""
    audio_dir = Path(audio_dir)
    audio_dir.mkdir(parents=True, exist_ok=True)
    music = synth_music(total_duration)
    sfx = synth_sfx(total_duration, cues or {})
    want = int(round(total_duration * SR))
    assert len(music) == want and len(sfx) == want, "stem length mismatch"
    music_path, sfx_path = audio_dir / MUSIC_NAME, audio_dir / SFX_NAME
    _write_wav(music_path, music)
    _write_wav(sfx_path, sfx)
    return music_path, sfx_path


if __name__ == "__main__":
    import sys

    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "projects" / "audio"
    default_cues = {
        "whoosh": [[3.0, 0.8], [9.0, 0.8], [16.0, 0.8], [23.0, 0.8], [30.0, 0.8],
                   [37.0, 0.8], [44.0, 0.8], [51.0, 0.8]],
        "impact": [[0.0, 0.6], [50.9, 0.85]],
        "pop": [[1.0, 0.8], [9.4, 0.75], [44.3, 0.7], [47.0, 0.7], [56.5, 0.8]],
        "twinkle": [[1.0, 0.55], [18.5, 0.65], [26.6, 0.85], [39.0, 0.7]],
        "blip": [[5.5, 0.5], [46.0, 0.5]],
        "riser": [[52.0, 0.5]],
    }
    m, s = prepare_wireless_audio(out_dir, 60.0, default_cues)
    print("music:", m, "sfx:", s)
