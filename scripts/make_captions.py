"""Generate SRT captions from the actual narration placement timings.

Usage:
    python scripts/make_captions.py ep03 hi en bn
    python scripts/make_captions.py ep02 hi
    python scripts/make_captions.py ep02 en bn      (after localized project exists)

Outputs (assets/youtube/):
    ep03_shorts_{hi,en,bn}.srt
    ep02_shorts_{hi,en,bn}.srt
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

OUT = ROOT / "assets" / "youtube"
FPS = 30.0
SR = 48000


def ts(sec: float) -> str:
    ms = max(0, round(sec * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def wrap(text: str, width: int = 38) -> list[str]:
    words = text.split()
    lines, cur = [], ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if len(cand) > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = cand
    if cur:
        lines.append(cur)
    # keep max 2 lines (captions should stay short)
    if len(lines) > 2:
        half = len(lines) // 2
        lines = [" ".join(lines[:half]), " ".join(lines[half:])]
    return lines


def write_srt(path: Path, cues: list[tuple[float, float, str]]) -> None:
    blocks = []
    for i, (start, end, text) in enumerate(cues, start=1):
        body = "\n".join(wrap(text))
        blocks.append(f"{i}\n{ts(start)} --> {ts(end)}\n{body}\n")
    path.write_text("\n".join(blocks), encoding="utf-8")
    print(f"{path.relative_to(ROOT)}  cues={len(cues)}  "
          f"first={cues[0][0]:.2f}s last_end={cues[-1][1]:.2f}s")


def ep03(langs: list[str]) -> None:
    import build_ep03 as b
    from ep03_tts_probe import synth

    tts_holder = {"tts": None}
    for lang in langs:
        cues = []
        scene_start = 0.0
        for scene_id in b.SCENE_ORDER:
            spec = b.SPECS[scene_id]
            narr = b.NARR[scene_id]
            target_frames = round(spec["target"] * FPS)
            lines = []
            for speaker_key, hi, en, bn in narr["lines"]:
                say = {"hi": hi, "en": en, "bn": bn}[lang]
                vk = "F" if speaker_key == "meera" else "M"
                arr = synth(lang, say, vk, tts_holder)
                lines.append({"say": say, "dur": len(arr) / SR})
            content = sum(l["dur"] for l in lines) + narr["gap"] * (len(lines) - 1)
            free = spec["target"] - narr["tail"] - narr["lead"] - content
            offset = max(0.0, free / 2.0)
            if scene_id == "ep03-hook":
                offset = min(offset, b.HOOK_OFFSET)
            cursor = narr["lead"] + offset
            placed = []
            for i, line in enumerate(lines):
                placed.append({**line, "start": cursor, "end": cursor + line["dur"]})
                if i < len(lines) - 1:
                    cursor += line["dur"] + narr["gap"]
            for line in placed:
                cues.append((scene_start + line["start"],
                             min(scene_start + line["end"], scene_start + spec["target"] - 0.02),
                             line["say"]))
            scene_start += target_frames / FPS
        write_srt(OUT / f"ep03_shorts_{lang}.srt", cues)


def ep02(langs: list[str]) -> None:
    import build_ep02_v2 as b
    from build_ep02 import synthesize_line

    tts_holder = {"tts": None}
    for lang in langs:
        if lang == "hi":
            cues = []
            scene_start = 0.0
            for spec in b.SCENES:
                cursor = spec["lead"]
                for i, (speaker_key, say, text) in enumerate(spec["lines"]):
                    pcm = synthesize_line({"say": say, "text": text},
                                          b.SPEAKERS[speaker_key], tts_holder)
                    dur = len(pcm) / SR
                    cues.append((scene_start + cursor, scene_start + cursor + dur, text))
                    cursor += dur + spec["gap"]
                scene_start += round(spec["target"] * FPS) / FPS
            write_srt(OUT / f"ep02_shorts_{lang}.srt", cues)
        else:
            loc = ROOT / "projects" / f"electronics_ep02_{lang}_captions.json"
            if not loc.is_file():
                raise SystemExit(f"missing {loc} (run build_ep02_localized.py first)")
            import json
            data = json.loads(loc.read_text(encoding="utf-8"))
            cues = [(c["start"], c["end"], c["text"]) for c in data["cues"]]
            write_srt(OUT / f"ep02_shorts_{lang}.srt", cues)


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        raise SystemExit("usage: make_captions.py ep02|ep03 lang [lang...]")
    ep, langs = argv[0], argv[1:]
    if ep == "ep03":
        ep03(langs)
    elif ep == "ep02":
        ep02(langs)
    else:
        raise SystemExit("unknown episode")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
