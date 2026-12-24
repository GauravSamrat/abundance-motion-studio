"""Build the Hindi 'Wireless Charging' Short (Aangan Science) inside AMS.

Current milestone: Scene 1 (0-3s hook) as a standalone 3.0s project. The same
file will grow scene by scene until the locked 60s cue map is complete.

Single narrator for the whole Hindi cut: one open voice, no female/male
switching. Pick the voice with AMS_WIRELESS_VOICE (default: kabir_m5):

    kabir_m5 / arjun_m1      Supertonic (M5 / M1)
    kokoro_hm_omega / kokoro_hm_psi   Kokoro Hindi male
    kokoro_hf_alpha / kokoro_hf_beta  Kokoro Hindi female

Audition every preset on the exact 139-word script first:
    python scripts/wireless_voice_audition.py all

Run:
    python scripts/build_wireless.py hi
    AMS_WIRELESS_VOICE=kokoro_hm_omega python scripts/build_wireless.py hi
    AMS_WIRELESS_PLACEHOLDER=1 python scripts/build_wireless.py hi  # no TTS

Outputs (projects/):
    wireless_hi.json, wireless_hi_draft.json,
    wireless_hi_narration.wav, wireless_hi_script.txt
"""
from __future__ import annotations

import json
import math
import os
import sys
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

from validator import validate_project  # noqa: E402

SR = 48000
FPS = 30
OUT_DIR = Path(os.environ.get("AMS_WIRELESS_PROJECT_DIR", str(ROOT / "projects")))
PROJECT_NAME = "wireless_{lang}.json"
DRAFT_NAME = "wireless_{lang}_draft.json"
NARR_NAME = "wireless_{lang}_narration.wav"
SCRIPT_NAME = "wireless_{lang}_script.txt"

A = "assets/images/wireless/"

# Aangan palette
INK = "#1F2A44"
RUST = "#B4472A"
MARIGOLD = "#F29F05"
MINT = "#1E9B6B"
BLUE_DEEP = "#23408E"
WHITE = "#FFFFFF"
CREAM = "#FFF3D6"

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
VOICE_KEY = os.environ.get("AMS_WIRELESS_VOICE", "kabir_m5")
if VOICE_KEY not in VOICE_PRESETS:
    raise SystemExit(f"AMS_WIRELESS_VOICE={VOICE_KEY!r}; choose one of {sorted(VOICE_PRESETS)}")
VOICE_PRESET = VOICE_PRESETS[VOICE_KEY]

# Locked scene map. Only the first entry is active in the current milestone.
SCENES = [
    {
        "id": "wireless-hook",
        "target": 3.0,
        "lead": 0.10,
        "tail": 0.08,
        "gap": 0.0,
        "lines": [
            ("kabir", "अरे! बिना तार के phone charge? पर कैसे?"),
        ],
    },
]

HOOK_OFFSET = 0.16
HI_BASE_SPEED = 1.05
HI_MAX_SPEED = 1.38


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
            end=None, out=0.0):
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
    lead, tail, gap = scene["lead"], scene["tail"], scene["gap"]
    lines = scene["lines"]
    fixed = lead + tail + gap * max(0, len(lines) - 1)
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
        content = sum(len(a) for a in pcm) / SR + gap * (len(pcm) - 1)
        used = fixed + content
        if placeholder or used <= target - 0.03 or speed >= HI_MAX_SPEED - 1e-9:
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
    free = target - tail - lead - content
    offset = max(0.0, free / 2.0)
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
            cursor += dur + gap
    return placed, speed, used


# ------------------------------------------------------------------- Scene 1
def scene_hook(t, times):
    dur = t["dur"]
    els = [
        bg_photo(A + "bg_takht.png", dur, zoom_to=1.14, focal_from=0.50, focal_to=0.52),
        # charge pulse ring behind the phone
        asset_photo(
            A + "pulse_ring.png", 260, 583.5, 560, 560,
            kf={
                "width": [[0.95, 560], [1.65, 980]],
                "height": [[0.95, 560], [1.65, 980]],
                "x": [[0.95, 260], [1.65, 50]],
                "y": [[0.95, 573.5], [1.65, 363.5]],
                "opacity": [[0.95, 0.0], [1.03, 0.9], [1.35, 0.5], [1.7, 0.0]],
            },
        ),
        # pad, phone and the charging-state overlay
        asset_photo(A + "pad.png", 230, 1182, 620, 360),
        asset_photo(A + "phone.png", 375, 536, 330, 635),
        asset_photo(
            A + "phone_charge.png", 375, 536, 330, 635,
            kf={
                "width": [[0.92, 323], [1.02, 338], [1.14, 330]],
                "height": [[0.92, 621.6], [1.02, 650.4], [1.14, 635]],
                "x": [[0.92, 378.5], [1.02, 371.0], [1.14, 375]],
                "y": [[0.92, 543.2], [1.02, 529.8], [1.14, 536]],
                "opacity": [[0.92, 0.0], [1.00, 1.0]],
            },
        ),
        # postcard slides into the gap between phone and pad
        asset_photo(
            A + "postcard.png", -520, 1002.9, 500, 314.3,
            kf={
                "x": [[0.34, -520], [0.80, 300], [0.93, 281], [1.04, 290]],
                "y": [[0.34, 1010], [0.80, 1002.9]],
                "opacity": [[0.34, 0.0], [0.42, 1.0]],
            },
        ),
        # headline (instant, bold, readable muted)
        ad_text("NO WIRE.", y=270, size=108, colour=INK, start=0.0, fade=0.10,
                slide_y=0, tracking=1.2,
                kf={"opacity": [[0.0, 0.82], [0.08, 1.0]],
                    "size": [[0.0, 112], [0.10, 118], [0.26, 108]]}),
        ad_text("CHARGING?", y=384, size=108, colour=RUST, start=0.04, fade=0.12,
                slide_y=0, tracking=1.2,
                kf={"opacity": [[0.04, 0.0], [0.14, 1.0]],
                    "size": [[0.04, 112], [0.15, 118], [0.30, 108]]}),
        # Devanagari kicker 1
        asset_photo(
            A + "kicker_chitthi.png", 370, 121.9, 340, 88.1,
            start=0.38, end=1.98,
            kf={"opacity": [[0.38, 0.0], [0.58, 1.0], [1.78, 1.0], [1.98, 0.0]],
                "y": [[0.38, 134], [0.58, 121.9]]},
        ),
        # Devanagari kicker 2
        asset_photo(
            A + "kicker_kaise.png", 390, 120.6, 300, 96.8,
            start=2.10,
            kf={"opacity": [[2.10, 0.0], [2.30, 1.0]],
                "y": [[2.10, 132], [2.30, 120.6]]},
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
        # single narrator subtitle
        asset_photo(
            A + "sub_s1.png", 90, 1566.4, 900, 71.25,
            start=0.06,
            kf={"opacity": [[0.06, 0.0], [0.28, 1.0]],
                "y": [[0.06, 1573], [0.28, 1566.4]]},
        ),
    ]
    return "ad_scene", {
        "background": CREAM, "background_bottom": "#F7E0BA",
        "seed": 1401, "elements": els,
    }


BUILDERS = {"wireless-hook": scene_hook}

# Preview audio: only tracked SFX files; full 60s music bed comes with all scenes.
SFX_TRACKS = [
    {"role": "sfx", "wav": "audio/impact.wav", "gain": 0.48, "start": 0.0},
    {"role": "sfx", "wav": "audio/whoosh.wav", "gain": 0.55, "start": 0.33},
    {"role": "sfx", "wav": "audio/whoosh.wav", "gain": 0.24, "start": 2.04},
    {"role": "sfx", "wav": "audio/digital_pulse.wav", "gain": 0.34, "start": 0.97},
]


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
        scenes.append(scene)
        placed_all.append((scene_start, placed))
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

    tracks = [{"role": "narration", "wav": NARR_NAME.format(lang=lang)}] + SFX_TRACKS
    project = {
        "uss_version": "0.1",
        "project": {
            "name": "Wireless Charging | Aangan Science (Hindi)",
            "width": 1080, "height": 1920, "fps": FPS,
            "output": f"wireless_{lang}.mp4",
        },
        "brand": {"background": CREAM, "foreground": INK, "accent": MARIGOLD},
        "scenes": scenes,
        "audio": {"ducking": False, "tracks": tracks},
    }
    validate_project(project, OUT_DIR)
    draft = json.loads(json.dumps(project))
    draft["project"].update(name="Wireless Charging | Scene 1 draft (Hindi)",
                            width=540, height=960,
                            output=f"wireless_{lang}_draft.mp4")
    validate_project(draft, OUT_DIR)
    (OUT_DIR / PROJECT_NAME.format(lang=lang)).write_text(
        json.dumps(project, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT_DIR / DRAFT_NAME.format(lang=lang)).write_text(
        json.dumps(draft, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    header = [
        "Wireless Charging - Aangan Science (Hindi)",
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
