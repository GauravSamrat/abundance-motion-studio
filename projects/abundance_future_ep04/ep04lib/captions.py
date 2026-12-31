"""Generate all shaped-text sprites: 72 captions + brand / end-card / note / dial labels."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import BUILD, CAPTIONS, PROJECT, load_spec, dump_json  # noqa: E402
from devtext import caption_sprite, text_sprite, TEXT_DIR  # noqa: E402

BRAND = {
    "brand_title1": ("ABUNDANCE INDIA STUDIO", 1920, 140, 44, "#F4EEE3", "sans", "600"),
    "brand_series": ("Abundance Future", 1920, 150, 78, "#F4EEE3", "sans", "700"),
    "brand_present": ("प्रस्तुत करता है", 1920, 100, 40, "#D6A454", "Tiro", "normal"),
    "brand_title3": ("आठ दिन", 1920, 150, 96, "#D6A454", "Tiro", "normal"),
    "end_title": ("अगली कड़ी", 900, 90, 40, "#D6A454", "Tiro", "normal"),
    "end_question": ("वे कौन थे?", 900, 180, 100, "#F4EEE3", "Tiro", "normal"),
    "end_continue": ("जारी रहेगा…", 900, 90, 42, "#C9BFAE", "Tiro", "normal"),
    "ep_label": ("Episode 04", 800, 80, 40, "#D6A454", "sans", "600"),
}


def build_captions() -> dict:
    spec = load_spec()
    CAPTIONS.mkdir(parents=True, exist_ok=True)
    info = {}
    for i, line in enumerate(spec["lines"]):
        lid = line["id"]
        p = caption_sprite(lid, line["text"])
        info[lid] = {"file": p.relative_to(PROJECT).as_posix(), "text": line["text"],
                     "speaker": line["speaker"]}
        if (i + 1) % 12 == 0:
            print(f"[caption] {i+1}/{len(spec['lines'])}", flush=True)
    dump_json(BUILD / "captions.json", info)
    return info


def build_text_sprites() -> dict:
    out = {}
    # brand intro — each line centred on a 1920x1080 transparent canvas
    for name, (text, w, h, size, colour, fam, weight) in BRAND.items():
        if fam == "sans":
            p = text_sprite(name, text, 1920, h, size, colour, align="center", top=10,
                            nowrap=True, family="sans", weight=weight,
                            extra_css="letter-spacing:0.14em;" if name == "brand_title1" else "")
        else:
            p = text_sprite(name, text, 1920, h, size, colour, align="center", top=10,
                            nowrap=True, family="Tiro")
        out[name] = p.relative_to(PROJECT).as_posix()
    # note: three handwritten Devanagari lines (S03_02)
    note = "आज रात मुझे देर होगी।\nसात बजे तक न लौटा,\nतो खाना शुरू कर दीजिए।"
    out["note"] = text_sprite("note_text", note, 900, 560, 46, "#2A1F18", align="left",
                              left=70, top=80, line_height=1.62).relative_to(PROJECT).as_posix()
    # dial labels (S05_04 watch face, S05 mantel clock, S06 lab clock, S07/S09 year dials)
    out["clock_1001"] = text_sprite("clock_1001", "10:01", 420, 120, 58, "#1E1B17",
                                    align="center", top=20, family="sans", weight="700").relative_to(PROJECT).as_posix()
    out["clock_0330"] = text_sprite("clock_0330", "3:30", 420, 120, 58, "#1E1B17",
                                    align="center", top=20, family="sans", weight="700").relative_to(PROJECT).as_posix()
    out["clock_0730"] = text_sprite("clock_0730", "7:30", 420, 120, 58, "#1E1B17",
                                    align="center", top=20, family="sans", weight="700").relative_to(PROJECT).as_posix()
    out["year_802701"] = text_sprite("year_802701", "8 02 701", 880, 130, 84, "#2B2018",
                                     align="center", top=10, family="sans", weight="700",
                                     extra_css="letter-spacing:0.06em;").relative_to(PROJECT).as_posix()
    out["year_802701_hi"] = text_sprite("year_802701_hi", "आठ लाख, दो हज़ार, सात सौ एक", 1000, 100, 40,
                                        "#F4EEE3", align="center", top=10).relative_to(PROJECT).as_posix()
    out["next_ep_hi"] = text_sprite("next_ep_hi", "अगली कड़ी: वे कौन थे?", 960, 120, 54, "#F4EEE3",
                                    align="left", left=0, top=10, nowrap=True).relative_to(PROJECT).as_posix()
    out["next_ep_cont"] = text_sprite("next_ep_cont", "जारी रहेगा…", 960, 80, 40, "#D6A454",
                                      align="left", left=0, top=10, nowrap=True).relative_to(PROJECT).as_posix()
    dump_json(BUILD / "text_sprites.json", out)
    return out


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    if which in ("all", "captions"):
        build_captions()
    if which in ("all", "text"):
        build_text_sprites()
    print("text sprites done ->", TEXT_DIR)
