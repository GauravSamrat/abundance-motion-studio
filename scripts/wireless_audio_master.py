"""Original 60s future-pop music bed + cue-matched SFX stem for the Hindi
'Wireless Charging' Short (FLUXPOP restyle).

Everything is synthesized with numpy + stdlib only, so Windows and Colab make
identical stems at build time (no tracked WAV samples, no external loops).

Music (FLUXPOP): 104 BPM -> 26 bars of 2.3077s = exactly 60.000s. One
continuous timeline (the scene cuts at 3/9/16/23/30/37/44/51s do NOT restart
the beat; SFX impacts land on the cuts instead). F# minor, F#m9 -> Dmaj7 ->
Aadd9 -> Eadd9 per bar (bars 25-26 = Dmaj7, Eadd9 to resolve into the loop):
sine-sweep kick (145->48 Hz), noise+body clap, 55-60% swung 16th hats, sub
bass with 60ms glide, FM bell pluck arp (A4-C#5-E5-B4, 0.433s echo), detuned
saw pad ducked 4 dB on each kick, noise risers / sub drops into the big cuts,
and a +4 dB lift across the final bars (51-60s) before the tail folds into the
loop. Section energy follows the script: sparse intro, kick in on S2, hats/arp
from S3, wide pad from S4/S5, stripped drop on S6 until the fact lands, drive
on S7/S8, stripped groove on S8, full bright lift on S9.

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
S16 = BEAT / 4.0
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


def _fft_highpass(x: np.ndarray, fc: float, order: int = 2) -> np.ndarray:
    n = len(x)
    spec = np.fft.rfft(x.astype(np.float64))
    freq = np.fft.rfftfreq(n, 1.0 / SR)
    gain = 1.0 / np.sqrt(1.0 + (fc / np.maximum(freq, 1e-6)) ** (2 * order))
    return np.fft.irfft(spec * gain, n).astype(np.float32)


def _fft_bandpass(x: np.ndarray, lo: float, hi: float, order: int = 2) -> np.ndarray:
    n = len(x)
    spec = np.fft.rfft(x.astype(np.float64))
    freq = np.fft.rfftfreq(n, 1.0 / SR)
    gain = (1.0 / np.sqrt(1.0 + (lo / np.maximum(freq, 1e-6)) ** (2 * order))) \
        * (1.0 / np.sqrt(1.0 + (freq / hi) ** (2 * order)))
    return np.fft.irfft(spec * gain, n).astype(np.float32)


def _tail(x: np.ndarray, seconds: float = 0.02) -> np.ndarray:
    k = min(len(x), int(seconds * SR))
    if k > 1:
        x[-k:] *= np.linspace(1.0, 0.0, k, dtype=np.float32)
    return x


# ------------------------------------------------------- future-pop voices
def _kick(f0: float = 145.0, f1: float = 48.0, dur: float = 0.36,
          pitch_tau: float = 0.045, amp_tau: float = 0.17, click: float = 0.16,
          seed: int = 0) -> np.ndarray:
    """Sine-sweep kick: 145 -> 48 Hz in ~45 ms, amplitude decay 170 ms."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-t / pitch_tau)
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = np.sin(ph) * np.exp(-t / amp_tau)
    y += 0.28 * np.sin(2 * ph) * np.exp(-t / (amp_tau * 0.32))
    rng = np.random.default_rng(seed)
    y += click * rng.uniform(-1.0, 1.0, n) * np.exp(-t / 0.0035)
    y *= 1.0 - np.exp(-t / 0.0012)
    return _norm(_tail(y.astype(np.float32), 0.02))


def _clap(seed: int = 0, dur: float = 0.32) -> np.ndarray:
    """Band-passed noise burst with 190 Hz body + 2 short delayed layers."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(seed)
    nz = rng.uniform(-1.0, 1.0, n)
    band = _fft_bandpass(nz, 950.0, 3900.0, 2)
    env = np.zeros(n)
    for dly, amp in ((0.0, 0.70), (0.011, 0.88), (0.024, 1.0)):
        i0 = int(dly * SR)
        tt = t[:n - i0]
        env[i0:] += amp * np.exp(-tt / 0.013)
    tail = np.exp(-t / 0.075)
    y = band * (0.62 * env + 0.34 * tail)
    y += 0.55 * np.sin(2 * np.pi * 190.0 * t) * np.exp(-t / 0.05)
    y += 0.25 * np.sin(2 * np.pi * 250.0 * t + 0.6) * np.exp(-t / 0.03)
    return _norm(_tail(y.astype(np.float32), 0.03))


def _hat(dur: float = 0.05, tau: float = 0.013, seed: int = 0, lo: float = 6500.0,
         hi: float = 13500.0) -> np.ndarray:
    """Filtered-noise hat: closed 35-65 ms, open 130-190 ms."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(seed)
    nz = rng.uniform(-1.0, 1.0, n)
    y = _fft_bandpass(nz, lo, hi, 3)
    env = np.exp(-t / tau) * (1.0 - np.exp(-t / 0.0006))
    return _norm(_tail((y * env).astype(np.float32), 0.008))


def _bell_pluck(freq: float, dur: float = 0.95, index: float = 1.8,
                tau: float = 0.26, seed: int = 0) -> np.ndarray:
    """FM bell pluck (ratio 2:1, index 1.5-2.2) -> low-passed at 3.5 kHz."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    ph = 2 * np.pi * freq * t
    mod_env = np.exp(-t / 0.085)
    y = np.sin(ph + index * mod_env * np.sin(2 * ph + 0.3))
    y += 0.22 * np.sin(3 * ph + 0.8) * np.exp(-t / 0.05)
    env = np.exp(-t / tau) * (1.0 - np.exp(-t / 0.0025))
    y = _fft_lowpass(y * env, 3500.0, 2)
    return _norm(_tail(y.astype(np.float32), 0.03))


def _pad_chord(freqs, dur: float, release: float = 0.70, lowpass: float = 2400.0,
               detune: float = 5.0, seed: int = 0) -> np.ndarray:
    """2 detuned saws per note (+/-5 cents), additive up to 3 kHz, LP, slow ADSR."""
    rng = np.random.default_rng(seed)
    n = int((dur + release) * SR)
    t = np.arange(n, dtype=np.float64) / SR
    y = np.zeros(n, dtype=np.float64)
    for f in freqs:
        for cents in (-detune, detune):
            ff = f * 2.0 ** (cents / 1200.0)
            ph0 = rng.uniform(0.0, 2.0 * np.pi)
            for k in range(1, 24):
                if k * ff > 3200.0:
                    break
                y += np.sin(2 * np.pi * k * ff * t + ph0 * k + k * 0.4) / k
    y /= max(1, len(freqs) * 2)
    y = _fft_lowpass(y, lowpass, 2)
    env = np.ones(n, dtype=np.float64)
    a = int(0.35 * SR)
    env[:a] = np.linspace(0.0, 1.0, a) ** 1.35
    r0 = int(dur * SR)
    env[r0:] = np.linspace(1.0, 0.0, n - r0) ** 1.7
    return (y * env).astype(np.float32)


def _sub_bass(freq: float, dur: float, prev_freq: float | None = None,
              glide: float = 0.06) -> np.ndarray:
    """Sine + soft saturation sub bass, 60 ms glide, A5ms / D130ms / S35% / R90ms."""
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    if prev_freq is not None and prev_freq > 0:
        f = freq + (prev_freq - freq) * np.exp(-t / glide)
    else:
        f = np.full(n, freq)
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = np.sin(ph) + 0.24 * np.sin(2 * ph) + 0.10 * np.sin(3 * ph)
    env = 0.35 + 0.65 * np.exp(-np.maximum(t - 0.006, 0.0) / 0.050)
    a = int(0.005 * SR)
    env[:a] *= np.linspace(0.0, 1.0, a)
    r = int(0.09 * SR)
    env[-r:] *= np.linspace(1.0, 0.0, r) ** 1.3
    y = np.tanh(1.6 * y * env) / np.tanh(1.6)
    return y.astype(np.float32)


def _noise_riser(dur: float = 0.9, seed: int = 0) -> np.ndarray:
    """Filtered-noise riser; peaks at the very end (fraction 1.0)."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    u = t / dur
    rng = np.random.default_rng(seed)
    nz = rng.uniform(-1.0, 1.0, n)
    lo = _fft_bandpass(nz, 500.0, 2600.0, 2)
    hi = _fft_bandpass(nz, 2600.0, 9500.0, 2)
    y = (lo * (1.0 - u) + hi * u * 1.25) * (u ** 2.6)
    return _norm(_tail(y.astype(np.float32), 0.012))


def _reverse_cymbal(dur: float = 0.85, seed: int = 0) -> np.ndarray:
    """Reverse cymbal: bright noise swelling into a hard stop."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    u = t / dur
    rng = np.random.default_rng(seed)
    nz = rng.uniform(-1.0, 1.0, n)
    y = _fft_bandpass(nz, 3200.0, 11000.0, 2)
    y = y * (u ** 3.2) * (1.0 + 0.25 * np.sin(2 * np.pi * 9.0 * t))
    y[-int(0.006 * SR):] *= np.linspace(1.0, 0.0, int(0.006 * SR))
    return _norm(y.astype(np.float32))


def _sub_drop(f0: float = 92.0, f1: float = 34.0, dur: float = 0.95,
              tau: float = 0.34) -> np.ndarray:
    """Cinematic sub drop that decays with the fall."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-t / 0.16)
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = (np.sin(ph) + 0.2 * np.sin(2 * ph)) * np.exp(-t / tau) * (1.0 - np.exp(-t / 0.004))
    return _norm(_tail(y.astype(np.float32), 0.04))


# ------------------------------------------------------------------ music bed
def synth_music(total_duration: float = 60.0) -> np.ndarray:
    n_total = int(round(total_duration * SR))
    mix = np.zeros(n_total, dtype=np.float32)
    pad_mix = np.zeros(n_total, dtype=np.float32)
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

    def pos(b: int, step16: int, swing: bool = True) -> float:
        sw = 0.12 * S16 if (swing and (step16 % 2 == 1)) else 0.0
        return b * BAR + step16 * S16 + sw

    # ---- harmony (F# minor): F#m9 -> Dmaj7 -> Aadd9 -> Eadd9
    FS1, D2, A1, E2 = 46.25, 73.42, 55.00, 82.41
    CHORDS = {
        "F#m9": ([185.00, 220.00, 277.18, 329.63, 415.30], FS1),
        "Dmaj7": ([146.83, 185.00, 220.00, 277.18, 369.99], D2),
        "Aadd9": ([164.81, 220.00, 246.94, 277.18, 329.63], A1),
        "Eadd9": ([164.81, 207.65, 246.94, 329.63, 369.99], E2),
    }
    ORDER = ["F#m9", "Dmaj7", "Aadd9", "Eadd9"]

    def chord_for(b: int) -> str:
        if b >= 24:
            return "Dmaj7" if b == 24 else "Eadd9"
        return ORDER[b % 4]

    # ---- section map (bar index -> energy)
    def mode_for(b: int) -> str:
        if b == 0:
            return "intro"
        if b in (1, 2):
            return "lite"
        if 3 <= b <= 5:
            return "hats"
        if 6 <= b <= 8:
            return "wide"
        if 9 <= b <= 11:
            return "bright"
        if b in (12, 13, 14):
            return "strip"
        if b == 15:
            return "return"
        if 16 <= b <= 18:
            return "drive"
        if 19 <= b <= 21:
            return "groove"
        return "final"

    SPEC = {
        "intro":  dict(kick=0.00, clap=0.0, hat=0.00, ohat=0.00, bass=0.00, pad=0.56, pluck=0.56,
                       hi=0.00, h16=0.00, lp=1900.0, lift=1.00, kick_steps=()),
        "lite":   dict(kick=0.58, clap=0.0, hat=0.16, ohat=0.00, bass=0.44, pad=0.44, pluck=0.58,
                       hi=0.00, h16=0.00, lp=2100.0, lift=1.00, kick_steps=(0, 10)),
        "hats":   dict(kick=0.78, clap=0.0, hat=0.32, ohat=0.14, bass=0.60, pad=0.46, pluck=0.66,
                       hi=0.00, h16=0.00, lp=2400.0, lift=1.00, kick_steps=(0, 7, 10)),
        "wide":   dict(kick=0.88, clap=0.50, hat=0.34, ohat=0.22, bass=0.80, pad=0.58, pluck=0.70,
                       hi=0.00, h16=0.00, lp=2800.0, lift=1.00, kick_steps=(0, 7, 10)),
        "bright": dict(kick=0.90, clap=0.52, hat=0.34, ohat=0.24, bass=0.84, pad=0.54, pluck=0.74,
                       hi=0.28, h16=0.10, lp=3100.0, lift=1.00, kick_steps=(0, 7, 10)),
        "strip":  dict(kick=0.56, clap=0.00, hat=0.12, ohat=0.00, bass=0.42, pad=0.54, pluck=0.42,
                       hi=0.00, h16=0.00, lp=2000.0, lift=0.90, kick_steps=(0, 10)),
        "return": dict(kick=0.86, clap=0.46, hat=0.32, ohat=0.20, bass=0.76, pad=0.56, pluck=0.72,
                       hi=0.20, h16=0.00, lp=2800.0, lift=1.00, kick_steps=(0, 7, 10)),
        "drive":  dict(kick=0.86, clap=0.46, hat=0.30, ohat=0.12, bass=0.82, pad=0.46, pluck=0.72,
                       hi=0.14, h16=0.24, lp=2600.0, lift=1.00, kick_steps=(0, 7, 10)),
        "groove": dict(kick=0.74, clap=0.00, hat=0.28, ohat=0.10, bass=0.68, pad=0.44, pluck=0.68,
                       hi=0.00, h16=0.06, lp=2400.0, lift=1.00, kick_steps=(0, 7, 10)),
        "final":  dict(kick=0.94, clap=0.56, hat=0.36, ohat=0.28, bass=0.90, pad=0.58, pluck=0.78,
                       hi=0.32, h16=0.12, lp=3400.0, lift=1.42, kick_steps=(0, 7, 10)),
    }
    # pluck patterns: (16th step, note name)
    A4, B4, CS5, E5, FS5, GS5, A5 = 440.00, 493.88, 554.37, 659.25, 739.99, 830.61, 880.00
    P = {
        "intro":  [(6, "A4")],
        "lite":   [(0, "A4"), (6, "C#5"), (11, "B4")],
        "hats":   [(0, "A4"), (3, "C#5"), (6, "E5"), (9, "B4"), (12, "A4")],
        "wide":   [(0, "A4"), (3, "C#5"), (6, "E5"), (9, "B4"), (12, "C#5"), (14, "E5")],
        "bright": [(0, "A4"), (3, "C#5"), (6, "E5"), (9, "B4"), (12, "C#5"), (14, "B4")],
        "strip":  [(0, "A4"), (6, "E5"), (10, "B4")],
        "return": [(0, "A4"), (3, "C#5"), (6, "E5"), (9, "B4"), (12, "C#5"), (14, "E5")],
        "drive":  [(0, "A4"), (2, "C#5"), (3, "E5"), (6, "B4"), (8, "A4"), (10, "C#5"), (11, "E5"), (14, "B4")],
        "groove": [(0, "A4"), (3, "E5"), (6, "C#5"), (9, "B4"), (12, "E5")],
        "final":  [(0, "A4"), (2, "E5"), (3, "C#5"), (6, "B4"), (8, "A4"), (10, "E5"), (11, "C#5"),
                   (14, "B4"), (15, "E5")],
    }
    HI_STEPS = {"bright": (0, 6, 12), "return": (0, 12), "drive": (0, 8), "final": (0, 6, 8, 14)}
    FREQ = {"A4": A4, "B4": B4, "C#5": CS5, "E5": E5, "F#5": FS5, "A5": A5}

    # ---- one-shot samples
    kick_main = _kick(seed=1)
    kick_soft = _kick(f0=122.0, f1=50.0, amp_tau=0.15, click=0.09, seed=2)
    claps = [_clap(seed=11), _clap(seed=12)]
    hat_c = [_hat(0.05, 0.013, seed=21), _hat(0.045, 0.012, seed=22), _hat(0.06, 0.015, seed=23)]
    hat_o = _hat(0.17, 0.050, seed=24, lo=5600.0, hi=12500.0)
    pluck = {}
    for i, name in enumerate(FREQ):
        pluck[name] = _bell_pluck(FREQ[name], index=1.5 + 0.14 * (i % 5), tau=0.26, seed=40 + i)
        pluck[name + "^"] = _bell_pluck(FREQ[name] * 2.0, index=1.7, tau=0.20, seed=60 + i)

    prev_root = 0.0
    kick_times = []
    for b in range(n_bars):
        tb = b * BAR
        mode = mode_for(b)
        sp = SPEC[mode]
        lift = sp["lift"]
        chord, root = CHORDS[chord_for(b)]

        # ---------------- pad (added to its own bus for kick ducking)
        pad = _pad_chord(chord, BAR, 0.70, sp["lp"], 5.0, seed=300 + b)
        i0 = int(round(tb * SR))
        m = min(len(pad), n_total - i0)
        if m > 0 and i0 >= 0:
            pad_mix[i0:i0 + m] += pad[:m] * (sp["pad"] * lift * 0.62)

        # ---------------- kick
        for step in sp["kick_steps"]:
            tk = pos(b, step, swing=False)
            if sp["kick"] > 0.0:
                k = kick_soft if mode in ("lite", "strip") else kick_main
                add(k, tk, sp["kick"] * lift * 0.78)
                kick_times.append(tk)

        # ---------------- clap on beats 2 & 4 (steps 4, 12)
        if sp["clap"] > 0.0:
            add(claps[b % 2], pos(b, 4, False), sp["clap"] * lift * 0.40)
            add(claps[(b + 1) % 2], pos(b, 12, False), sp["clap"] * lift * 0.44)

        # ---------------- hats: closed on odd 16ths with swing, open on the offbeat 8ths
        if sp["hat"] > 0.0:
            for j, step in enumerate(range(1, 16, 2)):
                g = sp["hat"] * (1.0 if step in (3, 7, 11, 15) else 0.72)
                add(hat_c[(j + b) % 3], pos(b, step, True), g * lift * 0.36)
        if sp["ohat"] > 0.0:
            for step in (2, 6, 10, 14):
                add(hat_o, pos(b, step, False), sp["ohat"] * lift * 0.26)
        if sp["h16"] > 0.0:
            for step in range(0, 16, 2):
                add(hat_c[(step // 2 + b) % 3], pos(b, step, False), sp["h16"] * lift * 0.26)

        # ---------------- sub bass on steps 0, 7, 10
        if sp["bass"] > 0.0:
            for step, dur in ((0, 1.02), (7, 0.44), (10, 0.86)):
                f = root
                add(_sub_bass(f, dur, prev_root if prev_root > 0 else None), pos(b, step, False),
                    sp["bass"] * lift * 0.62)
                prev_root = f
            # the 2nd note (step 7) and 3rd (step 10) glide from the bar root
            prev_root = root
        else:
            prev_root = root

        # ---------------- FM bell pluck arp + 0.433 s dotted-8th echo
        for step, name in P[mode]:
            t0 = pos(b, step, True)
            g = sp["pluck"] * lift * 0.50 * (1.0 if step in (0, 6, 12) else 0.84)
            add(pluck[name], t0, g)
            add(pluck[name], t0 + 0.433, g * 0.30)
            add(pluck[name], t0 + 0.866, g * 0.10)
        if sp["hi"] > 0.0:
            for step in HI_STEPS.get(mode, ()):
                _, name = next((s, n) for s, n in P[mode] if s == step)
                t0 = pos(b, step, True)
                g = sp["hi"] * lift * 0.42
                add(pluck[name + "^"], t0, g)
                add(pluck[name + "^"], t0 + 0.433, g * 0.32)

    # ---- sidechain-style pad duck (4 dB dip on every kick, 170 ms recovery)
    duck = np.ones(n_total, dtype=np.float32)
    for tk in kick_times:
        i0 = int(round(tk * SR))
        if i0 < 0 or i0 >= n_total:
            continue
        m = min(n_total - i0, int(0.5 * SR))
        tt = np.arange(m, dtype=np.float32) / SR
        dip = 1.0 - 0.37 * (1.0 - np.exp(-tt / 0.012)) * np.exp(-tt / 0.17)
        duck[i0:i0 + m] = np.minimum(duck[i0:i0 + m], dip)
    mix += pad_mix * duck

    # ---- transitions inside the bed (no beat restart at the cuts)
    add(_noise_riser(0.95, seed=71), 3.0 - 0.95, 0.16)
    add(_reverse_cymbal(0.80, seed=72), 30.0 - 0.80, 0.14)
    add(_noise_riser(1.15, seed=73), 51.0 - 1.15, 0.19)
    add(_reverse_cymbal(0.90, seed=74), 51.0 - 0.90, 0.12)
    add(_sub_drop(96.0, 36.0, 1.0, 0.36), 0.0, 0.26)
    add(_sub_drop(96.0, 34.0, 1.1, 0.40), 51.0, 0.30)

    # ---- glue + master
    mix = _fft_lowpass(mix, 15500.0, 2)
    ref = float(np.percentile(np.abs(mix), 99.7)) or 1.0
    mix = np.tanh(mix * (0.95 / ref)).astype(np.float32)
    mix = _fade_edges(mix, 0.004, 0.70)
    return _norm(mix, 0.86)


# --------------------------------------------------------------------- sfx kit
def _whoosh(dur: float = 0.5, seed: int = 0) -> np.ndarray:
    """Bright air sweep whose swell peaks at ~80% of the clip and falls fast."""
    n = int(dur * SR)
    u = np.linspace(0.0, 1.0, n)
    rng = np.random.default_rng(seed)
    nz = rng.uniform(-1.0, 1.0, n)
    nz = np.diff(nz, prepend=0.0) * 0.62 + nz * 0.30
    env = np.where(u < 0.80, (u / 0.80) ** 2.4, np.exp(-((u - 0.80) / 0.075) ** 2))
    slow = np.empty(n)
    acc = 0.0
    for i in range(n):
        fc = 450.0 + 3800.0 * env[i]
        k = 1.0 - np.exp(-2.0 * np.pi * fc / SR)
        acc += k * (nz[i] - acc)
        slow[i] = acc
    y = (slow - 0.35 * np.cumsum(nz) / np.arange(1, n + 1)) * env
    return _norm(_tail(y.astype(np.float32), 0.012))


def _impact(seed: int = 0, f0: float = 150.0, f1: float = 44.0,
            dur: float = 0.50, tau: float = 0.13) -> np.ndarray:
    """Crisp pop-impact: sub sine drop + soft noise snap."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-t / 0.05)
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = np.sin(ph) * np.exp(-t / tau) * (1.0 - np.exp(-t / 0.002))
    y += 0.32 * np.sin(2 * ph + 0.4) * np.exp(-t / 0.04)
    rng = np.random.default_rng(seed)
    snap = _fft_bandpass(rng.uniform(-1.0, 1.0, n), 1800.0, 7500.0, 2)
    y += 0.16 * snap * np.exp(-t / 0.008)
    return _norm(_tail(y.astype(np.float32), 0.03))


def _pop(seed: int = 0) -> np.ndarray:
    """Short rounded UI pop (210 -> 95 Hz, 170 ms)."""
    return _impact(seed=seed, f0=210.0, f1=95.0, dur=0.18, tau=0.042)


def _blip(f0: float = 1318.5, f1: float = 1975.5, dur: float = 0.16) -> np.ndarray:
    """Digital two-tone UI blip with a tiny 45 ms echo."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = f0 + (f1 - f0) * np.clip(t / 0.045, 0.0, 1.0)
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = (np.sin(ph) + 0.28 * np.sin(2 * ph) + 0.12 * np.sin(3 * ph))
    y *= np.exp(-t / 0.040) * (1.0 - np.exp(-t / 0.0015))
    echo = np.zeros(n)
    k = int(0.045 * SR)
    echo[k:] = y[:n - k] * 0.42
    return _norm(_tail((y + echo).astype(np.float32), 0.02))


def _twinkle(dur: float = 1.15) -> np.ndarray:
    """Glassy FM chime arpeggio (C6-E6-G6-C7-E7) for charge / reveal moments."""
    n = int(dur * SR)
    y = np.zeros(n)
    for f, dt, g in ((1046.50, 0.00, 0.85), (1318.51, 0.045, 0.80), (1567.98, 0.090, 0.78),
                     (2093.00, 0.140, 0.80), (2637.02, 0.195, 0.72)):
        n0 = int(dt * SR)
        t = np.arange(n - n0) / SR
        ph = 2 * np.pi * f * t
        mod = 1.25 * np.exp(-t / 0.07) * np.sin(2.0 * ph + 0.2)
        y[n0:] += g * np.sin(ph + mod) * np.exp(-t / 0.24) * (1.0 - np.exp(-t / 0.002))
    y = _fft_lowpass(y, 9000.0, 2)
    return _norm(_tail(y.astype(np.float32), 0.05))


def _riser(dur: float = 0.9, seed: int = 0) -> np.ndarray:
    """Noise + rising-tone riser that peaks at the end (fraction 1.0)."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    u = t / dur
    rng = np.random.default_rng(seed)
    f = 220.0 + 880.0 * u ** 2
    ph = 2 * np.pi * np.cumsum(f) / SR
    nz = _fft_bandpass(rng.uniform(-1.0, 1.0, n), 900.0, 8000.0, 2)
    y = 0.34 * np.sin(ph) + 0.12 * np.sin(2 * ph) + 0.50 * nz
    y *= u ** 2.4
    return _norm(_tail(y.astype(np.float32), 0.012))


def synth_sfx(total_duration: float, cues: dict) -> np.ndarray:
    n_total = int(round(total_duration * SR))
    out = np.zeros(n_total, dtype=np.float32)
    # kind: (signal, peak position as fraction of its length, base gain)
    kits = {
        "whoosh": (None, 0.80, 0.78),
        "impact": (_impact(seed=5), 0.0, 0.90),
        "pop": (_pop(seed=6), 0.0, 0.74),
        "blip": (_blip(), 0.0, 0.46),
        "twinkle": (_twinkle(), 0.0, 0.52),
        "riser": (_riser(), 1.0, 0.50),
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
    out = _fade_edges(out, 0.008, 0.3)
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
