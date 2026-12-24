"""Shaped text blocks (Bengali + Latin) rendered through Windows GDI+.

Pillow in this environment is built without libraqm/harfbuzz, so Indic scripts
(conjuncts, vowel signs, reordering) cannot be drawn correctly with Pillow's
ImageDraw.text. For strings containing Bengali code points we render the whole
text block once with System.Drawing (GDI+ complex-script shaping) at 3x
oversample and cache it as PNG + metrics; scenes composite the cached block
with the same anchors/animation math as the regular text paths.

Only needed for localized Bengali on-screen text; English/Hinglish scenes use
the original renderer paths unchanged.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "cache" / "shaped_text"
PS1 = ROOT / "scripts" / "gdi_text.ps1"
SS = 3  # oversample factor for cached blocks


def contains_bengali(text) -> bool:
    if not isinstance(text, str):
        return False
    return any("\u0980" <= ch <= "\u09FF" for ch in text)


def _hex(colour) -> str:
    return "#%02X%02X%02X" % tuple(int(c) for c in colour[:3])


@lru_cache(maxsize=128)
def _block(text: str, size: float, colour_hex: str, weight: str, align: str,
           line_height: float):
    key_src = f"{text}|{size}|{colour_hex}|{weight}|{align}|{line_height}|v2"
    key = hashlib.sha1(key_src.encode("utf-8")).hexdigest()[:20]
    png = CACHE / f"{key}.png"
    meta = CACHE / f"{key}.json"
    if not png.is_file() or not meta.is_file():
        CACHE.mkdir(parents=True, exist_ok=True)
        spec = {
            "text": text,
            "pixel_size": round(float(size) * SS, 2),
            "line_height": float(line_height),
            "color": colour_hex,
            "align": align if align in ("left", "right", "center") else "center",
            "weight": weight,
            "out_png": str(png),
            "out_json": str(meta),
        }
        with tempfile.TemporaryDirectory(prefix="ams_gdi_") as td:
            spec_path = Path(td) / "spec.json"
            spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
            res = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                 "-File", str(PS1), "-SpecFile", str(spec_path)],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
            if res.returncode != 0 or not png.is_file():
                raise RuntimeError(f"GDI text render failed: {res.stderr or res.stdout}")
    data = json.loads(meta.read_text(encoding="utf-8-sig"))
    image = Image.open(png).convert("RGBA")
    image.load()
    return {
        "image": image,
        "block_w": float(data["block_w"]),
        "line_h": float(data["line_h"]),
        "pad": float(data["pad"]),
        "lines": int(data["lines"]),
    }


def composite(canvas: Image.Image, text: str, size_px: float, logical_size: float,
              colour, weight: str, align: str, line_height: float,
              anchor_x: float, anchor_top: float, alpha: float,
              extra_y: float = 0.0, extra_x: float = 0.0, leading_px: float | None = None) -> None:
    """Composite a shaped block on ``canvas`` (RGBA).

    size_px       target pixel font size (logical_size * render scale)
    logical_size  logical font size used as cache key
    anchor_top    top of the block in canvas pixels (already incl. ox/oy)
    line_height   block leading multiplier (for height calc); if leading_px is
                  given the caller controls the top directly and it is unused.
    """
    block = _block(text, logical_size, _hex(colour), weight, align, round(line_height, 4))
    f = size_px / (float(logical_size) * SS)
    n = max(1, block["lines"])
    block_h = block["line_h"] * n * f
    block_w = block["block_w"] * f
    if align == "left":
        left = anchor_x
    elif align == "right":
        left = anchor_x - block_w
    else:
        left = anchor_x - block_w / 2.0
    dest_w = max(1, round(block["image"].width * f))
    dest_h = max(1, round(block["image"].height * f))
    sprite = block["image"].resize((dest_w, dest_h), Image.Resampling.LANCZOS)
    if alpha < 0.997:
        lut = [int(round(v * alpha)) for v in range(256)]
        sprite = sprite.copy()
        sprite.putalpha(block["image"].resize((dest_w, dest_h), Image.Resampling.LANCZOS)
                        .getchannel("A").point(lut))
    dest_x = round(left - block["pad"] * f + extra_x)
    dest_y = round(anchor_top - block["pad"] * f + extra_y)
    cw, ch = canvas.size
    sx = max(0, -dest_x)
    sy = max(0, -dest_y)
    dx = max(0, dest_x)
    dy = max(0, dest_y)
    w = min(dest_w - sx, cw - dx)
    h = min(dest_h - sy, ch - dy)
    if w > 0 and h > 0:
        canvas.alpha_composite(sprite, (dx, dy), (sx, sy, sx + w, sy + h))
