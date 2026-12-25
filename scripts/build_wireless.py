"""Build the Hindi 'Wireless Charging' Short (FLUXPOP restyle) inside AMS.

60.0s, 9:16, 9 scenes, locked cuts 0/3/9/16/23/30/37/44/51/60s. Transitions are
attached as each scene's outgoing ``transition`` and overlap inside the scene
duration, so the total always stays 1800 frames. Visual + sound identity is the
GenZ futuristic "FLUXPOP" reboot: glossy tech symbols, gradient editorial
plates, gold coils, electric-blue magnetic field loops, future-pop UK-garage
leaning music bed (104 BPM, one continuous timeline) with cut-synced SFX.

Single narrator for the whole Hindi cut: one open voice, no female/male
switching. Pick the voice with AMS_WIRELESS_VOICE (default: kokoro_hf_alpha):

    kokoro_hf_alpha / kokoro_hf_beta  Kokoro Hindi female  (hf_alpha is locked)
    kokoro_hm_omega / kokoro_hm_psi   Kokoro Hindi male
    kabir_m5 / arjun_m1               Supertonic fallback (M5 / M1)

Run:
    python scripts/build_wireless.py hi
    AMS_WIRELESS_PLACEHOLDER=1 python scripts/build_wireless.py hi  # silent stub

Audio: the 60.0s original futuristic future-pop bed and the cue-matched SFX
stem are synthesized at build time by scripts/wireless_audio_master.py into
projects/audio/ and mixed under the single narrator with ducking.

S1/S9 hero: Blender 3D layers (scripts/wireless_3d_hero.py, Cycles) when
assets/images/wireless/hero3d_{pad,paper,phone}.png exist; otherwise the
classic 2D pad/phone/paper sprites are used as fallback.

Outputs (projects/):
    wireless_hi.json, wireless_hi_draft.json,
    wireless_hi_narration.wav, wireless_hi_script.txt,
    audio/wireless_music_60.wav, audio/wireless_sfx_60.wav
"""
from __future__ import annotations

import json
import os
import sys
import wave
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

from validator import validate_project  # noqa: E402
from wireless_audio_master import (MUSIC_NAME, SFX_NAME,  # noqa: E402
                                    prepare_wireless_audio)

SR = 48000
FPS = 30
OUT_DIR = Path(os.environ.get("AMS_WIRELESS_PROJECT_DIR", str(ROOT / "projects")))
PROJECT_NAME = "wireless_{lang}.json"
DRAFT_NAME = "wireless_{lang}_draft.json"
NARR_NAME = "wireless_{lang}_narration.wav"
SCRIPT_NAME = "wireless_{lang}_script.txt"

A = "assets/images/wireless/"
EXTRA = "assets/fonts/Poppins-ExtraBold.ttf"

# FLUXPOP palette (Peacock Volt accents)
INK = "#18243B"          # ink on light plates
NAVY = "#101C42"
BLUE = "#1769FF"         # electric blue: electromagnetic process
CYAN = "#39DFFF"
GOLD = "#FFC83D"         # gold: power / charging / coil
GOLD_LIGHT = "#FFE178"
TEAL = "#087E8B"         # peacock teal
MAROON = "#6B2434"       # maroon-brown accent on light plates
HEAT = "#F4513D"         # heat coral
PARROT = "#7ED957"
WHITE = "#FFFFFF"
ICE = "#F5FAFF"
PEACH = "#FFE1D2"
YELLOW = "#FFF2A6"

# One narrator for the full Hindi film. Line slots stay keyed "kabir" but the
# actual voice comes from the single selected preset below.
VOICE_PRESETS = {
    "kabir_m5": {"label": "Kabir (Supertonic M5)", "provider": "supertonic", "voice": "M5"},
    "arjun_m1": {"label": "Arjun (Supertonic M1)", "provider": "supertonic", "voice": "M1"},
    "kokoro_hm_omega": {"label": "Kokoro hm_omega", "provider": "kokoro", "voice": "hm_omega"},
    "kokoro_hm_psi": {"label": "Kokoro hm_psi", "provider": "kokoro", "voice": "hm_psi"},
    "kokoro_hf_alpha": {"label": "Kokoro hf_alpha", "provider": "kokoro", "voice": "hf_alpha"},
    "kokoro_hf_beta": {"label": "Kokoro hf_beta", "provider": "kokoro", "voice": "hf_beta"},
}
VOICE_KEY = os.environ.get("AMS_WIRELESS_VOICE", "kokoro_hf_alpha")
if VOICE_KEY not in VOICE_PRESETS:
    raise SystemExit(f"AMS_WIRELESS_VOICE={VOICE_KEY!r}; choose one of {sorted(VOICE_PRESETS)}")
VOICE_PRESET = VOICE_PRESETS[VOICE_KEY]

# Locked cue map. targets sum to 60.0s (1800 frames). `gaps` are the pauses
# between lines inside a scene; `transition` is the OUTGOING transition.
SCENES = [
    {
        "id": "wireless-hook", "target": 3.0, "lead": 0.10, "tail": 0.08, "gap": 0.0,
        "lines": [("kabir", "Paper बीच में है। फिर भी phone charge?")],
        "transition": {"type": "wipe", "duration": 0.3},
    },
    {
        "id": "wireless-plug", "target": 6.0, "lead": 0.10, "tail": 0.12, "gaps": [0.25],
        "lines": [("kabir", "Twist ये है, pad तो plug से connected है।"),
                  ("kabir", "फिर phone तक power बिना wire कैसे पहुँचती है?")],
        "transition": None,
    },
    {
        "id": "wireless-coil", "target": 7.0, "lead": 0.10, "tail": 0.10, "gaps": [0.40],
        "lines": [("kabir", "Pad में copper coil है।"),
                  ("kabir", "इसमें AC current तेज़ी से दिशा बदलता रहता है।")],
        "transition": {"type": "dissolve", "duration": 0.25},
    },
    {
        "id": "wireless-field", "target": 7.0, "lead": 0.10, "tail": 0.10, "gaps": [0.30],
        "lines": [("kabir", "Current बदलता है, तो आसपास magnetic field भी बदलता है।"),
                  ("kabir", "दिखता नहीं, पर यही असली तरीका है।")],
        "transition": {"type": "slide_left", "duration": 0.25},
    },
    {
        "id": "wireless-layers", "target": 7.0, "lead": 0.10, "tail": 0.12, "gaps": [0.22, 0.22],
        "lines": [("kabir", "Phone में दूसरी coil है।"),
                  ("kabir", "बदलता magnetic field उसमें AC current बनाता है।"),
                  ("kabir", "यही induction है!")],
        "transition": {"type": "wipe", "duration": 0.3},
    },
    {
        "id": "wireless-myth", "target": 7.0, "lead": 0.10, "tail": 0.12, "gaps": [0.28, 0.25],
        "lines": [("kabir", "एक myth clear करें।"),
                  ("kabir", "Wi-Fi नहीं, Bluetooth नहीं।"),
                  ("kabir", "बिजली हवा में नहीं उड़ रही। ये magnetic field का काम है।")],
        "transition": None,
    },
    {
        "id": "wireless-convert", "target": 7.0, "lead": 0.10, "tail": 0.12, "gaps": [0.35],
        "lines": [("kabir", "Coil में AC बनती है, पर battery को DC चाहिए।"),
                  ("kabir", "Phone का circuit AC को DC में बदल देता है।")],
        "transition": {"type": "slide_left", "duration": 0.3},
    },
    {
        "id": "wireless-align", "target": 7.0, "lead": 0.10, "tail": 0.12, "gaps": [0.14, 0.12],
        "lines": [("kabir", "Coils सही align हों, तो charging बेहतर होती है।"),
                  ("kabir", "Phone खिसके, तो charging घट सकती है।"),
                  ("kabir", "कुछ energy heat बनती है।")],
        "transition": {"type": "dissolve", "duration": 0.25},
    },
    {
        "id": "wireless-vote", "target": 9.0, "lead": 0.08, "tail": 0.18, "gaps": [0.16, 0.14, 0.08],
        "offset_cap": 0.24,
        "lines": [("kabir", "तो ये है induction!"),
                  ("kabir", "आपका charger कौन सा — तार वाला 1, बिना तार 2?"),
                  ("kabir", "पसंद आई तो like करो, subscribe करो!"),
                  ("kabir", "अगली video जल्दी आ रही है!")],
        "transition": None,
    },
]

HOOK_OFFSET = 0.16
HI_BASE_SPEED = 1.05
HI_MAX_SPEED = 1.38
SUB_Y = 1545          # subtitle centre when the cream pill is used (S2-S8)
SUB_Y_HERO = 1602     # subtitle centre under the hero composition (S1, S9)


# ----------------------------------------------------------------- ad helpers
def asset_photo(path, x, y, width, height, kf=None, start=0.0, end=None,
                opacity=None, fade=0.0, out=0.0):
    """Transparent RGBA sprite with no colour grade, grain or vignette."""
    frames = dict(kf or {})
    if opacity is not None:
        frames["opacity"] = opacity
    if fade or out or end is not None:
        if "opacity" not in frames and (fade or out):
            a0 = 0.0 if fade else 1.0
            rows = [[round(start, 3), a0]]
            if fade:
                rows.append([round(start + fade, 3), 1.0])
            if out and end is not None:
                rows.append([round(end - out, 3), 1.0])
                rows.append([round(end, 3), 0.0])
            frames["opacity"] = rows
    el = {
        "kind": "photo", "path": path, "x": x, "y": y,
        "width": width, "height": height, "zoom": 1.0,
        "focal_x": 0.5, "focal_y": 0.5,
        "grade": {"exposure": 1.0, "contrast": 1.0,
                  "saturation": 1.0, "temperature": 0.0},
        "grain": 0.0, "vignette": 0.0, "radius": 0.0, "start": start,
    }
    if end is not None:
        el["end"] = end
    if frames:
        el["keyframes"] = frames
    return el


@lru_cache(maxsize=96)
def _size(path: str) -> tuple[int, int]:
    with Image.open(ROOT / path) as im:
        return im.size


def fit_asset(path, cx, cy, width, kf=None, **kw):
    """Sprite centred at (cx, cy) with its native aspect ratio."""
    iw, ih = _size(path)
    height = width * ih / iw
    return asset_photo(path, round(cx - width / 2.0, 1), round(cy - height / 2.0, 1),
                       round(width, 1), round(height, 1), kf=kf, **kw)


def ckf(cx, cy, seq, aspect=1.0):
    """Centred size keyframes [(t, width), ...] -> width/height/x/y frames."""
    out = {"width": [], "height": [], "x": [], "y": []}
    last = -1e9
    for tt, ww in seq:
        tt = round(float(tt), 3)
        ww = round(float(ww), 1)
        hh = round(ww * aspect, 1)
        if tt <= last + 0.005:
            continue
        out["width"].append([tt, ww])
        out["height"].append([tt, hh])
        out["x"].append([tt, round(cx - ww / 2.0, 1)])
        out["y"].append([tt, round(cy - hh / 2.0, 1)])
        last = tt
    return out


def flicker(t0, t1, lo=0.55, hi=1.0, step=0.3):
    """Opacity frames: fade in to hi, then alternate lo/hi until t1."""
    rows = [[round(t0, 3), 0.0], [round(t0 + 0.10, 3), hi]]
    tt = t0 + 0.10 + step
    val = lo
    while tt < t1 - 0.02:
        rows.append([round(tt, 3), val])
        val = hi if val == lo else lo
        tt += step
    rows.append([round(t1, 3), hi])
    return rows


def breathe(t0, t1, w0, lo, hi, step=0.42, ramp=0.3):
    """Width sequence: w0 -> hi, then alternate lo/hi until t1."""
    rows = [(t0, w0), (t0 + ramp, hi)]
    tt = t0 + ramp + step
    v = lo
    while tt < t1 - 0.02:
        rows.append((tt, v))
        v = hi if v == lo else lo
        tt += step
    rows.append((t1, (lo + hi) / 2.0))
    return rows


def subtitle_elements(times, keys, y=SUB_Y, max_w=950, pill=True):
    """Baked Devanagari subtitle sprites synced to line times lN/eN."""
    dur = times["dur"]
    els, spans = [], []
    for i, key in enumerate(keys, start=1):
        path = A + f"sub_{key}.png"
        iw, ih = _size(path)
        s = min(1.0, max_w / iw)
        s0 = max(0.0, round(times[f"l{i}"] - 0.04, 3))
        s1 = min(dur, round(times[f"e{i}"] + 0.14, 3))
        if s1 - s0 < 0.3:
            s1 = min(dur, round(s0 + 0.3, 3))
        spans.append((s0, s1))
        x0, y0 = round(540 - iw * s / 2.0, 1), round(y - ih * s / 2.0, 1)
        els.append(asset_photo(
            path, x0, y0, round(iw * s, 1), round(ih * s, 1), start=s0, end=s1,
            kf={"opacity": [[s0, 0.0], [round(s0 + 0.09, 3), 1.0],
                            [round(max(s0 + 0.10, s1 - 0.08), 3), 1.0], [s1, 0.0]],
                "y": [[s0, round(y0 + 10, 1)], [round(s0 + 0.09, 3), y0]]},
        ))
    out = []
    if pill:
        p0 = max(0.0, round(spans[0][0] - 0.03, 3))
        p1 = min(dur, round(spans[-1][1] + 0.03, 3))
        out.append(asset_photo(
            A + "sub_pill.png", 40, round(y - 103, 1), 1000, 206, start=p0, end=p1,
            kf={"opacity": [[p0, 0.0], [round(p0 + 0.10, 3), 1.0],
                            [round(max(p0 + 0.11, p1 - 0.08), 3), 1.0], [p1, 0.0]]},
        ))
    return out + els


def bg_photo(path, duration, zoom_to=1.14, focal_from=0.5, focal_to=0.5,
             grain=0.025, vignette=0.06):
    return {
        "kind": "photo", "path": path, "x": 0, "y": 0,
        "width": 1080, "height": 1920, "zoom": 1.04,
        "focal_x": focal_from, "focal_y": 0.5,
        "grade": {"exposure": 1.0, "contrast": 1.02,
                  "saturation": 1.02, "temperature": 0.0},
        "grain": grain, "vignette": vignette, "radius": 0.0, "start": 0.0,
        "keyframes": {
            "zoom": [[0.0, 1.04], [round(duration, 4), zoom_to]],
            "focal_x": [[0.0, focal_from], [round(duration, 4), focal_to]],
        },
    }


def ad_text(text, x=540, y=500, size=80, colour=INK, start=0.0, fade=0.28,
            slide_y=16, tracking=0.0, leading=1.06, align="center",
            valign="middle", max_width=None, weight="bold", kf=None,
            end=None, out=0.0, font=None):
    frames = dict(kf or {})
    if "opacity" not in frames:
        rows = [[round(start, 3), 0.0], [round(start + fade, 3), 1.0]]
        if out and end is not None:
            rows += [[round(end - out, 3), 1.0], [round(end, 3), 0.0]]
        frames["opacity"] = rows
    if slide_y and "y" not in frames:
        frames["y"] = [[round(start, 3), y + slide_y], [round(start + fade, 3), y]]
    el = {
        "kind": "text", "text": text, "x": x, "y": y, "size": size,
        "colour": colour, "weight": weight, "align": align, "valign": valign,
        "leading": leading, "tracking": tracking, "keyframes": frames,
    }
    if font:
        el["font"] = font
    if max_width:
        el["max_width"] = max_width
    if end is not None:
        el["end"] = end
    if out:
        el["out"] = out
    return el


# ------------------------------------------------------------- narration fit
def _placeholder_pcm(say: str) -> np.ndarray:
    """Silent placeholder with a rough Hindi duration for local preview JSON."""
    words = max(1, len(say.split()))
    return np.zeros(int(round((0.42 + words * 0.26) * SR)), dtype=np.float32)


def _synth_line(say: str, provider: str, voice: str, speed: float, holder: dict) -> np.ndarray:
    """Synthesize one line with the single selected narrator."""
    if provider == "kokoro":
        from tts import KokoroCPU
        from wireless_voice_audition import kokoro_text, trim_edges
        if holder.get("kokoro") is None:
            holder["kokoro"] = KokoroCPU()
        arr = holder["kokoro"].synthesize(
            kokoro_text(say), "hindi", voice, int(round(150 * speed)), 50)
        return trim_edges(np.asarray(arr, dtype=np.float32) / 32768.0)
    from ep03_tts_probe import synth
    return synth("hi", say, voice, holder, speed=speed)


def collect_lines(scene: dict, holder: dict, placeholder: bool):
    """Auto-fit the single narrator into this scene's locked cue slot."""
    target = float(scene["target"])
    lead, tail = float(scene["lead"]), float(scene["tail"])
    lines = scene["lines"]
    gaps = [float(g) for g in scene.get("gaps", [scene.get("gap", 0.0)] * max(0, len(lines) - 1))]
    if len(gaps) != max(0, len(lines) - 1):
        raise SystemExit(f"{scene['id']}: gaps must have {len(lines) - 1} entries")
    fixed = lead + tail + sum(gaps)
    speed = HI_BASE_SPEED
    while True:
        pcm = []
        for speaker, say in lines:
            if placeholder:
                arr = _placeholder_pcm(say)
            else:
                arr = _synth_line(say, VOICE_PRESET["provider"],
                                  VOICE_PRESET["voice"], speed, holder)
            pcm.append(arr)
        content = sum(len(a) for a in pcm) / SR
        used = fixed + content
        if placeholder:
            if used > target - 0.06:
                k = (target - 0.06 - fixed) / max(content, 1e-6)
                if k <= 0.15:
                    raise SystemExit(f"{scene['id']}: placeholder lines do not fit {target:.1f}s")
                pcm = [a[:max(1, int(len(a) * k))] for a in pcm]
                content = sum(len(a) for a in pcm) / SR
                used = fixed + content
            break
        if used <= target - 0.03 or speed >= HI_MAX_SPEED - 1e-9:
            break
        avail = target - fixed
        nxt = min(HI_MAX_SPEED, max(speed + 0.04, speed * content / max(avail, 0.1) + 0.02))
        print(f"  [{scene['id']}] narration {used:.2f}s > {target:.1f}s, "
              f"speed {speed:.2f} -> {nxt:.3f}", flush=True)
        speed = round(nxt, 3)
    if used > target + 0.02:
        raise SystemExit(
            f"{scene['id']}: narration {used:.2f}s does not fit {target:.1f}s "
            f"even at speed {speed:.2f}. Shorten the line by a word or two.")
    free = max(0.0, target - tail - lead - content - sum(gaps))
    cap = scene.get("offset_cap")
    if cap is not None and free / 2.0 > float(cap):
        # Keep the opening tight; push the leftover breathing room into gaps.
        offset = float(cap)
        extra = (free - 2.0 * offset) / max(1, len(gaps))
        gaps = [g + extra for g in gaps]
    else:
        offset = free / 2.0
    if scene["id"] == "wireless-hook":
        offset = min(offset, HOOK_OFFSET)
    placed = []
    cursor = lead + offset
    for i, ((speaker, say), arr) in enumerate(zip(lines, pcm)):
        dur = len(arr) / SR
        placed.append({"speaker": speaker, "say": say, "pcm": arr,
                       "start": round(cursor, 3), "end": round(cursor + dur, 3),
                       "dur": dur})
        if i < len(lines) - 1:
            cursor += dur + gaps[i]
    return placed, speed, used


# Blender 3D hero layers (S1 hook + S9 vote). Rendered on Colab by
# scripts/wireless_3d_hero.py into assets/images/wireless/hero3d_{pad,paper,phone}.png
# (square RGBA, same camera). When present they replace the flat pad/phone/
# paper sprites; until then the builder falls back to the old 2D stack so
# placeholder builds keep working anywhere.
HERO3D_X, HERO3D_Y, HERO3D_W = -24, 440, 1180


def _hero3d_ok() -> bool:
    return all((ROOT / (A + f"hero3d_{n}.png")).exists() for n in ("pad", "paper", "phone"))


def hero_elements(slide_t0: float, dur: float, charge_pop_t: float | None = None,
                  charge_fade_t: float | None = None) -> list:
    """Pad/phone/paper stack for S1/S9: Blender 3D layers if rendered, else 2D."""
    if _hero3d_ok():
        t1 = round(slide_t0 + 0.46, 3)
        paper = asset_photo(
            A + "hero3d_paper.png", HERO3D_X - 640, HERO3D_Y, HERO3D_W, HERO3D_W,
            kf={
                "x": [[round(slide_t0, 3), HERO3D_X - 640], [t1, HERO3D_X],
                      [round(t1 + 0.13, 3), HERO3D_X - 19], [round(t1 + 0.24, 3), HERO3D_X - 10]],
                "opacity": [[round(slide_t0, 3), 0.0], [round(slide_t0 + 0.08, 3), 1.0]],
            })
        # gentle hover bob for the phone (its baked pad shadow shifts <6px, invisible)
        mid = round(dur / 2.0, 3)
        phone = asset_photo(
            A + "hero3d_phone.png", HERO3D_X, HERO3D_Y, HERO3D_W, HERO3D_W,
            kf={"y": [[0.0, HERO3D_Y], [mid, HERO3D_Y - 6], [round(dur, 3), HERO3D_Y]]})
        return [asset_photo(A + "hero3d_pad.png", HERO3D_X, HERO3D_Y, HERO3D_W, HERO3D_W),
                paper, phone]
    els = [
        asset_photo(A + "pad.png", 230, 1146, 620, 360),
        asset_photo(A + "phone.png", 375, 500, 330, 635),
    ]
    if charge_pop_t is not None:
        t = charge_pop_t
        els.append(asset_photo(
            A + "phone_charge.png", 375, 500, 330, 635,
            kf={
                "width": [[t, 323], [round(t + 0.10, 3), 338], [round(t + 0.22, 3), 330]],
                "height": [[t, 621.6], [round(t + 0.10, 3), 650.4], [round(t + 0.22, 3), 635]],
                "x": [[t, 378.5], [round(t + 0.10, 3), 371.0], [round(t + 0.22, 3), 375]],
                "y": [[t, 507.2], [round(t + 0.10, 3), 493.8], [round(t + 0.22, 3), 500]],
                "opacity": [[t, 0.0], [round(t + 0.08, 3), 1.0]],
            }))
    elif charge_fade_t is not None:
        t = charge_fade_t
        els.append(asset_photo(A + "phone_charge.png", 375, 500, 330, 635,
                               kf={"opacity": [[t, 0.0], [round(t + 0.16, 3), 1.0]]}))
    els.append(asset_photo(
        A + "paper_slip.png", -520, 966.9, 500, 314.3,
        kf={
            "x": [[round(slide_t0, 3), -520], [round(slide_t0 + 0.46, 3), 300],
                  [round(slide_t0 + 0.59, 3), 281], [round(slide_t0 + 0.70, 3), 290]],
            "y": [[round(slide_t0, 3), 974], [round(slide_t0 + 0.46, 3), 966.9]],
            "opacity": [[round(slide_t0, 3), 0.0], [round(slide_t0 + 0.08, 3), 1.0]],
        }))
    return els


# ------------------------------------------------------------------- Scene 1
def scene_hook(t, times):
    dur = t["dur"]
    els = [
        bg_photo(A + "bg_hero.png", dur, zoom_to=1.14, focal_from=0.50, focal_to=0.52),
        # charge pulse ring behind the phone
        asset_photo(
            A + "pulse_ring.png", 260, 547.5, 560, 560,
            kf={
                "width": [[0.95, 560], [1.65, 980]],
                "height": [[0.95, 560], [1.65, 980]],
                "x": [[0.95, 260], [1.65, 50]],
                "y": [[0.95, 537.5], [1.65, 327.5]],
                "opacity": [[0.95, 0.0], [1.03, 0.9], [1.35, 0.5], [1.7, 0.0]],
            },
        ),
        # pad / phone / paper stack (Blender 3D layers when rendered, else 2D)
        *hero_elements(0.34, dur, charge_pop_t=0.92),
        # headline (instant, bold, white + gold on the dark flux plate)
        ad_text("NO WIRE.", y=270, size=108, colour=WHITE, start=0.0, fade=0.10,
                slide_y=0, tracking=1.2, font=EXTRA,
                kf={"opacity": [[0.0, 0.82], [0.08, 1.0]],
                    "size": [[0.0, 112], [0.10, 118], [0.26, 108]]}),
        ad_text("CHARGING?", y=384, size=108, colour=GOLD, start=0.04, fade=0.12,
                slide_y=0, tracking=1.2, font=EXTRA,
                kf={"opacity": [[0.04, 0.0], [0.14, 1.0]],
                    "size": [[0.04, 112], [0.15, 118], [0.30, 108]]}),
        # kicker 1 ("HOW THOUGH?")
        fit_asset(
            A + "kicker_chitthi.png", 540, 160, 560, start=0.38, end=1.98,
            kf={"opacity": [[0.38, 0.0], [0.58, 1.0], [1.78, 1.0], [1.98, 0.0]],
                "y": [[0.38, 172], [0.58, 160]]},
        ),
        # kicker 2 ("WAIT, HOW?")
        fit_asset(
            A + "kicker_2coil.png", 540, 154, 430, start=2.02,
            kf={"opacity": [[2.02, 0.0], [2.20, 1.0]],
                "y": [[2.02, 164], [2.20, 154]]},
        ),
        # CHARGING pill pops when the battery lights
        asset_photo(
            A + "chip_charging.png", 400, 440.5, 280, 55,
            start=0.98,
            kf={
                "opacity": [[0.98, 0.0], [1.06, 1.0]],
                "width": [[0.98, 280], [1.12, 368], [1.28, 350]],
                "height": [[0.98, 55], [1.12, 72.3], [1.28, 68.75]],
                "x": [[0.98, 400], [1.12, 356], [1.28, 365]],
                "y": [[0.98, 440.5], [1.12, 431.9], [1.28, 433.75]],
            },
        ),
    ]
    els += subtitle_elements(times, ["s1_1"], y=SUB_Y_HERO, max_w=900, pill=False)
    return "ad_scene", {
        "background": "#0B1F4B", "background_bottom": "#123C8C",
        "seed": 1401, "elements": els,
    }


# ------------------------------------------------------------------- Scene 2
def scene_plug(t, times):
    dur = t["dur"]
    els = [bg_photo(A + "bg_plug.png", dur, zoom_to=1.10, focal_from=0.50, focal_to=0.54),
           ad_text("NOT MAGIC.", y=262, size=104, colour=INK, start=0.02, fade=0.14,
                   slide_y=0, tracking=1.0, font=EXTRA),
           ad_text("STILL PLUGGED.", y=378, size=92, colour=MAROON, start=0.14, fade=0.14,
                   slide_y=0, tracking=1.0, font=EXTRA),
           fit_asset(A + "kicker_plug_pad.png", 540, 484, 440, start=0.62, end=2.62, kf={
               "opacity": [[0.62, 0.0], [0.82, 1.0], [2.42, 1.0], [2.62, 0.0]],
               "y": [[0.62, 496], [0.82, 484]]})]
    # power pulse spreading from the pad once the plug seats
    els.append(fit_asset(A + "pulse_ring.png", 690, 1208, 420, start=0.86, end=1.66, kf={
        **ckf(690, 1208, [(0.86, 320), (1.56, 460)], 1.0),
        "opacity": [[0.86, 0.0], [0.95, 0.9], [1.3, 0.55], [1.66, 0.0]]}))
    els.append(asset_photo(A + "pad.png", 400, 1040, 580, 337))
    # plug flies in and seats in the wall socket
    els.append(fit_asset(A + "plug.png", 181, 743, 104, start=0.12, kf={
        "x": [[0.12, 40], [0.58, 129]],
        "y": [[0.12, 560], [0.58, 672.2], [0.64, 666], [0.74, 672.2]],
        "opacity": [[0.12, 0.0], [0.22, 1.0]]}))
    for sx, sy, dly in ((238, 668, 0.0), (150, 654, 0.12)):
        t0 = round(0.70 + dly, 3)
        els.append(fit_asset(A + "spark_dot.png", sx, sy, 46, start=t0, end=t0 + 0.5, kf={
            "opacity": [[t0, 0.0], [t0 + 0.06, 1.0], [t0 + 0.18, 0.3], [t0 + 0.30, 1.0], [t0 + 0.5, 0.0]]}))
    els += subtitle_elements(times, ["s2_1", "s2_2"])
    return "ad_scene", {
        "background": "#FFE1D2", "background_bottom": "#FFF8F3",
        "seed": 1402, "elements": els,
    }


# ------------------------------------------------------------------- Scene 3
def scene_coil(t, times):
    dur = t["dur"]
    l1, l2 = times["l1"], times["l2"]
    tm = max(1.9, l2 - 0.55)                 # glowing coil -> technical coil morph beat
    k0 = max(0.12, round(l1 - 0.08, 3))
    els = [
        bg_photo(A + "bg_coil.png", dur, zoom_to=1.10, focal_from=0.50, focal_to=0.52),
        ad_text("AC INSIDE", y=256, size=104, colour=INK, start=0.03, fade=0.18,
                tracking=1.2, font=EXTRA),
        fit_asset(A + "kicker_jalebi_coil.png", 540, 366, 620, start=k0,
                  kf={"opacity": [[k0, 0.0], [round(k0 + 0.2, 3), 1.0]],
                      "y": [[k0, 378], [round(k0 + 0.2, 3), 366]]}),
    ]
    # a glowing ACTIVE coil is the hero of L1, then settles into the crisp copper coil
    els.append(fit_asset(A + "coil_glow.png", 540, 868, 560, start=0.18, kf={
        **ckf(540, 868, [(0.18, 300), (0.38, 604), (0.54, 560), (tm - 0.55, 556),
                         (tm - 0.05, 562), (tm + 0.34, 660)], 1.0),
        "opacity": [[0.18, 0.0], [0.30, 1.0], [round(tm - 0.02, 3), 1.0], [round(tm + 0.34, 3), 0.0]]}))
    els.append(fit_asset(A + "coil_copper.png", 540, 868, 560, start=round(tm, 3), kf={
        **ckf(540, 868, [(tm, 400), (tm + 0.28, 592), (tm + 0.50, 554),
                         (tm + 0.95, 562), (tm + 1.40, 552)], 1.0),
        "opacity": [[round(tm, 3), 0.0], [round(tm + 0.22, 3), 1.0]]}))
    # alternating AC wave under the coil
    t_ac = round(max(tm + 0.55, l2 - 0.05), 3)
    els.append(fit_asset(A + "ac_wave.png", 540, 1212, 300, start=t_ac, kf={
        **ckf(540, 1212, [(t_ac, 270), (t_ac + 0.20, 320), (t_ac + 0.44, 300)], 140 / 360),
        "opacity": flicker(t_ac, round(dur - 0.25, 3), 0.5, 1.0, 0.27)}))
    # frequency strip
    t_q = round(l2 + 0.30, 3)
    els.append(fit_asset(A + "strip_qikhz.png", 540, 1345, 620, start=t_q,
                         kf={"opacity": [[t_q, 0.0], [round(t_q + 0.2, 3), 1.0]]}))
    els += subtitle_elements(times, ["s3_1", "s3_2"])
    return "ad_scene", {
        "background": "#FFF4B8", "background_bottom": "#FFFFFF",
        "seed": 1403, "elements": els,
    }


# ------------------------------------------------------------------- Scene 4
def scene_field(t, times):
    dur = t["dur"]
    l2 = times["l2"]
    els = [
        bg_photo(A + "bg_field.png", dur, zoom_to=1.10, focal_from=0.50, focal_to=0.52),
        ad_text("MAGNETIC", y=230, size=98, colour=WHITE, start=0.02, fade=0.18,
                tracking=1.2, font=EXTRA),
        ad_text("FIELD", y=336, size=112, colour=CYAN, start=0.12, fade=0.18,
                tracking=2.0, font=EXTRA),
        fit_asset(A + "kicker_dikhta_nahi.png", 540, 434, 560, start=round(l2 - 0.08, 3),
                  kf={"opacity": [[round(l2 - 0.08, 3), 0.0], [round(l2 + 0.14, 3), 1.0]],
                      "y": [[round(l2 - 0.08, 3), 446], [round(l2 + 0.14, 3), 434]]}),
    ]
    # halo rings behind the pad
    els.append(fit_asset(A + "field_rings.png", 540, 1030, 620, start=0.05, kf={
        **ckf(540, 1030, [(0.05, 480), (0.35, 640), (0.9, 616), (1.5, 640), (2.1, 616),
                          (2.7, 640), (3.3, 616), (3.9, 640), (4.5, 616), (5.1, 640)], 1.0),
        "opacity": [[0.05, 0.0], [0.3, 0.85]]}))
    # the invisible field made visible: loops breathe around the pad's coil
    f_seq = breathe(0.25, dur - 0.35, 600, 756, 800, step=0.42, ramp=0.30)
    els.append(fit_asset(A + "field_loops.png", 540, 1010, 760, start=0.25, kf={
        **ckf(540, 1010, f_seq, 520 / 760),
        "opacity": flicker(0.25, round(dur - 0.35, 3), 0.68, 1.0, 0.42)}))
    # top-down pad with its coil, popping in
    els.append(fit_asset(A + "pad_top.png", 540, 1036, 430, start=0.12, kf={
        **ckf(540, 1036, [(0.12, 300), (0.32, 456), (0.48, 430)], 1.0),
        "opacity": [[0.12, 0.0], [0.22, 1.0]]}))
    els += subtitle_elements(times, ["s4_1", "s4_2"])
    return "ad_scene", {
        "background": "#065F6B", "background_bottom": "#0B1F4B",
        "seed": 1404, "elements": els,
    }


# ------------------------------------------------------------------- Scene 5
def scene_layers(t, times):
    dur = t["dur"]
    l2, l3 = times["l2"], times["l3"]
    els = [
        bg_photo(A + "bg_layers.png", dur, zoom_to=1.10, focal_from=0.50, focal_to=0.52),
        fit_asset(A + "kicker_phone_coil.png", 540, 300, 600, start=0.12, end=round(l3 - 0.10, 3),
                  kf={"opacity": [[0.12, 0.0], [0.34, 1.0], [round(l3 - 0.28, 3), 1.0], [round(l3 - 0.10, 3), 0.0]],
                      "y": [[0.12, 312], [0.34, 300]]}),
        ad_text("INDUCTION", y=296, size=124, colour=BLUE, start=round(l3 - 0.04, 3), fade=0.14,
                slide_y=0, tracking=1.2, font=EXTRA,
                kf={"opacity": [[round(l3 - 0.04, 3), 0.0], [round(l3 + 0.10, 3), 1.0]],
                    "size": [[round(l3 - 0.04, 3), 104], [round(l3 + 0.12, 3), 136], [round(l3 + 0.30, 3), 124]]}),
    ]
    # the phone as a stack of frosted-glass layers (draw bottom-most first)
    layer_specs = [("layer_back.png", 1040, 0.20), ("layer_battery.png", 945, 0.32),
                   ("layer_coil.png", 850, 0.44), ("layer_frame.png", 755, 0.56),
                   ("layer_screen.png", 660, 0.68)]
    for name, cy, t0 in layer_specs:
        x0, y0 = 260.0, cy - 70.0
        kf = {
            "opacity": [[t0, 0.0], [round(t0 + 0.16, 3), 1.0]],
            "x": [[t0, x0 + 90], [round(t0 + 0.24, 3), x0 - 7], [round(t0 + 0.36, 3), x0]],
            "y": [[t0, y0 + 44], [round(t0 + 0.24, 3), y0 - 3], [round(t0 + 0.36, 3), y0]],
        }
        if name == "layer_coil.png":
            # the coil layer swells in time with the incoming field
            kf["width"] = [[round(l2 - 0.06, 3), 560], [round(l2 + 0.14, 3), 600],
                           [round(l2 + 0.36, 3), 570], [round(l2 + 0.60, 3), 586],
                           [round(l2 + 0.86, 3), 570]]
            kf["height"] = [[round(l2 - 0.06, 3), 140], [round(l2 + 0.14, 3), 150],
                            [round(l2 + 0.36, 3), 142.5], [round(l2 + 0.60, 3), 146.5],
                            [round(l2 + 0.86, 3), 142.5]]
            kf["x"] = kf["x"] + [[round(l2 - 0.06, 3), 260], [round(l2 + 0.14, 3), 240],
                                 [round(l2 + 0.36, 3), 255], [round(l2 + 0.60, 3), 247],
                                 [round(l2 + 0.86, 3), 255]]
            kf["y"] = kf["y"] + [[round(l2 - 0.06, 3), 780], [round(l2 + 0.14, 3), 775],
                                 [round(l2 + 0.36, 3), 778.8], [round(l2 + 0.60, 3), 776.8],
                                 [round(l2 + 0.86, 3), 778.8]]
        els.append(fit_asset(A + name, 540, cy, 560, start=t0, kf=kf))
    # field loops washing around the exposed coil layer during L2
    t_f = round(max(1.0, l2 - 0.05), 3)
    ft1 = round(l3 + 0.06, 3)
    els.append(fit_asset(A + "field_loops.png", 540, 850, 560, start=t_f, kf={
        **ckf(540, 850, breathe(t_f, ft1, 430, 560, 612, step=0.32, ramp=0.22), 520 / 760),
        "opacity": flicker(t_f, ft1, 0.62, 0.92, 0.32) + [[round(l3 + 0.08, 3), 0.9], [round(l3 + 0.28, 3), 0.0]]}))
    # "यही induction!" burst on the coil
    t_b = round(l3 + 0.02, 3)
    els.append(fit_asset(A + "pulse_ring.png", 540, 850, 380, start=t_b, end=round(l3 + 0.50, 3), kf={
        **ckf(540, 850, [(t_b, 380), (round(l3 + 0.44, 3), 640)], 1.0),
        "opacity": [[t_b, 0.0], [round(t_b + 0.08, 3), 0.95], [round(t_b + 0.22, 3), 0.5], [round(t_b + 0.46, 3), 0.0]]}))
    els += subtitle_elements(times, ["s5_1", "s5_2", "s5_3"])
    return "ad_scene", {
        "background": "#E4F0FF", "background_bottom": "#FFFFFF",
        "seed": 1405, "elements": els,
    }


# ------------------------------------------------------------------- Scene 6
def scene_myth(t, times):
    dur = t["dur"]
    l2, l3 = times["l2"], times["l3"]
    d2 = max(0.8, times["e2"] - l2)
    els = [
        bg_photo(A + "bg_myth.png", dur, zoom_to=1.10, focal_from=0.50, focal_to=0.52),
        ad_text("MYTH vs FACT", y=256, size=92, colour=INK, start=0.04, fade=0.16,
                tracking=1.0, font=EXTRA),
    ]
    fade_dim = [[round(l3 - 0.06, 3), 1.0], [round(l3 + 0.14, 3), 0.32]]
    cards = [("card_wifi.png", 190, l2 + 0.08),
             ("card_bluetooth.png", 540, l2 + 0.08 + 0.30 * d2),
             ("card_air.png", 890, l2 + 0.08 + 0.58 * d2)]
    for name, cx, t0 in cards:
        t0 = round(t0, 3)
        tc = round(t0 + 0.20, 3)
        els.append(fit_asset(A + name, cx, 640, 270, start=t0, kf={
            **ckf(cx, 640, [(t0, 170), (t0 + 0.16, 288), (t0 + 0.28, 270)], 250 / 310),
            "opacity": [[t0, 0.0], [round(t0 + 0.10, 3), 1.0]] + fade_dim}))
        els.append(fit_asset(A + "cross.png", cx, 640, 150, start=tc, kf={
            **ckf(cx, 640, [(tc, 70), (tc + 0.12, 172), (tc + 0.24, 150)], 1.0),
            "opacity": [[tc, 0.0], [round(tc + 0.08, 3), 1.0]] + fade_dim}))
    # the real answer card pops on "ये magnetic field का काम है।"
    tf = round(l3 - 0.02, 3)
    els.append(fit_asset(A + "card_field.png", 540, 1015, 800, start=tf, kf={
        **ckf(540, 1015, [(tf, 600), (tf + 0.20, 852), (tf + 0.38, 800),
                          (tf + 1.00, 808), (tf + 1.60, 800)], 800 / 1520),
        "opacity": [[tf, 0.0], [round(tf + 0.12, 3), 1.0]]}))
    els += subtitle_elements(times, ["s6_1", "s6_2", "s6_3"])
    return "ad_scene", {
        "background": "#C9F5B0", "background_bottom": "#F4FFEF",
        "seed": 1406, "elements": els,
    }


# ------------------------------------------------------------------- Scene 7
def scene_convert(t, times):
    dur = t["dur"]
    l1, l2 = times["l1"], times["l2"]
    d1 = max(0.8, times["e1"] - l1)
    tc = l1 + 0.50 * d1                     # AC -> DC conversion beat
    tc = round(tc, 3)
    k0 = max(0.12, round(l1 - 0.10, 3))
    els = [
        bg_photo(A + "bg_convert.png", dur, zoom_to=1.10, focal_from=0.50, focal_to=0.52),
        ad_text("AC", x=322, y=262, size=112, colour=CYAN, start=0.04, fade=0.16,
                tracking=1.5, font=EXTRA),
        ad_text("DC", x=758, y=262, size=112, colour=GOLD, start=round(tc - 0.16, 3), fade=0.16,
                tracking=1.5, font=EXTRA),
        fit_asset(A + "arrow_right.png", 540, 272, 110, start=round(tc - 0.24, 3), kf={
            **ckf(540, 272, [(tc - 0.24, 70), (tc - 0.04, 120), (tc + 0.12, 110)], 120 / 200),
            "opacity": [[round(tc - 0.24, 3), 0.0], [round(tc - 0.12, 3), 1.0]]}),
        fit_asset(A + "kicker_battery_dc.png", 540, 386, 620, start=k0,
                  kf={"opacity": [[k0, 0.0], [round(k0 + 0.2, 3), 1.0]],
                      "y": [[k0, 398], [round(k0 + 0.2, 3), 386]]}),
    ]
    # coil + alternating AC in
    els.append(fit_asset(A + "coil_copper.png", 172, 880, 280, start=0.12, kf={
        **ckf(172, 880, [(0.12, 190), (0.32, 292), (0.46, 280)], 1.0),
        "opacity": [[0.12, 0.0], [0.22, 1.0]]}))
    t_ac = round(l1 - 0.06, 3)
    els.append(fit_asset(A + "ac_wave.png", 172, 1078, 260, start=t_ac, kf={
        **ckf(172, 1078, [(t_ac, 220), (t_ac + 0.20, 264), (t_ac + 0.36, 260)], 140 / 360),
        "opacity": flicker(t_ac, round(dur - 0.2, 3), 0.55, 1.0, 0.29)}))
    # two flow arrows nudge forward when the conversion happens
    for cx, t0 in ((345, 0.40), (688, 0.48)):
        els.append(fit_asset(A + "arrow_right.png", cx, 880, 116, start=t0, kf={
            **ckf(cx, 880, [(t0, 92), (t0 + 0.20, 120), (t0 + 0.34, 116), (tc - 0.02, 116),
                            (tc + 0.14, 132), (tc + 0.36, 116)], 0.6),
            "opacity": [[t0, 0.0], [round(t0 + 0.12, 3), 1.0]]}))
    # the phone's circuit chip does AC -> DC
    els.append(fit_asset(A + "chip_circuit.png", 520, 880, 320, start=0.42, kf={
        **ckf(520, 880, [(0.42, 230), (0.62, 338), (0.80, 320)], 360 / 400),
        "opacity": [[0.42, 0.0], [round(0.52, 3), 1.0]]}))
    # battery capsule fills with DC
    els.append(fit_asset(A + "battery_capsule.png", 880, 872, 240, start=0.56, kf={
        **ckf(880, 872, [(0.56, 170), (0.76, 252), (0.94, 240)], 420 / 300),
        "opacity": [[0.56, 0.0], [round(0.66, 3), 1.0]]}))
    els.append(asset_photo(A + "battery_full.png", 760, 704, 240, 336, start=round(tc - 0.06, 3), kf={
        "opacity": [[round(tc - 0.06, 3), 0.0], [round(tc + 0.24, 3), 1.0],
                    [round(l2, 3), 1.0], [round(l2 + 0.45, 3), 0.94]]}))
    els.append(fit_asset(A + "wave_dc.png", 880, 1100, 250, start=tc, kf={
        "opacity": [[tc, 0.0], [round(tc + 0.20, 3), 0.95], [round(l2, 3), 0.95],
                    [round(l2 + 0.45, 3), 0.5]]}))
    els += subtitle_elements(times, ["s7_1", "s7_2"])
    return "ad_scene", {
        "background": "#1769FF", "background_bottom": "#0E48B8",
        "seed": 1407, "elements": els,
    }


# ------------------------------------------------------------------- Scene 8
def scene_align(t, times):
    dur = t["dur"]
    l2, l3 = times["l2"], times["l3"]
    tt = round(l2 + 0.18, 3)                # phone gets tilted / misaligned
    els = [
        bg_photo(A + "bg_align.png", dur, zoom_to=1.08, focal_from=0.50, focal_to=0.52),
        ad_text("ALIGNMENT", y=256, size=104, colour=INK, start=0.03, fade=0.18,
                tracking=1.2, font=EXTRA),
        fit_asset(A + "kicker_tedha_dheema.png", 540, 376, 580, start=round(tt - 0.06, 3),
                  kf={"opacity": [[round(tt - 0.06, 3), 0.0], [round(tt + 0.14, 3), 1.0]],
                      "y": [[round(tt - 0.06, 3), 388], [round(tt + 0.14, 3), 376]]}),
    ]
    # field loops: strong while aligned, weak once tilted
    f_seq = breathe(0.28, tt + 0.02, 450, 612, 650, step=0.42, ramp=0.26)
    f_seq += [(tt + 0.34, 560), (tt + 0.90, 590), (tt + 1.50, 555), (tt + 2.10, 590),
              (tt + 2.70, 555), (tt + 3.30, 590), (tt + 3.90, 560)]
    f_op = flicker(0.28, tt - 0.02, 0.66, 0.95, 0.42)
    f_op += [[tt, 0.95], [round(tt + 0.34, 3), 0.24]]
    v, t2 = 0.42, tt + 0.74
    while t2 < dur - 0.35:
        f_op.append([round(t2, 3), v])
        v = 0.24 if v > 0.3 else 0.42
        t2 += 0.5
    f_op.append([round(min(dur - 0.05, t2), 3), 0.24])
    els.append(fit_asset(A + "field_loops.png", 540, 950, 620, start=0.28, kf={
        **ckf(540, 950, f_seq, 520 / 760), "opacity": f_op}))
    # pad below, phone above: face to face
    els.append(fit_asset(A + "pad_top.png", 540, 1052, 340, start=0.10, kf={
        **ckf(540, 1052, [(0.10, 240), (0.30, 358), (0.44, 340)], 1.0),
        "opacity": [[0.10, 0.0], [0.20, 1.0]]}))
    els.append(fit_asset(A + "phone_coil_top.png", 540, 830, 380, start=0.20, kf={
        **ckf(540, 830, [(0.20, 270), (0.40, 400), (0.55, 380), (tt - 0.02, 380), (tt + 0.20, 410)], 1.0),
        "opacity": [[0.20, 0.0], [0.30, 1.0], [round(tt + 0.02, 3), 1.0], [round(tt + 0.20, 3), 0.0]]}))
    # tilted copy slides off the centre on "Phone खिसके..."
    els.append(fit_asset(A + "phone_coil_tilt.png", 676, 800, 420, start=round(tt + 0.04, 3), kf={
        **ckf(676, 800, [(tt + 0.04, 370), (tt + 0.24, 440), (tt + 0.42, 420),
                         (tt + 0.85, 432), (tt + 1.30, 420)], 1.0),
        "opacity": [[round(tt + 0.04, 3), 0.0], [round(tt + 0.22, 3), 1.0]]}))
    # heat rising on L3
    h_seq = [(l3 - 0.02, 150), (l3 + 0.14, 204)] + [(l3 + 0.14 + k * 0.34, 190 if k % 2 else 204)
                                                    for k in range(1, 7)]
    els.append(fit_asset(A + "heat_waves.png", 812, 996, 190, start=round(l3 - 0.02, 3), kf={
        **ckf(812, 996, h_seq, 240 / 320),
        "opacity": flicker(round(l3 - 0.02, 3), round(dur - 0.15, 3), 0.72, 1.0, 0.34)}))
    tc2 = round(l3 + 0.05, 3)
    els.append(fit_asset(A + "chip_heat.png", 540, 1292, 300, start=tc2, kf={
        **ckf(540, 1292, [(tc2, 200), (tc2 + 0.18, 320), (tc2 + 0.34, 300)], 200 / 560),
        "opacity": [[tc2, 0.0], [round(tc2 + 0.10, 3), 1.0]]}))
    els += subtitle_elements(times, ["s8_1", "s8_2", "s8_3"])
    return "ad_scene", {
        "background": "#FFFFFF", "background_bottom": "#FFE1D2",
        "seed": 1408, "elements": els,
    }


# ------------------------------------------------------------------- Scene 9
def scene_vote(t, times):
    dur = t["dur"]
    l2, l3, l4 = times["l2"], times["l3"], times["l4"]
    d2 = max(0.8, times["e2"] - l2)
    tv2 = round(l2 + 0.42 * d2, 3)          # "2" vote chip lands on "बिना तार 2"
    cta = round(l3 - 0.06, 3)               # like/subscribe beat starts
    # like-button taps: double-beat pulse of the heart at the right rail,
    # each followed by an expanding ripple + sparkle (same rhythm as the SFX)
    beats = [round(cta + 1.00 + 0.80 * k, 3) for k in range(8)
             if cta + 1.00 + 0.80 * k < dur - 0.56]
    HX, HY, HB = 978, 1168, 252             # heart centre + resting width
    h_seq = [(cta, 30), (cta + 0.16, 316), (cta + 0.28, 238), (cta + 0.42, 264), (cta + 0.58, HB)]
    for tb in beats:
        h_seq += [(round(tb - 0.02, 3), HB), (round(tb + 0.10, 3), HB + 52),
                  (round(tb + 0.22, 3), HB - 8), (round(tb + 0.34, 3), HB + 16),
                  (round(tb + 0.48, 3), HB)]
    els = [
        bg_photo(A + "bg_vote.png", dur, zoom_to=1.14, focal_from=0.50, focal_to=0.52),
        asset_photo(A + "pulse_ring.png", 260, 547.5, 560, 560, kf={
            "width": [[0.95, 560], [1.65, 980]], "height": [[0.95, 560], [1.65, 980]],
            "x": [[0.95, 260], [1.65, 50]], "y": [[0.95, 537.5], [1.65, 327.5]],
            "opacity": [[0.95, 0.0], [1.03, 0.9], [1.35, 0.5], [1.7, 0.0]]}),
        *hero_elements(0.26, dur, charge_fade_t=0.50),
        # recap kicker + headline (L1)
        fit_asset(A + "kicker_so_induction.png", 540, 160, 640, start=0.12, end=round(l2 + 0.02, 3), kf={
            "opacity": [[0.12, 0.0], [0.26, 1.0], [round(l2 - 0.16, 3), 1.0], [round(l2 + 0.02, 3), 0.0]],
            "y": [[0.12, 172], [0.26, 160]]}),
        ad_text("2 COILS.", y=270, size=108, colour=WHITE, start=0.02, fade=0.10, slide_y=0,
                tracking=1.2, font=EXTRA, end=round(l2 + 0.06, 3),
                kf={"opacity": [[0.02, 0.0], [0.12, 1.0], [round(l2 - 0.14, 3), 1.0], [round(l2 + 0.04, 3), 0.0]],
                    "size": [[0.02, 108], [0.14, 116], [0.30, 108]]}),
        ad_text("1 FIELD.", y=384, size=108, colour=GOLD, start=0.14, fade=0.12, slide_y=0,
                tracking=1.2, font=EXTRA, end=round(l2 + 0.06, 3),
                kf={"opacity": [[0.14, 0.0], [0.26, 1.0], [round(l2 - 0.14, 3), 1.0], [round(l2 + 0.04, 3), 0.0]],
                    "size": [[0.14, 108], [0.26, 116], [0.42, 108]]}),
    ]
    # vote chips in the headline zone (L2): 1 = wired, 2 = wireless
    c1s = round(l2 + 0.02, 3)
    dim = [[round(cta - 0.24, 3), 1.0], [round(cta - 0.04, 3), 0.0]]
    els.append(fit_asset(A + "chip_vote1.png", 292, 322, 390, start=c1s, end=round(cta - 0.02, 3), kf={
        **ckf(292, 322, [(c1s, 300), (c1s + 0.18, 406), (c1s + 0.32, 390)], 124 / 460),
        "opacity": [[c1s, 0.0], [round(c1s + 0.10, 3), 1.0]] + dim}))
    els.append(fit_asset(A + "chip_vote2.png", 788, 322, 390, start=tv2, end=round(cta - 0.02, 3), kf={
        **ckf(788, 322, [(tv2, 300), (tv2 + 0.18, 420), (tv2 + 0.32, 390),
                         (tv2 + 0.62, 404), (tv2 + 0.88, 390)], 124 / 460),
        "opacity": [[tv2, 0.0], [round(tv2 + 0.10, 3), 1.0]] + dim}))
    # CTA headline (L3): LIKED IT? / SUBSCRIBE!  (holds to the loop point)
    els.append(ad_text("LIKED IT?", y=270, size=108, colour=WHITE, start=cta, fade=0.12, slide_y=0,
                       tracking=1.2, font=EXTRA,
                       kf={"opacity": [[cta, 0.0], [round(cta + 0.14, 3), 1.0]],
                           "size": [[cta, 96], [round(cta + 0.14, 3), 115], [round(cta + 0.30, 3), 108]]}))
    els.append(ad_text("SUBSCRIBE!", y=384, size=108, colour=GOLD, start=round(cta + 0.06, 3), fade=0.12,
                       slide_y=0, tracking=1.2, font=EXTRA,
                       kf={"opacity": [[round(cta + 0.06, 3), 0.0], [round(cta + 0.20, 3), 1.0]],
                           "size": [[round(cta + 0.06, 3), 94], [round(cta + 0.20, 3), 116],
                                    [round(cta + 0.36, 3), 108]]}))
    # gold Subscribe button pops, then pulses again on "अगली video जल्दी आ रही है!"
    s_in = round(cta + 0.28, 3)
    sub_seq = [(s_in, 260), (s_in + 0.16, 472), (s_in + 0.30, 430), (s_in + 0.44, 446),
               (s_in + 0.58, 438), (round(l4 - 0.02, 3), 438), (round(l4 + 0.14, 3), 476),
               (round(l4 + 0.30, 3), 430), (round(l4 + 0.44, 3), 446), (round(l4 + 0.58, 3), 438)]
    if l4 + 1.06 < dur - 0.10:
        sub_seq += [(round(l4 + 1.06, 3), 438), (round(l4 + 1.20, 3), 468), (round(l4 + 1.36, 3), 438)]
    els.append(fit_asset(A + "chip_subscribe.png", 540, 1464, 438, start=s_in, kf={
        **ckf(540, 1464, sub_seq, 120 / 520),
        "opacity": [[s_in, 0.0], [round(s_in + 0.10, 3), 1.0]]}))
    # like heart at the right rail (near YouTube's like button) + tap ripples
    r0 = round(cta + 0.06, 3)
    els.append(asset_photo(A + "like_ring.png", round(HX - 125, 1), round(HY - 125, 1), 250, 250,
                           start=r0, end=round(cta + 0.74, 3),
                           kf={**ckf(HX, HY, [(r0, 200), (round(cta + 0.70, 3), 620)], 1.0),
                               "opacity": [[r0, 0.0], [round(cta + 0.16, 3), 0.9],
                                           [round(cta + 0.70, 3), 0.0]]}))
    for tb in beats:
        els.append(asset_photo(A + "like_ring.png", round(HX - 125, 1), round(HY - 125, 1), 250, 250,
                               start=tb, end=round(tb + 0.64, 3),
                               kf={**ckf(HX, HY, [(tb, 250), (round(tb + 0.62, 3), 740)], 1.0),
                                   "opacity": [[tb, 0.0], [round(tb + 0.10, 3), 0.92],
                                               [round(tb + 0.62, 3), 0.0]]}))
        for sx, sy, bw, dly in ((1082, 1058, 74, 0.0), (886, 1078, 52, 0.06)):
            tp = round(tb + dly, 3)
            els.append(fit_asset(A + "like_spark.png", sx, sy, bw, start=tp, end=round(tp + 0.46, 3), kf={
                **ckf(sx, sy, [(tp, 8), (tp + 0.10, bw), (tp + 0.30, bw * 0.55), (tp + 0.44, 10)], 1.0),
                "opacity": [[tp, 0.0], [tp + 0.06, 1.0], [tp + 0.34, 0.85], [tp + 0.44, 0.0]]}))
    els.append(fit_asset(A + "like_heart.png", HX, HY, HB, start=cta, kf={
        **ckf(HX, HY, h_seq, 1.0),
        "opacity": [[cta, 0.0], [round(cta + 0.10, 3), 1.0]]}))
    els += subtitle_elements(times, ["s9_1", "s9_2", "s9_3", "s9_4"], y=SUB_Y_HERO, max_w=900, pill=False)
    return "ad_scene", {
        "background": "#087E8B", "background_bottom": "#0B1F4B",
        "seed": 1409, "elements": els,
    }


BUILDERS = {
    "wireless-hook": scene_hook,
    "wireless-plug": scene_plug,
    "wireless-coil": scene_coil,
    "wireless-field": scene_field,
    "wireless-layers": scene_layers,
    "wireless-myth": scene_myth,
    "wireless-convert": scene_convert,
    "wireless-align": scene_align,
    "wireless-vote": scene_vote,
}

MUSIC_GAIN = 0.80
SFX_GAIN = 0.72
DUCKING = {"duck_gain": 0.50, "attack": 0.05, "release": 0.30, "threshold": 0.02}


def build_cues(abs_times: list[dict]) -> dict:
    """SFX cue map (seconds on the final timeline) derived from scene/line times."""
    cues = {"whoosh": [], "impact": [], "pop": [], "blip": [], "twinkle": [], "riser": []}

    def add(kind, t, g=0.7):
        cues[kind].append([round(max(0.0, min(59.95, float(t))), 3), round(float(g), 2)])

    s1, s2, s3, s4, s5, s6, s7, s8, s9 = abs_times
    # S1 hook: landing hit, charging pulse twinkle, paper-slip sweep, kicker pop
    add("impact", 0.0, 0.62)
    add("pop", 1.0, 0.72); add("twinkle", 1.0, 0.5)
    add("whoosh", s1["start"] + 0.66, 0.42)
    add("pop", s1["start"] + 2.02, 0.5)
    # S2 plug seats in socket, pad pulses
    add("pop", s2["start"] + 0.58, 0.72); add("blip", s2["start"] + 0.66, 0.5)
    add("twinkle", s2["start"] + 0.95, 0.42)
    # S3 glowing coil pops, settles into copper coil, AC wave + kHz strip
    add("pop", s3["start"] + 0.30, 0.62)
    tm = max(1.6, s3["l2"] - 0.55)
    add("whoosh", s3["start"] + tm + 0.16, 0.58)
    add("blip", s3["start"] + max(tm + 0.62, s3["l2"]), 0.45)
    add("pop", s3["start"] + s3["l2"] + 0.30, 0.42)
    # S4 field visualised around the pad
    add("pop", s4["start"] + 0.30, 0.62); add("blip", s4["start"] + 0.45, 0.45)
    add("twinkle", s4["start"] + s4["l2"], 0.34)
    # S5 frosted phone layers slide in, field hits coil, INDUCTION burst
    for k, dt in enumerate((0.20, 0.32, 0.44, 0.56, 0.68)):
        add("pop" if k % 2 == 0 else "blip", s5["start"] + dt, 0.4)
    add("twinkle", s5["start"] + s5["l2"], 0.42)
    add("impact", s5["start"] + s5["l3"], 0.72)
    add("twinkle", s5["start"] + s5["l3"] + 0.03, 0.72)
    # S6 myth cards get crossed out, fact card lands
    d2 = max(0.8, s6["e2"] - s6["l2"])
    add("pop", s6["start"] + 0.04, 0.42)
    for i, off in enumerate((0.08, 0.08 + 0.30 * d2, 0.08 + 0.58 * d2)):
        t0 = s6["l2"] + off
        add("pop", s6["start"] + t0, 0.46)
        add("blip", s6["start"] + t0 + 0.20, 0.5)
    add("impact", s6["start"] + s6["l3"] - 0.02, 0.66)
    add("twinkle", s6["start"] + s6["l3"] + 0.06, 0.62)
    # S7 flow parts pop in, AC -> DC conversion blip
    for dt, g in ((0.16, 0.42), (0.44, 0.42), (0.58, 0.42)):
        add("pop", s7["start"] + dt, g)
    tc = s7["l1"] + 0.50 * max(0.8, s7["e1"] - s7["l1"])
    add("blip", s7["start"] + tc, 0.62)
    add("twinkle", s7["start"] + tc + 0.06, 0.56)
    # S8 pad + phone pop in, tilt sweep, heat shimmer
    add("pop", s8["start"] + 0.24, 0.55); add("pop", s8["start"] + 0.34, 0.55)
    add("whoosh", s8["start"] + s8["l2"] + 0.26, 0.55)
    add("pop", s8["start"] + s8["l3"] + 0.08, 0.5)
    add("twinkle", s8["start"] + s8["l3"] + 0.10, 0.38)
    # S9 hero returns, recap + vote chips, then like/subscribe CTA
    add("impact", s9["start"], 0.62)
    add("pop", s9["start"] + 0.30, 0.52)
    add("pop", s9["start"] + s9["l2"] + 0.02, 0.62)
    d2b = max(0.8, s9["e2"] - s9["l2"])
    add("pop", s9["start"] + s9["l2"] + 0.42 * d2b, 0.68)
    add("blip", s9["start"] + s9["l2"] + 0.42 * d2b + 0.12, 0.45)
    cta_b = s9["start"] + s9["l3"] - 0.06
    add("pop", cta_b, 0.60)
    add("twinkle", cta_b + 0.10, 0.80)
    add("pop", cta_b + 0.28, 0.55)
    add("blip", cta_b + 0.44, 0.45)
    add("pop", s9["start"] + s9["l4"] + 0.06, 0.52)
    add("twinkle", s9["start"] + s9["l4"] + 0.16, 0.62)
    tb = 1.00
    while tb < s9["dur"] - 0.56:
        add("blip", cta_b + tb, 0.40)
        tb += 0.80
    # Transitions ride in just before each cut (peak lands on the cut)
    for cut, g in ((3.0, 0.62), (9.0, 0.5), (16.0, 0.62), (23.0, 0.62),
                   (30.0, 0.62), (37.0, 0.5), (44.0, 0.62), (51.0, 0.62)):
        add("whoosh", cut, g)
    return {k: sorted(v) for k, v in cues.items() if v}


def write_wav(path: Path, samples: np.ndarray) -> None:
    pcm = np.clip(np.round(samples * 32767.0), -32768, 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def build_lang(lang: str) -> None:
    if lang != "hi":
        raise SystemExit("pehle Hindi cut bana rahe hain; sirf 'hi' supported hai")
    placeholder = os.environ.get("AMS_WIRELESS_PLACEHOLDER", "") not in ("", "0", "false")
    if placeholder:
        print("PLACEHOLDER narration: silent local timing stub (no TTS run)", flush=True)
    holder = {"tts": None}

    total_frames = sum(int(round(s["target"] * FPS)) for s in SCENES)
    total_duration = total_frames / FPS
    scenes = []
    scenario_rows = []
    placed_all = []
    abs_times = []
    scene_start = 0.0

    for idx, spec in enumerate(SCENES):
        placed, speed, used = collect_lines(spec, holder, placeholder)
        dur = int(round(spec["target"] * FPS)) / FPS
        times = {"dur": dur}
        for i, line in enumerate(placed, start=1):
            times[f"l{i}"] = line["start"]
            times[f"e{i}"] = line["end"]
        template, extra = BUILDERS[spec["id"]](times, times)
        scene = {"id": spec["id"], "template": template, "duration": dur}
        scene.update(extra)
        if spec.get("transition"):
            scene["transition"] = spec["transition"]
        scenes.append(scene)
        placed_all.append((scene_start, placed))
        abs_times.append({"start": scene_start, **times})
        scenario_rows.append(
            f"SCENE {idx + 1} [0.00s - {spec['target']:.2f}s] {spec['id']} "
            f"({template}) speed={speed:.2f}")
        for line in placed:
            scenario_rows.append(
                f"  [{line['start']:.2f}-{line['end']:.2f}s] "
                f"{VOICE_PRESET['label']}: {line['say']}")
        print(f"[hi] {spec['id']}: voice {placed[0]['start']:.2f}-{placed[-1]['end']:.2f}s "
              f"| used {used:.2f}/{spec['target']:.1f}s | speed {speed:.2f}", flush=True)
        scene_start += dur

    # narration master (single narrator)
    samples = np.zeros(int(round(total_duration * SR)), dtype=np.float32)
    for start, placed in placed_all:
        for line in placed:
            i0 = int(round((start + line["start"]) * SR))
            i1 = min(len(samples), i0 + len(line["pcm"]))
            if i0 < len(samples) and i1 > i0:
                samples[i0:i1] += line["pcm"][:i1 - i0]
    if not placeholder:
        samples = 0.68 * np.tanh(samples * 1.55 / 0.68)
        samples = 0.84 * np.tanh(samples * 1.50 / 0.84)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    narr_path = OUT_DIR / NARR_NAME.format(lang=lang)
    write_wav(narr_path, samples)

    cues = build_cues(abs_times)
    music_path, sfx_path = prepare_wireless_audio(
        OUT_DIR / "audio", total_duration=total_duration, cues=cues)
    want = int(round(total_duration * SR))
    for stem in (music_path, sfx_path):
        with wave.open(str(stem), "rb") as w:
            got = (w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes())
        assert got == (1, 2, SR, want), f"stem length mismatch {stem}: {got}"
        print(f"[hi] stem {stem.name}: {got[3] / SR:.3f}s", flush=True)

    tracks = [
        {"role": "narration", "wav": NARR_NAME.format(lang=lang)},
        {"role": "music", "wav": f"audio/{MUSIC_NAME}", "gain": MUSIC_GAIN},
        {"role": "sfx", "wav": f"audio/{SFX_NAME}", "gain": SFX_GAIN},
    ]
    project = {
        "uss_version": "0.1",
        "project": {
            "name": "Wireless Charging | FLUXPOP (Hindi)",
            "width": 1080, "height": 1920, "fps": FPS,
            "output": f"wireless_{lang}.mp4",
        },
        "brand": {"background": "#0B1F4B", "foreground": WHITE, "accent": GOLD},
        "scenes": scenes,
        "audio": {"ducking": DUCKING, "tracks": tracks},
    }
    validate_project(project, OUT_DIR)
    draft = json.loads(json.dumps(project))
    draft["project"].update(name="Wireless Charging | 540p draft (Hindi)",
                            width=540, height=960,
                            output=f"wireless_{lang}_draft.mp4")
    validate_project(draft, OUT_DIR)
    (OUT_DIR / PROJECT_NAME.format(lang=lang)).write_text(
        json.dumps(project, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT_DIR / DRAFT_NAME.format(lang=lang)).write_text(
        json.dumps(draft, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    header = [
        "Wireless Charging - FLUXPOP (Hindi)",
        f"Single narrator: {VOICE_PRESET['label']}",
        f"Runtime: {total_duration:.2f}s | {total_frames} frames | 1080x1920 @ {FPS}fps",
        "Narration: Hindi (Devanagari) + English technical terms",
        "",
    ]
    (OUT_DIR / SCRIPT_NAME.format(lang=lang)).write_text(
        "\n".join(header + scenario_rows) + "\n", encoding="utf-8")
    print(f"[hi] TOTAL {total_frames} frames | {total_duration:.2f}s -> "
          f"{PROJECT_NAME.format(lang=lang)}", flush=True)


def main(argv) -> int:
    langs = argv or ["hi"]
    for lang in langs:
        build_lang(lang)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
