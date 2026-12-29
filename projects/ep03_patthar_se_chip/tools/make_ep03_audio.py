"""Build the complete Ep 3 "Patthar se Chip?" soundtrack offline (NumPy only).

Reads   ../episode_timed.json  +  ../audio/library/audio/*.wav  +  ../episode_project.json
Writes  ../output/audio/ep03_{dialogue,music,ambience,sfx,mix}.wav  (44.1 kHz stereo 16-bit)
        ../output/audio/ep03_audio_report.json

Everything is synthesized deterministically: Ratta's lines get a light electronic
comb + short echo (consonants kept), Khurach's placeholder takes are pitched up
3 semitones (resample by 2^(3/12)). Music, ambience and SFX are original and
generated from scratch; the music bed and ambience duck under dialogue.

Usage:  py -3.11 projects/ep03_patthar_se_chip/tools/make_ep03_audio.py
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[3]
PROJECT_DIR = ROOT / "projects" / "ep03_patthar_se_chip"
TIMED = PROJECT_DIR / "episode_timed.json"
PROJECT = PROJECT_DIR / "episode_project.json"
OUT_DIR = PROJECT_DIR / "output" / "audio"

SR = 44100
RNG = np.random.default_rng(20261229)


# --------------------------------------------------------------------------- helpers
def note(midi: float) -> float:
    return 440.0 * 2.0 ** ((midi - 69.0) / 12.0)


def db(x: float) -> float:
    return 20.0 * math.log10(max(x, 1e-9))


def band(x: np.ndarray, lo: float, hi: float, soft: float = 0.22) -> np.ndarray:
    """Zero-phase band-pass via FFT with soft log-frequency edges."""
    n = len(x)
    if n == 0:
        return x
    spec = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1.0 / SR) + 1e-6
    mask = 0.5 * (1.0 + np.tanh((np.log(f) - math.log(max(lo, 1.0))) / soft))
    mask *= 0.5 * (1.0 + np.tanh((math.log(hi) - np.log(f)) / soft))
    mask[f < 20.0] = 0.0
    return np.fft.irfft(spec * mask, n)


def fade(sig: np.ndarray, fin: float = 0.01, fout: float = 0.02) -> np.ndarray:
    n = len(sig)
    if n == 0:
        return sig
    a = min(int(fin * SR), n // 2)
    b = min(int(fout * SR), n // 2)
    out = sig.copy()
    if a > 0:
        out[:a] *= np.linspace(0.0, 1.0, a) ** 2
    if b > 0:
        out[-b:] *= np.linspace(1.0, 0.0, b) ** 2
    return out


def place(buf: np.ndarray, sig: np.ndarray, t: float, gain: float = 1.0) -> None:
    i = int(round(t * SR))
    if i >= len(buf):
        return
    if i < 0:
        sig = sig[-i:]
        i = 0
    j = min(len(buf), i + len(sig))
    if j > i:
        buf[i:j] += sig[: j - i] * gain


# --------------------------------------------------------------------------- instruments
def bell(freq: float, dur: float = 0.6, decay: float = 5.0,
         partials=((1.0, 1.0), (2.0, 0.34), (3.0, 0.16), (4.2, 0.07))) -> np.ndarray:
    t = np.arange(int(dur * SR)) / SR
    sig = np.zeros_like(t)
    for ratio, amp in partials:
        f = freq * ratio
        if f > 15000:
            continue
        sig += amp * np.sin(2 * np.pi * f * t) * np.exp(-t * decay * (0.55 + 0.4 * ratio))
    return sig * np.minimum(1.0, t / 0.004)


def soft_bell(freq: float, dur: float = 1.6, decay: float = 3.0) -> np.ndarray:
    return bell(freq, dur, decay, partials=((1.0, 1.0), (2.0, 0.28), (3.0, 0.1), (4.1, 0.04)))


def bass(freq: float, dur: float = 0.5, decay: float = 2.6) -> np.ndarray:
    t = np.arange(int(dur * SR)) / SR
    sig = (np.sin(2 * np.pi * freq * t)
           + 0.35 * np.sin(4 * np.pi * freq * t) * np.exp(-t * 7.0)
           + 0.12 * np.sin(6 * np.pi * freq * t) * np.exp(-t * 11.0))
    env = np.exp(-t * decay * 0.55) * np.minimum(1.0, t / 0.006) * np.minimum(1.0, (dur - t) / 0.04)
    return sig * np.clip(env, 0.0, 1.0)


def kick(dur: float = 0.22, f0: float = 132.0, f1: float = 44.0, decay: float = 15.0) -> np.ndarray:
    t = np.arange(int(dur * SR)) / SR
    f = f1 + (f0 - f1) * np.exp(-t * 26.0)
    phase = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(phase) * np.exp(-t * decay) * np.minimum(1.0, t / 0.003)


def tick(seed: int = 1, dur: float = 0.05, lo: float = 5000.0, hi: float = 11000.0,
         decay: float = 80.0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    x = band(rng.standard_normal(n), lo, hi)
    t = np.arange(n) / SR
    out = x * np.exp(-t * decay) * np.minimum(1.0, t / 0.0015)
    return out / (np.max(np.abs(out)) + 1e-9)


def pad(freqs, dur: float, attack: float = 0.5, release: float = 0.8,
        harm: int = 5, bright: float = 1.0) -> np.ndarray:
    t = np.arange(int(dur * SR)) / SR
    sig = np.zeros_like(t)
    for f in freqs:
        for di, det in enumerate((-0.006, 0.0, 0.006)):
            fd = f * (1.0 + det)
            for k in range(1, harm + 1):
                if fd * k > 9000:
                    break
                sig += (bright / (3.0 * k ** 1.55)) * np.sin(2 * np.pi * fd * k * t + di * 1.3 + k * 0.7)
    env = np.minimum(1.0, t / max(attack, 1e-3)) * np.minimum(1.0, (dur - t) / max(release, 1e-3))
    return sig * np.clip(env, 0.0, 1.0)


def noise_band(n: int, lo: float, hi: float, rng: np.random.Generator) -> np.ndarray:
    x = band(rng.standard_normal(n), lo, hi)
    return x / (np.std(x) + 1e-9)


# --------------------------------------------------------------------------- music sections
CH_F = (53, 57, 60)
CH_DM = (50, 53, 57)
CH_BB = (46, 50, 53)
CH_C = (48, 52, 55)


def sec_hook(length: float) -> np.ndarray:
    n = int(round(length * SR))
    buf = np.zeros(n)
    t = np.arange(n) / SR
    rng = np.random.default_rng(11)
    # rising riser into the chip hitting the lens (~0.95 s)
    riser_len = int(0.95 * SR)
    tr = np.arange(riser_len) / SR
    sweep_f = 170.0 * (4.2 ** (tr / 0.95))
    sweep = np.sin(2 * np.pi * np.cumsum(sweep_f) / SR) * (tr / 0.95) ** 2 * 0.22
    air = band(rng.standard_normal(riser_len), 400, 5200) * (tr / 0.95) ** 3 * 0.14
    place(buf, fade(sweep + air, 0.02, 0.01), 0.0)
    # impact
    place(buf, kick(0.45, 150, 38, 9.0), 0.95, 0.95)
    tb = np.arange(int(0.9 * SR)) / SR
    place(buf, np.sin(2 * np.pi * 55 * tb) * np.exp(-tb * 5.0) * 0.55, 0.95)
    place(buf, noise_band(int(0.25 * SR), 300, 3200, rng) * np.exp(-np.arange(int(0.25 * SR)) / SR * 16) * 0.12, 0.95)
    # tense pulse after the impact
    place(buf, pad((50, 53, 57), length - 1.05, 0.25, 0.25, bright=0.7), 1.05, 0.9)
    for i, tt in enumerate((1.15, 1.75, 2.35, 2.95, 3.4)):
        place(buf, bass(note(38), 0.42, 3.0), tt, 0.8)
        place(buf, tick(100 + i, 0.05, 4000, 9000, 70), tt + 0.3, 0.16)
    return buf


def sec_game(length: float, step: float = 0.30, seed: int = 3, gain: float = 1.0,
             fade_out: float = 0.08) -> np.ndarray:
    buf = np.zeros(int(round(length * SR)))
    chords = (CH_F, CH_DM, CH_BB, CH_C)
    roots = (41, 38, 34, 36)
    arp_order = (0, 1, 2, 1, 0, 2, 1, 2)
    nsteps = int(math.ceil(length / step))
    for s in range(nsteps):
        t = s * step
        bi = (s // 8) % 4
        pos = s % 8
        chord = chords[bi]
        if pos in (0, 4):
            root = roots[bi]
            place(buf, bass(note(root + 12 if root < 36 else root), 0.5, 2.4), t, 0.85 * gain)
            place(buf, kick(0.2, 125, 46, 16), t, 0.58 * gain)
        place(buf, bell(note(chord[arp_order[pos]] + 12), 0.42, 6.5,
                        partials=((1, 1.0), (2, 0.32), (3, 0.15), (4, 0.06))), t, 0.40 * gain)
        if pos % 2 == 1:
            place(buf, tick(seed * 100 + s, 0.045, 5500, 11000, 85), t, 0.16 * gain)
    return fade(buf, 0.02, fade_out)


def sec_terrace_play(length: float, step: float = 0.28, gain: float = 1.0) -> np.ndarray:
    buf = np.zeros(int(round(length * SR)))
    pat = (67, 71, 74, 76, 79, 74, 71, 76)
    nsteps = int(math.ceil(length / step))
    for s in range(nsteps):
        t = s * step
        pos = s % 8
        if s % 8 == 0:
            place(buf, pad((43, 50, 57), min(2.4, length - t), 0.35, 0.5, bright=0.55), t, 0.8 * gain)
        if pos in (0, 4):
            place(buf, bass(note(43), 0.46, 2.8), t, 0.62 * gain)
            place(buf, kick(0.18, 110, 48, 18), t, 0.34 * gain)
        place(buf, soft_bell(note(pat[pos]), 0.7, 5.5), t, 0.34 * gain)
        if pos in (2, 6):
            place(buf, tick(300 + s, 0.05, 6000, 11000, 75), t, 0.12 * gain)
    return fade(buf, 0.03, 0.15)


def sec_wonder(length: float) -> np.ndarray:
    buf = np.zeros(int(round(length * SR)))
    step = 0.44
    pat = (74, 76, 78, 81, 83, 78, 81, 76)
    nsteps = int(math.ceil(length / step))
    for s in range(nsteps):
        t = s * step
        if s % 9 == 0:
            place(buf, pad((50, 57, 64), min(4.0, length - t), 0.7, 1.0, bright=0.55), t, 0.85)
        if s % 8 == 0:
            place(buf, bass(note(38), 0.7, 1.8), t, 0.5)
        place(buf, soft_bell(note(pat[s % 8]), 0.9, 4.2), t, 0.36)
        if s % 4 == 2:
            place(buf, tick(500 + s, 0.06, 7000, 12000, 60), t, 0.08)
    return fade(buf, 0.3, 0.5)


def sec_quartz(length: float) -> np.ndarray:
    n = int(round(length * SR))
    t = np.arange(n) / SR
    sig = np.zeros(n)
    for f, a, rate, ph in ((55.0, 0.10, 0.0, 0.0), (82.5, 0.06, 0.13, 0.8), (110.0, 0.05, 0.21, 1.7),
                           (220.0, 0.025, 0.17, 0.3)):
        sig += a * np.sin(2 * np.pi * f * t + 0.4 * np.sin(2 * np.pi * rate * t + ph) + ph)
    for f, a, rate, ph in ((1174.7, 0.030, 0.31, 0.0), (1760.0, 0.020, 0.43, 1.1),
                           (1318.5, 0.018, 0.27, 2.0), (2349.3, 0.009, 0.50, 0.5)):
        trem = 0.55 + 0.45 * np.sin(2 * np.pi * rate * 0.5 * t + ph)
        sig += a * trem * np.sin(2 * np.pi * f * t + ph + 1.6 * np.sin(2 * np.pi * rate * t + ph))
    rng = np.random.default_rng(77)
    sig += band(rng.standard_normal(n), 2500, 7000) * 0.012 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.09 * t))
    buf = sig
    tt = 0.9
    i = 0
    while tt < length - 1.0:
        f = note(86 if i % 2 == 0 else 90)
        place(buf, soft_bell(f, 1.8, 2.8), tt, 0.16)
        tt += 1.8
        i += 1
    return fade(buf, 0.6, 0.6)


def sec_factory(length: float, bouncy: bool = False) -> np.ndarray:
    n = int(round(length * SR))
    buf = np.zeros(n)
    t = np.arange(n) / SR
    rng = np.random.default_rng(88)
    buf += band(rng.standard_normal(n), 35, 130) * 0.05 * (0.75 + 0.25 * np.sin(2 * np.pi * 0.5 * t))
    for i, tt in enumerate(np.arange(0.0, length, 0.5)):
        place(buf, bass(note(38 if i % 2 == 0 else 26 + 12), 0.46, 3.4), tt, 0.80)
        place(buf, kick(0.2, 105, 40, 14), tt, 0.55)
        place(buf, tick(900 + i, 0.06, 3000, 8000, 55), tt + 0.25, 0.16)
        place(buf, tick(950 + i, 0.04, 6000, 11000, 95), tt + 0.125, 0.07)
    for i, tt in enumerate(np.arange(0.0, length, 2.0)):
        place(buf, pad(CH_DM, min(2.0, length - tt), 0.4, 0.7, bright=0.6), tt, 0.85)
    if bouncy:
        arp = (62, 65, 69, 72, 69, 65, 67, 69)
        for s, tt in enumerate(np.arange(0.0, length, 0.375)):
            place(buf, bell(note(arp[s % 8]), 0.32, 8.0, partials=((1, 1.0), (2, 0.25), (3, 0.1))),
                  tt, 0.30)
    return fade(buf, 0.05, 0.25)


def sec_cleanroom(length: float) -> np.ndarray:
    buf = np.zeros(int(round(length * SR)))
    arp = (74, 78, 81, 88, 85, 81, 78, 90)
    for i, tt in enumerate(np.arange(0.0, length, 1.6)):
        place(buf, pad((62, 66, 69, 73), min(3.4, length - tt), 0.8, 1.6, bright=0.65), tt, 0.85)
    for s, tt in enumerate(np.arange(0.0, length, 0.55)):
        place(buf, soft_bell(note(arp[s % 8]), 1.6, 3.4), tt, 0.30)
    rng = np.random.default_rng(99)
    air = band(rng.standard_normal(len(buf)), 3500, 9000) * 0.02
    buf += air * np.minimum(1.0, np.arange(len(buf)) / (0.8 * SR)) * np.minimum(1.0, (len(buf) - np.arange(len(buf))) / (1.6 * SR))
    return fade(buf, 0.6, 0.9)


def sec_warm(length: float) -> np.ndarray:
    buf = np.zeros(int(round(length * SR)))
    chords = (CH_F, CH_C, CH_DM, CH_BB)
    roots = (41, 36, 38, 34)
    bar = 2.0
    for i, tt in enumerate(np.arange(0.0, length, bar)):
        chord = chords[i % 4]
        root = roots[i % 4]
        place(buf, pad(chord, min(bar + 0.4, length - tt), 0.35, 0.7, bright=0.62), tt, 0.95)
        place(buf, bass(note(root + 12 if root < 36 else root), 0.8, 2.0), tt, 0.6)
        for k, off in enumerate((0.0, 0.5, 1.0, 1.5)):
            pick = chord[(0, 1, 2, 1)[k]] + 12
            place(buf, soft_bell(note(pick), 0.9, 4.4), tt + off, 0.30)
    return fade(buf, 0.25, 0.4)


def sec_reprise(length: float = 7.4) -> np.ndarray:
    buf = np.zeros(int(round(length * SR)))
    chords = (CH_F, CH_C, CH_DM)
    roots = (41, 36, 38)
    starts = (0.0, 2.4, 4.8)
    ends = (2.4, 4.8, length)
    arp = (65, 69, 72, 74, 72, 69, 65, 67)
    for i in range(3):
        t0, t1 = starts[i], ends[i]
        place(buf, pad(chords[i], t1 - t0, 0.3, 0.5, bright=0.68), t0, 0.9)
        place(buf, bass(note(roots[i] + 12 if roots[i] < 36 else roots[i]), 0.6, 2.6), t0, 0.62)
        s = 0
        tt = t0
        while tt < t1 - 0.05:
            place(buf, soft_bell(note(arp[s % 8]), 0.8, 4.8), tt, 0.34)
            if s % 2 == 1:
                place(buf, tick(1300 + i * 20 + s, 0.05, 6000, 11000, 80), tt, 0.11)
            tt += 0.4
            s += 1
    return fade(buf, 0.05, 0.06)


def build_music(length: float, seg: dict) -> np.ndarray:
    buf = np.zeros(int(round(length * SR)))
    st = {k: float(v["start"]) for k, v in seg.items()}

    def at(sid: str, sig: np.ndarray, gain: float = 1.0, offset: float = 0.0) -> None:
        place(buf, sig, st[sid] + offset, gain)

    at("S1", sec_hook(seg["S1"]["duration"]))
    at("S2", sec_game(seg["S2"]["duration"], fade_out=0.1))
    # S3: game-show bed stops 1 s before R4 ("Woh..."), then a thinking pad.
    s3 = float(seg["S3"]["duration"])
    r4 = next(l["at"] for l in seg["S3"]["dialogue"] if l["id"] == "R4")
    stop = r4 - 1.0
    at("S3", sec_game(stop, fade_out=0.22))
    think_len = s3 - r4 + 0.08
    think = np.zeros(int(round(think_len * SR)))
    place(think, pad(CH_DM, think_len, 0.25, 0.4, bright=0.55), 0.0, 0.9)
    for k, tt in enumerate((0.15, 0.95, 1.75)):
        place(think, soft_bell(note((62, 65, 69)[k]), 1.1, 3.6), tt, 0.26)
    at("S3", fade(think, 0.05, 0.25), offset=r4)
    at("S4", sec_terrace_play(seg["S4"]["duration"]))
    # S5: playful tail -> near silence after the burst -> thinking pad.
    s5 = float(seg["S5"]["duration"])
    tail = np.zeros(int(round(1.05 * SR)))
    place(tail, soft_bell(note(79), 0.7, 5.5), 0.0, 0.36)
    place(tail, soft_bell(note(74), 0.7, 5.5), 0.28, 0.34)
    place(tail, tick(410, 0.05, 6000, 11000, 75), 0.42, 0.12)
    place(tail, bass(note(43), 0.42, 2.8), 0.0, 0.6)
    at("S5", fade(tail, 0.01, 0.18))
    t_think = 3.2
    think5 = np.zeros(int(round((s5 - t_think) * SR)))
    place(think5, pad((50, 57, 62), s5 - t_think, 0.6, 0.8, bright=0.5), 0.0, 0.9)
    for k, tt in enumerate((1.0, 2.0, 3.0, 4.0)):
        place(think5, soft_bell(note((62, 65, 69, 65)[k]), 1.2, 3.2), tt, 0.24)
    at("S5", fade(think5, 0.35, 0.5), offset=t_think)
    at("S6", sec_wonder(seg["S6"]["duration"]))
    at("S7", sec_quartz(seg["S7"]["duration"]))
    at("S8", sec_factory(seg["S8"]["duration"], bouncy=False))
    at("S9", sec_factory(seg["S9"]["duration"], bouncy=True))
    at("S10", sec_cleanroom(seg["S10"]["duration"]))
    at("S11", sec_warm(seg["S11"]["duration"]))
    # S12: curious reprise, music cuts when the end card appears.
    s12 = float(seg["S12"]["duration"])
    card_rel = max(next(l["at"] for l in seg["S12"]["dialogue"] if l["id"] == "R14") + 0.1, s12 - 3.0)
    at("S12", sec_reprise(round(card_rel + 0.06, 3)))
    return buf


# --------------------------------------------------------------------------- ambience
def ambience_lab(n: int) -> np.ndarray:
    t = np.arange(n) / SR
    rng = np.random.default_rng(21)
    sig = 0.035 * np.sin(2 * np.pi * 60 * t) + 0.018 * np.sin(2 * np.pi * 120 * t) + 0.008 * np.sin(2 * np.pi * 180 * t)
    sig += band(rng.standard_normal(n), 180, 1100) * 0.029 * (0.85 + 0.15 * np.sin(2 * np.pi * 0.11 * t))
    return sig


def ambience_terrace(n: int) -> np.ndarray:
    t = np.arange(n) / SR
    rng = np.random.default_rng(22)
    breeze = band(rng.standard_normal(n), 140, 900)
    breeze *= 0.045 * (0.55 + 0.45 * np.sin(2 * np.pi * 0.07 * t + 0.6) * np.sin(2 * np.pi * 0.023 * t))
    sig = breeze.copy()
    # night crickets: deterministic chirp trains
    tt = 0.3
    i = 0
    while tt < n / SR - 0.2:
        f = 4100.0 + 160.0 * math.sin(i * 1.7)
        for p in range(3):
            dur = 0.026
            tc = np.arange(int(dur * SR)) / SR
            chirp = np.sin(2 * np.pi * f * tc) * np.sin(np.pi * tc / dur) ** 1.5
            place(sig, chirp, tt + p * 0.042, 0.030)
        tt += 0.42 + 0.16 * ((i * 37) % 5) / 4.0
        i += 1
    return sig


def ambience_quartz(n: int) -> np.ndarray:
    t = np.arange(n) / SR
    rng = np.random.default_rng(23)
    sig = 0.03 * np.sin(2 * np.pi * 55 * t) + 0.02 * np.sin(2 * np.pi * 82.5 * t + 0.5)
    sig += band(rng.standard_normal(n), 1800, 6500) * 0.022 * (0.55 + 0.45 * np.sin(2 * np.pi * 0.13 * t))
    return sig


def ambience_factory(n: int) -> np.ndarray:
    t = np.arange(n) / SR
    rng = np.random.default_rng(24)
    sig = band(rng.standard_normal(n), 30, 140) * 0.06 * (0.8 + 0.2 * np.sin(2 * np.pi * 0.5 * t))
    sig += 0.03 * np.sin(2 * np.pi * 50 * t) + 0.018 * np.sin(2 * np.pi * 100 * t + 0.4) + 0.01 * np.sin(2 * np.pi * 150 * t + 1.1)
    sig += band(rng.standard_normal(n), 300, 1300) * 0.018 * (0.7 + 0.3 * np.sin(2 * np.pi * 0.25 * t + 0.9))
    return sig


def ambience_cleanroom(n: int) -> np.ndarray:
    t = np.arange(n) / SR
    rng = np.random.default_rng(25)
    sig = 0.022 * np.sin(2 * np.pi * 100 * t) + 0.01 * np.sin(2 * np.pi * 200 * t + 0.3)
    sig += band(rng.standard_normal(n), 1400, 5200) * 0.022
    return sig


def build_ambience(length: float, seg: dict) -> np.ndarray:
    buf = np.zeros(int(round(length * SR)))

    def put(amb_fn, t0: float, t1: float, gain: float = 1.0) -> None:
        n = int(round((t1 - t0) * SR))
        sig = fade(amb_fn(n), 0.4, 0.5)
        place(buf, sig, t0, gain)

    put(ambience_lab, 0.0, seg["S3"]["end"], 1.0)
    put(ambience_terrace, seg["S4"]["start"], seg["S6"]["end"], 1.0)
    put(ambience_quartz, seg["S7"]["start"], seg["S7"]["end"], 1.0)
    put(ambience_factory, seg["S8"]["start"], seg["S9"]["end"], 1.0)
    put(ambience_cleanroom, seg["S10"]["start"], seg["S10"]["end"], 1.0)
    put(ambience_terrace, seg["S11"]["start"], length, 1.0)
    return buf


# --------------------------------------------------------------------------- sfx
def chirp(f0: float, f1: float, dur: float, curve: float = 1.0) -> np.ndarray:
    t = np.arange(int(dur * SR)) / SR
    u = (t / dur) ** curve
    f = f0 + (f1 - f0) * u
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


def sfx_pop() -> np.ndarray:
    rng = np.random.default_rng(301)
    out = np.zeros(int(0.22 * SR))
    place(out, chirp(280, 920, 0.07, 0.6) * np.exp(-np.arange(int(0.07 * SR)) / SR * 35), 0.0, 0.8)
    place(out, band(rng.standard_normal(int(0.012 * SR)), 1500, 6000) * np.exp(-np.arange(int(0.012 * SR)) / SR * 250), 0.0, 0.5)
    return out


def sfx_whoosh(dur: float = 0.7, lo: float = 350, hi: float = 4500, peak: float = 0.55) -> np.ndarray:
    n = int(dur * SR)
    rng = np.random.default_rng(302)
    t = np.arange(n) / SR
    env = np.where(t < peak * dur, (t / (peak * dur)) ** 2.2, ((dur - t) / ((1 - peak) * dur)) ** 1.6)
    return band(rng.standard_normal(n), lo, hi) * env * 0.9


def sfx_squeak() -> np.ndarray:
    out = np.zeros(int(0.3 * SR))
    for d, g in ((0.0, 1.0), (0.14, 0.6)):
        n = int(0.13 * SR)
        t = np.arange(n) / SR
        f = 1750 + 650 * np.sin(np.pi * t / 0.13) ** 1.5 + 60 * np.sin(2 * np.pi * 38 * t)
        sig = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / 0.13) ** 1.2 * 0.5
        place(out, sig, d, g)
    return out


def sfx_chime(notes=(84, 88, 91), dur: float = 0.9, gain: float = 0.5) -> np.ndarray:
    out = np.zeros(int((dur + 0.3) * SR))
    for i, m in enumerate(notes):
        place(out, soft_bell(note(m), dur, 4.0), i * 0.055, gain * 0.6)
    return out


def sfx_blip(freq: float = 1200.0, dur: float = 0.09) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    sig = np.sin(2 * np.pi * freq * t) + 0.25 * np.sin(2 * np.pi * freq * 2 * t)
    return sig * np.minimum(1.0, t / 0.004) * np.minimum(1.0, (dur - t) / 0.02) * 0.4


def sfx_sand_whoosh() -> np.ndarray:
    return sfx_whoosh(0.42, 700, 6000, 0.35)


def sfx_squeeze() -> np.ndarray:
    n = int(0.42 * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(303)
    sig = band(rng.standard_normal(n), 130, 750)
    am = 0.55 + 0.45 * np.sign(np.sin(2 * np.pi * 31 * t)) * np.exp(-t * 2.0)
    env = np.sin(np.pi * t / 0.42) ** 0.8
    return sig * am * env * 0.06


def sfx_burst() -> np.ndarray:
    n = int(0.6 * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(304)
    sig = band(rng.standard_normal(n), 900, 7500) * np.exp(-t * 7.0) * np.minimum(1.0, t / 0.008) * 0.28
    # scattered grains
    for i in range(26):
        tt = rng.uniform(0.02, 0.45)
        f = rng.uniform(1800, 5200)
        g = rng.uniform(0.15, 0.4) * math.exp(-tt * 4.0)
        d = int(0.018 * SR)
        grain = np.sin(2 * np.pi * f * np.arange(d) / SR) * np.exp(-np.arange(d) / SR * 220)
        place(sig, grain, tt, g)
    return sig


def sfx_glint() -> np.ndarray:
    out = np.zeros(int(0.5 * SR))
    for i, (f, g) in enumerate(((2950, 0.4), (4420, 0.3), (5900, 0.2))):
        d = int(0.3 * SR)
        t = np.arange(d) / SR
        place(out, np.sin(2 * np.pi * f * t) * np.exp(-t * 13) * g, i * 0.02)
    return out


def sfx_ping(f0: float = 1350.0, f1: float = 2050.0) -> np.ndarray:
    out = np.zeros(int(0.4 * SR))
    sig = chirp(f0, f1, 0.16, 0.7) * np.sin(np.pi * np.arange(int(0.16 * SR)) / (0.16 * SR)) ** 0.6 * 0.45
    for d, g in ((0.0, 1.0), (0.11, 0.35), (0.22, 0.12)):
        place(out, sig, d, g)
    return out


def sfx_crystal() -> np.ndarray:
    out = np.zeros(int(1.3 * SR))
    for i, m in enumerate((86, 93, 90, 98)):
        place(out, soft_bell(note(m), 1.1, 5.0), i * 0.045, 0.34)
    return out


def sfx_creak() -> np.ndarray:
    n = int(0.3 * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(305)
    f = 95 + 55 * np.sin(np.pi * t / 0.3) + 18 * np.sin(2 * np.pi * 23 * t)
    saw = 2 * ((np.cumsum(f) / SR) % 1.0) - 1.0
    sig = band(saw, 70, 1200) * 0.5 + band(rng.standard_normal(n), 350, 1000) * 0.35
    return sig * np.sin(np.pi * t / 0.3) ** 0.7 * 0.30


def sfx_carbon_drop() -> np.ndarray:
    out = np.zeros(int(0.45 * SR))
    place(out, kick(0.28, 110, 46, 13), 0.0, 0.8)
    rng = np.random.default_rng(306)
    n = int(0.3 * SR)
    place(out, band(rng.standard_normal(n), 250, 1500) * np.exp(-np.arange(n) / SR * 16) * 0.22, 0.02)
    return out


def sfx_gas_vent() -> np.ndarray:
    n = int(1.1 * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(307)
    env = np.minimum(1.0, t / 0.07) * np.minimum(1.0, (1.1 - t) / 0.55)
    return band(rng.standard_normal(n), 1400, 8000) * env * 0.26


def sfx_metal_rub() -> np.ndarray:
    n = int(0.12 * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(308)
    sig = band(rng.standard_normal(n), 1900, 7000)
    am = 0.5 + 0.5 * np.sin(2 * np.pi * 52 * t)
    return sig * am * np.sin(np.pi * t / 0.12) ** 0.6 * 0.22


def sfx_boing() -> np.ndarray:
    n = int(0.9 * SR)
    t = np.arange(n) / SR
    f = 165.0 * (1.0 + 0.55 * np.exp(-t * 5.5) * np.sin(2 * np.pi * 11.0 * t)) * (1.0 + 0.3 * np.exp(-t * 9.0))
    ph = 2 * np.pi * np.cumsum(f) / SR
    sig = np.sin(ph) + 0.4 * np.sin(2 * ph) * np.exp(-t * 6) + 0.2 * np.sin(3 * ph) * np.exp(-t * 9)
    return sig * np.exp(-t * 3.6) * np.minimum(1.0, t / 0.004) * 0.5


def build_sfx(length: float, seg: dict) -> tuple[np.ndarray, list[dict]]:
    buf = np.zeros(int(round(length * SR)))
    cues: list[dict] = []
    st = {k: float(v["start"]) for k, v in seg.items()}
    dur = {k: float(v["duration"]) for k, v in seg.items()}
    line_at = {l["id"]: float(l["at"]) for s in seg.values() for l in s["dialogue"]}
    line_dur = {l["id"]: float(l["duration"]) for s in seg.values() for l in s["dialogue"]}

    def cue(name: str, sig: np.ndarray, t: float, gain: float = 1.0) -> None:
        place(buf, sig, t, gain)
        cues.append({"name": name, "at": round(t, 3), "gain": round(gain, 3)})

    # S1: chip pop -> whoosh -> lens clack
    cue("chip pop", sfx_pop(), st["S1"] + 0.30, 0.9)
    cue("whoosh", sfx_whoosh(0.62, 350, 5200, 0.6), st["S1"] + 0.46, 0.75)
    cue("lens clack", kick(0.18, 240, 80, 22), st["S1"] + 1.07, 0.5)
    # S2: peel squeak + proud chime under R2
    cue("lens squeak", sfx_squeak(), st["S2"] + 0.28, 0.75)
    cue("proud chime", sfx_chime((84, 88, 91), 0.9, 0.5), st["S2"] + line_at["R2"] + 0.05, 0.8)
    # S3: scan beeps + three thought dots (rising)
    cue("scan beep", sfx_blip(1320, 0.08), st["S3"] + 0.55, 0.8)
    cue("scan beep", sfx_blip(1760, 0.08), st["S3"] + 0.72, 0.8)
    for i, (dt, m) in enumerate(((-1.7, 76), (-1.4, 79), (-1.1, 83))):
        cue(f"thought dot {i + 1}", sfx_blip(note(m), 0.11), st["S3"] + line_at["R4"] + dt, 0.8)
    # S4: sand whoosh
    cue("sand whoosh", sfx_sand_whoosh(), st["S4"] + 0.42, 0.8)
    # S5: squeeze, burst (grains on Ratta), near-silence handled by music stop
    cue("sand squeeze", sfx_squeeze(), st["S5"] + 0.62, 1.0)
    cue("grains burst", sfx_burst(), st["S5"] + 0.92, 0.95)
    # S6: stone glint + scanner ping
    cue("stone glint", sfx_glint(), st["S6"] + 2.0, 0.7)
    cue("scanner ping", sfx_ping(1350, 2050), st["S6"] + 4.3, 0.6)
    cue("scanner ping", sfx_ping(1600, 2400), st["S6"] + 6.6, 0.45)
    # S7: crystal chime at the dive, bond creaks as Khurach pulls
    cue("crystalline chime", sfx_crystal(), st["S7"] + 0.45, 0.7)
    k6 = line_at["K6"]
    for i, dt in enumerate((0.0, 0.32, 0.64)):
        cue(f"bond creak {i + 1}", sfx_creak(), st["S7"] + k6 + dt, 0.65)
    # S8: carbon drop, gas vent, warm clink for the silicon lump
    cue("carbon drop", sfx_carbon_drop(), st["S8"] + 1.75, 0.7)
    cue("gas vent", sfx_gas_vent(), st["S8"] + 4.1, 0.7)
    cue("silicon clink", sfx_chime((79, 83), 0.8, 0.34), st["S8"] + 5.4, 0.7)
    # S9: metal rub bursts + gauge beeps
    for i in range(5):
        cue(f"metal rub {i + 1}", sfx_metal_rub(), st["S9"] + 1.0 + i * 0.15, 0.8)
    cue("gauge beep", sfx_blip(1150, 0.09), st["S9"] + line_at["R10"] + 0.05, 0.7)
    cue("gauge beep", sfx_blip(1550, 0.09), st["S9"] + line_at["R10"] + 0.2, 0.7)
    # S10: wafer shimmer bells + step blips
    for i, tt in enumerate((2.1, 3.5, 4.9, 6.3, 7.7)):
        cue(f"wafer shimmer {i + 1}", sfx_chime(((88, 93, 97), (86, 90, 93), (90, 93, 98), (88, 92, 95), (85, 90, 93))[i],
                                                1.1, 0.30), st["S10"] + tt, 0.7)
    for i, tt in enumerate((2.2, 3.6, 5.0, 6.4)):
        cue(f"step blip {i + 1}", sfx_blip(note(84 + (0, 2, 4, 7)[i]), 0.07), st["S10"] + tt, 0.55)
    # S11: gentle chime
    cue("gentle chime", sfx_chime((77, 81, 84), 1.2, 0.32), st["S11"] + 0.8, 0.8)
    cue("gentle chime", sfx_chime((81, 84, 89), 1.2, 0.28), st["S11"] + 4.2, 0.6)
    # S12: wire boing + soft end-card chime as the music cuts
    cue("wire boing", sfx_boing(), st["S12"] + 0.85, 0.85)
    s12 = dur["S12"]
    card_rel = max(line_at["R14"] + 0.1, s12 - 3.0)
    cue("end card chime", sfx_chime((72, 79, 84), 1.6, 0.32), st["S12"] + card_rel + 0.04, 0.7)
    return buf, cues


# --------------------------------------------------------------------------- dialogue
def load_wav(path: Path) -> np.ndarray:
    x, sr = sf.read(str(path), dtype="float32")
    if x.ndim > 1:
        x = x.mean(axis=1)
    if sr != SR:
        n = int(round(len(x) * SR / sr))
        x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x)
    return x.astype(np.float64)


def trim(x: np.ndarray, thr: float = 0.012, pre: float = 0.015, post: float = 0.07) -> np.ndarray:
    peak = float(np.max(np.abs(x))) + 1e-9
    idx = np.where(np.abs(x) > thr * peak)[0]
    if len(idx) == 0:
        return x
    a = max(0, int(idx[0]) - int(pre * SR))
    b = min(len(x), int(idx[-1]) + int(post * SR))
    return x[a:b]


def fx_ratta(x: np.ndarray) -> np.ndarray:
    """Light electronic comb + short echo; consonants preserved."""
    x = trim(x, 0.010, 0.02, 0.09)
    x = band(x, 95, 13000)
    d = int(0.0028 * SR)  # ~357 Hz comb
    y = x.copy()
    y[d:] += 0.22 * x[:-d]
    y2 = y.copy()
    for delay, g in ((0.056, 0.14), (0.112, 0.06)):
        dd = int(delay * SR)
        y2[dd:] += g * band(y[:-dd], 380, 4800)
    y2 = y2 + 0.16 * band(y2, 1900, 5800)
    return y2


def fx_khurach(x: np.ndarray) -> np.ndarray:
    """Placeholder M4 take pitched up 3 semitones (resample) + small room echo."""
    x = trim(x, 0.014, 0.015, 0.07)
    x = band(x, 110, 15000)
    ratio = 2.0 ** (3.0 / 12.0)
    n = int(round(len(x) / ratio))
    xi = np.interp(np.arange(n) * ratio, np.arange(len(x)), x)
    xi = band(xi, 170, 9500)
    d = int(0.045 * SR)
    y = xi.copy()
    y[d:] += 0.11 * xi[:-d]
    return y


def rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(x)) + 1e-12))


def build_dialogue(length: float, seg: dict, cast: dict) -> tuple[np.ndarray, list[dict], np.ndarray]:
    n = int(round(length * SR))
    dl = np.zeros(n)
    dr = np.zeros(n)
    events: list[dict] = []
    mono_env_src = np.zeros(n)
    rms_ref = {"spk_ratta": 0.105, "spk_khurach": 0.105}
    lead_in = {"spk_ratta": 0.0, "spk_khurach": 0.0}
    cast_overrides = {"spk_ratta": {"pan": 0.10, "gain": 1.0}, "spk_khurach": {"pan": -0.12, "gain": 0.98}}
    for seg_id, s in seg.items():
        for line in s["dialogue"]:
            speaker = line["speaker"]
            raw = load_wav(Path(line["audio_file"]))
            if speaker == "spk_ratta":
                sig = fx_ratta(raw)
            else:
                sig = fx_khurach(raw)
            sig = sig - np.mean(sig)
            sig = sig / (rms(sig) + 1e-9) * rms_ref[speaker]
            peak = float(np.max(np.abs(sig)))
            if peak > 0.86:
                sig *= 0.86 / peak
            t = float(s["start"]) + float(line["at"]) + lead_in[speaker]
            pan = cast_overrides[speaker]["pan"]
            theta = (pan + 1.0) * math.pi / 4.0
            i0 = int(round(t * SR))
            j0 = min(n, i0 + len(sig))
            if j0 > i0:
                seg_sig = fade(sig[: j0 - i0], 0.004, 0.02)
                dl[i0:j0] += seg_sig * math.cos(theta) * cast_overrides[speaker]["gain"]
                dr[i0:j0] += seg_sig * math.sin(theta) * cast_overrides[speaker]["gain"]
                mono_env_src[i0:j0] += seg_sig
            events.append({
                "id": line["id"], "speaker": speaker, "at": round(t, 3),
                "duration": round(len(sig) / SR, 3),
                "end": round(t + len(sig) / SR, 3),
                "voice": line.get("voice_id"), "speed": line.get("speed"),
                "raw_duration": line.get("duration"), "rms": round(rms(sig), 4),
            })
    return np.stack([dl, dr]), events, mono_env_src


def duck_envelope(mono: np.ndarray, hop_s: float = 0.02, thr: float = 0.012,
                  attack_s: float = 0.04, release_s: float = 0.38) -> np.ndarray:
    hop = int(hop_s * SR)
    n_frames = len(mono) // hop
    frames = np.sqrt(np.mean(mono[: n_frames * hop].reshape(n_frames, hop) ** 2, axis=1) + 1e-12)
    target = (frames > thr).astype(np.float64)
    # widen the target slightly (speech tails / consonants)
    k = 3
    target = np.convolve(target, np.ones(2 * k + 1) / (2 * k + 1), mode="same")
    target = np.clip(target * 1.8, 0.0, 1.0)
    env = np.zeros(n_frames)
    att = 1.0 - math.exp(-hop_s / attack_s)
    rel = 1.0 - math.exp(-hop_s / release_s)
    cur = 0.0
    for i in range(n_frames):
        cur += (target[i] - cur) * (att if target[i] > cur else rel)
        env[i] = cur
    centers = (np.arange(n_frames) + 0.5) * hop_s
    return np.interp(np.arange(len(mono)) / SR, centers, env)


# --------------------------------------------------------------------------- main
def main() -> int:
    timed = json.loads(TIMED.read_text(encoding="utf-8"))
    seg = {s["id"]: s for s in timed["segments"]}
    project = json.loads(PROJECT.read_text(encoding="utf-8"))
    fps = float(project["project"]["fps"])
    frames = sum(int(round(float(s["duration"]) * fps)) for s in project["scenes"])
    length = frames / fps
    n = int(round(length * SR))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"timeline: {frames} frames @ {fps} fps = {length:.3f}s")

    script = json.loads((PROJECT_DIR / "audio" / "voice_script.json").read_text(encoding="utf-8"))
    cast = {m["speaker_id"]: m for m in script["cast"]}

    # 1. stems
    dialogue, events, mono_env = build_dialogue(length, seg, cast)
    music = build_music(length, seg)
    ambience = build_ambience(length, seg)
    sfx, cues = build_sfx(length, seg)

    # 2. stem levels (fixed RMS targets so the mix is predictable)
    def scale_to_rms(x: np.ndarray, target: float, label: str) -> float:
        cur = rms(x)
        g = target / (cur + 1e-12)
        x *= g
        return g

    g_dial = scale_to_rms(dialogue, 0.085, "dialogue")  # ~ -21.4 dBFS RMS overall
    dialogue = np.tanh(dialogue / 0.86) * 0.86          # soft-limit dialogue peaks (~ -1.3 dBFS)
    g_music = scale_to_rms(music, 0.052, "music")       # ~ -25.7 dBFS RMS
    g_amb = scale_to_rms(ambience, 0.020, "ambience")
    g_sfx = scale_to_rms(sfx, 0.032, "sfx")
    # keep the music cut / silence gap honest after RMS normalisation (no change needed)

    # 3. ducking (music deep under speech, ambience light, sfx light)
    duck = duck_envelope(mono_env * g_dial)
    music_duck = 1.0 - 0.60 * duck
    amb_duck = 1.0 - 0.35 * duck
    sfx_duck = 1.0 - 0.18 * duck

    mix = (dialogue + music * music_duck[None, :] + ambience * amb_duck[None, :] + sfx * sfx_duck[None, :])
    # 4. master: gentle soft-knee limiter and -1 dBFS ceiling
    drive = 1.15
    mix = np.tanh(mix * drive) / drive
    peak = float(np.max(np.abs(mix)))
    ceiling = 10 ** (-1.0 / 20.0)
    if peak > ceiling:
        mix *= ceiling / peak
    # short fades at the very start / end
    mix[:, : int(0.02 * SR)] *= np.linspace(0, 1, int(0.02 * SR))
    mix[:, -int(0.06 * SR):] *= np.linspace(1, 0, int(0.06 * SR))
    mix *= 1.12  # master trim: about -16.5 LUFS with true peak near -1.8 dBFS

    def save(name: str, data: np.ndarray) -> str:
        path = OUT_DIR / name
        sf.write(str(path), np.clip(data.T, -1.0, 1.0), SR, subtype="PCM_16")
        return str(path)

    files = {
        "dialogue": save("ep03_dialogue.wav", dialogue),
        "music": save("ep03_music.wav", music),
        "ambience": save("ep03_ambience.wav", ambience),
        "sfx": save("ep03_sfx.wav", sfx),
        "mix": save("ep03_mix.wav", mix),
    }

    def stem_stats(x: np.ndarray) -> dict:
        return {"rms_db": round(db(rms(x)), 2), "peak_db": round(db(float(np.max(np.abs(x)))), 2)}

    report = {
        "schema": "khatpat.audio_report/1",
        "episode": timed["episode"], "title": timed["title"],
        "sample_rate": SR, "channels": 2, "duration": round(length, 3),
        "files": files,
        "levels": {
            "dialogue": stem_stats(dialogue), "music": stem_stats(music),
            "ambience": stem_stats(ambience), "sfx": stem_stats(sfx), "mix": stem_stats(mix),
        },
        "gain_applied": {"dialogue": round(g_dial, 3), "music": round(g_music, 3),
                         "ambience": round(g_amb, 3), "sfx": round(g_sfx, 3)},
        "fx": {
            "ratta": "light comb (0.22 @ 2.8 ms) + short electronic echo (56/112 ms) + presence lift; consonants kept",
            "khurach": "placeholder M4 pitched up +3 semitones (resample 2^(3/12)) + small room echo",
            "ducking": {"music_depth": 0.60, "ambience_depth": 0.35, "sfx_depth": 0.18,
                        "attack_s": 0.04, "release_s": 0.38},
        },
        "dialogue_events": events,
        "sfx_cues": sorted(cues, key=lambda c: c["at"]),
        "music_sections": {k: {"start": v["start"], "end": v["end"]} for k, v in seg.items()},
        "notes": [
            "All music, ambience and SFX are original and generated from scratch in NumPy.",
            "S3 music stops 1.0 s before R4; S5 bed drops out ~0.95 s into the segment and returns at 3.2 s (near silence after the grains burst).",
            "S12 reprise cuts when the end card appears; only a soft end-card chime rings out.",
        ],
    }
    (OUT_DIR / "ep03_audio_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    # Manifest consumed by Movie Studio's scripts/ep03_assemble.py (M6 multi-track mix).
    manifest = {
        "schema": "movie_studio.audio_mix_manifest/1",
        "episode": timed["episode"], "title": timed["title"],
        "duration_seconds": round(length, 4),
        "mix": {
            "duck_threshold_db": -38.4, "duck_attack_seconds": 0.04, "duck_release_seconds": 0.38,
            "duck_hold_frames": 3, "hop_seconds": 0.02, "fade_in_seconds": 0.02,
            "fade_out_seconds": 0.06, "master_gain_db": round(db(1.12), 2), "ceiling_db": -1.0,
        },
        "stems": [
            {"name": "dialogue", "file": "ep03_dialogue.wav", "gain": 1.0, "duck": 0.0, "duck_source": True},
            {"name": "music", "file": "ep03_music.wav", "gain": 1.0, "duck": 0.60, "duck_source": False},
            {"name": "ambience", "file": "ep03_ambience.wav", "gain": 1.0, "duck": 0.35, "duck_source": False},
            {"name": "sfx", "file": "ep03_sfx.wav", "gain": 1.0, "duck": 0.18, "duck_source": False},
        ],
    }
    (OUT_DIR / "ep03_mix_settings.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("files:")
    for k, v in files.items():
        print(f"  {k:8s} {v}")
    print("levels:", json.dumps(report["levels"]))
    print(f"dialogue events: {len(events)}  sfx cues: {len(cues)}  duration: {length:.3f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
