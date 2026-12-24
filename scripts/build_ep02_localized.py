"""Build localized Ep02 v2 versions: English (full) and Bengali (+ English
technical terms) narration + on-screen text swap.

The visual layout/animation of v2 is reused as-is (same scenes, timings,
transitions, plates); only text-element strings are swapped and the narration
track is re-voiced with edge-tts:
    en -> en-IN-NeerjaExpressiveNeural / en-IN-PrabhatNeural  (+6%)
    bn -> bn-IN-TanishaaNeural / bn-IN-BashkarNeural          (+6%)

Outputs (existing v2 hi files untouched):
    projects/electronics_ep02_{en,bn}.json
    projects/electronics_ep02_{en,bn}_draft.json
    projects/electronics_ep02_{en,bn}_narration.wav
    projects/electronics_ep02_{en,bn}_script.txt
    projects/electronics_ep02_{en,bn}_captions.json

Run:  python scripts/build_ep02_localized.py [en bn]
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

import edge_tts  # noqa: E402
import build_ep02_v2 as b  # noqa: E402
from build_ep02 import SPEAKERS, SR, trim_silence  # noqa: E402
from validator import validate_project  # noqa: E402
from voice_audio import decode_voice  # noqa: E402

OUT_DIR = Path(os.environ.get("AMS_EP02_LOC_OUT_DIR", str(ROOT / "projects")))
CACHE = ROOT / "cache" / "ep02_tts"
CACHE.mkdir(parents=True, exist_ok=True)

EDGE = {
    "en": {"F": ("en-IN-NeerjaExpressiveNeural", "+12%"),
           "M": ("en-IN-PrabhatNeural", "+12%")},
    "bn": {"F": ("bn-IN-TanishaaNeural", "+14%"),
           "M": ("bn-IN-BashkarNeural", "+14%")},
}
PROC = {"eq": True, "compression": True, "normalize": True, "limit": True}

# ---------------------------------------------------------------- narration
# (speaker, en, bn) per scene id in b.SCENES order; hi stays in build_ep02_v2.
SAY = {
    "ep02-hook": [
        ("meera", "Can an electron be slower than a snail?!",
         "ইলেকট্রন শামুকের চেয়েও ধীর?!"),
        ("arjun", "Then why does a bulb light instantly?",
         "তাহলে বাল্ব সঙ্গে সঙ্গে জ্বলে কীভাবে?"),
    ],
    "ep02-current": [
        ("meera", "Copper electrons drift just millimetres per second.",
         "কপার তারে ইলেকট্রন সেকেন্ডে মিলিমিটার ধরে সরে।"),
        ("arjun", "But the signal races at light speed — instant ON!",
         "কিন্তু সিগন্যাল আলোর গতিতে — বাল্ব সঙ্গে সঙ্গে ON!"),
    ],
    "ep02-direction": [
        ("meera", "Electrons go from minus to plus.",
         "ইলেকট্রন মাইনাস থেকে প্লাসে যায়।"),
        ("arjun", "Conventional current: plus to minus!",
         "কনভেনশনাল কারেন্ট প্লাস থেকে মাইনাস!"),
    ],
    "ep02-voltage": [
        ("arjun", "Voltage is battery's push — potential difference.",
         "ভোল্টেজ ব্যাটারির ধাক্কা — পটেনশিয়াল ডিফারেন্স।"),
        ("meera", "1.5V, 9V, 12V batteries!",
         "দেড় ভোল্ট সেল, নয় ভোল্ট ব্যাটারি, বারো ভোল্ট কার!"),
    ],
    "ep02-circuit": [
        ("meera", "Current needs a closed loop.",
         "কারেন্টের জন্য ক্লোজড লুপ চাই।"),
        ("arjun", "Switch open — circuit broken, current zero!",
         "সুইচ ওপেন — কারেন্ট শূন্য!"),
    ],
    "ep02-resistance": [
        ("arjun", "The road narrows — traffic slows.",
         "রাস্তা সরু — ট্রাফিক ধীর!"),
        ("meera", "Resistance opposes current. Unit: OHM.",
         "রেসিস্ট্যান্স কারেন্টকে বাধা দেয়। একক: OHM।"),
    ],
    "ep02-ohms-law": [
        ("meera", "Ohm's Law: V equals I times R.",
         "ওহমের সূত্র: V ইকুয়ালস I গুণ R।"),
        ("arjun", "V voltage, I current, R resistance — all linked!",
         "V ভোল্টেজ, I কারেন্ট, R রেসিস্ট্যান্স — তিনটে linked!"),
    ],
    "ep02-bulb-chip": [
        ("arjun", "The filament heats up from resistance, then glows.",
         "বাল্বের ফিলামেন্ট রেসিস্ট্যান্সে গরম হয়ে আলো দেয়।"),
        ("meera", "Inside a chip, transistors control current!",
         "চিপের ভিতরে ট্রানজিস্টর কারেন্ট নিয়ন্ত্রণ করে!"),
    ],
    "ep02-next": [
        ("meera", "Current, voltage, resistance!",
         "কারেন্ট, ভোল্টেজ, রেসিস্ট্যান্স!"),
        ("arjun", "Next: semiconductor, diode, transistor!",
         "পরের বার: সেমিকন্ডাক্টর, ডায়োড, ট্রানজিস্টর!"),
        ("meera", "Current or voltage? Comment!",
         "কারেন্ট না ভোল্টেজ? কমেন্ট!"),
    ],
}

# ------------------------------------------------------------- on-screen text
# Shared English technical labels stay identical; only editorial lines change.
TEXT = {
    "en": {
        "SNAIL SE BHI": "SLOWER THAN",
        "SLOW?!": "SNAIL?!",
        "ULTA\nDIRECTION?": "OPPOSITE\nDIRECTION?",
        "BATTERY KA PUSH": "BATTERY'S PUSH",
        "SWITCH SE DEKHO": "LOOK AT THE SWITCH",
        "RUKAVAT": "OPPOSITION",
        "CURRENT ya VOLTAGE?": "CURRENT OR VOLTAGE?",
        "COMMENT KARO →": "COMMENT →",
    },
    "bn": {
        "SNAIL SE BHI": "শামুকের থেকেও",
        "SLOW?!": "ধীর?!",
        "ELECTRONS SLOW,": "ইলেকট্রন ধীর,",
        "SIGNAL FAST": "সিগন্যাল দ্রুত",
        "TWIST": "মোড়",
        "ULTA\nDIRECTION?": "উল্টো\nদিক?",
        "ELECTRONS": "ইলেকট্রন",
        "BATTERY KA PUSH": "ব্যাটারির PUSH",
        "SWITCH SE DEKHO": "SWITCH দেখো",
        "RUKAVAT": "বাধা",
        "OPPOSES CURRENT": "CURRENT-কে বাধা দেয়",
        "RESISTANCE OPPOSES": "RESISTANCE বাধা দেয়",
        "CURRENT ya VOLTAGE?": "CURRENT নাকি VOLTAGE?",
        "COMMENT KARO →": "COMMENT করো →",
    },
}


async def _edge_once(text: str, voice: str, rate: str, raw: Path) -> None:
    await edge_tts.Communicate(text, voice, rate=rate).save(str(raw))


def synth_edge(lang: str, text: str, voice_key: str) -> np.ndarray:
    voice, rate = EDGE[lang][voice_key]
    key = hashlib.sha1(f"edge|{voice}|{rate}|{text}".encode("utf-8")).hexdigest()[:16]
    raw = CACHE / f"{key}_{lang}_{voice_key}.mp3"
    if not raw.is_file() or raw.stat().st_size < 1000:
        async def _run():
            last = None
            for _ in range(3):
                try:
                    await _edge_once(text, voice, rate, raw)
                    return
                except Exception as exc:  # network retry
                    last = exc
                    await asyncio.sleep(1.5)
            raise last
        asyncio.run(_run())
        print(f"  TTS new {lang} {voice} | {text[:42]}", flush=True)
    pcm = decode_voice(raw, PROC)
    arr = np.asarray(pcm, dtype=np.float32) / 32768.0
    return trim_silence(arr)


def localize_extra(extra: dict, mapping: dict) -> None:
    for el in extra.get("elements", []):
        kind = el.get("kind")
        if kind == "text":
            t = el.get("text")
            if t in mapping:
                el["text"] = mapping[t]
        elif kind == "chips":
            for item in el.get("items", []):
                t = item.get("text")
                if t in mapping:
                    item["text"] = mapping[t]


def build_lang(lang: str, tts_holder: dict) -> None:
    mapping = TEXT[lang]
    scenes = []
    placed_all = []
    txt_rows = [f"Electronics Ep 02 v2 LOCALIZED [{lang}] - Bijli ka Safar (59s, light editorial)",
                "Narration script + localized on-screen text", ""]
    total_frames = 0
    prev_out_frames = 0
    scene_starts = []
    for spec in b.SCENES:
        incoming_frames = prev_out_frames
        say_rows = SAY[spec["id"]]
        src_lines = spec["lines"]
        assert len(say_rows) == len(src_lines), spec["id"]
        lines = []
        for (sp_src, _hi, hi_text), (sp, say_en, say_bn) in zip(src_lines, say_rows):
            assert sp_src == sp, (spec["id"], sp_src, sp)
            say = say_en if lang == "en" else say_bn
            vk = "F" if sp == "meera" else "M"
            arr = synth_edge(lang, say, vk)
            lines.append({"speaker": sp, "say": say, "text": say,
                          "pcm": (arr * 32768.0).astype(np.float32),
                          "dur": len(arr) / SR})
        cursor = spec["lead"]
        placed = []
        for index, line in enumerate(lines):
            placed.append({"speaker": line["speaker"], "say": line["say"],
                           "text": line["text"], "pcm": line["pcm"],
                           "start": round(cursor, 3),
                           "end": round(cursor + line["dur"], 3)})
            if index < len(lines) - 1:
                cursor += line["dur"] + spec["gap"]
        used = placed[-1]["end"] + spec["tail"]
        if used > spec["target"] + 1e-6:
            raise SystemExit(f"[{lang}] {spec['id']}: narration {used:.2f}s "
                             f"exceeds locked target {spec['target']:.2f}s")
        target_frames = round(spec["target"] * b.FPS)
        transition = b.TRANSITIONS.get(spec["id"])
        out_frames = round(transition["duration"] * b.FPS) if transition else 0
        duration = (target_frames + out_frames) / b.FPS
        in_dt = incoming_frames / b.FPS
        content_dur = (target_frames - incoming_frames) / b.FPS
        scene_start = total_frames / b.FPS
        times = {"dur": round(max(content_dur, 0.1), 4)}
        for i, line in enumerate(placed, start=1):
            times[f"l{i}"] = line["start"]
            times[f"e{i}"] = line["end"]
        template, extra = b.BUILDERS[spec["id"]](times)
        localize_extra(extra, mapping)
        if in_dt:
            b.shift_times(extra, in_dt)
        scene = {"id": spec["id"], "template": template,
                 "duration": round(duration, 4)}
        if transition:
            scene["transition"] = transition
        scene.update(extra)
        scenes.append(scene)
        placed_all.append((scene_start, placed))
        scene_starts.append(scene_start)
        txt_rows.append(f"SCENE {len(scenes)} [{scene_start:.2f}s - "
                        f"{scene_start + target_frames / b.FPS:.2f}s] {spec['id']} "
                        f"({template}, cue {target_frames / b.FPS:.2f}s + "
                        f"transition {out_frames / b.FPS:.2f}s)")
        for line in placed:
            sp = SPEAKERS[line["speaker"]]
            txt_rows.append(f"  [{scene_start + line['start']:.2f}s] "
                            f"{sp['say_name']} ({sp['voice']}): {line['say']}")
        txt_rows.append("")
        print(f"[{lang}] scene {len(scenes)} {spec['id']}: cue {spec['target']:.2f}s "
              f"+ out {out_frames / b.FPS:.2f}s (narration "
              f"{placed[0]['start']:.2f}-{placed[-1]['end']:.2f}, "
              f"slack {spec['target'] - used:+.2f}s)", flush=True)
        total_frames += target_frames
        prev_out_frames = out_frames

    total_duration = total_frames / b.FPS
    total_samples = int(round(total_duration * SR))
    narration = np.zeros(total_samples, dtype=np.float32)
    for scene_start, placed in placed_all:
        for line in placed:
            idx = int(round((scene_start + line["start"]) * SR))
            pcm = line["pcm"] / 32768.0
            end = min(total_samples, idx + len(pcm))
            if idx < total_samples:
                narration[idx:end] += pcm[:end - idx]

    # Master chain tuned per language (see LANG_MASTER below) against EBU R128.
    gain, ceil, post = LANG_MASTER[lang]
    peak_in = float(np.max(np.abs(narration))) if total_samples else 0.0
    narration = ceil * np.tanh(narration * gain / ceil)
    if post is not None:
        pc, pg = post
        narration = pc * np.tanh(narration * pg / pc)
    peak = float(np.max(np.abs(narration))) if total_samples else 0.0
    narr_name = f"electronics_ep02_{lang}_narration.wav"
    sf.write(str(OUT_DIR / narr_name), narration, SR, subtype="PCM_16")

    audio = {
        "ducking": {"duck_gain": 0.30, "attack": 0.05, "release": 0.35},
        "tracks": [
            {"role": "music", "wav": "audio/ep02_music_bed.wav",
             "gain": LANG_GAIN[lang][0]},
            {"role": "narration", "wav": narr_name},
            {"role": "sfx", "wav": "audio/ep02_sfx_stem.wav",
             "gain": LANG_GAIN[lang][1]},
        ],
    }
    project = {
        "uss_version": "0.1",
        "project": {"name": f"Electronics Ep 02 | Bijli ka Safar [{lang}]",
                    "width": 1080, "height": 1920, "fps": b.FPS,
                    "output": f"electronics_ep02_{lang}.mp4"},
        "brand": {"background": "#FFF6E3", "foreground": b.INK,
                  "accent": b.GOLD},
        "scenes": scenes,
        "audio": audio,
    }
    validate_project(project, OUT_DIR)
    draft = json.loads(json.dumps(project))
    draft["project"].update(name=f"Electronics Ep 02 Localized [{lang}] Draft",
                            width=540, height=960,
                            output=f"electronics_ep02_{lang}_draft.mp4")
    validate_project(draft, OUT_DIR)
    (OUT_DIR / f"electronics_ep02_{lang}.json").write_text(
        json.dumps(project, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT_DIR / f"electronics_ep02_{lang}_draft.json").write_text(
        json.dumps(draft, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT_DIR / f"electronics_ep02_{lang}_script.txt").write_text(
        "\n".join(txt_rows).strip() + "\n", encoding="utf-8")
    cues = []
    for (scene_start, placed), spec in zip(placed_all, b.SCENES):
        for line in placed:
            cues.append({"start": round(scene_start + line["start"], 3),
                         "end": round(min(scene_start + line["end"],
                                          scene_start + spec["target"] - 0.02), 3),
                         "text": line["text"]})
    (OUT_DIR / f"electronics_ep02_{lang}_captions.json").write_text(
        json.dumps({"language": lang, "cues": cues}, indent=2,
                   ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[{lang}] TOTAL {total_frames} frames | {total_duration:.2f}s | "
          f"narration peak {peak_in:.3f} -> {peak:.3f}", flush=True)
    print(f"[{lang}] wrote projects/electronics_ep02_{lang}.json "
          f"(+ draft/narration/script/captions)", flush=True)


# Per-language master (gain, ceil, post=(ceil2,gain2)|None) + music/sfx gains.
# Initial values follow the hi v2 master; tuned offline with ep02 tune probe.
LANG_MASTER = {
    "en": (1.46, 0.68, None),
    "bn": (1.58, 0.68, None),
}
LANG_GAIN = {
    "en": (0.76, 0.32),
    "bn": (0.76, 0.32),
}


def main(argv: list[str]) -> int:
    langs = argv or ["en", "bn"]
    tts_holder = {"tts": None}
    for lang in langs:
        build_lang(lang, tts_holder)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
