"""16:9 YouTube long-form scene for the Chip to Atom series (light theme)."""
from __future__ import annotations

import math
from functools import lru_cache
from typing import Any, Mapping

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

VW, VH = 1920, 1080
# Light editorial palette: dark ink for copy, deep teal/copper accents.
CYAN = (8, 126, 154)
COPPER = (178, 94, 44)
LIME = (74, 128, 16)
INK = (15, 23, 42)
SUB = (51, 65, 85)
MUTED = (100, 116, 139)
WHITE = (248, 250, 252)
# Bright glow colours stay inside the dark phone screen.
GLOW_CYAN = (57, 215, 255)
GLOW_COPPER = (224, 155, 99)
GLOW_LIME = (183, 255, 90)
GRID = (204, 218, 232)
PHONE_X, PHONE_Y = 1340, 540


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def progress(t: float, start: float, end: float) -> float:
    if end <= start:
        return 1.0 if t >= end else 0.0
    x = clamp((t - start) / (end - start))
    return x * x * (3.0 - 2.0 * x)


@lru_cache(maxsize=16)
def font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    candidates = (
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    )
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def mix(a: tuple[int, int, int], b: tuple[int, int, int],
        amount: float) -> tuple[int, int, int]:
    amount = clamp(amount)
    return tuple(round(a[i] + (b[i] - a[i]) * amount) for i in range(3))


def text(image: Image.Image, xy: tuple[float, float], value: str,
         size: int, color: tuple[int, int, int] = INK,
         alpha: float = 1.0, bold: bool = False,
         anchor: str = "ls") -> None:
    alpha = clamp(alpha)
    if alpha <= 0.002 or not value:
        return
    layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    f = font(size, bold)
    x, y = xy
    if color in (WHITE, GLOW_CYAN):
        # Soft dark backing only on the dark title band.
        draw.text((round(x) + 2, round(y) + 3), value, font=f,
                  fill=(0, 0, 0, round(70 * alpha)), anchor=anchor)
    draw.text((round(x), round(y)), value, font=f,
              fill=(*color, round(255 * alpha)), anchor=anchor)
    image.paste(layer, (0, 0), layer)


def render(scene: Mapping[str, Any], t: float,
           ctx: Mapping[str, Any]) -> Image.Image:
    w, h = int(ctx["width"]), int(ctx["height"])
    brand = ctx["brand"]
    top = tuple(int(brand["background"][i:i + 2], 16) for i in (1, 3, 5))
    bottom = mix(top, (198, 219, 240), 0.55)
    image = Image.new("RGB", (VW, VH), top)
    draw = ImageDraw.Draw(image)
    for y in range(VH):
        draw.line((0, y, VW, y), fill=mix(top, bottom, y / (VH - 1)))

    cx, cy = PHONE_X, PHONE_Y
    pan = 24 * math.sin(clamp(t / 20.0) * math.pi)
    spacing = 120
    ox = (cx - pan) % spacing
    oy = (cy - 80 * progress(t, 0.0, 20.0)) % spacing
    for x in range(round(-spacing + ox), VW + spacing, spacing):
        draw.line((x, 0, x, VH), fill=GRID, width=2)
    for y in range(round(-spacing + oy), VH + spacing, spacing):
        draw.line((0, y, VW, y), fill=GRID, width=2)

    push = progress(t, 10.0, 20.0)
    zoom = 0.68 * (1.0 + 0.08 * progress(t, 2.0, 8.0) + 1.25 * push)
    phone_cx = cx - 30 * progress(t, 10.0, 20.0)
    phone_cy = cy + 30 * progress(t, 15.0, 20.0)

    phone = Image.new("RGBA", (VW, VH), (0, 0, 0, 0))
    pd = ImageDraw.Draw(phone)
    pd.rounded_rectangle(
        (round(phone_cx - 260 * zoom), round(phone_cy - 620 * zoom),
         round(phone_cx + 260 * zoom), round(phone_cy + 620 * zoom)),
        radius=round(70 * zoom),
        fill=(248, 250, 252, 255),
        outline=(71, 85, 105, 255),
        width=max(4, round(7 * zoom)),
    )
    pd.rounded_rectangle(
        (round(phone_cx - 238 * zoom), round(phone_cy - 592 * zoom),
         round(phone_cx + 238 * zoom), round(phone_cy + 592 * zoom)),
        radius=round(52 * zoom),
        fill=(7, 11, 24, 255),
    )

    scan = progress(t, 2.0, 5.0)
    scan_y = phone_cy - 620 * zoom + 1240 * zoom * scan
    if scan > 0:
        pd.rounded_rectangle(
            (round(phone_cx - 210 * zoom), round(phone_cy - 520 * zoom),
             round(phone_cx + 210 * zoom), round(phone_cy + 190 * zoom)),
            radius=round(30 * zoom),
            fill=(16, 40, 46, 255),
        )
        pd.rounded_rectangle(
            (round(phone_cx - 190 * zoom), round(phone_cy + 230 * zoom),
             round(phone_cx + 190 * zoom), round(phone_cy + 520 * zoom)),
            radius=round(34 * zoom),
            fill=(34, 44, 64, 255),
            outline=(88, 150, 170, 255),
            width=max(3, round(4 * zoom)),
        )

        chip = (
            round(phone_cx - 82 * zoom), round(phone_cy - 190 * zoom),
            round(phone_cx + 82 * zoom), round(phone_cy - 25 * zoom),
        )
        pd.rounded_rectangle(
            chip,
            radius=round(18 * zoom),
            fill=(22, 24, 34, 255),
            outline=GLOW_COPPER,
            width=max(3, round(5 * zoom)),
        )

        power_paths = [
            [(phone_cx, phone_cy + 500 * zoom),
             (phone_cx, phone_cy + 330 * zoom),
             (phone_cx - 130 * zoom, phone_cy + 330 * zoom),
             (phone_cx - 130 * zoom, phone_cy - 190 * zoom),
             (phone_cx - 82 * zoom, phone_cy - 190 * zoom)],
            [(phone_cx + 35 * zoom, phone_cy + 500 * zoom),
             (phone_cx + 35 * zoom, phone_cy + 280 * zoom),
             (phone_cx + 130 * zoom, phone_cy + 280 * zoom),
             (phone_cx + 130 * zoom, phone_cy - 190 * zoom),
             (phone_cx + 82 * zoom, phone_cy - 190 * zoom)],
        ]
        for path in power_paths:
            pd.line([(round(x), round(y)) for x, y in path],
                    fill=GLOW_COPPER, width=max(4, round(7 * zoom)),
                    joint="curve")

        trace_paths = [
            [(phone_cx - 58 * zoom, phone_cy - 190 * zoom),
             (phone_cx - 58 * zoom, phone_cy - 390 * zoom),
             (phone_cx - 150 * zoom, phone_cy - 500 * zoom)],
            [(phone_cx, phone_cy - 190 * zoom),
             (phone_cx, phone_cy - 500 * zoom)],
            [(phone_cx + 58 * zoom, phone_cy - 190 * zoom),
             (phone_cx + 58 * zoom, phone_cy - 390 * zoom),
             (phone_cx + 150 * zoom, phone_cy - 500 * zoom)],
        ]
        for path in trace_paths:
            pd.line([(round(x), round(y)) for x, y in path],
                    fill=GLOW_COPPER, width=max(3, round(5 * zoom)),
                    joint="curve")

        mask = Image.new("L", (VW, VH), 0)
        ImageDraw.Draw(mask).rectangle((0, 0, VW, round(scan_y)), fill=255)
        phone.putalpha(ImageChops.darker(phone.getchannel("A"), mask))

    image.paste(phone, (0, 0), phone)

    glow = Image.new("RGBA", (VW, VH), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    flow = progress(t, 6.0, 7.5)
    if flow > 0:
        for n in range(14):
            phase = (n / 14 + t * 0.22) % 1.0
            x = phone_cx + ((-145 if n % 2 == 0 else 145) * phase * zoom)
            y = phone_cy + 500 * zoom - 690 * zoom * phase
            r = max(3.0, 8.0 * zoom)
            gd.ellipse((x-r, y-r, x+r, y+r),
                       fill=(*GLOW_CYAN, round(220 * flow)))
    glow = glow.filter(ImageFilter.GaussianBlur(max(8, round(26 * zoom))))
    image = Image.alpha_composite(image.convert("RGBA"), glow).convert("RGB")

    wake = progress(t, 10.0, 12.0)
    inside = progress(t, 15.0, 17.0)
    grid_draw = ImageDraw.Draw(image)
    if wake > 0:
        pulse = 0.75 + 0.25 * math.sin(t * 4.0)
        grid_draw.rounded_rectangle(
            (round(phone_cx - 82 * zoom), round(phone_cy - 190 * zoom),
             round(phone_cx + 82 * zoom), round(phone_cy - 25 * zoom)),
            radius=round(18 * zoom),
            outline=mix(GLOW_COPPER, GLOW_CYAN, 0.25),
            width=max(4, round(7 * wake * pulse)),
        )
    if inside > 0:
        left = phone_cx - 62 * zoom
        top_y = phone_cy - 152 * zoom
        size = 124 * zoom / 12
        tick = int(t * 3)
        for row in range(12):
            for column in range(12):
                x = left + column * size + 2
                y = top_y + row * size + 2
                on = ((row * 73856093) ^ (column * 19349663) ^
                      (tick * 83492791)) % 101 < 38
                color = GLOW_LIME if on else GLOW_CYAN
                alpha = 255 * inside if on else 70 * inside
                grid_draw.rectangle(
                    (round(x), round(y),
                     round(x + size * 0.52), round(y + size * 0.52)),
                    fill=(*color, round(alpha)),
                )

    def panel(box, alpha, radius=30, fill=(250, 252, 255), outline=(203, 218, 232),
              border=2):
        if alpha <= 0.002:
            return
        layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
        pd = ImageDraw.Draw(layer)
        pd.rounded_rectangle(box, radius=radius,
                             fill=(*fill, round(240 * alpha)),
                             outline=(*outline, round(255 * alpha)), width=border)
        image.paste(layer, (0, 0), layer)

    hook = 1.0 - progress(t, 1.8, 2.8)
    hook_in = progress(t, 0.0, 0.35)
    if hook > 0:
        panel((70, 240, 960, 720), hook * hook_in)
        text(image, (116, 345), "Aapke phone ke andar", 62,
             alpha=hook, bold=True)
        text(image, (104, 545), "BIJLI", 172, CYAN,
             alpha=hook, bold=True)
        text(image, (116, 660), "aati kahan se hai?", 66,
             alpha=hook, bold=True)

    def card(kicker: str, title: str, sub: str,
             start: float, end: float, color):
        alpha = progress(t, start, start + 0.5) * (
            1.0 - progress(t, end - 0.4, end))
        if alpha <= 0.002:
            return
        panel((70, 250, 1000, 750), alpha)
        text(image, (116, 340), kicker, 38, color,
             alpha=alpha, bold=True)
        text(image, (112, 480), title, 96, INK,
             alpha=alpha, bold=True)
        text(image, (116, 640), sub, 52, SUB,
             alpha=alpha)

    card("STEP 1  /  BATTERY", "Chemical energy",
         "se electric energy", 5.8, 10.6, CYAN)
    card("STEP 2  /  CHIP (SoC)", "Phone ka dimaag",
         "arabon transistors", 11.0, 15.2, COPPER)

    switch_alpha = progress(t, 16.2, 16.7) * (
        1.0 - progress(t, 18.6, 19.0))
    if switch_alpha > 0.002:
        panel((70, 250, 1000, 790), switch_alpha)
        text(image, (116, 390), "Har switch:", 76,
             alpha=switch_alpha, bold=True)
        text(image, (110, 680), "ON / OFF", 180, LIME,
             alpha=switch_alpha, bold=True)

    if t > 18.6:
        alpha = progress(t, 18.6, 19.2)
        band = Image.new("RGBA", (VW, 250), (15, 23, 42, round(238 * alpha)))
        image.paste(band, (0, VH - 250), band)
        text(image, (VW // 2, 935), str(scene.get("title", "CHIP SE ATOM TAK")),
             92, WHITE, alpha=alpha, bold=True, anchor="ms")
        text(image, (VW // 2, 1018), "Chaliye, andar chalte hain", 42,
             GLOW_CYAN, alpha, False, "ms")

    if 2.6 < t < 18.0:
        text(image, (VW - 80, VH - 40),
             "stylized view / not to scale", 24, MUTED,
             0.75, False, "rs")

    final_fade = clamp((20.0 - t) / 0.35)
    if final_fade < 1.0:
        image = Image.blend(
            Image.new("RGB", image.size, top),
            image,
            final_fade,
        )

    if (w, h) != (VW, VH):
        image = image.resize((w, h), Image.Resampling.LANCZOS)
    return image.convert("RGBA")
