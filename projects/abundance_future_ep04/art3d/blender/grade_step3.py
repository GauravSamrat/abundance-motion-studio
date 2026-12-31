"""Ep01-style grade for Step 3 3D shot plates (keeps original 2D plates untouched).

Reads raw RGB renders (S03_01.png ...) from --raw-dir and writes graded plates to a
SEPARATE folder (default art/plates_3d). Refuses to write into art/plates.

Usage (venv python):
  python art3d/blender/grade_step3.py --raw-dir art3d/tests/step3_batch1/raw \
      --out-dir art/plates_3d --report art3d/tests/step3_batch1/grade_report.json
"""
from __future__ import annotations

import argparse
import json
import sys
import zlib
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
EP04 = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from grade_step2 import GRADE, f32, grade, u8  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", default=str(EP04 / "art3d" / "tests" / "step3_batch1" / "raw"))
    ap.add_argument("--out-dir", default=str(EP04 / "art" / "plates_3d"))
    ap.add_argument("--report", default=str(EP04 / "art3d" / "tests" / "step3_batch1" / "grade_report.json"))
    args = ap.parse_args()

    raw_dir = Path(args.raw_dir).resolve()
    out_dir = Path(args.out_dir).resolve()
    originals = (EP04 / "art" / "plates").resolve()
    if out_dir == originals or originals in out_dir.parents:
        raise SystemExit("refusing to write graded 3D plates into the original art/plates folder")
    out_dir.mkdir(parents=True, exist_ok=True)
    report_path = Path(args.report).resolve()
    report_path.parent.mkdir(parents=True, exist_ok=True)

    done = {}
    for src in sorted(raw_dir.glob("S[0-9][0-9]_[0-9][0-9].png")):
        shot = src.stem
        im = Image.open(src).convert("RGB")
        W, H = im.size
        seed = zlib.crc32(shot.encode("ascii")) & 0xFFFFFFFF
        rng = np.random.default_rng(seed)
        out = grade(f32(im), W, H, rng, **GRADE)
        dst = out_dir / src.name
        u8(out).save(dst, optimize=True)
        done[shot] = {
            "raw": str(src).replace("\\", "/"),
            "plate": str(dst).replace("\\", "/"),
            "size": [W, H],
            "seed": seed,
            "raw_bytes": src.stat().st_size,
            "plate_bytes": dst.stat().st_size,
        }
        print(f"graded {shot} {W}x{H} -> {dst}")
    if not done:
        raise SystemExit(f"no S??_??.png raws found in {raw_dir}")
    report = {
        "schema": 1,
        "step": "Ep04 Step 3 - Ep01-style grade of raw 3D shot plates",
        "grade": GRADE,
        "grade_source": "grade_step2.py / Ep01 post_plates.py grade() at 16:9 (warm highlights, cool shadows, bloom, vignette, grain; no text, no fx)",
        "raw_dir": str(raw_dir),
        "out_dir": str(out_dir),
        "files": done,
    }
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("WROTE", report_path)


if __name__ == "__main__":
    main()
