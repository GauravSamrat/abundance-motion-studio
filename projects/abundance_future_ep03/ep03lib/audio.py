"""Original synthesised stems (no samples, no downloads): music, ambience, sfx."""
import numpy as np

from common import AUDIO, SR
from narration import write_wav

CHORDS = {"hook": (73.4, 110.0, 155.6), "intro": (98.0, 146.8, 196.0), "experiment": (98.0, 116.5, 146.8),
          "mystery": (110.0, 130.8, 164.8), "loss": (87.3, 130.8, 174.6), "laboratory": (73.4, 146.8, 220.0),
          "ending": (98.0, 123.5, 146.8)}
PULSE = {"experiment": (.5, .05), "mystery": (.75, .04), "laboratory": (.5, .045), "loss": (1.6, .06), "ending": (1.2, .045)}
INDOOR = {"hook", "intro", "experiment", "mystery", "loss", "ending"}


def build(timeline, total):
    n = int(round(total * SR))
    rng = np.random.default_rng(303)
    music, amb, sfx = np.zeros(n), np.zeros(n), np.zeros(n)
    t_ = lambda d: np.arange(int(d * SR)) / SR

    def put(buf, x, at):
        i = max(0, int(at * SR))
        if i < n:
            buf[i:i + len(x)] += x[:n - i]

    def noise(d, smooth):
        m = int(d * SR)
        c = np.cumsum(rng.normal(0, 1, m + smooth))
        return (c[smooth:] - c[:-smooth]) / np.sqrt(smooth)

    def env(m, a=.3, r=.3):
        return np.clip(np.minimum(np.arange(m) / (a * SR), np.arange(m)[::-1] / (r * SR)), 0, 1)

    def bell(f, d=1.6, amp=.12, decay=2.4):
        t = t_(d)
        return amp * (np.sin(2 * np.pi * f * t) + .4 * np.sin(2 * np.pi * 2.76 * f * t)) * np.exp(-decay * t) * np.minimum(1, t * 300)

    # one pad / pulse block per story section, cross-faded
    sections = []
    for s in timeline:
        if sections and sections[-1][0] == s["scene"]:
            sections[-1][2] = s["start"] + s["duration"]
        else:
            sections.append([s["scene"], s["start"], s["start"] + s["duration"]])
    for name, a, b in sections:
        d = b - a + 1.2
        t = t_(d)
        pad = sum(np.sin(2 * np.pi * f * t) + .15 * np.sin(4 * np.pi * f * t) for f in CHORDS[name]) * .03
        put(music, pad * env(len(t), 1.2, 1.2), a - .6)
        if name in PULSE:
            step, amp = PULSE[name]
            for k in range(int((b - a) / step)):
                put(music, bell(CHORDS[name][k % 3] * (4 if name == "loss" else 2), 1.0, amp, 4.0), a + k * step)
        if name in INDOOR:  # fire and clock
            put(amb, noise(b - a, 200) * .02 * env(int((b - a) * SR)), a)
            for at in rng.uniform(a, b, int((b - a) * 4)):
                m = int(rng.uniform(.004, .016) * SR)
                put(amb, rng.normal(0, 1, m) * np.exp(-np.linspace(0, 6, m)) * rng.uniform(.02, .09), at)
            for k in range(int(b - a)):
                put(amb, bell(2100 if k % 2 else 1600, .06, .018, 60), a + k)
        else:  # hollow laboratory air
            put(amb, (noise(b - a, 900) * .05 + .012 * np.sin(2 * np.pi * 55 * t_(b - a))) * env(int((b - a) * SR), .8, .8), a)

    for s in timeline:
        for kind, offset in s["sfx"]:
            at = s["start"] + offset
            if kind == "swell":
                t = t_(2.0)
                put(sfx, (noise(2.0, 400) * .06 + .08 * np.sin(2 * np.pi * 55 * t)) * env(len(t), .8, 1.0), at)
            elif kind == "ping":
                put(sfx, bell(1320, 1.8, .10), at)
            elif kind == "page":
                put(sfx, noise(.5, 4) * np.sin(np.linspace(0, np.pi, int(.5 * SR))) ** 2 * .06, at)
            elif kind == "tick":
                put(sfx, bell(1900, .12, .10, 40), at)
            elif kind == "heart":
                for k, amp in ((0, .35), (.18, .25)):
                    t = t_(.22)
                    put(sfx, amp * np.sin(2 * np.pi * 58 * t) * np.exp(-18 * t), at + k)
            elif kind == "click":
                put(sfx, noise(.035, 3) * np.exp(-np.linspace(0, 8, int(.035 * SR))) * .35, at)
                put(sfx, bell(720, .3, .10, 18), at + .02)
            elif kind in ("gust", "whoosh"):
                d = 1.6 if kind == "gust" else .6
                m = int(d * SR)
                put(sfx, noise(d, 60 if kind == "gust" else 25) * np.sin(np.linspace(0, np.pi, m)) ** 2 * .12, at)
            elif kind == "vanish":
                t = t_(1.6)
                sweep = np.sin(2 * np.pi * (300 * t + 500 * t ** 2)) * (t / 1.6) ** 2 * .10
                put(sfx, sweep * env(len(t), .01, .03), at)
                put(sfx, bell(1760, 1.8, .13), at + 1.6)
            elif kind in ("pencil", "cloth"):
                d = .9 if kind == "cloth" else .5
                m = int(d * SR)
                put(sfx, noise(d, 10) * np.sin(np.linspace(0, np.pi, m)) ** 2 * (.10 if kind == "cloth" else .05), at)
            elif kind == "spin":
                t = t_(2.2)
                put(sfx, noise(2.2, 30) * (.5 + .5 * np.sin(2 * np.pi * (4 + 5 * t) * t)) * env(len(t), .4, .5) * .10, at)
            elif kind == "shimmer":
                t = t_(2.4)
                put(sfx, sum(np.sin(2 * np.pi * f * t) for f in (880, 1108, 1318)) * env(len(t), .7, 1.2) * .018, at)
            elif kind == "steps":
                for k in range(4):
                    t = t_(.18)
                    put(sfx, (np.sin(2 * np.pi * 92 * t) + noise(.18, 30) * .6) * np.exp(-28 * t) * .22, at + k * .55)
            elif kind == "creak":
                t = t_(1.3)
                phase = 2 * np.pi * np.cumsum(170 + 90 * t + 25 * np.sin(2 * np.pi * 9 * t)) / SR
                put(sfx, (np.sin(phase) + .4 * np.sin(2 * phase)) * np.sin(np.linspace(0, np.pi, len(t))) ** 1.5 * .06, at)
            elif kind == "hum":
                t = t_(2.8)
                put(sfx, (np.sin(2 * np.pi * 65 * t) + .5 * np.sin(2 * np.pi * 131 * t)) * env(len(t), 1.0, 1.0) * .09, at)
            else:
                raise ValueError(f"unknown sfx {kind}")

    AUDIO.mkdir(parents=True, exist_ok=True)
    fade = env(n, .5, 1.5)
    for name, x, peak in (("music", music, .5), ("ambience", amb, .35), ("sfx", sfx, .7)):
        x = x * fade
        write_wav(AUDIO / f"{name}.wav", x * min(1.0, peak / (np.abs(x).max() or 1)))
