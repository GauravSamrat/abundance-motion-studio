#!/usr/bin/env python3
"""A4 tutorial video production pipeline (procedural, no AI images).

Renders a 1280x720 / 24 fps MP4 explainer for every tutorial whose canonical
frontmatter says ``video_status: "recorded"``. Visuals are drawn frame by frame
with Pillow from the canonical narration table + shot list (typed terminal,
mock Studio panels, keyframe timeline, workflow pills, render progress). The
narration is carried by the WebVTT caption track generated from the same table
by ``scripts/academy_build.py`` - the MP4 itself is silent (no TTS yet).

Usage (repo root, project venv):
    python scripts/academy_video.py                      # build all recorded tutorials
    python scripts/academy_video.py --tutorial move-a-character-in-studio
    python scripts/academy_video.py --check              # verify existing artifacts

Output: academy/media/tutorials/<slug>/tutorial.mp4
The generated targets (academy/dist/web/media/...) are written by
scripts/academy_build.py from these canonical media artifacts.
"""
from __future__ import annotations

import argparse
import math
import re
import subprocess
import sys
import time
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import academy_build as ab  # noqa: E402

WIDTH, HEIGHT, FPS = 1280, 720, 24
MEDIA_ROOT = Path("academy") / "media" / "tutorials"

BG_TOP = (16, 13, 12)
BG_BOTTOM = (34, 26, 19)
GOLD = (214, 168, 78)
GOLD2 = (240, 205, 138)
INK = (245, 238, 221)
SUB = (234, 217, 194)
MUTED = (185, 165, 142)
LINE = (69, 55, 39)
PANEL = (31, 26, 22)
PANEL2 = (26, 21, 18)
DEEP = (15, 13, 12)
GREEN = (126, 200, 120)
SHADOW = (10, 8, 7)

FONT_CANDIDATES = {
    "sans": ("segoeui.ttf", "DejaVuSans.ttf", "arial.ttf"),
    "sans_bold": ("segoeuib.ttf", "DejaVuSans-Bold.ttf", "arialbd.ttf"),
    "serif": ("georgia.ttf", "DejaVuSerif.ttf", "times.ttf"),
    "serif_bold": ("georgiab.ttf", "DejaVuSerif-Bold.ttf", "timesbd.ttf"),
    "mono": ("consola.ttf", "DejaVuSansMono.ttf", "cour.ttf"),
    "mono_bold": ("consolab.ttf", "DejaVuSansMono-Bold.ttf", "courbd.ttf"),
}


@lru_cache(maxsize=64)
def font(kind: str, size: int):
    from PIL import ImageFont

    for name in FONT_CANDIDATES.get(kind, FONT_CANDIDATES["sans"]):
        for folder in (Path(r"C:\Windows\Fonts"), Path("/usr/share/fonts/truetype/dejavu")):
            path = folder / name
            if path.is_file():
                try:
                    return ImageFont.truetype(str(path), size)
                except OSError:
                    continue
    return ImageFont.load_default()


def parse_clock(text: str) -> int:
    parts = [int(p) for p in text.strip().split(":")]
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    if len(parts) == 3:
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    raise ValueError(f"invalid time: {text!r}")


def parse_span(text: str) -> tuple[int, int]:
    m = re.fullmatch(r"\s*(\d+:\d{2}(?::\d{2})?)\s*[-\u2013]\s*(\d+:\d{2}(?::\d{2})?)\s*", text)
    if not m:
        raise ValueError(f"invalid time span: {text!r}")
    start, end = parse_clock(m.group(1)), parse_clock(m.group(2))
    if end <= start:
        raise ValueError(f"non-increasing time span: {text!r}")
    return start, end


def clock_text(seconds: float) -> str:
    whole = int(max(0, seconds))
    return f"{whole // 60}:{whole % 60:02d}"


def timeline_for(it: ab.Item) -> list[dict]:
    narration = ab._video_table(it, "Narration script")
    shots = ab._video_table(it, "Shot list")
    scenes: list[dict] = []
    for idx, (nrow, srow) in enumerate(zip(narration.rows, shots.rows)):
        if len(nrow) != 3 or len(srow) != 6:
            raise ValueError(f"{it.source_rel}: narration/shot row {idx + 1} has wrong column count")
        start, end = parse_span(nrow[0])
        scenes.append({
            "index": idx,
            "start": start,
            "end": end,
            "on_screen": ab.plain_inline(nrow[1]),
            "narration": ab.plain_inline(nrow[2]),
            "panel": ab.plain_inline(srow[2]),
            "action": ab.plain_inline(srow[3]),
            "expected": ab.plain_inline(srow[4]),
            "shot_caption": ab.plain_inline(srow[5]),
        })
    if not scenes:
        raise ValueError(f"{it.source_rel}: empty narration table")
    if scenes[0]["start"] != 0:
        raise ValueError(f"{it.source_rel}: narration must start at 0:00")
    for prev, cur in zip(scenes, scenes[1:]):
        if cur["start"] != prev["end"]:
            raise ValueError(f"{it.source_rel}: narration gaps/overlaps near {clock_text(cur['start'])}")
    total = scenes[-1]["end"]
    expected = int(it.fm["video_seconds"])
    if abs(total - expected) > 1:
        raise ValueError(f"{it.source_rel}: narration ends at {total}s but video_seconds is {expected}")
    return scenes


# ---------------------------------------------------------------------------
# Drawing helpers
# ---------------------------------------------------------------------------

def wrap_text(draw, text: str, fnt, max_width: int) -> list[str]:
    words = str(text).split()
    lines: list[str] = []
    cur = ""
    for word in words:
        trial = (cur + " " + word).strip()
        if draw.textlength(trial, font=fnt) <= max_width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines or [""]


def draw_wrapped(draw, xy, text: str, fnt, fill, max_width: int, line_height: int, max_lines: int = 4) -> int:
    lines = wrap_text(draw, text, fnt, max_width)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip(".") + "..."
    x, y = xy
    for line in lines:
        draw.text((x, y), line, font=fnt, fill=fill)
        y += line_height
    return y


def make_background(width: int, height: int):
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (width, height), BG_TOP)
    draw = ImageDraw.Draw(img)
    for y in range(height):
        u = y / max(1, height - 1)
        colour = tuple(int(BG_TOP[i] + (BG_BOTTOM[i] - BG_TOP[i]) * u) for i in range(3))
        draw.line([(0, y), (width, y)], fill=colour)
    # soft gold glow top-right + vignette bars (procedural, no images)
    glow = Image.new("RGB", (width, height), (0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    for step in range(18):
        alpha = 1.0 - step / 18.0
        r = 520 - step * 26
        col = (int(46 * alpha), int(33 * alpha), int(15 * alpha))
        gdraw.ellipse([width - 160 - r // 2, -260 - r // 2, width - 160 + r // 2, -260 + r // 2], fill=col)
    from PIL import ImageChops

    return ImageChops.add(img, glow)


def panel(draw, box, fill=PANEL, outline=LINE, radius=18, width=2):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def chip(draw, xy, text: str, fnt, fg=DEEP, bg=GOLD, pad_x=12, pad_y=5):
    x, y = xy
    w = int(draw.textlength(text, font=fnt)) + pad_x * 2
    h = fnt.size + pad_y * 2 + 4
    draw.rounded_rectangle([x, y, x + w, y + h], radius=h // 2, fill=bg)
    draw.text((x + pad_x, y + pad_y), text, font=fnt, fill=fg)
    return w, h


def draw_character(draw, cx: float, base_y: float, scale: float = 1.0, alpha_op: float = 1.0, pose: str = "present"):
    """Tiny procedural cutout character (head, torso, arms, legs) - no images."""
    def mix(colour):
        return tuple(int(BG_TOP[i] + (colour[i] - BG_TOP[i]) * alpha_op) for i in range(3))

    skin = mix((236, 205, 172))
    outfit = mix((64, 132, 138))
    outfit_d = mix((44, 96, 104))
    hair = mix((52, 38, 32))
    s = scale
    cx = float(cx)
    base_y = float(base_y)
    head_r = 30 * s
    head_cy = base_y - 196 * s
    # legs
    for dx in (-16, 16):
        draw.rounded_rectangle([cx + dx * s - 9 * s, base_y - 72 * s, cx + dx * s + 9 * s, base_y], radius=8,
                               fill=outfit_d)
    # torso
    draw.rounded_rectangle([cx - 40 * s, base_y - 168 * s, cx + 40 * s, base_y - 62 * s], radius=18 * s, fill=outfit)
    # arms
    if pose == "wave":
        draw.line([cx + 32 * s, base_y - 150 * s, cx + 74 * s, base_y - 236 * s], fill=skin, width=int(15 * s))
        draw.ellipse([cx + 64 * s - 11 * s, base_y - 246 * s - 11 * s, cx + 64 * s + 11 * s, base_y - 246 * s + 11 * s],
                     fill=skin)
    else:
        draw.line([cx + 32 * s, base_y - 150 * s, cx + 78 * s, base_y - 122 * s], fill=skin, width=int(15 * s))
        draw.ellipse([cx + 78 * s - 10 * s, base_y - 122 * s - 10 * s, cx + 78 * s + 10 * s, base_y - 122 * s + 10 * s],
                     fill=skin)
    draw.line([cx - 32 * s, base_y - 150 * s, cx - 66 * s, base_y - 102 * s], fill=skin, width=int(15 * s))
    # head + hair
    draw.ellipse([cx - head_r, head_cy - head_r, cx + head_r, head_cy + head_r], fill=skin)
    draw.pieslice([cx - head_r, head_cy - head_r, cx + head_r, head_cy + head_r], 180, 360, fill=hair)
    eye_y = head_cy + 2 * s
    for dx in (-11, 11):
        draw.ellipse([cx + dx * s - 3 * s, eye_y - 3 * s, cx + dx * s + 3 * s, eye_y + 3 * s], fill=mix((42, 32, 28)))
    draw.arc([cx - 11 * s, head_cy + 6 * s, cx + 11 * s, head_cy + 20 * s], 20, 160, fill=mix((120, 60, 50)),
             width=max(2, int(3 * s)))


# ---------------------------------------------------------------------------
# Scene renderers
# ---------------------------------------------------------------------------

class FrameRenderer:
    def __init__(self, it: ab.Item, scenes: list[dict], width: int, height: int):
        self.it = it
        self.scenes = scenes
        self.width = width
        self.height = height
        self.total = scenes[-1]["end"]
        self.background = make_background(width, height)
        self.terminal_lines = self._terminal_lines()

    def _terminal_lines(self) -> list[str]:
        if self.it.slug == "move-a-character-in-studio":
            return [
                'PS> Set-Location "C:\\abundance india\\abundance-motion-studio"',
                "PS> Copy-Item academy\\examples\\character-walk.json projects\\academy_character_walk.json",
                "PS> & $py scripts\\studio_ui.py projects\\academy_character_walk.json",
                "AMS UI -> http://127.0.0.1:8770  (projects/academy_character_walk.json)",
            ]
        return [
            f"# {self.scenes[1]['action']}" if len(self.scenes) > 1 else "# demo",
            f"# expected: {self.scenes[1]['expected']}" if len(self.scenes) > 1 else "# expected",
        ]

    def kind_for(self, scene: dict) -> str:
        order = ("title", "terminal", "studio", "scrub", "keyframe", "workflow", "final")
        idx = scene["index"]
        if idx < len(order) and len(self.scenes) == len(order):
            return order[idx]
        if idx == 0:
            return "title"
        if idx == len(self.scenes) - 1:
            return "final"
        return "cards"

    def render(self, t: float):
        from PIL import Image, ImageDraw

        img = self.background.copy()
        draw = ImageDraw.Draw(img)
        scene = self.scenes[-1]
        for item in self.scenes:
            if item["start"] <= t < item["end"]:
                scene = item
                break
        p = max(0.0, min(1.0, (t - scene["start"]) / max(1, scene["end"] - scene["start"])))
        self._chrome(draw, scene, t)
        kind = self.kind_for(scene)
        getattr(self, f"_scene_{kind}")(draw, scene, p)
        self._caption(draw, scene, p)
        if (self.width, self.height) != (WIDTH, HEIGHT):
            img = img.resize((self.width, self.height))
        return img

    # -- shared chrome -----------------------------------------------------
    def _chrome(self, draw, scene: dict, t: float):
        W = self.width
        draw.rectangle([0, 0, W, 6], fill=(35, 27, 21))
        pct = min(1.0, max(0.0, t / max(1, self.total)))
        draw.rectangle([0, 0, int(W * pct), 6], fill=GOLD)
        draw.text((64, 30), "AMS ACADEMY  \u00b7  STUDIO TUTORIAL", font=font("sans_bold", 15), fill=GOLD)
        draw.text((W - 64 - 12, 30), f"{scene['index'] + 1:02d} / {len(self.scenes):02d}   {clock_text(t)} / {clock_text(self.total)}",
                  font=font("mono", 15), fill=MUTED)

    def _caption(self, draw, scene: dict, p: float):
        W = self.width
        box = [64, 566, W - 64, 684]
        panel(draw, box, fill=PANEL2, outline=LINE, radius=16)
        draw.rounded_rectangle([64, 566, 70, 684], radius=3, fill=GOLD)
        label = f"SCENE {scene['index'] + 1:02d}  \u00b7  {scene['panel'].upper()}"
        draw.text((92, 578), label, font=font("sans_bold", 14), fill=GOLD)
        draw_wrapped(draw, (92, 602), scene["narration"], font("sans", 21), INK, W - 190, 28, max_lines=2)

    # -- scenes ------------------------------------------------------------
    def _scene_title(self, draw, scene: dict, p: float):
        W = self.width
        title = self.it.title
        lines = wrap_text(draw, title, font("serif_bold", 46), 760)
        y = 96
        for line in lines[:2]:
            draw.text((360, y), line, font=font("serif_bold", 46), fill=INK)
            y += 58
        subtitle = "X = 100 se 500 tak  \u00b7  1080\u00d71920 @ 30 fps  \u00b7  4 s (120 frames)"
        draw.text((362, y + 10), subtitle, font=font("sans", 21), fill=SUB)
        chip(draw, (362, y + 58), "keyframes", font("sans_bold", 15))
        chip(draw, (362 + 122, y + 58), "ease: linear", font("sans_bold", 15), bg=(44, 36, 27), fg=GOLD2)
        chip(draw, (362 + 270, y + 58), "Pillow + JSON", font("sans_bold", 15), bg=(44, 36, 27), fg=GOLD2)
        # track + animated character
        base_y = 508
        draw.line([(120, base_y), (W - 120, base_y)], fill=LINE, width=3)
        for tick, label in ((160, "x=100"), (560, "x=300"), (980, "x=500")):
            draw.line([(tick, base_y - 8), (tick, base_y + 8)], fill=GOLD, width=3)
            draw.text((tick - 26, base_y + 14), label, font=font("mono", 15), fill=MUTED)
        cx = 180 + 800 * p
        fade = min(1.0, p / 0.15, (1.0 - p) / 0.12 if p > 0.88 else 1.0)
        draw_character(draw, cx, base_y - 4, 0.78, max(0.08, fade))

    def _scene_terminal(self, draw, scene: dict, p: float):
        box = [130, 84, 1150, 530]
        draw.rounded_rectangle([box[0] + 8, box[1] + 10, box[2] + 8, box[3] + 10], radius=18, fill=SHADOW)
        panel(draw, box, fill=(13, 12, 11), outline=LINE, radius=18)
        draw.rounded_rectangle([box[0], box[1], box[2], box[1] + 44], radius=18, fill=(30, 25, 21))
        draw.rectangle([box[0], box[1] + 24, box[2], box[1] + 44], fill=(30, 25, 21))
        for i, col in enumerate(((214, 96, 80), (214, 168, 78), (110, 176, 110))):
            draw.ellipse([box[0] + 22 + i * 24, box[1] + 15, box[0] + 36 + i * 24, box[1] + 29], fill=col)
        draw.text((box[0] + 108, box[1] + 12), "Windows PowerShell  \u00b7  AMS Studio", font=font("mono", 16), fill=MUTED)
        lines = self.terminal_lines
        total_chars = sum(len(x) for x in lines)
        reveal = int(min(1.0, p / 0.82) * total_chars)
        y = box[1] + 74
        fnt = font("mono", 21)
        for line in lines:
            if reveal <= 0:
                break
            shown = line[:reveal]
            reveal -= len(line)
            colour = GOLD2 if shown.startswith("AMS UI") else (INK if shown.startswith("PS>") else SUB)
            draw.text((box[0] + 30, y), shown, font=fnt, fill=colour)
            y += 42
        if int(p * 8) % 2 == 0:
            last = ""
            reveal2 = int(min(1.0, p / 0.82) * total_chars)
            for line in lines:
                if reveal2 <= len(line):
                    last = line[:max(0, reveal2)]
                    break
                reveal2 -= len(line)
            if y <= box[3] - 20:
                draw.rectangle([box[0] + 32 + draw.textlength(last, font=fnt) + 4, y - 26,
                                box[0] + 44 + draw.textlength(last, font=fnt) + 4, y + 2], fill=GOLD)
        if p > 0.84:
            chip(draw, (box[0] + 30, box[3] - 58), "Studio server ready -> open http://127.0.0.1:8770",
                 font("sans_bold", 17), fg=DEEP, bg=GREEN)

    def _scene_studio(self, draw, scene: dict, p: float):
        # left: Scenes
        panel(draw, [64, 84, 320, 530])
        draw.text((88, 104), "SCENES", font=font("sans_bold", 15), fill=GOLD)
        panel(draw, [86, 140, 298, 206], fill=(52, 40, 26), outline=GOLD, radius=12)
        draw.text((106, 154), "walk", font=font("sans_bold", 22), fill=GOLD2)
        draw.text((106, 182), "ad_scene \u00b7 4.0 s", font=font("mono", 13), fill=MUTED)
        draw.text((106, 240), "Scene 1 of 1", font=font("sans", 15), fill=MUTED)
        # center: viewer
        panel(draw, [344, 84, 920, 530], fill=(20, 16, 14))
        draw.text((368, 104), "VIEWER", font=font("sans_bold", 15), fill=GOLD)
        vbox = [392, 136, 872, 508]
        draw.rounded_rectangle(vbox, radius=14, fill=(27, 20, 16), outline=LINE, width=2)
        draw.text((vbox[0] + 22, vbox[1] + 14), "WALK ACROSS THE FRAME.", font=font("serif_bold", 24), fill=GOLD2)
        draw.text((vbox[0] + 22, vbox[1] + 46), "x = 100 se 500 tak, 2.5 s mein", font=font("sans", 16), fill=SUB)
        draw.line([(vbox[0] + 20, 470), (vbox[2] - 20, 470)], fill=LINE, width=2)
        cx = vbox[0] + 110 + (vbox[2] - vbox[0] - 250) * (0.5 + 0.08 * math.sin(p * 6))
        draw_character(draw, cx, 462, 0.88, 1.0)
        # highlight box (dashed overlay)
        for x0 in range(int(cx - 74), int(cx + 98), 14):
            draw.line([(x0, 274), (min(x0 + 8, cx + 98), 274)], fill=GOLD, width=2)
            draw.line([(x0, 462), (min(x0 + 8, cx + 98), 462)], fill=GOLD, width=2)
        draw.text((vbox[0] + 18, vbox[3] - 28), "frame preview + dashed rig overlay", font=font("mono", 13), fill=MUTED)
        # right: inspector
        panel(draw, [944, 84, 1216, 530])
        draw.text((968, 104), "INSPECTOR \u00b7 ELEMENT", font=font("sans_bold", 15), fill=GOLD)
        panel(draw, [966, 140, 1194, 198], fill=PANEL2, outline=GOLD if p > 0.35 else LINE, radius=10)
        draw.text((980, 150), "4  rig \u00b7 chr_sample_01", font=font("mono", 15), fill=GOLD2)
        draw.text((980, 172), "present / smile", font=font("mono", 13), fill=MUTED)
        rows = [("pose", "present"), ("expression", "smile"), ("x (base)", "100"), ("ease", '"linear"')]
        y = 224
        for label, value in rows:
            draw.text((970, y), label, font=font("sans", 15), fill=MUTED)
            panel(draw, [966, y + 24, 1194, y + 62], fill=DEEP, outline=LINE, radius=8, width=1)
            draw.text((980, y + 32), value, font=font("mono", 16), fill=INK)
            y += 72
        if p > 0.3:
            chip(draw, (966, 500), "rig selected  \u00b7  Validate ready", font("sans_bold", 13), fg=DEEP, bg=GOLD)

    def _scene_scrub(self, draw, scene: dict, p: float):
        draw.text((64, 84), "TIME SLIDER: KEYFRAMES SE POSITION", font=font("sans_bold", 16), fill=GOLD)
        # scene time runs 0..4; scrub key moments 0.25 -> 1.50 -> 2.75
        t_keys = (0.25, 1.50, 2.75)
        idx = min(2, int(p * 3))
        local = (p * 3) - idx
        t = t_keys[idx] + ((t_keys[idx + 1] if idx < 2 else t_keys[idx]) - t_keys[idx]) * min(1.0, local * 1.15) if idx < 2 else 2.75
        if t <= 0.25:
            x = 100.0
        elif t >= 2.75:
            x = 500.0
        else:
            x = 100.0 + 400.0 * (t - 0.25) / 2.5
        alpha = min(1.0, (t - 0.25) / 0.25 + 0.02, max(0.0, (4.0 - t) / 0.3 + 0.3))
        box = [64, 120, 1216, 530]
        panel(draw, box, fill=(22, 17, 14))
        draw.line([(150, 440), (1130, 440)], fill=LINE, width=3)
        for kt, label in ((0.25, "t 0.25 \u2192 x 100"), (1.50, "t 1.50 \u2192 x 300"), (2.75, "t 2.75 \u2192 x 500")):
            px = 170 + (kt / 4.0) * 940
            draw.line([(px, 430), (px, 450)], fill=GOLD, width=3)
            draw.text((px - 62, 466), label, font=font("mono", 15), fill=MUTED)
        cx = 170 + ((x - 50) / 700.0) * 940
        draw_character(draw, cx, 436, 0.95, max(0.1, min(1.0, alpha)))
        # readout + timeline
        panel(draw, [64, 148, 330, 232], fill=DEEP, outline=LINE, radius=12)
        draw.text((84, 160), f"t = {t:5.2f} s", font=font("mono", 24), fill=GOLD2)
        draw.text((84, 194), f"x = {x:5.1f} px   alpha = {alpha:.2f}", font=font("mono", 17), fill=SUB)
        track_y = 86
        draw.line([(64, track_y + 10), (1216, track_y + 10)], fill=LINE, width=2)
        for kt in (0.25, 2.75):
            px = 64 + (kt / 4.0) * 1152
            draw.rectangle([px - 2, track_y, px + 2, track_y + 20], fill=GOLD)
            draw.text((px - 16, track_y - 24), f"{kt:.2f}", font=font("mono", 13), fill=MUTED)
        cur = 64 + (t / 4.0) * 1152
        draw.ellipse([cur - 9, track_y + 1, cur + 9, track_y + 19], fill=GOLD2)
        draw.text((640, 110), "ease: linear  \u00b7  constant 160 design px/s", font=font("sans", 17), fill=SUB)

    def _scene_keyframe(self, draw, scene: dict, p: float):
        edited = p > 0.36
        end = 650.0 if edited else 500.0
        t = 1.5 + 0.625 * max(0.0, (p - 0.5) / 0.5) if p > 0.5 else 1.5
        x = 100.0 + (end - 100.0) * (t - 0.25) / 2.5
        draw.text((64, 84), "KEYFRAMES: FORM EDIT + INSTANT RE-SCRUB", font=font("sans_bold", 16), fill=GOLD)
        # left: chips + form
        panel(draw, [64, 120, 560, 530])
        draw.text((88, 140), "rig \u00b7 keyframes.x", font=font("mono", 17), fill=GOLD2)
        chip(draw, (88, 178), "0.25s  \u00b7  100", font("mono_bold", 17), bg=(44, 36, 27), fg=SUB)
        chip(draw, (88, 226), "2.75s  \u00b7  " + ("650" if edited else "500"), font("mono_bold", 17),
             bg=GOLD if edited else (44, 36, 27), fg=DEEP if edited else SUB)
        form = [("prop", "x"), ("time", "2.75"), ("value", "650" if edited else "500")]
        y = 300
        for label, value in form:
            draw.text((88, y), label, font=font("sans", 17), fill=MUTED)
            panel(draw, [170, y - 8, 430, y + 34], fill=DEEP, outline=GOLD if (edited and label == "value") else LINE,
                  radius=8, width=2 if (edited and label == "value") else 1)
            draw.text((186, y - 1), value, font=font("mono", 20), fill=INK)
            y += 56
        chip(draw, (170, 474), "Set key", font("mono_bold", 18), bg=GOLD, fg=DEEP)
        draw.text((292, 480), "purana 2.75s 500 chip replace", font=font("sans", 15), fill=MUTED)
        # right: graph
        panel(draw, [590, 120, 1216, 530], fill=(18, 14, 12))
        gx0, gy0, gx1, gy1 = 640, 170, 1170, 460
        draw.line([(gx0, gy1), (gx1, gy1)], fill=LINE, width=2)
        draw.line([(gx0, gy0), (gx0, gy1)], fill=LINE, width=2)
        draw.text((gx0, gy0 - 28), "x(t) = 100 + (end - 100) \u00d7 u", font=font("mono", 16), fill=SUB)
        def map_pt(tt, xx):
            return (gx0 + (tt / 4.0) * (gx1 - gx0), gy1 - ((xx - 50) / 700.0) * (gy1 - gy0))
        a = map_pt(0.25, 100)
        b = map_pt(2.75, end)
        draw.line([a, b], fill=GOLD, width=5)
        for pt, label in ((a, "0.25, 100"), (b, f"2.75, {int(end)}")):
            draw.ellipse([pt[0] - 8, pt[1] - 8, pt[0] + 8, pt[1] + 8], fill=GOLD2)
            draw.text((pt[0] + 12, pt[1] - 24), label, font=font("mono", 15), fill=SUB)
        cur = map_pt(t, x)
        draw.line([(cur[0], gy1), cur], fill=(90, 72, 46), width=2)
        draw.ellipse([cur[0] - 11, cur[1] - 11, cur[0] + 11, cur[1] + 11], fill=INK)
        draw.ellipse([cur[0] - 4, cur[1] - 4, cur[0] + 4, cur[1] + 4], fill=DEEP)
        draw.text((640, 488), f"t = {t:.3f} s   ->   x = {x:.1f} px", font=font("mono_bold", 22), fill=GOLD2)

    def _scene_workflow(self, draw, scene: dict, p: float):
        steps = [
            ("Validate", "valid OK", "schema + ranges"),
            ("Save JSON", "saved OK", "projects/academy_character_walk.json"),
            ("Render Draft", "540\u00d7960 draft", "academy_character_walk_draft.mp4"),
        ]
        draw.text((64, 84), "VALIDATE  \u2192  SAVE  \u2192  RENDER DRAFT", font=font("sans_bold", 16), fill=GOLD)
        active = min(len(steps) - 1, int(p * len(steps)))
        y = 128
        for i, (name, status, detail) in enumerate(steps):
            lit = i <= active
            panel(draw, [64, y, 760, y + 104], fill=(45, 34, 20) if lit else PANEL, outline=GOLD if lit else LINE,
                  radius=14, width=2 if lit else 1)
            draw.text((92, y + 22), f"{i + 1}. {name}", font=font("sans_bold", 26), fill=GOLD2 if lit else MUTED)
            draw.text((92, y + 60), detail, font=font("mono", 16), fill=SUB if lit else MUTED)
            if lit:
                chip(draw, (600, y + 34), status, font("sans_bold", 17), fg=DEEP, bg=GREEN)
            y += 122
        # draft preview card
        panel(draw, [800, 128, 1216, 530], fill=(20, 16, 14))
        draw.text((824, 148), "RENDER OUTPUT \u00b7 DRAFT", font=font("sans_bold", 15), fill=GOLD)
        prog = min(1.0, p / 0.72)
        draw.rounded_rectangle([824, 186, 1192, 206], radius=10, fill=DEEP, outline=LINE, width=1)
        draw.rounded_rectangle([824, 186, 824 + int(368 * prog), 206], radius=10, fill=GOLD)
        draw.text((824, 218), f"{int(prog * 100):03d}%   \u00b7   540\u00d7960 @ 30 fps", font=font("mono", 16), fill=SUB)
        vbox = [886, 262, 1130, 500]
        draw.rounded_rectangle(vbox, radius=12, fill=(27, 20, 16), outline=LINE, width=2)
        cx = vbox[0] + 60 + (vbox[2] - vbox[0] - 120) * (0.15 + 0.7 * prog)
        draw_character(draw, cx, 494, 0.62, 1.0)
        draw.text((824, 504), "Done: academy_character_walk_draft.mp4" if p > 0.82 else "Rendering draft frames ...",
                  font=font("mono", 14), fill=GREEN if p > 0.82 else MUTED)

    def _scene_final(self, draw, scene: dict, p: float):
        draw.text((64, 84), "RENDER FINAL: 1080\u00d71920 @ 30 FPS", font=font("sans_bold", 16), fill=GOLD)
        panel(draw, [64, 124, 720, 530], fill=(20, 16, 14))
        prog = min(1.0, p / 0.78)
        frames = int(round(prog * 120))
        draw.text((92, 148), f"RENDER FINAL  \u00b7  {int(prog * 100):03d}%", font=font("sans_bold", 26), fill=GOLD2)
        draw.rounded_rectangle([92, 200, 692, 228], radius=12, fill=DEEP, outline=LINE, width=2)
        draw.rounded_rectangle([92, 200, 92 + int(600 * prog), 228], radius=12, fill=GOLD)
        draw.text((92, 246), f"frames {frames:03d} / 120   \u00b7   duration 4.0 s   \u00b7   overlap_frames 0",
                  font=font("mono", 18), fill=SUB)
        rows = [("output", "output/academy_character_walk_final/"), ("video", "character_walk.mp4"),
                ("report", "character_walk.report.json"), ("status", "PASS" if prog >= 1 else "rendering ...")]
        y = 310
        for key, value in rows:
            draw.text((92, y), key, font=font("sans_bold", 17), fill=MUTED)
            draw.text((220, y), value, font=font("mono", 18), fill=GREEN if (key == "status" and prog >= 1) else INK)
            y += 44
        # final preview
        panel(draw, [760, 124, 1216, 530], fill=(20, 16, 14))
        draw.text((784, 144), "FINAL PREVIEW  \u00b7  9:16", font=font("sans_bold", 15), fill=GOLD)
        vbox = [896, 176, 1080, 504]
        draw.rounded_rectangle(vbox, radius=12, fill=(27, 20, 16), outline=GOLD if prog >= 1 else LINE, width=2)
        draw.text((vbox[0] + 16, vbox[1] + 16), "WALK ACROSS THE FRAME.", font=font("serif_bold", 15), fill=GOLD2)
        cx = vbox[0] + 40 + (vbox[2] - vbox[0] - 80) * (0.2 + 0.6 * prog)
        draw_character(draw, cx, 496, 0.56, 1.0)
        if prog >= 1:
            chip(draw, (996, 144), "Render PASS", font("sans_bold", 15), fg=DEEP, bg=GREEN)

    def _scene_cards(self, draw, scene: dict, p: float):
        panel(draw, [64, 96, 1216, 530], fill=PANEL2)
        draw.text((96, 124), scene["panel"].upper(), font=font("sans_bold", 17), fill=GOLD)
        draw_wrapped(draw, (96, 176), scene["action"], font("serif_bold", 38), INK, 1060, 48, max_lines=3)
        draw.text((96, 360), "EXPECTED VISUAL", font=font("sans_bold", 15), fill=GOLD)
        draw_wrapped(draw, (96, 392), scene["expected"], font("sans", 24), SUB, 1040, 34, max_lines=3)
        draw.rounded_rectangle([96, 492, 1184, 502], radius=5, fill=DEEP, outline=LINE, width=1)
        draw.rounded_rectangle([96, 492, 96 + int(1088 * p), 502], radius=5, fill=GOLD)


# ---------------------------------------------------------------------------
# Encoding
# ---------------------------------------------------------------------------

def require_ffmpeg() -> str:
    import shutil

    exe = shutil.which("ffmpeg")
    if not exe:
        raise SystemExit("ffmpeg not found on PATH; install it or run from the project environment")
    return exe


def render_tutorial(it: ab.Item, root: Path, *, fps: int = FPS, frame_limit: int | None = None,
                    log=print) -> Path:
    from PIL import Image

    try:
        import PIL  # noqa: F401
    except ImportError as exc:  # pragma: no cover
        raise SystemExit("Pillow is required for scripts/academy_video.py") from exc
    ffmpeg = require_ffmpeg()
    scenes = timeline_for(it)
    total = scenes[-1]["end"]
    out = root / MEDIA_ROOT / it.slug / "tutorial.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp.mp4")
    if tmp.exists():
        tmp.unlink()
    renderer = FrameRenderer(it, scenes, WIDTH, HEIGHT)
    frames = total * fps
    if frame_limit is not None:
        frames = min(frames, frame_limit)
    cmd = [
        ffmpeg, "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WIDTH}x{HEIGHT}", "-r", str(fps), "-i", "-",
        "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(tmp),
    ]
    started = time.time()
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for idx in range(frames):
            t = idx / fps
            img = renderer.render(t)
            proc.stdin.write(img.tobytes())
            if idx and idx % (fps * 20) == 0:
                log(f"  {it.slug}: {idx}/{frames} frames ({time.time() - started:.1f} s)")
        proc.stdin.close()
        stderr = proc.stderr.read().decode("utf-8", "replace") if proc.stderr else ""
        code = proc.wait()
    except Exception:
        proc.kill()
        raise
    if code != 0:
        if tmp.exists():
            tmp.unlink()
        raise SystemExit(f"ffmpeg failed ({code}): {stderr.strip()}")
    if tmp.exists():
        tmp.replace(out)
    log(f"Rendered {it.slug}: {frames} frames, {total} s @ {fps} fps -> {out.relative_to(root).as_posix()} "
        f"({out.stat().st_size / (1024 * 1024):.2f} MB, {time.time() - started:.1f} s)")
    return out


def probe_duration(path: Path) -> float:
    import shutil

    exe = shutil.which("ffprobe")
    if not exe:
        raise SystemExit("ffprobe not found on PATH")
    proc = subprocess.run(
        [exe, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True, timeout=60,
    )
    if proc.returncode != 0:
        raise SystemExit(f"ffprobe failed for {path}: {proc.stderr.strip()}")
    return float(proc.stdout.strip().splitlines()[0])


def check_tutorial(it: ab.Item, root: Path) -> list[str]:
    problems: list[str] = []
    total = int(it.fm["video_seconds"])
    path = root / MEDIA_ROOT / it.slug / "tutorial.mp4"
    if not path.is_file():
        return [f"missing video: {path.relative_to(root).as_posix()} (run scripts/academy_video.py)"]
    if path.stat().st_size < 10_000:
        problems.append(f"video too small: {path.relative_to(root).as_posix()}")
    try:
        duration = probe_duration(path)
    except (SystemExit, ValueError) as exc:
        return problems + [f"cannot probe {path.name}: {exc}"]
    if abs(duration - total) > 0.6:
        problems.append(f"{path.name}: duration {duration:.2f}s does not match video_seconds {total}s")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="academy_video.py",
        description="A4 tutorial video production pipeline (procedural Pillow frames -> H.264 MP4).",
    )
    parser.add_argument("--root", default=str(ROOT), help="repository root (default: repo containing this script)")
    parser.add_argument("--tutorial", action="append", default=[], help="tutorial slug (repeatable; default: all recorded)")
    parser.add_argument("--check", action="store_true", help="verify existing media artifacts only (writes nothing)")
    parser.add_argument("--frame-limit", type=int, default=None, help="debug: stop after N frames")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    canon = ab.load_canonical(root)
    tutorials = [it for it in canon.of_type("tutorial") if it.fm.get("video_status") == "recorded"]
    if args.tutorial:
        wanted = set(args.tutorial)
        tutorials = [it for it in canon.of_type("tutorial") if it.slug in wanted]
        missing = wanted - {it.slug for it in tutorials}
        if missing:
            raise SystemExit(f"unknown tutorial slug(s): {', '.join(sorted(missing))}")
    if not tutorials:
        print("No recorded tutorials (video_status: recorded) - nothing to build.")
        return 0
    log = (lambda *a, **k: None) if args.quiet else print
    if args.check:
        problems: list[str] = []
        for it in tutorials:
            if it.fm.get("video_status") != "recorded":
                continue
            problems += check_tutorial(it, root)
        if problems:
            print("Academy video check failed:", file=sys.stderr)
            for line in problems:
                print(f"  {line}", file=sys.stderr)
            return 1
        print(f"Academy video check OK: {len([it for it in tutorials if it.fm.get('video_status') == 'recorded'])} recorded tutorial video(s) match canonical narration")
        return 0
    for it in tutorials:
        if it.fm.get("video_status") != "recorded":
            log(f"Skipping {it.slug}: video_status is {it.fm.get('video_status')!r}")
            continue
        try:
            timeline_for(it)
        except ValueError as exc:
            raise SystemExit(str(exc))
        render_tutorial(it, root, frame_limit=args.frame_limit, log=log)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
