"""Original score, ambience beds and 19 planned SFX cues for Episode 04.

All content is synthesised deterministically from maths + seeded noise, except a
few short repo-internal free SFX clips from ``projects/audio`` that are reused
only where they genuinely fit (riser, whoosh, impact).  No video is rendered here.
"""
from __future__ import annotations

import math

import numpy as np
import soundfile as sf

from config import REPO
import audio_synth as sy
from audio_synth import SR, TWO_PI

FPS = 30
TOTAL_FRAMES = 13441
N = TOTAL_FRAMES * (SR // FPS)          # 21,505,600 samples == 448.033333 s
DURATION_S = TOTAL_FRAMES / FPS
FREE_AUDIO_DIR = REPO / "projects" / "audio"

# motif: three rising notes F4 -> A4 -> C5 (Abundance Future signature)
MOTIF = (349.23, 440.00, 523.25)
CHORDS = {
    "F":  (174.61, 261.63, 349.23, 440.00),   # F3 C4 F4 A4
    "Dm": (146.83, 220.00, 293.66, 349.23),   # D3 A3 D4 F4
    "Bb": (116.54, 174.61, 233.08, 293.66),   # Bb2 F3 Bb3 D4
    "C":  (130.81, 196.00, 261.63, 329.63),   # C3 G3 C4 E4
    "Gm": (98.00, 146.83, 196.00, 233.08),    # G2 D3 G3 Bb3
    "Am": (110.00, 164.81, 220.00, 261.63),   # A2 E3 A3 C4
    "Fmaj9": (174.61, 220.00, 261.63, 329.63, 392.00),
}


# --------------------------------------------------------------------------- mixing helpers
def add_clip(buf, clip, t, gain=1.0, pan=0.0):
    """Add a mono or stereo clip to stereo buffer at time t (seconds)."""
    start = int(round(t * SR))
    clip = np.asarray(clip, dtype=np.float32)
    if clip.ndim == 1:
        n = len(clip)
        if start < 0:
            clip = clip[-start:]
            n = len(clip)
            start = 0
        if start >= len(buf) or n <= 0:
            return
        n = min(n, len(buf) - start)
        a = (pan + 1.0) * math.pi / 4.0
        buf[start:start + n, 0] += clip[:n] * (math.cos(a) * gain)
        buf[start:start + n, 1] += clip[:n] * (math.sin(a) * gain)
    else:
        n = len(clip)
        if start < 0:
            clip = clip[-start:]
            n = len(clip)
            start = 0
        if start >= len(buf) or n <= 0:
            return
        n = min(n, len(buf) - start)
        gl = gain * min(1.4142, math.cos((pan + 1.0) * math.pi / 4.0) * 1.4142)
        gr = gain * min(1.4142, math.sin((pan + 1.0) * math.pi / 4.0) * 1.4142)
        buf[start:start + n, 0] += clip[:n, 0] * gl
        buf[start:start + n, 1] += clip[:n, 1] * gr


def fade_region(buf, a, b, fi=0.005, fo=0.05):
    """Apply fade-in/fade-out inside [a, b] (seconds)."""
    ia, ib = max(0, int(round(a * SR))), min(len(buf), int(round(b * SR)))
    if ib <= ia:
        return
    nfi, nfo = min(ib - ia, int(fi * SR)), min(ib - ia, int(fo * SR))
    if nfi > 1:
        buf[ia:ia + nfi] *= np.linspace(0.0, 1.0, nfi, dtype=np.float32)[:, None]
    if nfo > 1:
        buf[ib - nfo:ib] *= np.linspace(1.0, 0.0, nfo, dtype=np.float32)[:, None]


def rms(x):
    return float(np.sqrt(np.mean(np.square(x, dtype=np.float64)) + 1e-20))


def scale_to_rms(x, target_rms):
    cur = rms(x)
    if cur < 1e-9:
        return x
    return (x * (target_rms / cur)).astype(np.float32)


def load_free_clip(name, expect_sr=48000):
    """Load a repo-internal free mono clip from projects/audio."""
    x, sr = sf.read(FREE_AUDIO_DIR / name, dtype="float32", always_2d=True)
    if sr != expect_sr:
        raise ValueError(f"{name}: sample rate {sr} != {expect_sr}")
    return x[:, 0].astype(np.float32)


def make_sfx_plan(tl):
    """The 19 planned SFX cues with absolute times derived from the timeline."""
    shots = {s["id"]: s for s in tl["shots"]}
    lines = {l["id"]: l for s in tl["shots"] for l in s["lines"]}

    def sh(sid):
        return shots[sid]["start_s"], shots[sid]["start_s"] + shots[sid]["duration_s"]

    plan = []

    def add(shot, label, t0, t1, note=""):
        plan.append({"n": len(plan) + 1, "shot": shot, "label": label,
                     "t0": round(t0, 4), "t1": round(t1, 4), "note": note})

    a, _ = sh("S01_01"); add("S01_01", "distant_uneven_footsteps", a + 0.25, a + 2.40)
    a, _ = sh("S01_02"); add("S01_02", "door_creak_chatter_stops", a + 0.05, a + 1.50)
    a, _ = sh("S02_01"); add("S02_01", "brand_sting_air_shimmer", a + 0.20, a + 3.20,
                             "felt-piano triplet lives in music; SFX adds air/shimmer layer")
    a, _ = sh("S03_01"); add("S03_01", "fire_cutlery", a + 0.40, a + 6.30)
    a, _ = sh("S05_02"); add("S05_02", "heartbeat_very_low", a + 0.25, a + 5.75)
    a, _ = sh("S06_02"); add("S06_02", "ratchet_oil_drop", a + 0.55, a + 3.40)
    a, _ = sh("S06_04"); add("S06_04", "lever_clunk_whoomp_clunk", a + 2.15, a + 5.65)
    a, _ = sh("S06_05"); add("S06_05", "one_deep_clock_strike", a + 0.55, a + 4.90)
    a, _ = sh("S06_06"); add("S06_06", "rising_whoosh", a + 1.85, a + 5.45)
    a, _ = sh("S07_01"); add("S07_01", "wind_build", a + 0.05, a + 8.95)
    a, _ = sh("S08_03"); add("S08_03", "drum_accelerating", a + 0.20, a + 5.35)
    impact = shots["S08_05"]["start_s"]
    silence_start = impact - 0.8
    a, _ = sh("S08_04")
    add("S08_04", "lever_slam_then_0.8s_total_silence", max(a + 0.3, silence_start - 0.80),
        silence_start - 0.01, f"silence window [{silence_start:.4f}, {impact:.4f})")
    a, b = sh("S08_05"); add("S08_05", "thunderclap_metal_crash", impact, min(b - 0.08, impact + 3.2))
    a, _ = sh("S09_01"); add("S09_01", "hail", a + 0.05, a + 6.90)
    a, _ = sh("S09_04"); add("S09_04", "final_ratchet_click", a + 0.60, a + 3.65)
    a, _ = sh("S09_06"); add("S09_06", "warm_note", a + 0.45, a + 3.90)
    a, _ = sh("S10_05"); add("S10_05", "single_soft_chime", a + 0.55, a + 4.25)
    a, _ = sh("S11_02"); add("S11_02", "tiny_childlike_laugh", a + 0.30, a + 3.20)
    a, _ = sh("S12_01"); add("S12_01", "brand_tail_shimmer", a + 0.35, a + 5.60,
                             "felt-piano triplet lives in music; SFX adds shimmer/air tail")
    return plan


# --------------------------------------------------------------------------- music
def build_music(tl):
    """Return stereo float32 music buffer (pre-duck, pre-gate) and cue metadata."""
    shots = {s["id"]: s for s in tl["shots"]}
    scenes = {s["id"]: s for s in tl["scenes"]}
    lines = {l["id"]: l for s in tl["shots"] for l in s["lines"]}
    music = np.zeros((N, 2), dtype=np.float32)
    cue_meta = {}

    def region(sid):
        s = scenes[sid]
        return s["start_s"], s["start_s"] + s["duration_s"]

    def ln(lid):
        return lines[lid]

    def commit(sb, a, b, fi=0.008, fo=0.06, name=""):
        fade_region(sb, a, b, fi, fo)
        ia, ib = max(0, int(round(a * SR))), min(N, int(round(b * SR)))
        music[ia:ib] += sb[ia:ib]
        cue_meta[name] = {"t0": round(a, 4), "t1": round(b, 4)}

    def pad(buf, t0, dur, chord, g_choir=0.34, g_str=0.55, g_bass=0.22, bright=1500.0,
            attack=0.7, release=1.0, tag="pad"):
        freqs = CHORDS[chord] if isinstance(chord, str) else tuple(chord)
        if g_choir:
            add_clip(buf, sy.choir_pad(freqs, dur, g_choir, attack, release, tag=tag + "_ch"), t0)
        if g_str:
            add_clip(buf, sy.string_ensemble(freqs, dur, g_str, attack, release, bright=bright,
                                             tag=tag + "_st"), t0)
        if g_bass:
            add_clip(buf, sy.cello(freqs[0] / 2.0, dur, g_bass, attack=min(0.6, attack),
                                   release=release, bright=min(700.0, bright)), t0)

    # ---------------- S01: silence until the last line, then one low cello note
    a, b = region("S01")
    sb = np.zeros((N, 2), dtype=np.float32)
    l = ln("S01_05_L1")
    t0 = l["start_s"]
    end = b - 0.10
    dur = end - t0
    add_clip(sb, sy.cello(73.42, dur, 0.75, attack=0.45, release=0.55, vibrato=0.0, bright=520), t0)
    add_clip(sb, sy.cello(146.83, dur, 0.20, attack=0.8, release=0.55, vibrato=0.0, bright=700), t0)
    # swell the sustained note after the line ends
    ia, ib = int(t0 * SR), int(end * SR)
    tt = np.linspace(0.0, 1.0, ib - ia, dtype=np.float32)
    env = 0.55 + 0.45 * np.clip((tt - 0.5) / 0.25, 0, 1)
    sb[ia:ib] *= env[:, None]
    commit(sb, a, b, 0.01, 0.12, "S01_cello")

    # ---------------- S02: brand sting (3 rising felt-piano notes + shimmer), resolved by 6.0 s
    a, b = region("S02")
    sb = np.zeros((N, 2), dtype=np.float32)
    for i, (f, off) in enumerate(zip(MOTIF, (0.70, 1.50, 2.30))):
        add_clip(sb, sy.felt_piano(f, 3.8 + 0.3 * i, 0.9), a + off, 0.95, pan=-0.12 + 0.12 * i)
        add_clip(sb, sy.celesta(f * 2.0, 2.6, 0.6), a + off, 0.28, pan=0.15 - 0.12 * i)
    add_clip(sb, sy.felt_piano(174.61, 4.4, 0.7), a + 2.32, 0.55)
    add_clip(sb, sy.shimmer(4.6, 0.8, base=1568.0, tag="s02sh"), a + 0.95, 0.62)
    add_clip(sb, sy.choir_pad(CHORDS["F"], 4.0, 0.5, 1.0, 1.5, tag="s02_pad"), a + 2.35, 0.55)
    add_clip(sb, sy.string_ensemble(CHORDS["F"], 4.0, 0.45, 0.9, 1.4, bright=1500, tag="s02_str"), a + 2.35)
    # one gold sheen crossing at 4.5 s
    for i, f in enumerate((1046.5, 1318.5, 1568.0, 2093.0)):
        add_clip(sb, sy.celesta(f, 1.8, 0.5), a + 4.50 + 0.07 * i, 0.30, pan=-0.4 + 0.27 * i)
    commit(sb, a, b, 0.02, 0.14, "S02_brand_sting")

    # ---------------- S03: light pizzicato + clarinet, dry and playful (F major, 92 BPM)
    a, b = region("S03")
    sb = np.zeros((N, 2), dtype=np.float32)
    beat = 60.0 / 92.0
    bar_d = 4.0 * beat
    prog = ["F", "Dm", "Bb", "C", "F", "Dm", "Gm", "C"]
    bass = {"F": 87.31, "Dm": 73.42, "Bb": 116.54, "C": 65.41, "Gm": 98.00}
    chord_pizz = {"F": (261.63, 349.23), "Dm": (220.00, 293.66), "Bb": (233.08, 349.23),
                  "C": (196.00, 329.63), "Gm": (196.00, 293.66)}
    C4, D4, E4, F4, G4, A4, Bb4 = 261.63, 293.66, 329.63, 349.23, 392.00, 440.00, 466.16
    C5, D5, E5, F5 = 523.25, 587.33, 659.25, 698.46
    A3, F3 = 220.00, 174.61
    A5, C6 = 880.00, 1046.50
    # (bar, beat, beats, freq)
    M1 = [
        (0, 0, .5, F4), (0, .5, .5, A4), (0, 1, 1, C5), (0, 2, .5, A4), (0, 2.5, 1, F4),
        (1, 0, .5, D4), (1, .5, .5, F4), (1, 1, 1.5, A4), (1, 2.5, .5, G4), (1, 3, .75, F4),
        (2, 0, .5, Bb4), (2, .5, .5, D5), (2, 1, 1, C5), (2, 2, .5, Bb4), (2, 2.5, 1, A4),
        (3, 0, .5, G4), (3, .5, .5, E4), (3, 1, 1, G4), (3, 2, 1.5, C5),
        (4, 0, .5, A4), (4, .5, .5, C5), (4, 1, 1, F5), (4, 2, .5, C5), (4, 2.5, .5, A4), (4, 3, .75, F4),
        (5, 0, .5, F4), (5, .5, .5, E4), (5, 1, 1.5, D4), (5, 2.5, .5, C4), (5, 3, .75, D4),
        (6, 0, .5, G4), (6, .5, .5, Bb4), (6, 1, 1, D5), (6, 2, .5, C5), (6, 2.5, .5, Bb4), (6, 3, .75, A4),
        (7, 0, 1, G4), (7, 1, .5, E4), (7, 1.5, .5, G4), (7, 2, 1, A4), (7, 3, .5, G4),
    ]
    M2 = [
        (0, 0, .5, C5), (0, .5, .5, A4), (0, 1, 1, F4), (0, 2, .5, A4), (0, 2.5, .5, C5), (0, 3, .5, A4), (0, 3.5, .5, G4),
        (1, 0, .5, F4), (1, .5, .5, A4), (1, 1, 1, D5), (1, 2, .5, C5), (1, 2.5, .5, A4), (1, 3, 1, F4),
        (2, 0, .5, D5), (2, .5, .5, C5), (2, 1, 1, Bb4), (2, 2, .5, A4), (2, 2.5, .5, Bb4), (2, 3, 1, C5),
        (3, 0, .5, E4), (3, .5, .5, G4), (3, 1, 1.5, C5), (3, 2.5, .5, D5), (3, 3, .75, E5),
        (4, 0, 1, F5), (4, 1, .5, C5), (4, 1.5, .5, A4), (4, 2, 1, F4), (4, 3, .5, A4), (4, 3.5, .5, C5),
        (5, 0, .5, D5), (5, .5, .5, C5), (5, 1, 1, A4), (5, 2, .5, F4), (5, 2.5, .5, E4), (5, 3, 1, D4),
        (6, 0, .5, Bb4), (6, .5, .5, A4), (6, 1, 1, G4), (6, 2, .5, Bb4), (6, 2.5, .5, D5), (6, 3, 1, C5),
        (7, 0, .5, A4), (7, .5, .5, G4), (7, 1, 1, E4), (7, 2, .5, G4), (7, 2.5, 1.25, C5),
    ]
    t_start = a + 0.12
    t_end = b - 0.06
    cycle = 0
    bar = 0
    while t_start + bar * bar_d < t_end - 0.4:
        bt = t_start + bar * bar_d
        chord = prog[bar % 8]
        # pizzicato accompaniment
        for bi, bfreq, bg, pan in ((0, bass[chord], 0.62, -0.18), (1, chord_pizz[chord][0], 0.34, 0.22),
                                   (2, bass[chord] * 1.5, 0.48, -0.10), (3, chord_pizz[chord][1], 0.34, 0.28)):
            tt = bt + bi * beat
            if tt < t_end - 0.3:
                add_clip(sb, sy.pizz(bfreq, 0.55, 1.0), tt, bg, pan=pan)
        # clarinet melody
        phrase = M2 if (cycle % 3 == 1) else M1
        for (mb, b0, bl, f) in phrase:
            if mb == (bar % 8):
                tt = bt + b0 * beat
                d = bl * beat - 0.035
                if tt + d < t_end:
                    add_clip(sb, sy.clarinet(f, d, 0.95), tt, 0.72, pan=0.10)
        bar += 1
        cycle = bar // 8
    # a soft light celesta ping on the downbeat of every 4th bar
    for k in range(0, bar, 4):
        tt = t_start + k * bar_d
        if tt < t_end - 0.5:
            add_clip(sb, sy.celesta(MOTIF[(k // 4) % 3] * 2.0, 1.2, 0.5), tt, 0.20, pan=0.3)
    commit(sb, a, b, 0.03, 0.05, "S03_pizz_clarinet")

    # ---------------- S04: music is out on entry; a wry bassoon figure returns on 'मटन'
    a, b = region("S04")
    sb = np.zeros((N, 2), dtype=np.float32)
    l = ln("S04_02_L2")
    pos = l["text"].find("मटन")
    frac = (pos / max(1, len(l["text"]))) if pos >= 0 else 0.8
    t_mat = l["start_s"] + frac * l["duration_s"]
    t_mat = min(max(t_mat, a + 0.5), b - 4.0)
    fig = [(0.00, 116.54, 0.26), (0.34, 130.81, 0.22), (0.64, 110.00, 0.28), (1.02, 87.31, 0.55)]
    for i, (off, f, d) in enumerate(fig):
        add_clip(sb, sy.bassoon(f, d, 1.0), t_mat + off, 0.95, pan=-0.08 + 0.06 * i)
    # little answering pizzicato nod after the figure
    for off, f in ((1.72, 174.61), (1.90, 87.31)):
        if t_mat + off < b - 0.2:
            add_clip(sb, sy.pizz(f, 0.4, 0.8), t_mat + off, 0.42, pan=0.15)
    cue_meta["S04_bassoon_t_matn"] = {"t0": round(t_mat, 4), "t1": round(t_mat + 2.3, 4),
                                     "text_pos": int(pos), "line": l["id"]}
    commit(sb, a, b, 0.01, 0.05, "S04_bassoon")

    # ---------------- S05: sparse low strings, one pulse every 2 s
    a, b = region("S05")
    sb = np.zeros((N, 2), dtype=np.float32)
    pulse_notes = [73.42, 73.42, 87.31, 73.42, 110.00, 98.00, 73.42, 87.31]
    t = a + 0.27
    k = 0
    while t < b - 1.2:
        f = pulse_notes[k % len(pulse_notes)]
        d = 1.25
        add_clip(sb, sy.cello(f, d, 1.1, attack=0.16, release=0.45, bright=620), t, 0.95, pan=-0.08)
        add_clip(sb, sy.cello(f * 2.0, d, 0.35, attack=0.22, release=0.45, bright=900), t, 0.55, pan=0.18)
        if k % 4 == 0:
            add_clip(sb, sy.cello(f / 2.0, d + 0.3, 0.6, attack=0.25, release=0.5, bright=420), t, 0.8, pan=0.0)
        t += 2.0
        k += 1
    commit(sb, a, b, 0.02, 0.12, "S05_low_string_pulse")

    # ---------------- S06: ticking woodblock + celesta, layers slowly added
    a, b = region("S06")
    sb = np.zeros((N, 2), dtype=np.float32)
    tick = 0.5
    k = 0
    t = a + 0.12
    while t < b - 0.35:
        acc = (k % 4 == 0)
        add_clip(sb, sy.woodblock(760.0 if acc else 610.0, 0.09, 1.0), t,
                 0.55 if acc else 0.34, pan=-0.12 if acc else 0.14)
        # ticking layers
        if t >= a + 8.0 and (k % 2 == 1):
            add_clip(sb, sy.woodblock(1180.0, 0.06, 0.5), t + 0.25, 0.18, pan=0.35)
        if t >= a + 16.0 and (k % 4 == 2):
            add_clip(sb, sy.celesta((MOTIF + (MOTIF[1],))[(k // 2) % 4] * 2.0, 1.4, 0.5), t, 0.26, pan=0.3)
        if t >= a + 32.0 and (k % 2 == 0):
            add_clip(sb, sy.woodblock(520.0, 0.08, 0.5), t + 0.25, 0.20, pan=-0.4)
        k += 1
        t += tick
    # celesta motif fragment that slowly grows
    for i, off in enumerate((0.5, 2.0, 4.0, 6.0)):
        add_clip(sb, sy.celesta(MOTIF[i % 3], 2.2, 0.7), a + off, 0.42, pan=0.22 - 0.12 * i)
    t = a + 8.0
    i = 0
    while t < b - 1.0:
        add_clip(sb, sy.celesta(MOTIF[i % 3] * (2.0 if (i // 3) % 2 else 1.0), 1.8, 0.65),
                 t, 0.34, pan=-0.25 + 0.16 * (i % 4))
        t += 2.0
        i += 1
    # bass pulse from S06_03 onward
    t = a + 16.0
    roots = (87.31, 87.31, 73.42, 87.31, 116.54, 110.00, 98.00, 130.81)
    i = 0
    while t < b - 1.0:
        add_clip(sb, sy.pizz(roots[i % len(roots)], 0.7, 0.9), t, 0.62, pan=-0.05)
        t += 2.0
        i += 1
    # soft string pad from S06_04
    pad(sb, a + 20.0, 7.0, "F", 0.16, 0.30, 0.16, bright=1300, attack=1.0, release=1.0, tag="s06a")
    pad(sb, a + 27.0, 6.0, "Dm", 0.18, 0.34, 0.16, bright=1300, attack=0.8, release=0.9, tag="s06b")
    # clock dissolve: descending celesta run (10:01 -> 3:30 feel) then rising run for the push
    for i, f in enumerate((C5, A4, F4, D4, C4, A3, F3)):
        add_clip(sb, sy.celesta(f, 2.0, 0.7), a + 27.19 + 0.5 * i, 0.34 - 0.02 * i, pan=-0.3 + 0.1 * i)
    for i, f in enumerate((F4, A4, C5, F5, A5, C6)):
        add_clip(sb, sy.celesta(f, 1.6, 0.8), a + 33.1 + 0.24 * i, 0.40, pan=-0.35 + 0.14 * i)
        add_clip(sb, sy.pizz(f / 2.0, 0.4, 0.8), a + 33.1 + 0.24 * i, 0.34, pan=0.1)
    pad(sb, a + 32.0, 5.0, "F", 0.30, 0.55, 0.22, bright=1600, attack=0.8, release=0.5, tag="s06c")
    commit(sb, a, b, 0.02, 0.06, "S06_ticking")

    # ---------------- S07: accelerating ticks -> wide choir pad -> swell -> pad alone
    a, b = region("S07")
    sb = np.zeros((N, 2), dtype=np.float32)
    # accelerating tick (220.15 -> ~236.5)
    t = a + 0.12
    interval = 0.56
    k = 0
    while t < a + 17.2:
        g = max(0.0, 1.0 - max(0.0, (t - (a + 14.0))) / 3.2)
        add_clip(sb, sy.woodblock(860.0 if k % 2 == 0 else 720.0, 0.07, 1.0), t, 0.42 * g + 0.08, pan=-0.2 + 0.4 * (k % 2))
        t += interval
        interval = max(0.155, interval * 0.935)
        k += 1
    # pads S07_02
    pad(sb, a + 9.1, 5.6, "F", 0.34, 0.55, 0.20, bright=1500, attack=1.6, release=1.2, tag="s07a")
    pad(sb, a + 14.2, 5.4, "Bb", 0.38, 0.60, 0.22, bright=1600, attack=1.0, release=1.2, tag="s07b")
    # S07_03 lurch: Dm pad + low dissonant cluster
    pad(sb, a + 19.1, 6.0, "Dm", 0.42, 0.62, 0.26, bright=1500, attack=0.9, release=1.2, tag="s07c")
    pad(sb, a + 24.6, 5.6, "Bb", 0.40, 0.60, 0.24, bright=1700, attack=0.9, release=1.2, tag="s07d")
    add_clip(sb, sy.string_ensemble((73.42, 77.78, 146.83), 10.5, 0.55, 1.0, 1.5, bright=700, tag="s07lurch"), a + 19.2)
    # S07_04 skyline: Bb | C | Dm | F (3.5 s each) with pad + ostinato
    sky = [("Bb", 30.1), ("C", 33.6), ("Dm", 37.1), ("F", 40.6)]
    for i, (ch, off) in enumerate(sky):
        pad(sb, a + off, 4.0, ch, 0.40, 0.64, 0.24, bright=1800, attack=0.5, release=0.9, tag=f"s07sky{i}")
        freqs = CHORDS[ch]
        ext = (freqs[0] * 2, freqs[1], freqs[2], freqs[1] * 1.5, freqs[2] * 1.5, freqs[3], freqs[2], freqs[1])
        step = 0.35
        tt = a + off
        j = 0
        while tt < a + off + 3.45:
            add_clip(sb, sy.celesta(ext[j % len(ext)] * 2.0, 0.9, 0.6), tt, 0.26,
                     pan=-0.35 + 0.7 * ((j % 4) / 3.0))
            if j % 2 == 0:
                add_clip(sb, sy.pizz(ext[j % len(ext)], 0.35, 0.8), tt, 0.30, pan=0.1)
            tt += step
            j += 1
    # S07_05 dials: Dm | Bb with fast celesta runs
    pad(sb, a + 44.1, 3.8, "Dm", 0.42, 0.62, 0.24, bright=1800, attack=0.4, release=0.8, tag="s07d1")
    pad(sb, a + 47.6, 3.8, "Bb", 0.44, 0.64, 0.24, bright=1900, attack=0.4, release=0.8, tag="s07d2")
    run_notes = (587.33, 698.46, 880.0, 1046.5, 880.0, 698.46, 587.33, 698.46,
                 880.0, 1046.5, 1174.66, 1396.9, 1046.5, 880.0, 698.46, 587.33)
    tt = a + 44.2
    j = 0
    while tt < a + 51.2:
        add_clip(sb, sy.celesta(run_notes[j % len(run_notes)], 0.8, 0.6), tt, 0.24,
                 pan=-0.4 + 0.8 * ((j % 5) / 4.0))
        tt += 0.22
        j += 1
    # S07_06 exhilaration swell: Bb -> C -> F, choir + strings + melody
    pad(sb, a + 51.05, 2.2, "Bb", 0.52, 0.72, 0.26, bright=2000, attack=0.35, release=0.5, tag="s07e1")
    pad(sb, a + 52.9, 2.0, "C", 0.58, 0.78, 0.28, bright=2200, attack=0.3, release=0.5, tag="s07e2")
    for i, (off, f, d) in enumerate(((51.10, 466.16, 0.8), (51.95, 587.33, 0.8), (52.95, 659.25, 0.9),
                                     (53.90, 783.99, 1.2), (51.10, 349.23, 0.8), (51.95, 392.0, 0.8))):
        add_clip(sb, sy.cello(f / 2.0 if i < 5 else f / 2.0, d, 0.55, attack=0.08, release=0.25, bright=1400), a + off, 0.75,
                 pan=-0.15 + 0.1 * (i % 4))
        add_clip(sb, sy.celesta(f, 1.4, 0.8), a + off, 0.42, pan=0.25 - 0.1 * (i % 4))
    add_clip(sb, sy.drum_low(1.0, 58.0, 0.9, tag="s07drum"), a + 53.85, 0.8)
    # S07_07 pad alone in the vast green future
    pad(sb, a + 55.1, 8.8, "Fmaj9", 0.46, 0.55, 0.20, bright=1700, attack=0.9, release=1.4, tag="s07f")
    add_clip(sb, sy.shimmer(7.5, 0.5, base=1318.5, tag="s07sh"), a + 55.6, 0.55)
    add_clip(sb, sy.cello(87.31, 8.7, 0.5, attack=0.8, release=1.4, bright=600), a + 55.1, 0.6)
    commit(sb, a, b, 0.02, 0.07, "S07_time_stream")

    # ---------------- S08: high tone + accelerating low drum; silence before impact
    a, b = region("S08")
    impact = shots["S08_05"]["start_s"]
    silence_start = impact - 0.8
    sb = np.zeros((N, 2), dtype=np.float32)
    tone_dur = (silence_start - 0.03) - (a + 0.10)
    add_clip(sb, sy.high_tone(tone_dur, 1244.5, 0.95, swell=0.55), a + 0.10)
    # cold high partial line (very soft)
    tone2_dur = (silence_start - 0.03) - (a + 12.0)
    add_clip(sb, sy.high_tone(tone2_dur, 1864.66, 0.5, swell=0.8), a + 12.0, 0.5, pan=0.2)
    # low rumble from S08_02
    n_r = int((silence_start - 0.04 - (a + 5.1)) * SR)
    if n_r > 0:
        ru = sy.noise_band(n_r, 24, 90, "s08rumble", 2, pink=True)
        ru = sy.scale_to_rms(ru, 0.10) if hasattr(sy, "scale_to_rms") else ru
        tt = np.linspace(0, 1, n_r, dtype=np.float32)
        ru = (ru / max(1e-6, np.sqrt(np.mean(ru.astype(np.float64) ** 2))) * 0.085) * (0.4 + 0.6 * tt)
        add_clip(sb, ru.astype(np.float32), a + 5.1)
    # accelerating low drum from S08_02 to just before silence
    t = a + 5.3
    interval = 0.88
    k = 0
    while t < silence_start - 0.36:
        p = np.clip((t - (a + 5.3)) / (silence_start - 0.4 - (a + 5.3)), 0, 1)
        d = min(0.50, max(0.16, silence_start - 0.02 - t))
        clip = sy.drum_low(0.45 + 0.75 * p, pitch=54.0 - 8.0 * p, dur=d, tag=f"s08d{k}")
        add_clip(sb, clip, t, 0.9, pan=-0.08 if k % 2 else 0.08)
        t += interval
        interval = max(0.21, interval * 0.955)
        k += 1
    cue_meta["S08_drum_hits"] = k
    # impact accent at the start of S08_05
    add_clip(sb, sy.drum_low(1.3, 40.0, 1.9, tag="s08boom"), impact, 1.0)
    add_clip(sb, sy.string_ensemble((55.0, 58.27, 82.41, 110.0), 2.9, 0.9, 0.02, 1.6, bright=750, tag="s08cluster"), impact)
    cue_meta["S08_silence_window"] = [round(silence_start, 4), round(impact, 4)]
    commit(sb, a, impact + 3.2, 0.02, 0.08, "S08_high_tone_drum")

    # ---------------- S09: hail silence, then solo bansuri-like line, unresolved; warm chord enters
    a, b = region("S09")
    sb = np.zeros((N, 2), dtype=np.float32)
    phrases = [
        (a + 20.6, [(440.00, 1.10), (523.25, 0.70), (587.33, 1.50), (523.25, 0.55), (440.00, 1.90)]),
        (a + 30.6, [(349.23, 1.00), (392.00, 0.65), (440.00, 1.20), (523.25, 2.20)]),
        (a + 37.6, [(293.66, 1.10), (349.23, 0.90), (440.00, 1.80), (392.00, 0.70), (329.63, 2.20)]),
        (a + 48.15, [(349.23, 1.10), (440.00, 1.10), (523.25, 2.60)]),
    ]
    for pi, (pt, notes) in enumerate(phrases):
        tt = pt
        for ni, (f, d) in enumerate(notes):
            clip = sy.bansuri(f, d * 0.985, 0.95, breath=0.16)
            if pi == 3:
                clip = sy.bansuri(f, d * 0.985, 0.95, breath=0.12)
            add_clip(sb, clip, tt, 0.95, pan=-0.06 + 0.04 * (ni % 3))
            tt += d
    # S09_06: music gains one warm note (strings chord) when he chooses to step down
    w0 = a + 45.18
    pad(sb, w0, 9.6, "F", 0.40, 0.62, 0.26, bright=1500, attack=1.7, release=2.6, tag="s09warm")
    add_clip(sb, sy.warm_note(523.25, 4.0, 0.8), w0 + 0.85, 0.55, pan=0.15)
    add_clip(sb, sy.cello(87.31, 9.4, 0.6, attack=1.4, release=2.6, bright=520), w0, 0.75)
    cue_meta["S09_bansuri_phrases"] = [[round(p[0], 3), round(p[0] + sum(x[1] for x in p[1]), 3)] for p in phrases]
    commit(sb, a, b - 0.2, 0.02, 0.10, "S09_bansuri")

    # ---------------- S10: warm strings resolving the brand's three notes
    a, b = region("S10")
    sb = np.zeros((N, 2), dtype=np.float32)
    segs = [(0.10, 6.37, "F"), (6.47, 5.50, "Bb"), (11.97, 5.00, "Dm"), (16.97, 4.00, "Bb"),
            (20.97, 3.00, "C"), (23.97, 6.50, "F"), (30.47, 5.00, "Bb"), (35.47, 4.30, "F")]
    for i, (off, d, ch) in enumerate(segs):
        pad(sb, a + off, d, ch, 0.40, 0.66, 0.24, bright=1600, attack=0.75, release=0.95, tag=f"s10_{i}")
    # motif resolution on felt piano + celesta at Filby's restraining hand (S10_03)
    for i, (off, f) in enumerate(((13.62, MOTIF[0]), (14.52, MOTIF[1]), (15.42, MOTIF[2]), (16.32, MOTIF[2] * 4.0 / 3.0))):
        g = 0.78 if i < 3 else 0.42
        add_clip(sb, sy.felt_piano(f, 3.6, 0.9), a + off, g, pan=-0.16 + 0.11 * i)
        add_clip(sb, sy.celesta(f * 2.0, 1.9, 0.5), a + off, 0.24, pan=0.2 - 0.1 * i)
    # gentle answer when the white flower is found (S10_05)
    for i, (off, f) in enumerate(((28.15, MOTIF[0]), (29.05, MOTIF[1]), (29.95, MOTIF[2]))):
        add_clip(sb, sy.warm_note(f, 2.8, 0.7), a + off, 0.48, pan=-0.1 + 0.1 * i)
    # high counter-line
    for off, f, d in ((0.6, 523.25, 5.2), (6.9, 587.33, 4.6), (12.3, 698.46, 4.2), (17.3, 587.33, 3.4),
                      (21.3, 659.25, 2.4), (24.3, 698.46, 5.6), (30.9, 587.33, 4.0), (35.8, 523.25, 3.6)):
        add_clip(sb, sy.cello(f, d, 0.35, attack=0.7, release=0.9, vibrato=0.004, bright=1800), a + off, 0.55, pan=0.15)
    cue_meta["S10_motif_resolution"] = {"t0": round(a + 13.62, 4), "notes": list(MOTIF) + [MOTIF[2] * 4.0 / 3.0]}
    commit(sb, a, b, 0.03, 0.08, "S10_warm_strings")

    # ---------------- S11: bansuri motif answered by a second, higher voice
    a, b = region("S11")
    sb = np.zeros((N, 2), dtype=np.float32)
    pad(sb, a + 0.10, 8.9, (110.00, 164.81, 261.63, 329.63), 0.20, 0.30, 0.14, bright=1100, attack=1.2, release=1.0, tag="s11a")
    pad(sb, a + 8.9, 6.0, (87.31, 174.61, 261.63, 329.63), 0.20, 0.30, 0.14, bright=1100, attack=0.8, release=1.0, tag="s11b")
    pad(sb, a + 14.8, 3.2, (110.00, 164.81, 220.00, 261.63), 0.20, 0.28, 0.14, bright=1100, attack=0.6, release=0.8, tag="s11c")
    v1 = [(0.60, [(440.00, 1.05), (523.25, 0.65), (587.33, 1.55), (523.25, 0.55), (440.00, 1.55)])]
    v2 = [(5.60, [(587.33, 0.85), (659.25, 0.60), (783.99, 1.15), (659.25, 0.60), (587.33, 1.50)])]
    both1 = [(10.10, [(440.00, 1.05), (523.25, 0.80), (587.33, 1.25), (659.25, 0.85), (587.33, 2.15)])]
    both2 = [(10.60, [(659.25, 0.85), (783.99, 0.70), (880.00, 1.05), (783.99, 0.80), (659.25, 1.90)])]
    for group, gain, pan in ((v1, 0.92, -0.16), (v2, 0.80, 0.22), (both1, 0.86, -0.20), (both2, 0.74, 0.24)):
        for st, notes in group:
            tt = a + st
            for f, d in notes:
                add_clip(sb, sy.bansuri(f, d * 0.985, 0.95, breath=0.14), tt, gain, pan=pan)
                tt += d
    add_clip(sb, sy.celesta(1046.5, 2.2, 0.5), a + 5.95, 0.28, pan=0.25)
    add_clip(sb, sy.celesta(1318.5, 2.2, 0.5), a + 6.85, 0.22, pan=-0.2)
    commit(sb, a, b, 0.03, 0.08, "S11_bansuri_answer")

    # ---------------- S12: brand tail - three rising notes, last one left unresolved
    a, b = region("S12")
    sb = np.zeros((N, 2), dtype=np.float32)
    for i, (f, off) in enumerate(zip(MOTIF, (0.60, 1.50, 2.40))):
        add_clip(sb, sy.felt_piano(f, 5.2, 0.95), a + off, 0.95, pan=-0.12 + 0.12 * i)
        add_clip(sb, sy.celesta(f * 2.0, 2.6, 0.45), a + off, 0.22, pan=0.16 - 0.12 * i)
    # Bbmaj7 under the final C: the third note hangs, unresolved
    # the pad rings until the scene end (b), where commit() fades it over the final 1.5 s
    pad(sb, a + 2.40, 14.0, (116.54, 174.61, 233.08, 293.66), 0.40, 0.58, 0.24, bright=1400,
        attack=1.1, release=3.6, tag="s12_unres")
    add_clip(sb, sy.shimmer(6.5, 0.7, base=1568.0, tag="s12sh"), a + 2.40, 0.55)
    add_clip(sb, sy.warm_note(523.25, 5.0, 0.6), a + 2.42, 0.45, pan=0.1)
    cue_meta["S12_unresolved_last_note"] = {"t": round(a + 2.40, 4), "note_hz": MOTIF[2], "under": "Bbmaj7"}
    # the tail rings to the last frame of the episode and fades over the final 1.5 s
    commit(sb, a, b, 0.02, 1.5, "S12_brand_tail")

    return music, cue_meta

# --------------------------------------------------------------------------- ambience beds
from scipy import signal as _signal  # noqa: E402

FIRE_RMS = 0.0140
CLOCK_RMS = 0.0045
LAB_RMS = 0.0075
WIND_RMS = 0.0210
HAIL_RMS = 0.0240


def make_fire(n, tag, target_rms):
    out = np.zeros((n, 2), dtype=np.float32)
    for ch in range(2):
        roar = sy.noise_band(n, 55, 520, f"{tag}_roar{ch}", 2, pink=True)
        lfo = sy.lowpass(sy.rng(f"{tag}_lfo{ch}").standard_normal(n).astype(np.float32), 1.4, 1)
        lfo = 0.75 + 0.25 * lfo / (np.max(np.abs(lfo)) + 1e-9)
        roar = roar * lfo
        roar = roar / (np.sqrt(np.mean(roar.astype(np.float64) ** 2)) + 1e-9)
        out[:, ch] = roar * 0.55
    rp = sy.rng(tag + "_pops")
    n_pops = int(n / SR * 7.0)
    times = np.sort(rp.random(n_pops)) * (n / SR)
    for t in times:
        dur = float(rp.uniform(0.012, 0.045))
        m = max(8, int(dur * SR))
        tt = np.arange(m) / SR
        burst = sy.bandpass(rp.standard_normal(m).astype(np.float32),
                            float(rp.uniform(700, 1800)), float(rp.uniform(3000, 7500)), 2)
        burst *= np.exp(-tt / rp.uniform(0.003, 0.010)).astype(np.float32)
        burst *= (1.0 - np.exp(-tt / 0.0004)).astype(np.float32)
        amp = float(rp.uniform(0.2, 1.0) ** 2) * 0.9
        add_clip(out, burst.astype(np.float32), float(t), amp, pan=float(rp.uniform(-0.8, 0.8)))
    return scale_to_rms(out, target_rms)


def make_clock(n, tag, target_rms, interval=1.0, start_phase=0.08):
    out = np.zeros((n, 2), dtype=np.float32)
    k = 0
    t = start_phase
    m = int(0.06 * SR)
    tt = np.arange(m) / SR
    while t < n / SR - 0.12:
        f = 2280.0 if k % 2 == 0 else 1790.0
        tick = (np.sin(TWO_PI * f * tt) * np.exp(-tt / 0.008)
                + 0.45 * np.sin(TWO_PI * f * 2.01 * tt) * np.exp(-tt / 0.004)
                + 0.20 * np.sin(TWO_PI * f * 0.5 * tt) * np.exp(-tt / 0.012))
        tick = tick * (1.0 - np.exp(-tt / 0.0006))
        add_clip(out, tick.astype(np.float32), t, 0.5, pan=0.12)
        k += 1
        t += interval
    return scale_to_rms(out, target_rms)


def make_wind(n, tag, target_rms, lo=130.0, hi=1400.0, gust_hz=0.11, depth=0.45, whistle=0.25):
    out = np.zeros((n, 2), dtype=np.float32)
    tt = np.arange(n) / SR
    for ch in range(2):
        base = sy.noise_band(n, lo, hi, f"{tag}_b{ch}", 2, pink=True)
        g = sy.lowpass(sy.rng(f"{tag}_g{ch}").standard_normal(n).astype(np.float32), gust_hz, 1)
        g = g / (np.max(np.abs(g)) + 1e-9)
        env = np.clip(0.55 + depth * g + 0.12 * np.sin(TWO_PI * 0.07 * tt + ch * 0.9), 0.10, 1.45)
        layer = base * env.astype(np.float32)
        air = sy.noise_band(n, 900, 4200, f"{tag}_a{ch}", 1)
        g2 = sy.lowpass(sy.rng(f"{tag}_g2{ch}").standard_normal(n).astype(np.float32), gust_hz * 1.7, 1)
        g2 = g2 / (np.max(np.abs(g2)) + 1e-9)
        layer = layer + air * (0.5 + 0.5 * g2) * (whistle * 0.5)
        out[:, ch] = layer.astype(np.float32)
    return scale_to_rms(out, target_rms)


def make_lab(n, tag, target_rms):
    out = np.zeros((n, 2), dtype=np.float32)
    tt = np.arange(n) / SR
    for ch in range(2):
        tone = sy.noise_band(n, 45, 420, f"{tag}_room{ch}", 2, pink=True) * 0.8
        hum = (np.sin(TWO_PI * 60.0 * tt) + 0.5 * np.sin(TWO_PI * 120.0 * tt + 0.4)) * 0.12
        out[:, ch] = (tone + hum * 0.4).astype(np.float32)
    out = scale_to_rms(out, target_rms)
    rb = sy.rng(tag + "_birds")
    tcur = float(rb.uniform(0.8, 2.5))
    while tcur < n / SR - 1.5:
        nb = int(rb.integers(2, 5))
        for _ in range(nb):
            f0 = float(rb.uniform(2400, 3900))
            f1 = f0 * float(rb.uniform(0.78, 1.3))
            dur = float(rb.uniform(0.06, 0.13))
            m = int(dur * SR)
            t2 = np.arange(m) / SR
            f = f0 + (f1 - f0) * (t2 / dur) + 160.0 * np.sin(TWO_PI * 38.0 * t2)
            y = np.sin(TWO_PI * np.cumsum(f) / SR) + 0.35 * np.sin(TWO_PI * 2.0 * np.cumsum(f) / SR)
            y *= np.sin(np.pi * t2 / dur) ** 1.5
            y = sy.lowpass((y * 0.14).astype(np.float32), 5200, 2)
            add_clip(out, y.astype(np.float32), tcur, float(rb.uniform(0.35, 1.0)), pan=float(rb.uniform(-0.85, 0.85)))
            tcur += float(rb.uniform(0.10, 0.22))
        tcur += float(rb.uniform(1.8, 4.5))
    return out


def make_hail(n, tag, target_rms, density_hz=240.0, decay_tau=0.0045, heavy=0.035, env=None):
    r = sy.rng(tag)
    out = np.zeros((n, 2), dtype=np.float32)
    tt = np.arange(n) / SR
    kl = int(0.016 * SR)
    tk = np.arange(kl) / SR
    for ch in range(2):
        imp = (r.random(n) < density_hz / SR).astype(np.float32) * (r.random(n) ** 2).astype(np.float32)
        if env is not None:
            imp *= env.astype(np.float32)
        tr = _signal.fftconvolve(imp, np.exp(-tk / decay_tau).astype(np.float32))[:n]
        tr = sy.bandpass(tr.astype(np.float32), 1800, 8200, 2)
        imp2 = (r.random(n) < density_hz * heavy / SR).astype(np.float32) * (r.random(n) ** 1.5).astype(np.float32)
        if env is not None:
            imp2 *= env.astype(np.float32)
        tr2 = _signal.fftconvolve(imp2, np.exp(-tk / 0.022).astype(np.float32))[:n]
        tr2 = sy.bandpass(tr2.astype(np.float32), 260, 1400, 2)
        # sparse heavier stones (clear single ticks) so hail reads as hailstones, not hiss
        imp3 = (r.random(n) < 14.0 / SR).astype(np.float32) * (r.random(n) ** 1.3).astype(np.float32)
        if env is not None:
            imp3 *= env.astype(np.float32)
        tr3 = _signal.fftconvolve(imp3, np.exp(-tk / 0.012).astype(np.float32))[:n]
        tr3 = sy.bandpass(tr3.astype(np.float32), 1300, 5200, 2)
        out[:, ch] = tr * 1.0 + tr2 * 2.2 + tr3 * 6.0
    return scale_to_rms(out, target_rms)


def build_ambience(tl):
    scenes = {s["id"]: s for s in tl["scenes"]}
    shots = {s["id"]: s for s in tl["shots"]}
    amb = np.zeros((N, 2), dtype=np.float32)
    impact = shots["S08_05"]["start_s"]

    def region(sid):
        s = scenes[sid]
        return s["start_s"], s["start_s"] + s["duration_s"]

    def place(clip, t, env=None):
        if env is not None:
            m = min(len(clip), len(env))
            clip = clip[:m] * env[:m, None]
        add_clip(amb, clip, t, 1.0)

    def env_linear(n, a, b, fi, fo):
        e = np.ones(n, dtype=np.float32)
        ni, no = min(n, int(fi * SR)), min(n, int(fo * SR))
        if ni > 1:
            e[:ni] *= np.linspace(0, 1, ni, dtype=np.float32)
        if no > 1:
            e[n - no:] *= np.linspace(1, 0, no, dtype=np.float32)
        return e

    # S01: fire + clock, clock stops at 16.0 (S01_05 start), fire out before the hard cut / brand
    fire = make_fire(int(21.90 * SR), "amb_s01_fire", FIRE_RMS)
    place(fire, 0.0, env_linear(len(fire), 0, 0, 0.2, 0.25))
    clk = make_clock(int(16.0 * SR), "amb_s01_clock", CLOCK_RMS)
    place(clk, 0.0, env_linear(len(clk), 0, 0, 0.1, 0.06))
    # S03
    a, b = region("S03")
    d = (b - a) - 0.06
    place(make_fire(int(d * SR), "amb_s03_fire", FIRE_RMS), a, env_linear(int(d * SR), 0, 0, 0.18, 0.10))
    place(make_clock(int(d * SR), "amb_s03_clock", CLOCK_RMS, start_phase=0.42), a, env_linear(int(d * SR), 0, 0, 0.12, 0.08))
    # S04
    a, b = region("S04")
    d = (b - a) - 0.06
    place(make_fire(int(d * SR), "amb_s04_fire", FIRE_RMS), a, env_linear(int(d * SR), 0, 0, 0.05, 0.08))
    place(make_clock(int(d * SR), "amb_s04_clock", CLOCK_RMS, start_phase=0.27), a, env_linear(int(d * SR), 0, 0, 0.05, 0.08))
    # S05 (fire becomes key light)
    a, b = region("S05")
    d = (b - a) - 0.06
    place(make_fire(int(d * SR), "amb_s05_fire", FIRE_RMS * 1.15), a, env_linear(int(d * SR), 0, 0, 0.10, 0.10))
    place(make_clock(int(d * SR), "amb_s05_clock", CLOCK_RMS * 0.85, start_phase=0.63), a, env_linear(int(d * SR), 0, 0, 0.10, 0.08))
    # S06 laboratory: room tone + distant birds
    a, b = region("S06")
    d = (b - a) - 0.05
    place(make_lab(int(d * SR), "amb_s06_lab", LAB_RMS), a, env_linear(int(d * SR), 0, 0, 0.18, 0.12))
    # S07 time stream: layered wind
    a, b = region("S07")
    d = (b - a) - 0.04
    place(make_wind(int(d * SR), "amb_s07_wind", WIND_RMS, lo=120, hi=1500, gust_hz=0.13), a,
          env_linear(int(d * SR), 0, 0, 0.45, 0.10))
    a2 = a + 30.0
    d2 = (b - a2) - 0.04
    place(make_wind(int(d2 * SR), "amb_s07_wind2", WIND_RMS * 0.65, lo=260, hi=2400, gust_hz=0.21, whistle=0.4), a2,
          env_linear(int(d2 * SR), 0, 0, 2.0, 0.10))
    # S08 time stream wind fading to total silence before impact
    d = 25.2
    w8 = make_wind(int(d * SR), "amb_s08_wind", WIND_RMS, lo=110, hi=1200, gust_hz=0.16)
    e8 = np.ones(len(w8), dtype=np.float32)
    t8 = np.arange(len(w8)) / SR
    e8 *= np.clip(t8 / 0.08, 0, 1)
    e8 *= np.clip(1.0 - np.clip((t8 - 16.0) / 8.8, 0, 1), 0, 1) ** 1.4
    place(w8, region("S08")[0], e8)
    # S09 lawn: hail easing, then wind; no birds
    a, b = region("S09")
    h0 = a - 0.9
    hd = 21.5
    th = np.arange(int(hd * SR)) / SR
    eh = np.clip(th / 0.12, 0, 1) * np.clip(1.0 - np.clip((th - 7.0) / 14.5, 0, 1), 0, 1) ** 1.5
    hail = make_hail(int(hd * SR), "amb_s09_hail", HAIL_RMS, density_hz=240.0, env=eh)
    place(hail, h0)
    dw = (b - a) - 0.04
    w9 = make_wind(int(dw * SR), "amb_s09_wind", WIND_RMS * 0.95, lo=150, hi=1300, gust_hz=0.10, whistle=0.18)
    tw = np.arange(len(w9)) / SR
    e9 = np.ones(len(w9), dtype=np.float32)
    e9 *= np.clip(tw / 0.3, 0, 1)
    e9 *= 0.40 + 0.60 * np.clip((tw - 6.0) / 16.0, 0, 1)
    e9 *= np.clip((len(w9) / SR - tw) / 0.25, 0, 1)
    place(w9, a, e9)
    # S10 drawing room late night, low fire
    a, b = region("S10")
    d = (b - a) - 0.06
    place(make_fire(int(d * SR), "amb_s10_fire", FIRE_RMS * 0.85), a, env_linear(int(d * SR), 0, 0, 0.12, 0.12))
    place(make_clock(int(d * SR), "amb_s10_clock", CLOCK_RMS * 0.9, start_phase=0.51), a, env_linear(int(d * SR), 0, 0, 0.12, 0.10))
    # S11 sphinx lawn at dusk: wind only, no birds
    a, b = region("S11")
    d = (b - a) - 0.04
    place(make_wind(int(d * SR), "amb_s11_wind", WIND_RMS * 0.72, lo=140, hi=1100, gust_hz=0.09, whistle=0.12), a,
          env_linear(int(d * SR), 0, 0, 0.25, 0.10))
    # S12 dimmed sphinx end card: wind fading out under the brand tail
    a, b = region("S12")
    d = (b - a) - 0.12
    w12 = make_wind(int(d * SR), "amb_s12_wind", WIND_RMS * 0.52, lo=140, hi=1000, gust_hz=0.08, whistle=0.10)
    t12 = np.arange(len(w12)) / SR
    e12 = np.clip(t12 / 0.15, 0, 1) * np.clip((len(w12) / SR - t12) / 4.0, 0, 1) ** 1.3
    place(w12, a, e12)
    # enforce the pre-impact total-silence window on ambience too (the mixer re-gates everything)
    i0, i1 = int(round((impact - 0.8) * SR)), int(round(impact * SR))
    amb[i0:i1] = 0.0
    return amb

# --------------------------------------------------------------------------- SFX (19 cues)
def build_sfx(tl):
    plan = make_sfx_plan(tl)
    shots = {s["id"]: s for s in tl["shots"]}
    lines = {l["id"]: l for s in tl["shots"] for l in s["lines"]}
    sfx = np.zeros((N, 2), dtype=np.float32)
    impact = shots["S08_05"]["start_s"]
    S = lambda sid: shots[sid]["start_s"]

    def rv(clip, decay=0.45, mix=0.25, tag="rev", damp=3200.0):
        return sy.reverb_stereo(clip, decay=decay, mix=mix, tag=tag, damp=damp)

    # 1 - S01_01 distant uneven footsteps (limping: short-long, distant, from screen-left)
    s = S("S01_01")
    for i, (off, vel) in enumerate(((0.34, 0.52), (0.88, 0.40), (1.28, 0.52), (1.80, 0.40), (2.14, 0.46))):
        st = sy.footstep(vel, tag=f"s0101_{i}", low=82.0)
        st = sy.lowpass(st, 820, 2)
        st = rv(st, decay=0.55, mix=0.5, tag=f"s0101rev{i}", damp=1500)
        add_clip(sfx, st, s + off, 0.60, pan=-0.33)

    # 2 - S01_02 door creak + room chatter stops dead
    s = S("S01_02")
    cr = rv(sy.creak(0.95, 0.95, tag="s0102creak"), decay=0.4, mix=0.22, tag="s0102rev")
    add_clip(sfx, cr, s + 0.05, 0.66, pan=-0.32)
    m = int(0.42 * SR)
    r = sy.rng("s0102chatter")
    chat = sy.bandpass(r.standard_normal(m).astype(np.float32), 260, 1600, 2)
    syll = sy.lowpass(r.standard_normal(m).astype(np.float32), 11.0, 1)
    syll = np.clip(0.35 + 0.65 * np.abs(syll) / (np.max(np.abs(syll)) + 1e-9), 0.0, 1.6)
    env = np.clip(np.arange(m) / (0.012 * SR), 0, 1) * np.clip((m - np.arange(m)) / (0.008 * SR), 0, 1)
    add_clip(sfx, (chat * syll * env).astype(np.float32), s + 0.03, 0.30, pan=0.05)
    add_clip(sfx, rv(sy.clunk(0.55, pitch=260.0, dur=0.26, tag="s0102latch"), 0.3, 0.2, tag="s0102lrev"), s + 1.03, 0.45, pan=-0.3)

    # 3 - S02_01 brand sting support: air + shimmer layer (felt-piano triplet lives in music)
    s = S("S02_01")
    m = int(0.85 * SR)
    t = np.arange(m) / SR
    swell = sy.bandpass(sy.rng("s0201swell").standard_normal(m).astype(np.float32), 500, 5000, 1) * (t / 0.85) ** 2.4 * np.clip((0.85 - t) / 0.05, 0, 1)
    # S02 is a nearly silent bed: this support layer sits 17 dB under the score sting
    # (felt piano + ensemble in the music stem carry the brand sting; ambience is digital zero).
    add_clip(sfx, swell.astype(np.float32), s + 0.05, 0.045)
    add_clip(sfx, sy.shimmer(3.0, 0.8, base=1568.0, tag="s0201sh"), s + 0.25, 0.077)
    add_clip(sfx, rv(sy.soft_bell(523.25, 3.4, 0.9, tag="s0201bell"), 0.6, 0.3, tag="s0201rev"), s + 2.30, 0.070, pan=0.1)

    # 4 - S03_01 fire / cutlery
    s = S("S03_01")
    for i, (off, base, g, pan) in enumerate(((0.62, 2360, 0.70, -0.25), (1.46, 2810, 0.52, 0.30), (2.55, 2120, 0.62, -0.10),
                                             (3.42, 3140, 0.46, 0.42), (4.30, 2490, 0.58, 0.05), (5.22, 2680, 0.44, -0.35),
                                             (5.92, 3010, 0.50, 0.22))):
        add_clip(sfx, rv(sy.clink(1.0, base=float(base), dur=0.36, tag=f"s0301c{i}"), 0.3, 0.2, tag=f"s0301rev{i}"), s + off, g, pan=pan)
    m = int(0.5 * SR)
    t = np.arange(m) / SR
    poof = sy.noise_band(m, 150, 1100, "s0301poof", 2, pink=True) * (0.5 - 0.5 * np.cos(TWO_PI * np.clip(t / 0.5, 0, 1) * 1.5)) * np.clip((0.5 - t) / 0.15, 0, 1)
    add_clip(sfx, (poof / (np.max(np.abs(poof)) + 1e-9) * 0.5).astype(np.float32), s + 3.02, 0.42, pan=0.0)

    # 5 - S05_02 heartbeat (very low)
    s = S("S05_02")
    t = s + 0.28
    k = 0
    while t < s + 5.45:
        add_clip(sfx, sy.thump(0.80, tag=f"s0502l{k}", pitch=52.0, dur=0.30), t, 0.85)
        add_clip(sfx, sy.thump(0.58, tag=f"s0502d{k}", pitch=43.0, dur=0.26), t + 0.27, 0.85)
        t += 0.95
        k += 1

    # 6 - S06_02 ratchet / oil drop
    s = S("S06_02")
    for i, off in enumerate((0.06, 0.20, 0.33, 0.45, 0.58)):
        add_clip(sfx, sy.ratchet_click(0.85, base=1880.0 + 170.0 * (i % 2), tag=f"s0602r{i}"), s + 0.55 + off, 0.62, pan=-0.25 + 0.1 * i)
    add_clip(sfx, sy.oil_drop(0.9), s + 1.58, 0.62, pan=0.12)
    add_clip(sfx, sy.oil_drop(0.65), s + 1.92, 0.55, pan=0.05)

    # 7 - S06_04 lever clunk / whoomp / clunk
    s = S("S06_04")
    add_clip(sfx, rv(sy.clunk(1.0, pitch=138.0, dur=0.5, tag="s0604a"), 0.35, 0.2, tag="s0604ar"), s + 2.17, 0.78, pan=-0.1)
    add_clip(sfx, sy.whoomp(1.40, 1.0, tag="s0604w", rise=0.4), s + 2.40, 0.56)
    add_clip(sfx, rv(sy.clunk(1.0, pitch=104.0, dur=0.6, tag="s0604b"), 0.45, 0.22, tag="s0604br"), s + 4.88, 0.92, pan=0.08)

    # 8 - S06_05 one deep clock strike
    s = S("S06_05")
    add_clip(sfx, rv(sy.clock_strike(1.0, base=98.0, dur=3.2, tag="s0605strike"), 0.65, 0.3, tag="s0605rev", damp=2400), s + 0.58, 0.85)

    # 9 - S06_06 rising whoosh (original swell + selective free riser/whoosh reuse)
    s = S("S06_06")
    riser = load_free_clip("riser.wav")
    add_clip(sfx, riser, s + 1.85, 0.42)
    wh = load_free_clip("whoosh.wav")
    add_clip(sfx, wh, s + 4.52, 0.46, pan=0.15)
    d = 2.35
    m = int(d * SR)
    t = np.arange(m) / SR
    x = t / d
    lo = sy.noise_band(m, 160, 1100, "s0606lo", 2, pink=True)
    hi = sy.noise_band(m, 900, 5600, "s0606hi", 2)
    mx = np.clip((x - 0.25) / 0.75, 0, 1).astype(np.float32)
    syn = (lo * (1.0 - 0.65 * mx) + hi * (0.9 * mx)) * (x.astype(np.float32) ** 2.1) * sy.smooth_env(m, 0.05, 0.12)
    syn = syn / (np.max(np.abs(syn)) + 1e-9) * 0.55
    add_clip(sfx, syn.astype(np.float32), s + 3.0, 0.62, pan=-0.1)

    # 10 - S07_01 wind build
    s = S("S07_01")
    d = 8.92
    m = int(d * SR)
    t = np.arange(m) / SR
    x = t / d
    lo = sy.noise_band(m, 140, 1000, "s0701lo", 2, pink=True)
    hi = sy.noise_band(m, 800, 4200, "s0701hi", 2)
    mx = np.clip((x - 0.2) / 0.8, 0, 1).astype(np.float32)
    wb = (lo * (1.0 - 0.55 * mx) + hi * (0.55 * mx)) * ((0.08 + 0.92 * x ** 1.9).astype(np.float32)) * sy.smooth_env(m, 0.25, 0.25)
    wb = wb / (np.max(np.abs(wb)) + 1e-9) * 0.55
    add_clip(sfx, wb.astype(np.float32), s + 0.05, 0.75)
    wb2 = np.flip(wb.copy())

    # 11 - S08_03 accelerating drum
    s = S("S08_03")
    t = s + 0.22
    intervals = (0.70, 0.58, 0.48, 0.40, 0.34, 0.29, 0.25, 0.22, 0.20)
    for i, iv in enumerate(intervals):
        p = i / (len(intervals) - 1)
        clip = sy.drum_low(0.55 + 0.5 * p, pitch=64.0 - 10.0 * p, dur=0.42, tag=f"s0803d{i}")
        add_clip(sfx, clip, t, 0.90, pan=-0.1 if i % 2 else 0.1)
        t += iv

    # 12 - S08_04 lever slam, then 0.8 s total silence before impact
    silence_start = impact - 0.8
    t0 = silence_start - 0.80
    add_clip(sfx, sy.clunk(1.0, pitch=132.0, dur=0.72, tag="s0804lever"), t0, 0.95, pan=-0.05)
    add_clip(sfx, sy.metal_crash(0.72, 0.55, tag="s0804ring"), t0 + 0.015, 0.50, pan=0.1)

    # 13 - S08_05 thunderclap / metal crash (+ selective free impact reuse)
    add_clip(sfx, sy.thunderclap(3.0, 1.0, tag="s0805thunder"), impact, 0.78)
    add_clip(sfx, sy.metal_crash(2.4, 1.0, tag="s0805crash"), impact + 0.04, 0.52, pan=0.12)
    add_clip(sfx, load_free_clip("impact.wav"), impact, 0.55)
    for i, (off, g, pan) in enumerate(((0.55, 0.34, -0.3), (0.92, 0.25, 0.35), (1.32, 0.18, -0.12))):
        add_clip(sfx, sy.metal_crash(1.2, 1.0, tag=f"s0805c{i}"), impact + off, g, pan=pan)

    # 14 - S09_01 hail + hand landing among stones / crushed flowers
    s = S("S09_01")
    d = 6.85
    m = int(d * SR)
    t = np.arange(m) / SR
    eh = (0.38 + 0.62 * np.exp(-t / 3.2)) * sy.smooth_env(m, 0.06, 0.5)
    hail = make_hail(m, "s0901hail", 0.042, density_hz=300.0, decay_tau=0.0040, heavy=0.05, env=eh)
    add_clip(sfx, hail, s + 0.05, 0.82)
    add_clip(sfx, sy.thump(0.75, tag="s0901hand", pitch=74.0, dur=0.4), s + 0.42, 0.50, pan=0.05)
    for i, off in enumerate((0.62, 1.02, 1.38)):
        mm = int(0.22 * SR)
        tt = np.arange(mm) / SR
        rust = sy.bandpass(sy.rng(f"s0901rust{i}").standard_normal(mm).astype(np.float32), 1100, 4600, 2) * np.sin(np.pi * tt / 0.22) ** 2
        add_clip(sfx, (rust / (np.max(np.abs(rust)) + 1e-9) * 0.35).astype(np.float32), s + off, 0.35, pan=-0.15 + 0.15 * i)

    # 15 - S09_04 final ratchet click (decelerating click train + final click)
    s = S("S09_04")
    times = (0.0, 0.15, 0.32, 0.52, 0.75, 1.02, 1.34, 1.74, 2.25, 2.84)
    for i, off in enumerate(times):
        g = 0.50 + 0.30 * (i / (len(times) - 1))
        add_clip(sfx, sy.ratchet_click(1.0, base=1760.0 + 140.0 * (i % 3), tag=f"s0904r{i}"), s + 0.60 + off, g, pan=-0.12 + 0.05 * (i % 3))
    add_clip(sfx, rv(sy.clunk(0.5, pitch=170.0, dur=0.3, tag="s0904settle"), 0.25, 0.2, tag="s0904rev"), s + 0.60 + 2.86, 0.44, pan=-0.02)

    # 16 - S09_06 warm note
    s = S("S09_06")
    wn = rv(sy.warm_note(523.25, 3.6, 0.95), 0.6, 0.28, tag="s0906rev", damp=3000)
    add_clip(sfx, wn, s + 0.50, 0.62, pan=0.12)

    # 17 - S10_05 single soft chime
    s = S("S10_05")
    ch = rv(sy.soft_chime(880.0, 4.0, 0.95), 0.65, 0.3, tag="s1005rev", damp=3800)
    add_clip(sfx, ch, s + 0.55, 0.62, pan=0.06)

    # 18 - S11_02 tiny child-like laugh (+ small hand rustle, no full face)
    s = S("S11_02")
    mm = int(0.34 * SR)
    tt = np.arange(mm) / SR
    rust = sy.bandpass(sy.rng("s1102rust").standard_normal(mm).astype(np.float32), 1200, 5200, 2) * np.sin(np.pi * tt / 0.34) ** 2
    add_clip(sfx, (rust / (np.max(np.abs(rust)) + 1e-9) * 0.30).astype(np.float32), s + 0.32, 0.30, pan=-0.1)
    rl = sy.rng("s1102laugh")
    syllables = ((0.88, 0.13, 590.0, "a"), (1.06, 0.12, 642.0, "a"), (1.21, 0.12, 615.0, "e"),
                 (1.43, 0.14, 652.0, "a"), (1.61, 0.16, 566.0, "a"), (1.84, 0.11, 522.0, "e"))
    for i, (off, dur, f0, vowel) in enumerate(syllables):
        mm = int(dur * SR)
        tt = np.arange(mm) / SR
        inst = f0 * (1.0 - 0.10 * (tt / dur)) + 12.0 * np.sin(TWO_PI * 6.5 * tt)
        ph = TWO_PI * np.cumsum(inst) / SR
        src = _signal.sawtooth(ph, 0.4).astype(np.float32)
        formants = ((950.0, 250.0, 0.8), (1500.0, 300.0, 1.2), (2900.0, 450.0, 1.6)) if vowel == "a" else \
                   ((560.0, 180.0, 0.8), (2100.0, 350.0, 1.2), (3000.0, 450.0, 1.6))
        y = np.zeros(mm, dtype=np.float32)
        for cf, bw, wt in formants:
            y += wt * sy.bandpass(src, cf - bw, cf + bw, 2)
        y += 0.10 * sy.bandpass(rl.standard_normal(mm).astype(np.float32), 2200, 6000, 1)
        env = np.clip(tt / 0.012, 0, 1) * np.clip((dur - tt) / 0.055, 0, 1) ** 1.3
        y = y * env.astype(np.float32)
        y = y / (np.max(np.abs(y)) + 1e-9) * 0.5
        y = sy.reverb_stereo(y, decay=0.35, mix=0.22, tag=f"s1102rev{i}", damp=3600)
        add_clip(sfx, y, s + off, 0.40, pan=0.22 + 0.05 * (i % 3))

    # 19 - S12_01 brand tail shimmer/air (three-note motif lives in music, last note unresolved)
    s = S("S12_01")
    add_clip(sfx, sy.shimmer(4.8, 0.85, base=1568.0, tag="s1201sh"), s + 0.40, 0.55)
    add_clip(sfx, rv(sy.soft_bell(523.25, 4.2, 0.9, tag="s1201bell"), 0.6, 0.28, tag="s1201rev"), s + 2.40, 0.45, pan=0.12)
    add_clip(sfx, rv(sy.felt_piano(174.61, 4.8, 0.7), 0.6, 0.25, tag="s1201f"), s + 2.40, 0.38)

    # total silence before impact (all SFX hard-zero); the mixer re-applies every silence rule to all stems
    i0, i1 = int(round((impact - 0.8) * SR)), int(round(impact * SR))
    sfx[i0:i1] = 0.0
    return sfx, plan
