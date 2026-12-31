"""Deterministic original synthesis toolkit for the Episode 04 soundtrack.

Everything in this module is generated from maths + seeded noise (no samples,
no paid models, no downloads).  Instruments return mono float32 clips; stereo
helpers return (n, 2) float32.  Amplitudes are deliberately modest; the mixer
sets final balance.
"""
from __future__ import annotations

import math
import zlib

import numpy as np
from scipy import signal

SR = 48000
TWO_PI = 2.0 * math.pi


# --------------------------------------------------------------------------- utils
def seed_of(tag: str) -> int:
    return zlib.crc32(tag.encode("utf-8")) & 0xFFFFFFFF


def rng(tag: str) -> np.random.Generator:
    return np.random.default_rng(seed_of(tag))


def _sos(x, cutoff, btype, order=2):
    nyq = SR / 2.0
    if btype in ("lowpass", "highpass"):
        wn = float(np.clip(cutoff / nyq, 1e-4, 0.99))
        if btype == "highpass" and cutoff >= nyq * 0.98:
            return np.zeros_like(x)
    else:
        lo, hi = cutoff
        wn = [float(np.clip(lo / nyq, 1e-4, 0.98)), float(np.clip(hi / nyq, 1e-4, 0.99))]
        if wn[1] <= wn[0]:
            wn[1] = min(0.99, wn[0] + 0.002)
    sos = signal.butter(order, wn, btype=btype, output="sos")
    return signal.sosfilt(sos, x.astype(np.float64)).astype(np.float32)


def lowpass(x, cutoff, order=2):
    return _sos(x, cutoff, "lowpass", order)


def highpass(x, cutoff, order=2):
    return _sos(x, cutoff, "highpass", order)


def bandpass(x, lo, hi, order=2):
    return _sos(x, (lo, hi), "bandpass", order)


def white(n, tag):
    return rng(tag).standard_normal(n).astype(np.float32)


def noise_band(n, lo, hi, tag, order=2, pink=False):
    x = white(n, tag)
    if pink:
        # cheap 1/f tilt: integrate-and-leak (pink-ish) then band-limit
        x = signal.lfilter([0.049922035, -0.095993537, 0.050612699, -0.004408786],
                           [1.0, -2.494956002, 2.017265875, -0.522189400], x).astype(np.float32)
    return bandpass(x, lo, hi, order)


def smooth_env(n, attack_s, release_s):
    e = np.ones(n, dtype=np.float32)
    na = min(n, int(round(attack_s * SR)))
    nr = min(n, int(round(release_s * SR)))
    if na > 1:
        e[:na] = (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, na))).astype(np.float32)
    if nr > 1:
        e[n - nr:] *= (0.5 + 0.5 * np.cos(np.linspace(0, np.pi, nr))).astype(np.float32)
    return e


def _fade_tail(y, fade_s=0.02):
    nf = min(len(y), max(1, int(fade_s * SR)))
    y = y.copy()
    y[-nf:] *= np.linspace(1.0, 0.0, nf, dtype=np.float32) ** 2
    return y


# --------------------------------------------------------------------------- melody instruments
def felt_piano(freq, dur, vel=1.0):
    """Soft felt upright: rounded partials, gentle attack, low hammer thump."""
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    y = np.zeros(n, dtype=np.float64)
    b_inh = 0.00045
    base_tau = 1.9 / max(0.55, (freq / 261.63) ** 0.32)
    for k in range(1, 9):
        fk = freq * k * math.sqrt(1.0 + b_inh * k * k)
        if fk > SR * 0.42:
            break
        amp = (1.0 / (k ** 1.45)) * math.exp(-0.10 * (k - 1))
        tau = base_tau / (1.0 + 0.62 * (k - 1))
        y += amp * np.sin(TWO_PI * fk * t + 0.25 * k) * np.exp(-t / tau)
    # 3 ms felt attack
    y *= (1.0 - np.exp(-t / 0.006))
    # hammer thump
    r = rng(f"piano_hammer_{freq:.2f}_{dur:.2f}")
    thump = lowpass(r.standard_normal(n).astype(np.float32), 900, 2) * np.exp(-t / 0.016).astype(np.float32)
    y = y.astype(np.float32) + 0.07 * thump
    y = lowpass(y, 3200, 2)
    # normalise body, then apply velocity
    peak = max(1e-6, float(np.abs(y).max()))
    y = y / peak * 0.42 * vel
    return _fade_tail(y.astype(np.float32), 0.04)


def celesta(freq, dur, vel=1.0):
    """Bright-soft bell keyboard (celesta-like partials)."""
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    y = np.zeros(n, dtype=np.float64)
    ratios = (1.0, 2.0, 3.01, 4.18, 5.43)
    weights = (1.0, 0.34, 0.17, 0.08, 0.035)
    base_tau = 1.05 / max(0.6, (freq / 261.63) ** 0.28)
    for i, (r, w) in enumerate(zip(ratios, weights)):
        f = freq * r
        if f > SR * 0.42:
            break
        tau = base_tau / (1.0 + 0.85 * i)
        y += w * np.sin(TWO_PI * f * t + 0.4 * i) * np.exp(-t / tau)
    y *= (1.0 - np.exp(-t / 0.0025))
    y = lowpass(y.astype(np.float32), 5200, 2)
    peak = max(1e-6, float(np.abs(y).max()))
    y = y / peak * 0.34 * vel
    return _fade_tail(y, 0.03)


def pizz(freq, dur=0.5, vel=1.0):
    """Pizzicato string: plucked saw-ish tone, fast decay, woody attack."""
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    y = np.zeros(n, dtype=np.float64)
    for k in range(1, 9):
        fk = freq * k
        if fk > SR * 0.4:
            break
        tau = (0.28 / (1.0 + 0.55 * (k - 1))) * max(0.65, (freq / 220.0) ** -0.2)
        y += (1.0 / (k ** 1.15)) * np.sin(TWO_PI * fk * t + 0.2 * k) * np.exp(-t / tau)
    y *= (1.0 - np.exp(-t / 0.004))
    y = lowpass(y.astype(np.float32), 2400, 2)
    r = rng(f"pizz_click_{freq:.2f}")
    click = highpass(r.standard_normal(n).astype(np.float32), 1800, 2) * np.exp(-t / 0.006).astype(np.float32)
    y = y + 0.10 * click
    peak = max(1e-6, float(np.abs(y).max()))
    y = y / peak * 0.36 * vel
    return _fade_tail(y.astype(np.float32), 0.03)


def clarinet(freq, dur, vel=1.0):
    """Dry, rounded clarinet: odd-harmonic weighted tone with light vibrato."""
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    vib_depth = 0.0035
    vib_delay = np.clip((t - 0.12) / 0.25, 0.0, 1.0)
    phase = TWO_PI * freq * (t + vib_depth * vib_delay * np.sin(TWO_PI * 5.1 * t) / 5.1)
    y = np.zeros(n, dtype=np.float64)
    for k, w in ((1, 1.0), (2, 0.06), (3, 0.34), (4, 0.03), (5, 0.16), (6, 0.02), (7, 0.07), (9, 0.03)):
        if freq * k > SR * 0.4:
            break
        y += w * np.sin(k * phase + 0.15 * k)
    env = smooth_env(n, 0.055, 0.09).astype(np.float64)
    # slight swell so held notes breathe
    env *= 0.88 + 0.12 * np.sin(np.clip(t / max(dur, 1e-3), 0, 1) * np.pi)
    y = lowpass((y * env).astype(np.float32), 2700, 2)
    breath = bandpass(rng(f"clar_{freq:.2f}_{dur:.2f}").standard_normal(n).astype(np.float32), 900, 2600, 1)
    y = y + 0.025 * breath * smooth_env(n, 0.05, 0.09)
    peak = max(1e-6, float(np.abs(y).max()))
    return (y / peak * 0.36 * vel).astype(np.float32)


def bassoon(freq, dur, vel=1.0):
    """Wry bassoon: rich low harmonics with a nasal 480 Hz formant."""
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    y = np.zeros(n, dtype=np.float64)
    weights = (1.0, 0.82, 0.68, 0.52, 0.40, 0.30, 0.22, 0.16, 0.11, 0.08)
    for k, w in enumerate(weights, start=1):
        fk = freq * k
        if fk > SR * 0.4:
            break
        y += w * np.sin(TWO_PI * fk * t + 0.17 * k)
    env = np.ones(n, dtype=np.float64)
    na = min(n, int(0.028 * SR))
    env[:na] = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, na))
    decay = 0.72 + 0.28 * np.exp(-t / 0.22)
    env *= decay
    env *= smooth_env(n, 0.0, 0.06)
    y = lowpass((y * env).astype(np.float32), 1900, 2)
    formant = bandpass((y * 1.0).astype(np.float32), 360, 640, 2)
    y = y + 0.9 * formant
    peak = max(1e-6, float(np.abs(y).max()))
    return (y / peak * 0.38 * vel).astype(np.float32)


def cello(freq, dur, vel=1.0, attack=0.25, release=0.35, vibrato=0.0, bright=None):
    """Low sustained bowed string (sawtooth -> lowpass), optional vibrato."""
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    if vibrato > 0:
        vd = vibrato / freq
        vdep = np.clip((t - 0.18) / 0.40, 0.0, 1.0)
        phase = TWO_PI * freq * (t + vd * vdep * np.sin(TWO_PI * 5.0 * t) / 5.0)
    else:
        phase = TWO_PI * freq * t
    # two slightly detuned saws for body
    y = 0.6 * signal.sawtooth(phase, 0.5) + 0.4 * signal.sawtooth(phase * 1.003 + 0.4, 0.5)
    y = y.astype(np.float32)
    cut = bright if bright else float(np.clip(freq * 7.0, 420.0, 1500.0))
    y = lowpass(y, cut, 2)
    y = highpass(y, max(25.0, freq * 0.5), 1)
    env = smooth_env(n, attack, release)
    y = y * env
    peak = max(1e-6, float(np.abs(y).max()))
    return (y / peak * 0.40 * vel).astype(np.float32)


def string_ensemble(freqs, dur, vel=1.0, attack=0.8, release=1.1, bright=1500.0,
                    voices=3, detune_cents=7.0, tag="str"):
    """Warm stereo string section (detuned saws -> lowpass), attack/release shaped."""
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    out = np.zeros((n, 2), dtype=np.float32)
    r = rng(f"{tag}_{'_'.join(f'{f:.1f}' for f in freqs)}_{dur:.2f}")
    for fi, f in enumerate(freqs):
        for v in range(voices):
            cents = (r.random() * 2.0 - 1.0) * detune_cents
            fv = f * (2.0 ** (cents / 1200.0))
            ph = TWO_PI * fv * t + r.random() * TWO_PI
            # gentle delayed vibrato
            ph = ph + 0.0035 * fv / 5.2 * np.clip((t - 0.4) / 0.8, 0, 1) * np.sin(TWO_PI * 5.2 * t + r.random() * TWO_PI)
            saw = signal.sawtooth(ph, 0.5).astype(np.float32)
            pan = (v / max(1, voices - 1) - 0.5) * 1.2 if voices > 1 else 0.0
            pan = float(np.clip(pan + (r.random() - 0.5) * 0.25, -0.85, 0.85))
            a = (pan + 1.0) * math.pi / 4.0
            out[:, 0] += saw * math.cos(a)
            out[:, 1] += saw * math.sin(a)
    out[:, 0] = lowpass(out[:, 0], bright, 2)
    out[:, 1] = lowpass(out[:, 1], bright, 2)
    out[:, 0] = highpass(out[:, 0], 55.0, 1)
    out[:, 1] = highpass(out[:, 1], 55.0, 1)
    env = smooth_env(n, attack, release)
    out *= env[:, None]
    # slow breathing movement
    lfo = (0.9 + 0.1 * np.sin(TWO_PI * 0.17 * t + 0.3)).astype(np.float32)
    out *= lfo[:, None]
    gain = 0.22 * vel / max(1.0, math.sqrt(len(freqs) * voices) * 0.55)
    return (out * gain).astype(np.float32)


def choir_pad(freqs, dur, vel=1.0, attack=1.2, release=1.8, tag="choir"):
    """Wide syllable-less choir pad: detuned saws through 'ah' formants."""
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    out = np.zeros((n, 2), dtype=np.float32)
    r = rng(f"{tag}_{'_'.join(f'{f:.1f}' for f in freqs)}_{dur:.2f}")
    formants = ((700.0, 110.0, 1.0), (1120.0, 140.0, 0.55), (2650.0, 260.0, 0.22))
    for f in freqs:
        for ch in range(2):
            acc = np.zeros(n, dtype=np.float64)
            for v in range(3):
                cents = (r.random() * 2.0 - 1.0) * 9.0
                fv = f * (2.0 ** (cents / 1200.0))
                ph = TWO_PI * fv * t + r.random() * TWO_PI
                ph = ph + 0.004 * fv / 4.8 * np.clip((t - 0.5) / 1.0, 0, 1) * np.sin(TWO_PI * 4.8 * t + r.random() * TWO_PI)
                acc += signal.sawtooth(ph, 0.5)
            acc = acc.astype(np.float32)
            formed = np.zeros(n, dtype=np.float32)
            for cf, bw, w in formants:
                formed += w * bandpass(acc, max(60.0, cf - bw), cf + bw, 2)
            formed = lowpass(formed, 3600, 2)
            out[:, ch] += formed
    env = smooth_env(n, attack, release)
    out *= env[:, None]
    lfo = (0.88 + 0.12 * np.sin(TWO_PI * 0.23 * t + 1.1)).astype(np.float32)
    out *= lfo[:, None]
    peak = max(1e-6, float(np.abs(out).max()))
    return (out / peak * 0.30 * vel).astype(np.float32)


def bansuri(freq, dur, vel=1.0, breath=0.14):
    """Solo bansuri-like line: pure tone + octave harmonic, soft breath, delayed vibrato."""
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    # little upward scoop at note start
    scoop = 1.0 - 0.018 * np.exp(-t / 0.035)
    vdep = np.clip((t - 0.22) / 0.35, 0.0, 1.0)
    vib = 1.0 + 0.0065 * vdep * np.sin(TWO_PI * 5.0 * t)
    phase = TWO_PI * np.cumsum(freq * scoop * vib) / SR
    y = np.sin(phase) + 0.26 * np.sin(2.0 * phase + 0.3) + 0.09 * np.sin(3.0 * phase + 0.7)
    env = smooth_env(n, 0.075, min(0.30, dur * 0.45))
    # gentle swell
    env *= 0.82 + 0.18 * np.sin(np.clip(t / max(dur, 1e-3), 0, 1) * np.pi)
    y = y * env
    r = rng(f"bansuri_{freq:.2f}_{dur:.2f}")
    br = noise_band(n, max(400.0, freq * 1.3), min(9000.0, freq * 4.5), f"bansuri_br_{freq:.2f}_{dur:.2f}", 2)
    br = br * env * (0.7 + 0.3 * np.sin(TWO_PI * 5.0 * t + 0.8))
    chiff = highpass(r.standard_normal(n).astype(np.float32), 2500, 1) * np.exp(-t / 0.035).astype(np.float32)
    y = (y + breath * br + 0.05 * chiff).astype(np.float32)
    y = lowpass(y, 5200, 2)
    peak = max(1e-6, float(np.abs(y).max()))
    return (y / peak * 0.36 * vel).astype(np.float32)


def woodblock(freq=820.0, dur=0.10, vel=1.0, tag="wb"):
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    y = np.sin(TWO_PI * freq * t) * np.exp(-t / 0.014)
    y += 0.55 * np.sin(TWO_PI * freq * 1.63 * t + 0.5) * np.exp(-t / 0.009)
    r = rng(f"{tag}_{freq:.1f}_{dur:.2f}")
    click = bandpass(r.standard_normal(n).astype(np.float32), 1400, 5200, 1) * np.exp(-t / 0.004).astype(np.float32)
    y = (y + 0.6 * click).astype(np.float32)
    y *= (1.0 - np.exp(-t / 0.0008)).astype(np.float32)
    peak = max(1e-6, float(np.abs(y).max()))
    return _fade_tail(y / peak * 0.34 * vel, 0.01)


def drum_low(vel=1.0, pitch=52.0, dur=0.55, tag="drum"):
    """Deep cinematic drum: pitch-dropping body + soft thump."""
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    f = pitch * (1.0 + 1.1 * np.exp(-t / 0.05))
    phase = TWO_PI * np.cumsum(f) / SR
    body = np.sin(phase) * np.exp(-t / (dur * 0.32))
    r = rng(f"{tag}_{pitch:.1f}_{dur:.2f}")
    thump = lowpass(r.standard_normal(n).astype(np.float32), 190, 2) * np.exp(-t / 0.07).astype(np.float32)
    y = (body + 0.5 * thump).astype(np.float32)
    y *= (1.0 - np.exp(-t / 0.003)).astype(np.float32)
    peak = max(1e-6, float(np.abs(y).max()))
    return _fade_tail(y / peak * 0.55 * vel, 0.03)


def high_tone(dur, freq=1244.5, vel=1.0, swell=0.5):
    """Sustained tense high sine cluster with slow beating."""
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    y = (0.62 * np.sin(TWO_PI * freq * t) + 0.34 * np.sin(TWO_PI * (freq * 1.0035) * t + 0.4)
         + 0.12 * np.sin(TWO_PI * (freq * 0.5) * t + 0.2) + 0.06 * np.sin(TWO_PI * (freq * 2.0) * t))
    x = t / max(dur, 1e-3)
    env = (1.0 - swell) + swell * x
    env *= smooth_env(n, 0.35, 0.2)
    y = (y * env).astype(np.float32)
    peak = max(1e-6, float(np.abs(y).max()))
    return (y / peak * 0.26 * vel).astype(np.float32)


def shimmer(dur, vel=1.0, base=2093.0, tag="shimmer"):
    """Soft stereo sparkle cloud (high sine partials, slow tremolo)."""
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    out = np.zeros((n, 2), dtype=np.float32)
    r = rng(f"{tag}_{dur:.2f}_{base:.0f}")
    ratios = (1.0, 1.25, 1.5, 2.0, 2.5, 3.0, 4.0)
    for ch in range(2):
        acc = np.zeros(n, dtype=np.float64)
        for i, rr in enumerate(ratios):
            f = base * rr * (1.0 + (r.random() - 0.5) * 0.004)
            if f > 0.45 * SR:
                continue
            trem = 0.55 + 0.45 * np.sin(TWO_PI * (0.8 + 0.37 * i) * t + r.random() * TWO_PI)
            acc += (1.0 / (i + 1) ** 0.7) * trem * np.sin(TWO_PI * f * t + r.random() * TWO_PI)
        out[:, ch] = acc.astype(np.float32)
    out *= smooth_env(n, min(0.6, dur * 0.3), min(0.9, dur * 0.4))[:, None]
    peak = max(1e-6, float(np.abs(out).max()))
    return (out / peak * 0.16 * vel).astype(np.float32)


def soft_bell(freq, dur, vel=1.0, tag="bell"):
    """Clear soft chime / tubular-bell style inharmonic partials."""
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    y = np.zeros(n, dtype=np.float64)
    partials = ((1.0, 1.0, 1.6), (2.0, 0.42, 1.0), (2.76, 0.30, 0.7), (5.40, 0.16, 0.35), (8.93, 0.07, 0.2))
    for ratio, w, tau_scale in partials:
        f = freq * ratio
        if f > 0.42 * SR:
            continue
        y += w * np.sin(TWO_PI * f * t + 0.3 * ratio) * np.exp(-t / (tau_scale * dur * 0.42))
    y *= (1.0 - np.exp(-t / 0.004))
    y = lowpass(y.astype(np.float32), 7000, 2)
    peak = max(1e-6, float(np.abs(y).max()))
    return _fade_tail(y / peak * 0.30 * vel, 0.04)


def warm_note(freq, dur, vel=1.0):
    """Warm felt + soft bell hybrid used for the 'one warm note' cue."""
    a = felt_piano(freq, dur, 1.0) * 0.75
    b = soft_bell(freq * 2.0, dur, 1.0) * 0.28
    n = min(len(a), len(b))
    y = a[:n] + b[:n]
    peak = max(1e-6, float(np.abs(y).max()))
    return (y / peak * 0.40 * vel).astype(np.float32)


# --------------------------------------------------------------------------- SFX building blocks
def footstep(vel=1.0, tag="step", low=90.0):
    n = int(0.30 * SR)
    t = np.arange(n, dtype=np.float64) / SR
    body = np.sin(TWO_PI * low * t * (1.0 + 0.4 * np.exp(-t / 0.03))) * np.exp(-t / 0.055)
    r = rng(tag)
    scuff = bandpass(r.standard_normal(n).astype(np.float32), 350, 2200, 1) * np.exp(-t / 0.035).astype(np.float32)
    y = (body.astype(np.float32) + 0.55 * scuff).astype(np.float32)
    y = lowpass(y, 2600, 2)
    peak = max(1e-6, float(np.abs(y).max()))
    return _fade_tail(y / peak * 0.4 * vel, 0.02)


def clink(vel=1.0, base=2350.0, dur=0.35, tag="clink"):
    """Small metallic cutlery/glass clink."""
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    r = rng(f"{tag}_{base:.0f}")
    y = np.zeros(n)
    for i, ratio in enumerate((1.0, 1.48, 2.09, 2.71, 3.54)):
        f = base * ratio * (1.0 + (r.random() - 0.5) * 0.03)
        if f > 0.45 * SR:
            continue
        y += (1.0 / (i + 1) ** 0.8) * np.sin(TWO_PI * f * t + r.random() * 6.28) * np.exp(-t / (0.06 + 0.05 / (i + 1)))
    y *= (1.0 - np.exp(-t / 0.002))
    r2 = rng(f"{tag}_click_{base:.0f}")
    y += 0.35 * highpass(r2.standard_normal(n).astype(np.float32), 3000, 1) * np.exp(-t / 0.004).astype(np.float32)
    peak = max(1e-6, float(np.abs(y).max()))
    return _fade_tail((y / peak * 0.3 * vel).astype(np.float32), 0.02)


def creak(dur=0.9, vel=1.0, tag="creak"):
    """Wooden door creak: stick-slip FM-ish tone with irregular grain."""
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    r = rng(tag)
    # pitch rises then falls
    x = t / max(dur, 1e-3)
    f0 = 150.0 + 120.0 * np.sin(x * np.pi) ** 1.2 + 25.0 * np.sin(TWO_PI * 1.7 * t)
    grain = np.cumsum(r.standard_normal(n))
    grain = grain - np.mean(grain)
    grain = grain / (np.max(np.abs(grain)) + 1e-9)
    phase = TWO_PI * np.cumsum(f0 * (1.0 + 0.06 * grain)) / SR
    y = signal.sawtooth(phase, 0.35).astype(np.float32)
    y = bandpass(y, 220, 2600, 2)
    am = 0.45 + 0.55 * (np.abs(signal.sosfilt(signal.butter(2, 28.0 / (SR / 2), "low", output="sos"),
                                                    r.standard_normal(n))) * 18.0).clip(0, 1)
    env = smooth_env(n, 0.06, 0.12) * (0.25 + 0.75 * np.sin(x * np.pi) ** 0.7)
    y = (y * am * env).astype(np.float32)
    # friction hiss
    hiss = bandpass(r.standard_normal(n).astype(np.float32), 1800, 5200, 1) * am * env * 0.18
    y = y + hiss
    peak = max(1e-6, float(np.abs(y).max()))
    return (y / peak * 0.36 * vel).astype(np.float32)


def whoomp(dur=1.3, vel=1.0, tag="whoomp", rise=0.35):
    """Air-pressure whoomp: low noise with sweeping band + sine drop."""
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    nz = noise_band(n, 45, 380, f"{tag}_n", 2, pink=True)
    # sweeping band via two static bands crossfaded
    lo = lowpass(nz, 180, 2)
    hi = bandpass(rng(f"{tag}_hi").standard_normal(n).astype(np.float32), 180, 900, 2)
    x = t / max(dur, 1e-3)
    mix = np.clip(x / rise, 0, 1)
    y = lo * (1.0 - 0.7 * mix) + hi * 0.5 * mix
    env = smooth_env(n, 0.03, 0.25) * (0.35 + 0.65 * np.sin(np.clip(x / 0.9, 0, 1) * np.pi))
    tone = np.sin(TWO_PI * np.cumsum(95.0 * np.exp(-x * 0.9) + 42.0) / SR) * 0.45
    y = (y * env + tone * env).astype(np.float32)
    peak = max(1e-6, float(np.abs(y).max()))
    return (y / peak * 0.5 * vel).astype(np.float32)


def clunk(vel=1.0, pitch=120.0, dur=0.55, tag="clunk"):
    """Mechanical lever clunk: heavy thunk + metallic ring."""
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    thunk = np.sin(TWO_PI * pitch * t * (1.0 + 0.5 * np.exp(-t / 0.02))) * np.exp(-t / 0.07)
    r = rng(tag)
    ring = np.zeros(n)
    for i, ratio in enumerate((2.9, 4.3, 6.25, 8.8)):
        f = pitch * ratio * (1.0 + (r.random() - 0.5) * 0.04)
        ring += (1.0 / (i + 1)) * np.sin(TWO_PI * f * t + r.random() * 6.28) * np.exp(-t / (0.10 / (1 + 0.45 * i)))
    nclick = bandpass(r.standard_normal(n).astype(np.float32), 700, 4200, 1) * np.exp(-t / 0.012).astype(np.float32)
    y = (thunk + 0.45 * ring + 0.5 * nclick).astype(np.float32)
    y *= (1.0 - np.exp(-t / 0.0015)).astype(np.float32)
    peak = max(1e-6, float(np.abs(y).max()))
    return _fade_tail(y / peak * 0.52 * vel, 0.03)


def clock_strike(vel=1.0, base=98.0, dur=3.2, tag="strike"):
    """Deep single clock strike / low bell with long decay."""
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    y = np.zeros(n)
    partials = ((1.0, 1.0, 1.2), (2.0, 0.55, 0.9), (2.4, 0.30, 0.6), (3.0, 0.28, 0.5), (4.2, 0.16, 0.35), (5.4, 0.10, 0.25), (6.8, 0.06, 0.18))
    for ratio, w, tau in partials:
        f = base * ratio
        if f > 0.42 * SR:
            continue
        y += w * np.sin(TWO_PI * f * t + 0.2 * ratio) * np.exp(-t / tau)
    y *= (1.0 - np.exp(-t / 0.004))
    r = rng(tag)
    strike = bandpass(r.standard_normal(n).astype(np.float32), 500, 3500, 1) * np.exp(-t / 0.01).astype(np.float32)
    y = lowpass((y.astype(np.float32) + 0.35 * strike), 2800, 2)
    peak = max(1e-6, float(np.abs(y).max()))
    return _fade_tail((y / peak * 0.5 * vel).astype(np.float32), 0.08)


def ratchet_click(vel=1.0, base=1900.0, tag="ratchet"):
    """Short mechanical ratchet click (pawl + body)."""
    n = int(0.085 * SR)
    t = np.arange(n, dtype=np.float64) / SR
    r = rng(tag)
    click = bandpass(r.standard_normal(n).astype(np.float32), base * 0.8, base * 2.4, 2) * np.exp(-t / 0.004).astype(np.float32)
    body = np.sin(TWO_PI * base * 0.42 * t) * np.exp(-t / 0.012)
    tick = np.sin(TWO_PI * base * 1.7 * t + 0.3) * np.exp(-t / 0.006)
    y = 0.9 * click + 0.5 * body.astype(np.float32) + 0.35 * tick.astype(np.float32)
    y *= (1.0 - np.exp(-t / 0.0008)).astype(np.float32)
    peak = max(1e-6, float(np.abs(y).max()))
    return _fade_tail((y / peak * 0.34 * vel).astype(np.float32), 0.01)


def oil_drop(vel=1.0):
    """Tiny oil 'plip' (pitch-rising bubble)."""
    n = int(0.11 * SR)
    t = np.arange(n, dtype=np.float64) / SR
    f = 420.0 + 900.0 * (1.0 - np.exp(-t / 0.018))
    y = np.sin(TWO_PI * np.cumsum(f) / SR) * np.exp(-t / 0.022)
    y *= (1.0 - np.exp(-t / 0.001)).astype(np.float64)
    return _fade_tail((y * 0.45 * vel).astype(np.float32), 0.01)


def thunderclap(dur=3.0, vel=1.0, tag="thunder"):
    """Broadband thunder crack + rolling low rumble."""
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    r = rng(tag)
    crack = highpass(r.standard_normal(n).astype(np.float32), 900, 1) * (np.exp(-t / 0.045) + 0.5 * np.exp(-t / 0.22)).astype(np.float32)
    roll = noise_band(n, 24, 190, f"{tag}_roll", 2, pink=True)
    env = smooth_env(n, 0.005, dur * 0.5) * (0.35 + 0.65 * np.exp(-t / (dur * 0.28)))
    rumble = (0.55 + 0.45 * np.abs(signal.sosfilt(signal.butter(2, 5.0 / (SR / 2), "low", output="sos"),
                                                      r.standard_normal(n)))) * 4.0
    y = (0.55 * crack * np.exp(-t / 0.5).astype(np.float32) + 1.3 * roll * env * np.clip(rumble, 0, 2.0)).astype(np.float32)
    peak = max(1e-6, float(np.abs(y).max()))
    return _fade_tail(y / peak * 0.65 * vel, 0.25)


def metal_crash(dur=2.4, vel=1.0, tag="crash"):
    """Metal machine crash: inharmonic clangs + scrapes."""
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    r = rng(tag)
    y = np.zeros(n)
    for i in range(9):
        f = 240.0 + 1900.0 * r.random() ** 1.4 + 130.0 * i
        tau = 0.55 / (1.0 + 0.35 * i)
        y += (1.0 / (1.0 + 0.5 * i)) * np.sin(TWO_PI * f * t + r.random() * 6.28) * np.exp(-t / tau)
        y += 0.25 * np.sin(TWO_PI * f * 1.006 * t + r.random() * 6.28) * np.exp(-t / (tau * 0.8))
    rattle = bandpass(r.standard_normal(n).astype(np.float32), 500, 5200, 1)
    am = np.abs(signal.sosfilt(signal.butter(2, 13.0 / (SR / 2), "low", output="sos"), r.standard_normal(n))) * 20.0
    y += 0.8 * rattle * np.clip(am, 0, 1.6) * np.exp(-t / 0.55)
    y *= (1.0 - np.exp(-t / 0.003))
    y = highpass(lowpass(y.astype(np.float32), 6500, 2), 55, 1)
    peak = max(1e-6, float(np.abs(y).max()))
    return _fade_tail(y / peak * 0.55 * vel, 0.25)


def thump(vel=1.0, tag="thump", pitch=68.0, dur=0.45):
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    y = np.sin(TWO_PI * pitch * t * (1.0 + 0.7 * np.exp(-t / 0.035))) * np.exp(-t / (dur * 0.32))
    r = rng(tag)
    y += 0.55 * lowpass(r.standard_normal(n).astype(np.float32), 380, 2) * np.exp(-t / 0.06).astype(np.float32)
    y *= (1.0 - np.exp(-t / 0.002))
    peak = max(1e-6, float(np.abs(y).max()))
    return _fade_tail((y / peak * 0.5 * vel).astype(np.float32), 0.03)


def soft_chime(freq=880.0, dur=4.0, vel=1.0):
    y = soft_bell(freq, dur, 1.0, tag="chime")
    y2 = soft_bell(freq * 1.5, dur, 1.0, tag="chime2")
    n = min(len(y), len(y2))
    out = y[:n] + 0.35 * y2[:n]
    peak = max(1e-6, float(np.abs(out).max()))
    return (out / peak * 0.38 * vel).astype(np.float32)


def reverb_stereo(x, decay=0.45, mix=0.22, tag="rev", damp=3200.0):
    """Lightweight stereo Schroeder reverb for mono or stereo input (n,) or (n,2)."""
    x = np.asarray(x, dtype=np.float32)
    if x.ndim == 1:
        xm = x
    else:
        xm = x.mean(axis=1).astype(np.float32)
    n = len(xm)
    tail = int(min(1.6, max(0.3, decay * 2.2)) * SR)
    nout = n + tail
    outs = []
    for ch in range(2):
        acc = np.zeros(nout, dtype=np.float64)
        for i, d in enumerate((0.0297, 0.0371, 0.0411, 0.0437)):
            ds = int(d * SR * (1.0 + 0.07 * ch + 0.013 * i))
            g = decay * (0.92 ** i)
            a = np.zeros(ds + 1)
            a[0] = 1.0
            a[ds] = -g
            comb = signal.lfilter([1.0], a, xm.astype(np.float64))
            acc[:len(comb)] += comb[:nout]
        for d in (0.0050, 0.0017):
            ds = int(d * SR * (1.0 + 0.1 * ch))
            b = np.zeros(ds + 1)
            b[0] = -0.7
            b[ds] = 0.7
            a = np.zeros(ds + 1)
            a[0] = 1.0
            a[ds] = -0.7
            acc = signal.lfilter(b, a, acc)
        acc = lowpass(acc.astype(np.float32), damp, 2).astype(np.float32)
        outs.append(acc)
    wet = np.stack(outs, axis=1) * (1.0 / 4.0)
    dry = np.zeros((nout, 2), dtype=np.float32)
    dry[:n, 0] = xm
    dry[:n, 1] = xm
    out = dry * (1.0 - mix) + wet * mix
    peak = max(1e-6, float(np.abs(out).max()))
    dry_peak = max(1e-6, float(np.abs(dry).max()))
    return (out * (dry_peak / peak) if peak > dry_peak else out).astype(np.float32)
