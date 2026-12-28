"""Project-driven advertising scene for AMS Image Studio.

Layout is authored on a 1080x1920 design canvas and scaled to the output
resolution. Elements are composited in list order (later = on top):

``rig``
    Library character rendered by :mod:`rig2d` (pose, expression, x/y/scale/
    rotation/opacity, optional keyframes).
``photo``
    Image with focal-point crop, Ken Burns zoom/focal keyframes, colour grade,
    film grain, vignette, rounded/circle mask and gradient scrims.
``text``
    Custom/system font, size, colour, tracking, leading, wrapping and fades.

Every numeric element property can be animated with
``"keyframes": {"property": [[time, value], ...]}`` (smoothstep eased).
``start``/``end``/``in``/``out`` give an element its own time window.
"""
from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path
from typing import Any, Mapping

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageEnhance, ImageFilter, ImageFont

import shaped_text

import library
import rig2d

DESIGN_W, DESIGN_H = 1080, 1920
ROOT = Path(__file__).resolve().parents[2]

_FONT_CANDIDATES = {
    ("sans", False): ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf",
                      "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ("sans", True): ("C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf",
                     "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("serif", False): ("C:/Windows/Fonts/georgia.ttf", "C:/Windows/Fonts/times.ttf",
                       "C:/Windows/Fonts/segoeui.ttf"),
    ("serif", True): ("C:/Windows/Fonts/georgiab.ttf", "C:/Windows/Fonts/timesbd.ttf",
                      "C:/Windows/Fonts/segoeuib.ttf"),
}

_DEFAULT_GRADE = {"exposure": 1.0, "contrast": 1.0, "saturation": 1.0, "temperature": 0.0}


class SceneError(ValueError):
    """Raised for malformed ad_scene content at render time."""


# --------------------------------------------------------------------- helpers
def _clamp(value: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if value < lo else hi if value > hi else value


def _ease(u: float) -> float:
    u = _clamp(u)
    return u * u * (3.0 - 2.0 * u)


def _rgb(value: Any, default: tuple[int, int, int] = (245, 238, 221)) -> tuple[int, int, int]:
    if not isinstance(value, str):
        return default
    try:
        return ImageColor.getrgb(value)[:3]
    except (ValueError, TypeError):
        return default


def _prop(element: Mapping[str, Any], key: str, t: float, default: float) -> float:
    """Base numeric property, overridden/interpolated by ``keyframes[key]``."""
    frames = (element.get("keyframes") or {}).get(key)
    if not frames:
        return float(element.get(key, default))
    linear = element.get("ease") == "linear"
    if t <= frames[0][0]:
        return float(frames[0][1])
    if t >= frames[-1][0]:
        return float(frames[-1][1])
    for (t0, v0), (t1, v1) in zip(frames, frames[1:]):
        if t0 <= t <= t1:
            u = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
            if not linear:
                u = _ease(u)
            return float(v0) + (float(v1) - float(v0)) * u
    return float(element.get(key, default))


def _window(element: Mapping[str, Any], t: float, duration: float) -> float:
    start = float(element.get("start", 0.0))
    end = float(element.get("end", duration))
    if t < start or t > end:
        return 0.0
    alpha = 1.0
    fade_in = float(element.get("in", 0.0))
    fade_out = float(element.get("out", 0.0))
    if fade_in > 0.0:
        alpha = min(alpha, _ease((t - start) / fade_in))
    if fade_out > 0.0:
        alpha = min(alpha, _ease((end - t) / fade_out))
    return max(0.0, alpha)


def _alpha(element: Mapping[str, Any], t: float, duration: float) -> float:
    return _clamp(_window(element, t, duration) * _prop(element, "opacity", t, 1.0))


def _composite_clipped(canvas: Image.Image, sprite: Image.Image, x: float, y: float) -> None:
    cw, ch = canvas.size
    left, top = round(x), round(y)
    x0, y0 = max(0, left), max(0, top)
    x1, y1 = min(cw, left + sprite.width), min(ch, top + sprite.height)
    if x1 <= x0 or y1 <= y0:
        return
    if (x0, y0, x1, y1) != (left, top, left + sprite.width, top + sprite.height):
        sprite = sprite.crop((x0 - left, y0 - top, x1 - left, y1 - top))
    canvas.alpha_composite(sprite, dest=(x0, y0))


def _resolve_file(raw: str, label: str) -> Path:
    path = Path(raw)
    candidates = [path] if path.is_absolute() else [Path.cwd() / path, ROOT / path]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f"ad_scene {label} not found: {raw}")


def _resolve_asset(raw: str) -> Path:
    path = Path(raw)
    candidates = [path] if path.is_absolute() else [
        library.LIBRARY_ROOT / raw, Path.cwd() / path, ROOT / path]
    for candidate in candidates:
        if candidate.is_dir():
            return candidate
    raise FileNotFoundError(f"ad_scene rig asset not found: {raw}")


# ------------------------------------------------------------------ background
@lru_cache(maxsize=16)
def _background(width: int, height: int, top: tuple[int, int, int],
                bottom: tuple[int, int, int]) -> Image.Image:
    top_arr = np.asarray(top, dtype=np.float32)
    bottom_arr = np.asarray(bottom, dtype=np.float32)
    ramp = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None, None]
    rows = top_arr + (bottom_arr - top_arr) * ramp
    array = np.repeat(rows, width, axis=1).astype(np.uint8)
    return Image.fromarray(array, "RGB")


# ---------------------------------------------------------------------- photo
@lru_cache(maxsize=16)
def _load_photo(path_text: str, stamp_ns: int) -> Image.Image:
    with Image.open(path_text) as source:
        # Transparent PNG sprites must keep their alpha channel so layered
        # cutouts (postcards, phone layers, coil icons) can sit on a plate.
        if source.mode in ("RGBA", "LA") or (
            source.mode == "P" and "transparency" in source.info
        ):
            return source.convert("RGBA")
        return source.convert("RGB")


@lru_cache(maxsize=4)
def _grain_field(width: int, height: int, seed: int, frame: int) -> np.ndarray:
    rng = np.random.default_rng((seed * 100003 + frame) & 0x7FFFFFFF)
    return rng.normal(0.0, 1.0, (height, width)).astype(np.float32)


@lru_cache(maxsize=16)
def _vignette_mask(width: int, height: int, strength: float) -> Image.Image:
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    nx = (xx - (width - 1) / 2.0) / max(1.0, width / 2.0)
    ny = (yy - (height - 1) / 2.0) / max(1.0, height / 2.0)
    radius = np.sqrt(nx * nx + ny * ny) / math.sqrt(2.0)
    falloff = np.clip((radius - 0.38) / 0.62, 0.0, 1.0) ** 1.7
    return Image.fromarray((falloff * strength * 255.0).astype(np.uint8), "L")


@lru_cache(maxsize=64)
def _scrim(width: int, height: int, rgb: tuple[int, int, int], strength: float,
           direction: str, fade: float) -> Image.Image:
    if direction in ("bottom", "top"):
        length, other = height, width
    else:
        length, other = width, height
    u = np.linspace(0.0, 1.0, length, dtype=np.float32)
    if direction in ("top", "left"):
        u = 1.0 - u
    alpha_1d = np.clip((u - (1.0 - fade)) / max(fade, 1e-6), 0.0, 1.0) * strength
    if direction in ("bottom", "top"):
        alpha = np.repeat(alpha_1d[:, None], other, axis=1)
    else:
        alpha = np.repeat(alpha_1d[None, :], other, axis=0)
    rgba = np.empty((height, width, 4), dtype=np.uint8)
    rgba[..., 0], rgba[..., 1], rgba[..., 2] = rgb
    rgba[..., 3] = (alpha * 255.0).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA")


def _photo_crop(source: Image.Image, width: int, height: int,
                focal_x: float, focal_y: float, zoom: float) -> Image.Image:
    sw, sh = source.size
    aspect = width / height
    if sw / sh > aspect:
        crop_h = sh / zoom
        crop_w = crop_h * aspect
    else:
        crop_w = sw / zoom
        crop_h = crop_w / aspect
    crop_w = min(crop_w, sw)
    crop_h = min(crop_h, sh)
    x0 = _clamp(focal_x * sw - crop_w / 2.0, 0.0, sw - crop_w)
    y0 = _clamp(focal_y * sh - crop_h / 2.0, 0.0, sh - crop_h)
    box = (x0, y0, x0 + crop_w, y0 + crop_h)
    return source.resize((width, height), Image.Resampling.BICUBIC, box=box)


def _grade(sprite: Image.Image, exposure: float, contrast: float,
           saturation: float, temperature: float) -> Image.Image:
    if (abs(exposure - 1.0) < 1e-4 and abs(contrast - 1.0) < 1e-4
            and abs(saturation - 1.0) < 1e-4 and abs(temperature) < 1e-4):
        return sprite
    gains = (1.0 + 0.12 * temperature, 1.0 + 0.02 * temperature,
             1.0 - 0.14 * temperature)
    luts = []
    for gain in gains:
        for value in range(256):
            normalised = (value / 255.0) * exposure * gain
            graded = (normalised - 0.5) * contrast + 0.5
            luts.append(int(round(_clamp(graded) * 255.0)))
    alpha = sprite.getchannel("A") if sprite.mode == "RGBA" else None
    rgb = sprite.convert("RGB") if alpha is not None else sprite
    rgb = rgb.point(luts)
    if abs(saturation - 1.0) > 1e-4:
        rgb = ImageEnhance.Color(rgb).enhance(saturation)
    if alpha is not None:
        rgb.putalpha(alpha)
    return rgb


def _draw_photo(canvas: Image.Image, element: Mapping[str, Any], t: float,
                duration: float, scale: float, ox: float, oy: float,
                scene_seed: int) -> None:
    alpha = _alpha(element, t, duration)
    if alpha <= 0.002:
        return
    raw = element.get("path")
    if not isinstance(raw, str) or not raw:
        raise SceneError("photo element requires a path")
    path = _resolve_file(raw, "photo")
    source = _load_photo(str(path), path.stat().st_mtime_ns)

    left = ox + _prop(element, "x", t, 0.0) * scale
    top = oy + _prop(element, "y", t, 0.0) * scale
    width = max(1, round(_prop(element, "width", t, DESIGN_W) * scale))
    height = max(1, round(_prop(element, "height", t, DESIGN_H) * scale))
    cw, ch = canvas.size
    dx0, dy0 = max(0, round(left)), max(0, round(top))
    dx1, dy1 = min(cw, round(left) + width), min(ch, round(top) + height)
    if dx1 <= dx0 or dy1 <= dy0:
        return

    zoom = max(1.0, _prop(element, "zoom", t, 1.0))
    focal_x = _clamp(_prop(element, "focal_x", t, 0.5))
    focal_y = _clamp(_prop(element, "focal_y", t, 0.5))
    sprite = _photo_crop(source, width, height, focal_x, focal_y, zoom)

    grade = dict(_DEFAULT_GRADE)
    raw_grade = element.get("grade")
    if isinstance(raw_grade, Mapping):
        for key in _DEFAULT_GRADE:
            if key in raw_grade:
                grade[key] = float(raw_grade[key])
    sprite = _grade(sprite, grade["exposure"], grade["contrast"],
                    grade["saturation"], grade["temperature"])

    grain = _clamp(_prop(element, "grain", t, 0.0))
    if grain > 0.002:
        seed = int(element.get("seed", scene_seed))
        frame = int(round(t * 1000.0))
        noise = _grain_field(width, height, seed, frame)
        array = np.asarray(sprite, dtype=np.float32)
        if sprite.mode == "RGBA":
            array[..., :3] += noise[..., None] * (grain * 34.0)
            sprite = Image.fromarray(np.clip(array, 0.0, 255.0).astype(np.uint8), "RGBA")
        else:
            array = array + noise[..., None] * (grain * 34.0)
            sprite = Image.fromarray(np.clip(array, 0.0, 255.0).astype(np.uint8), "RGB")

    vignette = _clamp(_prop(element, "vignette", t, 0.0))
    if vignette > 0.002:
        mask = _vignette_mask(width, height, round(vignette, 2))
        if sprite.mode == "RGBA":
            alpha = sprite.getchannel("A")
            rgb = Image.composite(Image.new("RGB", (width, height), (0, 0, 0)),
                                  sprite.convert("RGB"), mask)
            rgb.putalpha(alpha)
            sprite = rgb
        else:
            sprite = Image.composite(Image.new("RGB", (width, height), (0, 0, 0)),
                                     sprite, mask)

    sprite = sprite.convert("RGBA")
    radius = _prop(element, "radius", t, 0.0) * scale
    shape = element.get("shape", "rect")
    if shape == "circle" or radius > 0.0:
        mask = Image.new("L", (width, height), 0)
        mask_draw = ImageDraw.Draw(mask)
        if shape == "circle":
            mask_draw.ellipse((0, 0, width - 1, height - 1), fill=255)
        else:
            mask_draw.rounded_rectangle((0, 0, width - 1, height - 1),
                                        radius=min(radius, width / 2.0, height / 2.0), fill=255)
        sprite.putalpha(mask)

    for scrim in element.get("scrims", []):
        overlay = _scrim(width, height, _rgb(scrim.get("colour", "#141110")),
                         _clamp(float(scrim.get("strength", 0.6))),
                         str(scrim.get("direction", "bottom")),
                         _clamp(float(scrim.get("fade", 0.45)), 0.01, 1.0))
        sprite = Image.alpha_composite(sprite, overlay)

    if alpha < 0.999:
        lut = [int(round(value * alpha)) for value in range(256)]
        sprite.putalpha(sprite.getchannel("A").point(lut))

    crop = sprite.crop((dx0 - round(left), dy0 - round(top),
                        dx1 - round(left), dy1 - round(top)))
    canvas.alpha_composite(crop, dest=(dx0, dy0))


# ------------------------------------------------------------------------ rig
def _draw_rig(canvas: Image.Image, element: Mapping[str, Any], t: float,
              duration: float, scale: float, ox: float, oy: float) -> None:
    alpha = _alpha(element, t, duration)
    if alpha <= 0.002:
        return
    raw = element.get("asset")
    if not isinstance(raw, str) or not raw:
        raise SceneError("rig element requires an asset")
    asset_dir = _resolve_asset(raw)
    transform = {
        "x": ox + _prop(element, "x", t, 540.0) * scale,
        "y": oy + _prop(element, "y", t, 1700.0) * scale,
        "scale": _prop(element, "scale", t, 1.55) * scale,
        "rotation": _prop(element, "rotation", t, 0.0),
        "opacity": alpha,
        "flip_x": bool(element.get("flip_x", False)),
    }
    frame = rig2d.render(asset_dir, pose=element.get("pose", "neutral"),
                         expression=element.get("expression"),
                         transform=transform, canvas_size=canvas.size)
    canvas.alpha_composite(frame)


# ----------------------------------------------------------------------- text
@lru_cache(maxsize=64)
def _font(family: str, bold: bool, size: int, custom: str = "") -> ImageFont.ImageFont:
    candidates = []
    if custom:
        path = Path(custom)
        candidates.extend([path] if path.is_absolute() else [Path.cwd() / path, ROOT / path])
    candidates.extend(_FONT_CANDIDATES.get((family, bold), _FONT_CANDIDATES[("sans", bold)]))
    for path in candidates:
        try:
            return ImageFont.truetype(str(path), size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def _text_width(text: str, font: ImageFont.ImageFont, tracking: float) -> float:
    if not text:
        return 0.0
    return sum(font.getlength(ch) for ch in text) + tracking * (len(text) - 1)


def _wrap_text(text: str, font: ImageFont.ImageFont, max_width: float | None,
               tracking: float) -> list[str]:
    lines: list[str] = []
    for paragraph in text.split("\n"):
        if max_width is None:
            lines.append(paragraph)
            continue
        current = ""
        for word in paragraph.split(" "):
            trial = word if not current else f"{current} {word}"
            if not current or _text_width(trial, font, tracking) <= max_width:
                current = trial
            else:
                lines.append(current)
                current = word
        lines.append(current)
    return lines


def _draw_text(canvas: Image.Image, element: Mapping[str, Any], t: float,
               duration: float, scale: float, ox: float, oy: float,
               palette: Mapping[str, tuple[int, int, int]]) -> None:
    alpha = _alpha(element, t, duration)
    if alpha <= 0.002:
        return
    text = element.get("text")
    if not isinstance(text, str) or not text:
        raise SceneError("text element requires text")
    case = element.get("case", "none")
    if case == "upper":
        text = text.upper()
    elif case == "lower":
        text = text.lower()

    if shaped_text.contains_bengali(text):
        logical = max(1.0, _prop(element, "size", t, 64.0))
        size_px = logical * scale
        colour = _rgb(element.get("colour", element.get("color")), palette["fg"])
        leading = float(element.get("leading", 1.16))
        x = ox + _prop(element, "x", t, DESIGN_W / 2.0) * scale
        y = oy + _prop(element, "y", t, DESIGN_H / 2.0) * scale
        align = element.get("align", "center")
        valign = element.get("valign", "top")
        block_h = size_px * leading * max(1, text.count("\n") + 1)
        if valign == "middle":
            top = y - block_h / 2.0
        elif valign == "bottom":
            top = y - block_h
        else:
            top = y
        shaped_text.composite(
            canvas, text, size_px, logical, colour,
            "bold" if element.get("weight", "bold") == "bold" else "regular",
            align, leading, x, top, alpha,
        )
        return

    size = max(1, round(_prop(element, "size", t, 64.0) * scale))
    family = element.get("family", "sans")
    bold = element.get("weight", "bold") == "bold"
    font = _font(family, bold, size, str(element.get("font", "")))
    colour = _rgb(element.get("colour", element.get("color")), palette["fg"])
    tracking = _prop(element, "tracking", t, 0.0) * scale
    leading = float(element.get("leading", 1.16))
    max_width = element.get("max_width")
    lines = _wrap_text(text, font, float(max_width) * scale if max_width else None, tracking)
    widths = [_text_width(line, font, tracking) for line in lines]
    line_height = size * leading

    x = ox + _prop(element, "x", t, DESIGN_W / 2.0) * scale
    y = oy + _prop(element, "y", t, DESIGN_H / 2.0) * scale
    align = element.get("align", "center")
    valign = element.get("valign", "top")
    block_height = line_height * len(lines)
    if valign == "middle":
        top = y - block_height / 2.0
    elif valign == "bottom":
        top = y - block_height
    else:
        top = y

    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    fill = (*colour, int(round(255 * alpha)))
    for index, line in enumerate(lines):
        width = widths[index]
        if align == "left":
            cursor_x = x
        elif align == "right":
            cursor_x = x - width
        else:
            cursor_x = x - width / 2.0
        cursor_y = top + index * line_height
        if tracking:
            for char in line:
                draw.text((cursor_x, cursor_y), char, font=font, fill=fill)
                cursor_x += font.getlength(char) + tracking
        else:
            draw.text((cursor_x, cursor_y), line, font=font, fill=fill)
    canvas.alpha_composite(layer)


# --------------------------------------------------------------------- render
def render(scene: Mapping[str, Any], t: float, ctx: Mapping[str, Any]) -> Image.Image:
    """Render one frame of an ``ad_scene`` at ``ctx['width'] x ctx['height']``."""
    width, height = int(ctx["width"]), int(ctx["height"])
    if width < 1 or height < 1:
        raise ValueError("width and height must be positive")
    duration = float(scene.get("duration", 1.0))
    if duration <= 0:
        raise ValueError("duration must be positive")
    t = _clamp(float(t), 0.0, duration)

    brand = ctx.get("brand", {})
    palette = {
        "fg": _rgb(brand.get("foreground"), (245, 238, 221)),
        "accent": _rgb(brand.get("accent"), (214, 168, 78)),
        "bg": _rgb(brand.get("background"), (20, 17, 16)),
    }
    scale = min(width / DESIGN_W, height / DESIGN_H)
    ox = (width - DESIGN_W * scale) / 2.0
    oy = (height - DESIGN_H * scale) / 2.0

    top = _rgb(scene.get("background"), palette["bg"])
    bottom = _rgb(scene.get("background_bottom"), top)
    canvas = _background(width, height, top, bottom).convert("RGBA")
    scene_seed = int(scene.get("seed", 7))

    for element in scene.get("elements", []):
        kind = element.get("kind")
        if kind == "photo":
            _draw_photo(canvas, element, t, duration, scale, ox, oy, scene_seed)
        elif kind == "rig":
            _draw_rig(canvas, element, t, duration, scale, ox, oy)
        elif kind == "text":
            _draw_text(canvas, element, t, duration, scale, ox, oy, palette)
        else:
            raise SceneError(f"Unknown ad_scene element kind: {kind!r}")
    return canvas.convert("RGB")
