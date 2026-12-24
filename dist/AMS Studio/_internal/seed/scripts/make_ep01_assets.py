"""Generate stylised transparent PNG assets for Episode 1 (phone + chip).

Run with a Python environment that has Pillow:
    python scripts/make_ep01_assets.py
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "images"
S = 2  # supersampling factor


def sc(value: float) -> int:
    return round(value * S)


def gradient(size: tuple[int, int], top: tuple[int, ...], bottom: tuple[int, ...]) -> Image.Image:
    width, height = size
    image = Image.new("RGBA", size)
    draw = ImageDraw.Draw(image)
    for y in range(height):
        f = y / max(1, height - 1)
        color = tuple(round(top[i] + (bottom[i] - top[i]) * f) for i in range(4))
        draw.line([(0, y), (width, y)], fill=color)
    return image


def paste_masked(canvas: Image.Image, shape_mask: Image.Image, art: Image.Image) -> None:
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    layer.paste(art, (0, 0))
    layer.putalpha(shape_mask)
    canvas.alpha_composite(layer)


def make_phone() -> None:
    width, height = sc(600), sc(1260)
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    body = (sc(96), sc(40), sc(504), sc(1216))
    radius = sc(64)

    # outer halo
    halo = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    hd = ImageDraw.Draw(halo)
    hd.rounded_rectangle((body[0] - sc(26), body[1] - sc(26),
                          body[2] + sc(26), body[3] + sc(26)),
                         radius=radius + sc(26), fill=(85, 185, 245, 62))
    halo = halo.filter(ImageFilter.GaussianBlur(sc(46)))
    canvas.alpha_composite(halo)

    # side buttons
    for box in (
        (sc(86), sc(250), sc(100), sc(350)),
        (sc(86), sc(390), sc(100), sc(470)),
        (sc(500), sc(300), sc(514), sc(500)),
    ):
        draw.rounded_rectangle(box, radius=sc(7), fill=(75, 92, 120, 255))

    # body gradient clipped to rounded mask
    mask = Image.new("L", canvas.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(body, radius=radius, fill=255)
    body_art = gradient(canvas.size, (32, 46, 74, 255), (7, 11, 20, 255))
    paste_masked(canvas, mask, body_art)

    # metallic outline
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(body, radius=radius, outline=(150, 205, 245, 200), width=sc(5))
    inner_body = (body[0] + sc(12), body[1] + sc(12),
                  body[2] - sc(12), body[3] - sc(12))
    draw.rounded_rectangle(inner_body, radius=radius - sc(12),
                           outline=(255, 200, 87, 70), width=sc(2))

    # screen
    screen = (sc(120), sc(84), sc(480), sc(1172))
    s_mask = Image.new("L", canvas.size, 0)
    ImageDraw.Draw(s_mask).rounded_rectangle(screen, radius=sc(44), fill=255)
    screen_art = gradient(canvas.size, (11, 24, 44, 255), (4, 8, 16, 255))
    paste_masked(canvas, s_mask, screen_art)

    # screen grid
    grid = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid)
    for x in range(screen[0] + sc(20), screen[2], sc(36)):
        gd.line([(x, screen[1]), (x, screen[3])], fill=(120, 190, 255, 22), width=sc(1))
    for y in range(screen[1] + sc(20), screen[3], sc(36)):
        gd.line([(screen[0], y), (screen[2], y)], fill=(120, 190, 255, 18), width=sc(1))
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    layer.paste(grid, (0, 0))
    layer.putalpha(s_mask)
    canvas.alpha_composite(layer)

    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(screen, radius=sc(44),
                           outline=(120, 190, 255, 110), width=sc(2))

    # notch / camera pill
    draw.rounded_rectangle((sc(250), sc(102), sc(350), sc(130)),
                           radius=sc(14), fill=(3, 6, 11, 255))
    draw.ellipse((sc(322), sc(110), sc(336), sc(124)), fill=(55, 110, 160, 255))

    # chip icon glow inside screen
    cx, cy = width // 2, sc(600)
    orb = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(orb)
    od.ellipse((cx - sc(190), cy - sc(190), cx + sc(190), cy + sc(190)),
               fill=(85, 185, 245, 95))
    od.ellipse((cx - sc(100), cy - sc(100), cx + sc(100), cy + sc(100)),
               fill=(255, 200, 87, 45))
    orb = orb.filter(ImageFilter.GaussianBlur(sc(46)))
    canvas.alpha_composite(orb)

    draw = ImageDraw.Draw(canvas)
    # traces around chip
    for i in range(-2, 3):
        offset = i * sc(48)
        draw.line([(cx + offset, cy - sc(74)), (cx + offset, cy - sc(128))],
                  fill=(255, 200, 87, 110), width=sc(4))
        draw.line([(cx + offset, cy + sc(74)), (cx + offset, cy + sc(128))],
                  fill=(255, 200, 87, 110), width=sc(4))
        draw.line([(cx - sc(74), cy + offset), (cx - sc(128), cy + offset)],
                  fill=(120, 190, 255, 110), width=sc(4))
        draw.line([(cx + sc(74), cy + offset), (cx + sc(128), cy + offset)],
                  fill=(120, 190, 255, 110), width=sc(4))

    chip = (cx - sc(78), cy - sc(78), cx + sc(78), cy + sc(78))
    draw.rounded_rectangle(chip, radius=sc(20), fill=(12, 22, 38, 255),
                           outline=(255, 200, 87, 230), width=sc(5))
    die = (cx - sc(44), cy - sc(44), cx + sc(44), cy + sc(44))
    draw.rounded_rectangle(die, radius=sc(12), fill=(85, 185, 245, 190),
                           outline=(220, 245, 255, 230), width=sc(3))
    core = (cx - sc(18), cy - sc(18), cx + sc(18), cy + sc(18))
    draw.rounded_rectangle(core, radius=sc(6), fill=(245, 252, 255, 240))

    # screen reflection (alpha mask keeps it subtle instead of opaque)
    reflection_mask = Image.new("L", canvas.size, 0)
    ImageDraw.Draw(reflection_mask).polygon(
        [(sc(120), sc(84)), (sc(330), sc(84)),
         (sc(160), sc(620)), (sc(120), sc(620))],
        fill=16,
    )
    reflection_mask = ImageChops.multiply(reflection_mask, s_mask)
    r_layer = Image.new("RGBA", canvas.size, (255, 255, 255, 0))
    r_layer.putalpha(reflection_mask)
    canvas.alpha_composite(r_layer)

    # home indicator
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle((sc(258), sc(1138), sc(342), sc(1146)),
                           radius=sc(4), fill=(190, 210, 235, 190))

    result = canvas.resize((width // S, height // S), Image.Resampling.LANCZOS)
    result.save(OUT / "ep01_phone.png")


def make_chip() -> None:
    size = sc(800)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    cx = cy = size // 2

    # halo
    halo = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    hd = ImageDraw.Draw(halo)
    hd.ellipse((cx - sc(340), cy - sc(340), cx + sc(340), cy + sc(340)),
               fill=(85, 185, 245, 70))
    hd.ellipse((cx - sc(220), cy - sc(220), cx + sc(220), cy + sc(220)),
               fill=(255, 200, 87, 40))
    halo = halo.filter(ImageFilter.GaussianBlur(sc(44)))
    canvas.alpha_composite(halo)

    draw = ImageDraw.Draw(canvas)
    half = sc(190)
    pin_len = sc(70)
    pin_w = sc(13)
    # 10 pins per side
    for i in range(10):
        offset = -sc(162) + i * sc(36)
        for box in (
            (cx + offset - pin_w // 2, cy - half - pin_len,
             cx + offset + pin_w // 2, cy - half + sc(12)),
            (cx + offset - pin_w // 2, cy + half - sc(12),
             cx + offset + pin_w // 2, cy + half + pin_len),
            (cx - half - pin_len, cy + offset - pin_w // 2,
             cx - half + sc(12), cy + offset + pin_w // 2),
            (cx + half - sc(12), cy + offset - pin_w // 2,
             cx + half + pin_len, cy + offset + pin_w // 2),
        ):
            draw.rounded_rectangle(box, radius=pin_w // 2,
                                   fill=(206, 216, 230, 235))

    body = (cx - half, cy - half, cx + half, cy + half)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle(body, radius=sc(48), fill=255)
    art = gradient((size, size), (28, 40, 64, 255), (8, 13, 24, 255))
    paste_masked(canvas, mask, art)

    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(body, radius=sc(48),
                           outline=(210, 224, 242, 220), width=sc(7))
    frame = (cx - sc(140), cy - sc(140), cx + sc(140), cy + sc(140))
    draw.rounded_rectangle(frame, radius=sc(28),
                           outline=(255, 200, 87, 190), width=sc(3))

    # inner traces
    for i in range(-2, 3):
        off = i * sc(48)
        draw.line([(cx + off, cy - sc(140)), (cx + off, cy - sc(88))],
                  fill=(255, 200, 87, 90), width=sc(3))
        draw.line([(cx + off, cy + sc(88)), (cx + off, cy + sc(140))],
                  fill=(255, 200, 87, 90), width=sc(3))
        draw.line([(cx - sc(140), cy + off), (cx - sc(88), cy + off)],
                  fill=(120, 190, 255, 90), width=sc(3))
        draw.line([(cx + sc(88), cy + off), (cx + sc(140), cy + off)],
                  fill=(120, 190, 255, 90), width=sc(3))

    # glowing die
    die_glow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(die_glow).rounded_rectangle(
        (cx - sc(90), cy - sc(90), cx + sc(90), cy + sc(90)),
        radius=sc(22), fill=(85, 185, 245, 120))
    die_glow = die_glow.filter(ImageFilter.GaussianBlur(sc(26)))
    canvas.alpha_composite(die_glow)

    draw = ImageDraw.Draw(canvas)
    die = (cx - sc(78), cy - sc(78), cx + sc(78), cy + sc(78))
    draw.rounded_rectangle(die, radius=sc(18), fill=(18, 52, 86, 255),
                           outline=(170, 225, 255, 230), width=sc(4))
    core = (cx - sc(34), cy - sc(34), cx + sc(34), cy + sc(34))
    draw.rounded_rectangle(core, radius=sc(9), fill=(235, 250, 255, 235))

    # pin-1 marker
    draw.ellipse((cx - sc(166), cy - sc(166), cx - sc(142), cy - sc(142)),
                 fill=(255, 200, 87, 255))

    # diagonal sheen on body (multiply masks so it stays translucent)
    sheen_mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(sheen_mask).polygon(
        [(body[0], body[1]), (cx + sc(30), body[1]),
         (body[0] + sc(40), body[3]), (body[0], body[3])],
        fill=15,
    )
    sheen_mask = ImageChops.multiply(sheen_mask, mask)
    s_layer = Image.new("RGBA", (size, size), (255, 255, 255, 0))
    s_layer.putalpha(sheen_mask)
    canvas.alpha_composite(s_layer)

    result = canvas.resize((size // S, size // S), Image.Resampling.LANCZOS)
    result.save(OUT / "ep01_chip.png")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    make_phone()
    make_chip()
    print("saved:", OUT / "ep01_phone.png")
    print("saved:", OUT / "ep01_chip.png")
