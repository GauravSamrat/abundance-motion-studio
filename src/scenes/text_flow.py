"""Project-driven vertical kinetic typography scene for AMS.

Each scene is a list of timed elements (text, chips, rule). Elements animate
with deterministic typewriter, word-reveal, fade or slide effects. Layout is
authored on a 1080x1920 vertical canvas and scaled to the output resolution.
"""
from __future__ import annotations

import math
import random
from functools import lru_cache
from pathlib import Path
from typing import Any, Mapping

from PIL import Image, ImageColor, ImageDraw, ImageFilter, ImageFont

import shaped_text

DESIGN_W, DESIGN_H = 1080, 1920

_FONT_CANDIDATES = {
    True: (
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ),
    False: (
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ),
}


def _clamp(value: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, value))


def _smooth(u: float) -> float:
    u = _clamp(u)
    return u * u * u * (u * (u * 6 - 15) + 10)


def _rgb(value: str) -> tuple[int, int, int]:
    return ImageColor.getrgb(value)[:3]


@lru_cache(maxsize=64)
def _font(size: int, bold: bool) -> ImageFont.ImageFont:
    for path in _FONT_CANDIDATES[bold]:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


@lru_cache(maxsize=4)
def _background(width: int, height: int, base: str, accent: str) -> Image.Image:
    """Dark charcoal gradient with soft electric-blue and warm-gold glows."""
    top = _rgb(base)
    image = Image.new("RGB", (width, height), top)
    draw = ImageDraw.Draw(image)
    for y in range(height):
        factor = 1.0 - 0.24 * (y / max(1, height - 1))
        draw.line([(0, y), (width, y)],
                  fill=tuple(round(c * factor) for c in top))

    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow)
    glow_draw.ellipse(
        (width * 0.50, -height * 0.10, width * 1.35, height * 0.40),
        fill=(85, 185, 245, 38),
    )
    glow_draw.ellipse(
        (-width * 0.35, height * 0.68, width * 0.55, height * 1.16),
        fill=(*_rgb(accent), 24),
    )
    glow = glow.filter(ImageFilter.GaussianBlur(radius=max(1, round(width * 0.16))))
    image = Image.alpha_composite(image.convert("RGBA"), glow)
    return image


def _palette(brand: Mapping[str, Any]) -> dict[str, tuple[int, int, int]]:
    return {
        "text": _rgb(brand["foreground"]),
        "gold": _rgb(brand["accent"]),
        "blue": (85, 185, 245),
        "proton": (224, 114, 90),
        "neutron": (163, 171, 180),
        "muted": (145, 154, 168),
    }


def _color(name: str, palette: Mapping[str, tuple[int, int, int]]) -> tuple[int, int, int]:
    if isinstance(name, str) and name.startswith("#"):
        return _rgb(name)
    return palette.get(name, palette["text"])


@lru_cache(maxsize=12)
def _orb_sprite(radius: int, color: tuple[int, int, int]) -> Image.Image:
    """Soft radial glow, built once per size and colour."""
    size = radius * 2 + 24
    sprite = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(sprite)
    draw.ellipse((12, 12, size - 13, size - 13), fill=(*color, 48))
    return sprite.filter(ImageFilter.GaussianBlur(radius * 0.55))


@lru_cache(maxsize=16)
def _load_asset(path: str, stamp: float) -> Image.Image:
    return Image.open(path).convert("RGBA")


@lru_cache(maxsize=12)
def _particle_layout(seed: int) -> tuple[tuple[float, float, float, float], ...]:
    rng = random.Random(seed)
    return tuple(
        (rng.random(), rng.random(), rng.random(), rng.random() * math.tau)
        for _ in range(38)
    )


def _draw_fx(image: Image.Image, scene: Mapping[str, Any], t: float,
             palette: Mapping[str, tuple[int, int, int]],
             scale: float, ox: float, oy: float) -> None:
    """Per-scene animated atmosphere with a different look for each preset."""
    fx = scene.get("fx", "drift")
    if fx is False or fx == "none":
        return
    preset = fx if isinstance(fx, str) else "drift"
    width, height = image.size
    seed = int(scene.get("fx_seed", 7))
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    cx, cy = width / 2, height * 0.52
    span = min(width, height)

    if preset == "drift":
        step = max(10, round(84 * scale))
        shift_x = (t * 7 * scale) % step
        shift_y = (t * 4 * scale) % step
        for x in range(-step, width + step, step):
            draw.line([(x + shift_x, 0), (x + shift_x, height)],
                      fill=(120, 190, 255, 7), width=1)
        for y in range(-step, height + step, step):
            draw.line([(0, y + shift_y), (width, y + shift_y)],
                      fill=(120, 190, 255, 6), width=1)
    elif preset == "scan":
        step = max(10, round(96 * scale))
        shift_x = (t * 4 * scale) % step
        for x in range(-step, width + step, step):
            draw.line([(x + shift_x, 0), (x + shift_x, height)],
                      fill=(120, 190, 255, 5), width=1)
        scan_y = ((t * 0.32) % 1.0) * height
        band = max(2, round(3 * scale))
        draw.rectangle((0, scan_y, width, scan_y + band),
                       fill=(150, 205, 255, 16))
        draw.rectangle((0, max(0, scan_y - round(26 * scale)), width, scan_y),
                       fill=(150, 205, 255, 4))
    elif preset == "pulse":
        for k in range(3):
            phase = (t * 0.34 + k / 3) % 1.0
            radius = phase * span * 0.62
            alpha = round(54 * (1 - phase) ** 1.4)
            if alpha > 0 and radius > 1:
                draw.ellipse(
                    (cx - radius, cy - radius, cx + radius, cy + radius),
                    outline=(150, 205, 255, alpha),
                    width=max(1, round(2.2 * scale)),
                )
    elif preset == "warp":
        for i in range(28):
            angle = i * math.tau / 28 + 0.08 * math.sin(t * 0.4 + i)
            inner = (0.10 + 0.025 * math.sin(t * 0.8 + i)) * span
            outer = (0.52 + 0.06 * math.sin(t * 0.55 + i)) * span
            draw.line(
                [(cx + math.cos(angle) * inner, cy + math.sin(angle) * inner),
                 (cx + math.cos(angle) * outer, cy + math.sin(angle) * outer)],
                fill=(150, 205, 255, 9),
                width=max(1, round(1.3 * scale)),
            )
    elif preset == "tunnel":
        reach = max(width, height)
        for i in range(20):
            angle = i * math.tau / 20 + t * 0.015
            draw.line(
                [(cx, cy),
                 (cx + math.cos(angle) * reach, cy + math.sin(angle) * reach)],
                fill=(120, 190, 255, 6), width=1,
            )
        for k in range(1, 5):
            phase = (t * 0.12 + k / 5) % 1.0
            rw, rh = phase * width * 0.85, phase * height * 0.85
            draw.rectangle(
                (cx - rw / 2, cy - rh / 2, cx + rw / 2, cy + rh / 2),
                outline=(150, 205, 255, round(20 * (1 - phase))), width=1,
            )

    count = {"drift": 38, "scan": 24, "pulse": 20,
             "warp": 18, "tunnel": 26}.get(preset, 26)
    speed = {"drift": (6, 14, 3, 9), "scan": (2, 6, 2, 5),
             "pulse": (1, 4, 1, 4), "warp": (0.5, 2, 0.5, 2),
             "tunnel": (1, 4, 1, 4)}.get(preset, (4, 10, 2, 6))
    for x0, y0, depth, phase in _particle_layout(seed)[:count]:
        px = (x0 * DESIGN_W + t * (speed[0] + speed[1] * depth)) % DESIGN_W
        py = (y0 * DESIGN_H - t * (speed[2] + speed[3] * depth)) % DESIGN_H
        twinkle = 0.55 + 0.45 * math.sin(t * 0.9 + phase)
        alpha = round(78 * (0.22 + 0.78 * depth) * twinkle)
        radius = max(1, round((1.6 + 3.4 * depth) * scale))
        px, py = ox + px * scale, oy + py * scale
        color = palette["gold"] if phase > 4.4 else palette["blue"]
        draw.ellipse((px - radius, py - radius, px + radius, py + radius),
                     fill=(*color, alpha))

    blue = _orb_sprite(max(2, round(190 * scale)), palette["blue"])
    gold = _orb_sprite(max(2, round(150 * scale)), palette["gold"])
    bx = ox + (0.50 + 0.22 * math.sin(t * 0.23)) * DESIGN_W * scale
    by = oy + (0.24 + 0.05 * math.sin(t * 0.31)) * DESIGN_H * scale
    gx = ox + (0.32 + 0.10 * math.cos(t * 0.19)) * DESIGN_W * scale
    gy = oy + (0.78 + 0.04 * math.sin(t * 0.27)) * DESIGN_H * scale
    overlay.alpha_composite(blue, (round(bx - blue.width / 2),
                                   round(by - blue.height / 2)))
    overlay.alpha_composite(gold, (round(gx - gold.width / 2),
                                   round(gy - gold.height / 2)))

    if preset == "drift":
        sweep_period = 6.5
        phase = (t % sweep_period) / sweep_period
        sweep_x = ox + (phase * 1.5 - 0.25) * DESIGN_W * scale
        band = max(24, round(58 * scale))
        draw.polygon(
            [(sweep_x, 0), (sweep_x + band, 0),
             (sweep_x + band * 2.1, height), (sweep_x + band * 1.1, height)],
            fill=(150, 205, 255, 6),
        )

    image.alpha_composite(overlay)


def _wrap(text: str, font: ImageFont.ImageFont, max_width: float) -> list[str]:
    lines: list[str] = []
    for paragraph in text.split("\n"):
        words = paragraph.split()
        if not words:
            lines.append("")
            continue
        current = words[0]
        for word in words[1:]:
            candidate = current + " " + word
            if font.getlength(candidate) <= max_width:
                current = candidate
            else:
                lines.append(current)
                current = word
        lines.append(current)
    return lines


def _line_width(text: str, font: ImageFont.ImageFont, tracking: float) -> float:
    if not text:
        return 0.0
    if not tracking:
        return font.getlength(text)
    return sum(font.getlength(ch) for ch in text) + tracking * (len(text) - 1)


def _draw_tracked(draw: ImageDraw.ImageDraw, x: float, y: float, text: str,
                  font: ImageFont.ImageFont, fill, tracking: float,
                  align: str) -> None:
    if not text:
        return
    total = _line_width(text, font, tracking)
    if align == "center":
        x -= total / 2
    elif align == "right":
        x -= total
    if not tracking:
        draw.text((x, y), text, font=font, fill=fill)
        return
    for char in text:
        draw.text((x, y), char, font=font, fill=fill)
        x += font.getlength(char) + tracking


def _element_alpha(element: Mapping[str, Any], t: float, duration: float) -> float:
    start = float(element.get("start", 0))
    end = float(element.get("end", duration))
    if t < start or t > end:
        return 0.0
    alpha = 1.0
    if end < duration:
        alpha *= _clamp((end - t) / 0.25)
    return alpha


def _opacity_start(element: Mapping[str, Any], t: float, default: float = 0.35) -> float:
    start = float(element.get("start", 0))
    span = float(element.get("in", default))
    return _smooth((t - start) / max(span, 1e-6))


def _draw_text_element(image: Image.Image, element: Mapping[str, Any],
                       t: float, scene_duration: float, ctx: Mapping[str, Any],
                       scale: float, ox: float, oy: float,
                       palette: Mapping[str, tuple[int, int, int]]) -> None:
    alpha = _element_alpha(element, t, scene_duration)
    if alpha <= 0.002:
        return
    start = float(element.get("start", 0))
    anim = element.get("anim", "fade")
    raw_text = str(element.get("text", ""))
    if shaped_text.contains_bengali(raw_text):
        logical = float(element.get("size", 64))
        size_px = max(6.0, logical * scale)
        align = element.get("align", "center")
        lh = float(element.get("line_height", 1.24))
        x = ox + float(element.get("x", DESIGN_W / 2)) * scale
        y = oy + float(element.get("y", DESIGN_H / 2)) * scale
        rgb = _color(element.get("color", "text"), palette)
        appear = _opacity_start(element, t)
        if appear <= 0.002:
            return
        offset = (1.0 - appear) * float(element.get("slide", 24)) * scale
        offset_x = 0.0
        if anim == "slide":
            offset_x = (1.0 - appear) * float(element.get("slide_x", 80)) * scale
        shaped_text.composite(
            image, raw_text, size_px, logical, rgb,
            "bold" if element.get("weight", "bold") == "bold" else "regular",
            align, lh, x, y + offset, alpha * appear, extra_x=offset_x,
        )
        return
    size = max(6, round(float(element.get("size", 64)) * scale))
    tracking = float(element.get("tracking", 0)) * scale
    bold = element.get("weight", "bold") == "bold"
    font = _font(size, bold)
    align = element.get("align", "center")
    max_width = float(element.get("width", 900)) * scale
    lines = _wrap(str(element.get("text", "")), font, max_width)
    line_height = float(element.get("line_height", 1.24)) * size
    x = ox + float(element.get("x", DESIGN_W / 2)) * scale
    y = oy + float(element.get("y", DESIGN_H / 2)) * scale
    rgb = _color(element.get("color", "text"), palette)
    reveal_duration = float(element.get("duration", element.get("in", 1.1)))

    if anim == "typewriter":
        progress = _clamp((t - start) / max(reveal_duration, 1e-6))
        total_chars = sum(len(line) for line in lines)
        reveal = int(round(total_chars * progress))
        draw = ImageDraw.Draw(image, "RGBA")
        remaining = reveal
        cursor = None
        for index, line in enumerate(lines):
            shown = line[:remaining]
            remaining -= len(shown)
            line_y = y + index * line_height
            _draw_tracked(draw, x, line_y, shown, font, (*rgb, round(255 * alpha)),
                          tracking, align)
            if progress < 1.0:
                cursor = (index, shown, line_y)
            if remaining <= 0 and progress < 1.0:
                break
        if cursor is not None:
            index, shown, line_y = cursor
            width = _line_width(shown, font, tracking)
            if align == "center":
                left = x - width / 2
            elif align == "right":
                left = x - width
            else:
                left = x
            if (t * 2.2) % 1.0 < 0.55:
                cursor_x = left + width + max(2, round(4 * scale))
                draw.rectangle(
                    (cursor_x, line_y + size * 0.08,
                     cursor_x + max(2, round(6 * scale)), line_y + size * 0.90),
                    fill=(*_color("gold", palette), round(220 * alpha)),
                )
        return

    if anim == "words":
        draw = ImageDraw.Draw(image, "RGBA")
        stagger = float(element.get("stagger", 0.075))
        word_index = 0
        slide_offset = float(element.get("slide", 16)) * scale
        for line_i, line in enumerate(lines):
            words = line.split()
            if not words:
                continue
            widths = [font.getlength(word) for word in words]
            space = font.getlength(" ")
            total = sum(widths) + space * max(0, len(words) - 1)
            if align == "center":
                cursor_x = x - total / 2
            elif align == "right":
                cursor_x = x - total
            else:
                cursor_x = x
            line_y = y + line_i * line_height
            for word, word_width in zip(words, widths):
                word_start = start + word_index * stagger
                word_alpha = _smooth((t - word_start) / max(float(element.get("word_in", 0.38)), 1e-6))
                if word_alpha > 0.002:
                    offset = (1.0 - word_alpha) * slide_offset
                    draw.text(
                        (cursor_x, line_y + offset), word, font=font,
                        fill=(*rgb, round(255 * alpha * word_alpha)),
                    )
                cursor_x += word_width + space
                word_index += 1
        return

    appear = _opacity_start(element, t)
    if appear <= 0.002:
        return
    offset = (1.0 - appear) * float(element.get("slide", 24)) * scale
    if anim == "slide":
        offset_x = (1.0 - appear) * float(element.get("slide_x", 80)) * scale
    else:
        offset_x = 0.0
    draw = ImageDraw.Draw(image, "RGBA")
    for index, line in enumerate(lines):
        _draw_tracked(
            draw, x + offset_x, y + offset + index * line_height, line,
            font, (*rgb, round(255 * alpha * appear)), tracking, align,
        )


def _draw_image_element(image: Image.Image, element: Mapping[str, Any],
                        t: float, scene_duration: float,
                        palette: Mapping[str, tuple[int, int, int]],
                        scale: float, ox: float, oy: float) -> None:
    alpha_base = _element_alpha(element, t, scene_duration)
    if alpha_base <= 0.002:
        return
    appear = _opacity_start(element, t, float(element.get("in", 0.6)))
    if appear <= 0.002:
        return
    raw = element.get("path")
    if not isinstance(raw, str) or not raw:
        return
    path = Path(raw)
    if not path.is_absolute():
        path = Path.cwd() / path
    if not path.is_file():
        raise FileNotFoundError(f"text_flow image not found: {path}")
    source = _load_asset(str(path), path.stat().st_mtime)
    zoom = 1.0 - (1.0 - appear) * float(element.get("zoom_in", 0.05))
    dest_w = max(1, round(float(element.get("width", 320)) * scale * zoom))
    dest_h = max(1, round(source.height * dest_w / source.width))
    sprite = source.resize((dest_w, dest_h), Image.Resampling.LANCZOS)
    alpha = alpha_base * appear
    if alpha < 0.997:
        sprite = sprite.copy()
        sprite.putalpha(
            sprite.getchannel("A").point(lambda value: round(value * alpha))
        )
    x = ox + float(element.get("x", DESIGN_W / 2)) * scale
    y = oy + float(element.get("y", DESIGN_H / 2)) * scale
    slide = float(element.get("slide", 26)) * scale
    y += (1.0 - appear) * slide
    y += math.sin(
        t * float(element.get("bob_speed", 0.9)) + float(element.get("phase", 0.0))
    ) * float(element.get("bob", 5)) * scale

    if element.get("glow", True):
        glow_color = _color(element.get("glow_color", "blue"), palette)
        radius = max(2, round(max(dest_w, dest_h) * float(element.get("glow_scale", 0.62))))
        glow = _orb_sprite(radius, glow_color)
        left = round(x - glow.width / 2)
        top = round(y - glow.height / 2)
        sx, sy = max(0, -left), max(0, -top)
        dx, dy = max(0, left), max(0, top)
        gw = min(glow.width - sx, image.width - dx)
        gh = min(glow.height - sy, image.height - dy)
        if gw > 0 and gh > 0:
            image.alpha_composite(glow, (dx, dy), (sx, sy, sx + gw, sy + gh))

    left = round(x - dest_w / 2)
    top = round(y - dest_h / 2)
    sx, sy = max(0, -left), max(0, -top)
    dx, dy = max(0, left), max(0, top)
    w = min(dest_w - sx, image.width - dx)
    h = min(dest_h - sy, image.height - dy)
    if w > 0 and h > 0:
        image.alpha_composite(sprite, (dx, dy), (sx, sy, sx + w, sy + h))


def _draw_chips_element(image: Image.Image, element: Mapping[str, Any],
                        t: float, scene_duration: float, ctx: Mapping[str, Any],
                        scale: float, ox: float, oy: float,
                        palette: Mapping[str, tuple[int, int, int]]) -> None:
    alpha_base = _element_alpha(element, t, scene_duration)
    if alpha_base <= 0.002:
        return
    start = float(element.get("start", 0))
    stagger = float(element.get("stagger", 0.22))
    size = max(6, round(float(element.get("size", 40)) * scale))
    font = _font(size, True)
    pad_x = float(element.get("pad_x", 0.70)) * size
    height = float(element.get("height", 1.95)) * size
    gap = float(element.get("gap", 16)) * scale
    row_gap = float(element.get("row_gap", 14)) * scale
    max_width = float(element.get("max_width", 900)) * scale
    x = ox + float(element.get("x", DESIGN_W / 2)) * scale
    y = oy + float(element.get("y", DESIGN_H / 2)) * scale
    default_color = element.get("color", "blue")
    fade = float(element.get("out", 0.25))
    # optional light-theme pill fill (defaults keep the original dark pill)
    fill_raw = element.get("fill")
    chip_fill = _color(fill_raw, palette) if fill_raw else (14, 19, 26)
    chip_fill_alpha = float(element.get("fill_alpha", 210 if not fill_raw else 235))
    chip_outline_alpha = 170 if not fill_raw else 205

    items = []
    for item in element.get("items", []):
        if isinstance(item, dict):
            items.append((str(item.get("text", "")), item.get("color", default_color)))
        else:
            items.append((str(item), default_color))
    if not items:
        return

    widths = [font.getlength(label) + 2 * pad_x for label, _ in items]
    rows: list[list[tuple[int, str, str, float]]] = []
    current_row: list[tuple[int, str, str, float]] = []
    current_width = 0.0
    for index, ((label, color), width) in enumerate(zip(items, widths)):
        needed = width if not current_row else current_width + gap + width
        if current_row and needed > max_width:
            rows.append(current_row)
            current_row = [(index, label, color, width)]
            current_width = width
        else:
            current_row.append((index, label, color, width))
            current_width = needed
    if current_row:
        rows.append(current_row)

    draw = ImageDraw.Draw(image, "RGBA")
    total_height = len(rows) * height + (len(rows) - 1) * row_gap
    row_y = y - total_height / 2
    for row in rows:
        row_width = sum(item[3] for item in row) + gap * (len(row) - 1)
        cursor = x - row_width / 2
        for index, label, color, width in row:
            chip_start = start + index * stagger
            appear = _smooth((t - chip_start) / max(float(element.get("in", 0.30)), 1e-6))
            alpha = alpha_base * appear
            if alpha > 0.002:
                offset = (1.0 - appear) * 22 * scale
                fill_rgb = _color(color, palette)
                box = (
                    cursor, row_y + offset,
                    cursor + width, row_y + offset + height,
                )
                draw.rounded_rectangle(
                    box, radius=min(height / 2, 22 * scale),
                    fill=(*chip_fill, round(chip_fill_alpha * alpha)),
                    outline=(*fill_rgb, round(chip_outline_alpha * alpha)),
                    width=max(1, round(2.2 * scale)),
                )
                text_alpha = round(255 * alpha)
                draw.text(
                    (cursor + width / 2, row_y + offset + height / 2),
                    label, font=font, fill=(*fill_rgb, text_alpha),
                    anchor="mm",
                )
            cursor += width + gap
        row_y += height + row_gap


def _draw_rule_element(image: Image.Image, element: Mapping[str, Any],
                       t: float, scene_duration: float,
                       scale: float, ox: float, oy: float,
                       palette: Mapping[str, tuple[int, int, int]]) -> None:
    alpha_base = _element_alpha(element, t, scene_duration)
    if alpha_base <= 0.002:
        return
    appear = _opacity_start(element, t, 0.6)
    if appear <= 0.002:
        return
    length = float(element.get("width", 220)) * scale
    x = ox + float(element.get("x", DESIGN_W / 2)) * scale
    y = oy + float(element.get("y", DESIGN_H / 2)) * scale
    thickness = max(1, round(float(element.get("thickness", 4)) * scale))
    rgb = _color(element.get("color", "gold"), palette)
    draw = ImageDraw.Draw(image, "RGBA")
    half = length * appear / 2
    draw.rounded_rectangle(
        (x - half, y - thickness / 2, x + half, y + thickness / 2),
        radius=thickness / 2,
        fill=(*rgb, round(230 * alpha_base * appear)),
    )




def _cast_activation(scene, speaker, t):
    best = 0.0
    for element in scene.get("elements", []):
        if not isinstance(element, dict) or element.get("kind") != "dialogue":
            continue
        for line in element.get("lines", []):
            if not isinstance(line, dict) or line.get("speaker") != speaker:
                continue
            start = float(line.get("start", 0))
            end = float(line.get("end", start + 2))
            if t < start - 0.08 or t > end + 0.35:
                continue
            enter = _smooth((t - (start - 0.08)) / 0.18)
            leave = _smooth(((end + 0.35) - t) / 0.30)
            best = max(best, min(enter, leave))
    return best


def _avatar_sprite(path_text, diameter, dim=1.0):
    source_path = Path(path_text)
    if not source_path.is_absolute():
        source_path = Path.cwd() / source_path
    if not source_path.is_file():
        raise FileNotFoundError(f"text_flow avatar not found: {source_path}")
    source = _load_asset(str(source_path), source_path.stat().st_mtime)
    sprite = source.resize((diameter, diameter), Image.Resampling.LANCZOS)
    if dim < 0.999:
        sprite = sprite.copy()
        alpha = sprite.getchannel("A").point(lambda value: round(value * dim))
        sprite.putalpha(alpha)
    return sprite


def _draw_cast_element(image, element, t, scene_duration, scene, scale, ox, oy, palette):
    alpha_base = _element_alpha(element, t, scene_duration)
    if alpha_base <= 0.002:
        return
    appear = _opacity_start(element, t, float(element.get("in", 0.5)))
    if appear <= 0.002:
        return
    members = [m for m in element.get("members", []) if isinstance(m, dict)]
    if not members:
        return
    count = len(members)
    card_w = float(element.get("card_width", 446)) * scale
    card_h = float(element.get("height", 148)) * scale
    gap = float(element.get("gap", 32)) * scale
    total_w = count * card_w + (count - 1) * gap
    center_x = ox + float(element.get("x", DESIGN_W / 2)) * scale
    center_y = oy + float(element.get("y", 178)) * scale
    left = center_x - total_w / 2
    top = center_y - card_h / 2
    avatar_d = max(8, round(card_h * 0.70))
    name_font = _font(max(7, round(34 * scale)), True)
    role_font = _font(max(6, round(19 * scale)), False)
    for index, member in enumerate(members):
        active = _cast_activation(scene, str(member.get("id", "")), t)
        lift = -5 * scale * active
        slide = (1.0 - appear) * 26 * scale
        x0 = left + index * (card_w + gap)
        y0 = top + slide + lift
        x1, y1 = x0 + card_w, y0 + card_h
        color = _color(member.get("color", "blue"), palette)
        a = alpha_base * appear
        if active > 0.01:
            glow = _orb_sprite(max(2, round(58 * scale)), color)
            gx = round((x0 + x1) / 2 - glow.width / 2)
            gy = round((y0 + y1) / 2 - glow.height / 2)
            image.alpha_composite(glow, (gx, gy))
        draw = ImageDraw.Draw(image, "RGBA")
        if active > 0.35:
            outline = (*color, round((150 + 105 * active) * a))
            fill = (21, 32, 50, round(235 * a))
        else:
            outline = (104, 124, 152, round(100 * a))
            fill = (11, 17, 27, round(175 * a))
        radius = max(2, round(28 * scale))
        draw.rounded_rectangle((x0, y0, x1, y1), radius=radius, fill=fill,
                               outline=outline,
                               width=max(1, round((2.4 + 1.8 * active) * scale)))
        ax = x0 + 22 * scale
        ay = y0 + (card_h - avatar_d) / 2
        raw = member.get("avatar")
        if isinstance(raw, str) and raw:
            try:
                sprite = _avatar_sprite(raw, avatar_d,
                                        dim=a * (0.60 + 0.40 * active))
                image.alpha_composite(sprite, (round(ax), round(ay)))
                draw = ImageDraw.Draw(image, "RGBA")
            except FileNotFoundError:
                pass
        ring = max(1, round((2.4 + 2.2 * active) * scale))
        grow = 4 * scale
        draw.ellipse((ax - grow, ay - grow,
                      ax + avatar_d + grow, ay + avatar_d + grow),
                     outline=(*color, round((120 + 135 * active) * a)),
                     width=ring)
        text_x = ax + avatar_d + 20 * scale
        name_rgb = palette["text"] if active < 0.35 else color
        draw.text((text_x, y0 + card_h * 0.32), str(member.get("name", "")).upper(),
                  font=name_font,
                  fill=(*name_rgb, round((150 + 105 * active) * a)), anchor="lm")
        role = str(member.get("role", "")).upper()
        if role:
            draw.text((text_x, y0 + card_h * 0.66), role, font=role_font,
                      fill=(*palette["muted"], round((120 + 100 * active) * a)),
                      anchor="lm")
        if active > 0.05:
            bar_w = max(1, round(4 * scale))
            base_x = x1 - 34 * scale
            base_y = y1 - 24 * scale
            for b in range(3):
                hgt = (7 + 11 * abs(math.sin(t * 7.2 + b * 1.6 + index))) * scale * active
                bx = base_x + b * 9 * scale
                draw.rounded_rectangle((bx, base_y - hgt, bx + bar_w, base_y),
                                       radius=bar_w / 2,
                                       fill=(*color, round(235 * a * active)))


def _draw_dialogue_element(image, element, t, scene_duration, palette, scale, ox, oy):
    alpha_base = _element_alpha(element, t, scene_duration)
    if alpha_base <= 0.002:
        return
    lines = [line for line in element.get("lines", []) if isinstance(line, dict)]
    if not lines:
        return
    first = float(lines[0].get("start", 0))
    last = float(lines[-1].get("end", first + 2))
    box_start = float(element.get("start", max(0.0, first - 0.16)))
    box_end = float(element.get("end", last + 0.22))
    tail = 0.30
    if t < box_start or t > box_end + tail:
        return
    enter = _smooth((t - box_start) / max(float(element.get("in", 0.26)), 1e-6))
    leave = _smooth(((box_end + tail) - t) / 0.28)
    box_alpha = alpha_base * min(enter, leave)
    if box_alpha <= 0.002:
        return
    width = float(element.get("width", 940)) * scale
    height = float(element.get("height", 212)) * scale
    cx = ox + float(element.get("x", DESIGN_W / 2)) * scale
    cy = oy + float(element.get("y", 885)) * scale
    x0, x1 = cx - width / 2, cx + width / 2
    y0 = cy - height / 2 + (1.0 - enter) * 16 * scale
    y1 = y0 + height

    fades = []
    for index, line in enumerate(lines):
        start = float(line.get("start", 0))
        end = float(line.get("end", start + 2))
        la = _smooth((t - (start - 0.06)) / max(float(element.get("line_in", 0.18)), 1e-6))
        if la <= 0.002:
            continue
        if index + 1 < len(lines):
            next_start = float(lines[index + 1].get("start", end))
            la *= 1.0 - _smooth((t - (next_start - 0.12)) / max(float(element.get("line_out", 0.16)), 1e-6))
        else:
            la *= 1.0 - _smooth((t - (end + 0.20)) / max(float(element.get("line_out", 0.16)), 1e-6))
        if la > 0.002:
            fades.append((line, la))
    primary = max(fades, key=lambda item: item[1])[0] if fades else lines[-1]
    accent = _color(primary.get("color", element.get("color", "blue")), palette)

    shadow = Image.new("RGBA", image.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    pad = 4 * scale
    sd.rounded_rectangle((x0 + pad, y0 + 12 * scale, x1 + pad, y1 + 14 * scale),
                         radius=max(2, round(34 * scale)),
                         fill=(0, 0, 0, round(120 * box_alpha)))
    image.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(max(1, round(16 * scale)))))
    draw = ImageDraw.Draw(image, "RGBA")
    radius = max(2, round(34 * scale))
    draw.rounded_rectangle((x0, y0, x1, y1), radius=radius,
                           fill=(8, 13, 23, round(230 * box_alpha)),
                           outline=(*accent, round(95 * box_alpha)),
                           width=max(1, round(2.4 * scale)))
    bar_w = max(2, round(9 * scale))
    draw.rounded_rectangle((x0 + 13 * scale, y0 + 24 * scale,
                            x0 + 13 * scale + bar_w, y1 - 24 * scale),
                           radius=bar_w / 2,
                           fill=(*accent, round(235 * box_alpha)))

    text_size = max(7, round(float(element.get("size", 44)) * scale))
    font = _font(text_size, True)
    line_h = float(element.get("line_height", 1.28)) * text_size
    max_w = width - 96 * scale
    word_stagger = float(element.get("word_stagger", 0.06))

    for line, la in fades:
        line_color = _color(line.get("color", element.get("color", "blue")), palette)
        a = box_alpha * la
        tag = str(line.get("name", line.get("speaker", ""))).upper()
        tag_font = _font(max(6, round(24 * scale)), True)
        tag_h = 42 * scale
        tag_pad = 20 * scale
        tag_w = tag_font.getlength(tag) + tag_pad * 2
        tag_x = x0 + 42 * scale
        tag_y = y0 - tag_h * 0.46
        draw.rounded_rectangle((tag_x, tag_y, tag_x + tag_w, tag_y + tag_h),
                               radius=tag_h / 2,
                               fill=(*line_color, round(242 * a)))
        draw.text((tag_x + tag_w / 2, tag_y + tag_h / 2 - 1 * scale), tag,
                  font=tag_font, fill=(10, 16, 26, round(255 * a)), anchor="mm")
        wrapped = _wrap(str(line.get("text", "")), font, max_w)
        block_h = len(wrapped) * line_h
        start_y = cy - block_h / 2 + 10 * scale
        text_x = x0 + 56 * scale
        start = float(line.get("start", 0))
        word_index = 0
        for row_i, row in enumerate(wrapped):
            words = row.split()
            if not words:
                continue
            space = font.getlength(" ")
            row_w = sum(font.getlength(word) for word in words) + space * (len(words) - 1)
            cursor_x = text_x if element.get("align", "left") == "left" else cx - row_w / 2
            row_y = start_y + row_i * line_h
            for word in words:
                wa = _smooth((t - (start + word_index * word_stagger)) / 0.15)
                word_index += 1
                if wa > 0.002:
                    draw.text((cursor_x, row_y + (1.0 - wa) * 7 * scale), word,
                              font=font,
                              fill=(*palette["text"], round(255 * a * wa)))
                cursor_x += font.getlength(word) + space



def _safe_alpha_composite(image, sprite, x, y):
    sx, sy = max(0, -x), max(0, -y)
    dx, dy = max(0, x), max(0, y)
    w = min(sprite.width - sx, image.width - dx)
    h = min(sprite.height - sy, image.height - dy)
    if w > 0 and h > 0:
        image.alpha_composite(sprite, (dx, dy), (sx, sy, sx + w, sy + h))


@lru_cache(maxsize=64)
def _flow_geometry(points: tuple, closed: bool):
    segments = []
    total = 0.0
    count = len(points)
    limit = count if closed else count - 1
    for index in range(limit):
        x0, y0, w0 = points[index]
        x1, y1, w1 = points[(index + 1) % count]
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        if length <= 1e-6:
            continue
        weight = max(0.02, (float(w0) + float(w1)) * 0.5)
        span = length / weight
        segments.append((x0, y0, dx, dy, length, span, total))
        total += span
    return tuple(segments), total


def _flow_sample(geometry, u):
    segments, total = geometry
    if not segments or total <= 0.0:
        return None
    u = u % total
    for x0, y0, dx, dy, length, span, start in segments:
        if u <= start + span or start + span >= total:
            frac = max(0.0, min(1.0, (u - start) / span if span > 0 else 0.0))
            return x0 + dx * frac, y0 + dy * frac, dx / length, dy / length
    x0, y0, dx, dy, length, span, start = segments[-1]
    return x0 + dx, y0 + dy, dx / length, dy / length


def _flow_hidden(x, y, rects):
    for rx0, ry0, rx1, ry1 in rects:
        if rx0 <= x <= rx1 and ry0 <= y <= ry1:
            return True
    return False


def _draw_flow_element(image, element, t, scene_duration, palette, scale, ox, oy):
    alpha_base = _element_alpha(element, t, scene_duration)
    if alpha_base <= 0.002:
        return
    appear = _opacity_start(element, t, float(element.get("in", 0.45)))
    if appear <= 0.002:
        return
    occluders = []
    for rect_item in element.get("occluders", []):
        if isinstance(rect_item, (list, tuple)) and len(rect_item) == 4:
            occluders.append(tuple(float(v) for v in rect_item))
    default_speed = float(element.get("speed", 120.0))
    default_size = float(element.get("size", 8.0))
    default_trail = float(element.get("trail", 0.16))
    for path_index, path in enumerate(element.get("paths", [])):
        if not isinstance(path, dict):
            continue
        raw_points = []
        for point in path.get("points", []):
            if not isinstance(point, (list, tuple)) or len(point) < 2:
                continue
            weight = float(point[2]) if len(point) > 2 else 1.0
            raw_points.append((float(point[0]), float(point[1]), weight))
        if len(raw_points) < 2:
            continue
        closed = bool(path.get("closed", False))
        geometry = _flow_geometry(tuple(raw_points), closed)
        total = geometry[1]
        if not geometry[0] or total <= 0.0:
            continue
        color = _color(path.get("color", element.get("color", "blue")), palette)
        speed = max(1.0, float(path.get("speed", default_speed)))
        reverse = bool(path.get("reverse", False))
        direction = -1.0 if reverse else 1.0
        count = max(1, int(path.get("count", 10)))
        size = max(1.0, float(path.get("size", default_size)))
        trail = max(0.0, float(path.get("trail", default_trail)))
        wobble = float(path.get("wobble", 0.0))
        wobble_speed = float(path.get("wobble_speed", 1.6))
        phase = float(path.get("phase", 0.0))
        edge = max(0.0, float(path.get("edge_fade", 0.06)))
        halo = _orb_sprite(max(2, round(size * 2.4 * scale)), color)
        trail_steps = 4 if trail > 0.0 else 0
        for i in range(count):
            u0 = ((phase + i / count) * total + direction * speed * t) % total
            edge_alpha = 1.0
            if not closed and edge > 0.0:
                span = total * edge
                edge_alpha = _smooth(u0 / span) * _smooth((total - u0) / span)
                if edge_alpha <= 0.01:
                    continue
            sample = _flow_sample(geometry, u0)
            if sample is None:
                continue
            x, y, tx, ty = sample
            wob = wobble * math.sin(t * wobble_speed + i * 1.73 + path_index * 2.1)
            if wobble:
                x += -ty * wob
                y += tx * wob
            if _flow_hidden(x, y, occluders):
                continue
            twinkle = 0.82 + 0.18 * math.sin(t * 3.4 + i * 1.9 + path_index)
            fade = alpha_base * appear * edge_alpha
            a = fade * twinkle
            px, py = ox + x * scale, oy + y * scale
            halo_use = halo
            if fade < 0.995:
                halo_use = halo.copy()
                halo_use.putalpha(halo.getchannel("A").point(
                    lambda value: round(value * fade)))
            _safe_alpha_composite(image, halo_use,
                                  round(px - halo_use.width / 2),
                                  round(py - halo_use.height / 2))
            draw = ImageDraw.Draw(image, "RGBA")
            if trail_steps:
                for j in range(trail_steps, 0, -1):
                    back = direction * speed * trail * (j / trail_steps)
                    ub = u0 - back
                    if closed:
                        ub %= total
                    elif ub < 0.0 or ub > total:
                        continue
                    psample = _flow_sample(geometry, ub)
                    if psample is None:
                        continue
                    sx, sy, stx, sty = psample
                    if wobble:
                        sx += -sty * wob
                        sy += stx * wob
                    if _flow_hidden(sx, sy, occluders):
                        continue
                    fall = 1.0 - j / (trail_steps + 1)
                    tr = max(1.0, size * (1.12 - 0.52 * j / trail_steps) * scale)
                    spx, spy = ox + sx * scale, oy + sy * scale
                    draw.ellipse((spx - tr, spy - tr, spx + tr, spy + tr),
                                 fill=(*color, round(105 * a * fall)))
            core = max(1.0, size * scale * (0.92 + 0.08 * twinkle))
            draw.ellipse((px - core, py - core, px + core, py + core),
                         fill=(*color, round(238 * a)))
            hl = max(1.0, core * 0.38)
            hx = px - core * 0.32
            hy = py - core * 0.32
            draw.ellipse((hx - hl, hy - hl, hx + hl, hy + hl),
                         fill=(242, 250, 255, round(235 * a)))


def render(scene: Mapping[str, Any], t: float, ctx: Mapping[str, Any]) -> Image.Image:
    width, height = int(ctx["width"]), int(ctx["height"])
    if width < 1 or height < 1:
        raise ValueError("width and height must be positive")
    duration = float(scene.get("duration", 1.0))
    if duration <= 0:
        raise ValueError("duration must be positive")
    t = _clamp(float(t), 0.0, duration)
    brand = ctx["brand"]
    base = _background(width, height, brand["background"], brand["accent"]).copy()
    palette = _palette(brand)
    scale = min(width / DESIGN_W, height / DESIGN_H)
    ox = (width - DESIGN_W * scale) / 2
    oy = (height - DESIGN_H * scale) / 2

    _draw_fx(base, scene, t, palette, scale, ox, oy)

    for element in scene.get("elements", []):
        kind = element.get("kind", "text")
        if kind == "text":
            _draw_text_element(base, element, t, duration, ctx, scale, ox, oy, palette)
        elif kind == "image":
            _draw_image_element(base, element, t, duration, palette, scale, ox, oy)
        elif kind == "chips":
            _draw_chips_element(base, element, t, duration, ctx, scale, ox, oy, palette)
        elif kind == "rule":
            _draw_rule_element(base, element, t, duration, scale, ox, oy, palette)
        elif kind == "flow":
            _draw_flow_element(base, element, t, duration, palette, scale, ox, oy)
        elif kind == "cast":
            _draw_cast_element(base, element, t, duration, scene, scale, ox, oy, palette)
        elif kind == "dialogue":
            _draw_dialogue_element(base, element, t, duration, palette, scale, ox, oy)
        else:
            raise ValueError(f"Unknown text_flow element kind: {kind}")

    return base
