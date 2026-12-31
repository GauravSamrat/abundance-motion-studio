"""Step 2 contact sheet: six canonical portraits + Ep01/Ep02 reference strip + three 16:9 test renders.

Review aid only. Reference plates are read from projects/magic_of_words_ep01_dialogue/art/gen/
(read-only; Ep02's config/asset_manifest.json reuses these same plates for the established cast).
"""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
EP04 = HERE.parents[1]
REPO = EP04.parents[1]
STEP2 = EP04 / "art3d" / "tests" / "step2"
CHARS = EP04 / "art3d" / "characters"
EP01_GEN = REPO / "projects" / "magic_of_words_ep01_dialogue" / "art" / "gen"
REFS_DIR = STEP2 / "refs"

CAST = [
    ("time_traveller", "Time Traveller", "TT"),
    ("shorter_adult_male", "Filby", "Filby"),
    ("thin_adult_male", "Psychologist", "Psychologist"),
    ("master_human", "Narrator", "Narrator"),
    ("heart_face_inventor", "Editor", "Editor"),
    ("heavy_adult_male", "Medical Man", "Medical Man"),
]
SHOTS = [
    ("T1_wide_all_six.png", "T1 - Wide: all six seated in the drawing room (ref Ep04 S05_06 / S10_01)"),
    ("T2_tt_medium_closeup.png", "T2 - Medium close-up: Time Traveller - natural shoulders, glass + open hand, coat/waistcoat detail"),
    ("T3_twoshot_filby_psychologist.png", "T3 - Medium two-shot: Filby (flat cap restored) & Psychologist (spectacles, tweed suit)"),
]
# (output name, source plate, crop box in source px, caption line 1, caption line 2)
REFS = [
    ("ref1_ep01_n07_afterdinner.png", "n07_afterdinner.png", (0, 790, 1080, 1398),
     "REF 1 - Ep01 n07_afterdinner: full cast, natural shoulder line",
     "Ep02 asset_manifest reuses it (also n06_chairs / n01_talk)"),
    ("ref2_ep01_d07_filby.png", "d07_filby.png", (0, 560, 1080, 1168),
     "REF 2 - Ep01 d07_filby: flat cap, scarf, overcoat, moustache",
     "Ep02 asset_manifest.json reuses this exact plate for Filby"),
    ("ref3_ep01_d08_doctor.png", "d08_doctor.png", (0, 540, 1080, 1148),
     "REF 3 - Ep01 d08_doctor: spectacles, tweed suit, bow tie",
     "Ep02 asset_manifest reuses it for Psychologist / Editor"),
]


def font(size):
    for name in ("arialbd.ttf", "arial.ttf", "segoeuib.ttf"):
        try:
            return ImageFont.truetype("C:/Windows/Fonts/" + name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def main():
    W = 1800
    pad = 24
    title_h = 64
    strip_cell_w = (W - pad * 5) // 6
    strip_h = strip_cell_w
    cap = 34
    shot_w = W - pad * 2
    shot_h = int(shot_w * 9 / 16)
    shot_cap = 36
    ref_cell_w = (W - pad * 4) // 3
    ref_h = int(ref_cell_w * 9 / 16)
    ref_cap = 58
    ref_title_h = 40

    H = (title_h + strip_h + cap + pad
         + ref_title_h + ref_h + ref_cap + pad
         + len(SHOTS) * (shot_h + shot_cap + pad) + pad)
    sheet = Image.new("RGB", (W, H), "#141018")
    d = ImageDraw.Draw(sheet)
    f_title = font(31)
    f_name = font(20)
    f_sub = font(16)
    f_cap = font(22)
    f_sec = font(22)
    f_ref_cap = font(16)

    d.text((pad, 16), "EPISODE 04 - STEP 2 TEST RENDERS v2  |  Ep01/Ep02-style modular 3D cast (shoulders + flat cap fixed)",
           fill="#F1E4C8", font=f_title)

    y = title_h
    for i, (preset, role, short) in enumerate(CAST):
        p = CHARS / preset / "portrait.png"
        im = Image.open(p).convert("RGB")
        im.thumbnail((strip_cell_w, strip_h), Image.LANCZOS)
        x = pad + i * (strip_cell_w + pad)
        sheet.paste(im, (x + (strip_cell_w - im.width) // 2, y + (strip_h - im.height) // 2))
        d.rectangle([x, y, x + strip_cell_w - 1, y + strip_h - 1], outline="#5a4636", width=2)
        d.text((x + 4, y + strip_h + 4), role, fill="#F1E4C8", font=f_name)
        d.text((x + 4, y + strip_h + 6 + 22), "preset: " + preset, fill="#A99880", font=f_sub)
    y += strip_h + cap + pad

    # ---- Ep01/Ep02 reference strip (read-only crops from Ep01 plates that Ep02 reuses)
    REFS_DIR.mkdir(parents=True, exist_ok=True)
    d.text((pad, y), "ESTABLISHED Ep01 / Ep02 LOOK - SOURCE OF TRUTH (projects/magic_of_words_ep01_dialogue/art/gen, reused by Ep02)",
           fill="#F1E4C8", font=f_sec)
    y += ref_title_h
    ref_meta = []
    for i, (out_name, src_name, box, c1, c2) in enumerate(REFS):
        src = EP01_GEN / src_name
        crop = Image.open(src).convert("RGB").crop(box)
        crop = crop.resize((ref_cell_w, ref_h), Image.LANCZOS)
        out_ref = REFS_DIR / out_name
        crop.save(out_ref, optimize=True)
        x = pad + i * (ref_cell_w + pad)
        sheet.paste(crop, (x, y))
        d.rectangle([x, y, x + ref_cell_w - 1, y + ref_h - 1], outline="#5a4636", width=2)
        d.text((x + 2, y + ref_h + 4), c1, fill="#F1E4C8", font=f_ref_cap)
        d.text((x + 2, y + ref_h + 4 + 21), c2, fill="#A99880", font=f_ref_cap)
        ref_meta.append({"file": f"refs/{out_name}", "source": str(src.relative_to(REPO)).replace("\\", "/"),
                         "crop_px": list(box)})
    y += ref_h + ref_cap + pad

    for fname, label in SHOTS:
        p = STEP2 / fname
        im = Image.open(p).convert("RGB").resize((shot_w, shot_h), Image.LANCZOS)
        sheet.paste(im, (pad, y))
        d.rectangle([pad, y, pad + shot_w - 1, y + shot_h - 1], outline="#5a4636", width=2)
        d.text((pad, y + shot_h + 4), label, fill="#F1E4C8", font=f_cap)
        y += shot_h + shot_cap + pad

    out = STEP2 / "EP04_STEP2_contact_sheet.png"
    sheet.save(out, optimize=True)
    meta = {"contact_sheet": out.name, "size": [W, H], "cast": CAST,
            "shots": [{"file": f, "label": l} for f, l in SHOTS],
            "references_ep01_ep02": ref_meta,
            "note": "Ep02 config/asset_manifest.json maps the established cast to these Ep01 art/gen plates directly."}
    (STEP2 / "contact_sheet.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print("WROTE", out, W, H, round(out.stat().st_size / 1024), "KB")


if __name__ == "__main__":
    main()
