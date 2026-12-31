"""Devanagari text sprites with Pillow + RAQM (same line + word-highlight idea as Episodes 01/02)."""
from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

from common import FONT, TEXT, W, rel, save_json

IVORY, GOLD = (244, 238, 223, 255), (255, 211, 107, 255)
SIZE, STEP, MAXW = 54, 84, 900


def sprite(width, height, draw_fn):
    im = Image.new("RGBA", (width, height))
    draw_fn(ImageDraw.Draw(im))
    shadow = Image.new("RGBA", im.size, (8, 6, 5, 0))
    shadow.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(8)).point(lambda v: min(255, v * 3)))
    return Image.alpha_composite(shadow, im)


def build(shots):
    if not features.check("raqm"):
        raise SystemExit("Pillow has no RAQM: Hindi matras would break. Use the pinned Pillow wheel.")
    TEXT.mkdir(parents=True, exist_ok=True)
    font, small = ImageFont.truetype(str(FONT), SIZE), ImageFont.truetype(str(FONT), 40)
    specs = {}
    for shot in shots:
        sid, text = shot["id"], shot["screen_text"]
        if not text or shot["plate"].startswith("new:ui_"):  # title cards already carry their text
            continue
        lines = []
        for para in text.split("\n"):
            current = ""
            for word in para.split():
                trial = f"{current} {word}".strip()
                if current and font.getlength(trial) > MAXW:
                    lines.append(current)
                    current = word
                else:
                    current = trial
            lines.append(current)
        spec = {"lines": [], "words": [], "speaker": None}
        if shot["speaker"] and shot["voice"] != "F5":
            path = TEXT / f"{sid}_who.png"
            sprite(W, 66, lambda d: d.text((W / 2, 46), shot["speaker"], font=small, fill=GOLD, anchor="ms")).save(path)
            spec["speaker"] = {"path": rel(path), "y": 1350, "h": 66}
        for i, line in enumerate(lines):
            page, row = i // 2, i % 2
            y, left = 1420 + row * STEP, (W - font.getlength(line)) / 2
            path = TEXT / f"{sid}_line{i:02d}.png"
            sprite(W, STEP, lambda d: d.text((left, 58), line, font=font, fill=IVORY, anchor="ls")).save(path)
            spec["lines"].append({"path": rel(path), "y": y, "h": STEP, "page": page})
            prefix = ""
            for j, word in enumerate(line.split()):
                # position = width of everything before the word, shaped as one string
                x = left + (font.getlength(prefix + " ") if prefix else 0)
                width = int(font.getlength(word)) + 24
                path = TEXT / f"{sid}_hi{i:02d}_{j:02d}.png"
                sprite(width, STEP, lambda d: d.text((12, 58), word, font=font, fill=GOLD, anchor="ls")).save(path)
                spec["words"].append({"path": rel(path), "x": round(x - 12), "y": y, "w": width, "h": STEP,
                                      "page": page, "word": word})
                prefix = f"{prefix} {word}".strip()
        specs[sid] = spec
    save_json(TEXT.parent / "text_specs.json", specs)
    return specs
