from __future__ import annotations
import math
from typing import List, Tuple, Optional

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

from .timeline import Segment


# ---------- 颜色 ----------
BG = (8, 9, 12)
IVORY = (235, 230, 220)
COPPER = (184, 115, 51)
COPPER_LIGHT = (228, 172, 104)
GOLD = (212, 175, 55)
BLUE = (64, 156, 255)
BLUE_SOFT = (110, 180, 255)


def _ease_in_out(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def _font(size: int, bold: bool = False):
    candidates = [
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
    ]
    for p in candidates:
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            continue
    return ImageFont.load_default()


def _draw_glow_text(
    draw: ImageDraw.ImageDraw,
    xy: Tuple[float, float],
    text: str,
    font,
    fill: Tuple[int, int, int],
    alpha: float = 1.0,
    anchor: str = "mm",
):
    if alpha <= 0:
        return
    a = int(255 * _clamp01(alpha))
    # 简单光晕：偏移绘制低透明度副本
    for dx, dy, k in [(2, 2, 0.25), (0, 0, 1.0)]:
        col = tuple(min(255, int(c * (0.6 + 0.4 * k))) for c in fill) + (a,)
        draw.text((xy[0] + dx, xy[1] + dy), text, font=font, fill=col, anchor=anchor)


# ---------- 晶格生成（确定性） ----------
def _lattice_points(width: int, height: int, t: float) -> List[Tuple[float, float]]:
    """
    简化金属晶格：二维点阵 + 轻微透视偏移。
    铜离子核心在格点附近做极小幅度热振动（不参与漂移）。
    """
    pts = []
    cols, rows = 13, 7
    x0, y0 = width * 0.14, height * 0.30
    x1, y1 = width * 0.86, height * 0.72
    for j in range(rows):
        for i in range(cols):
            u = i / (cols - 1)
            v = j / (rows - 1)
            bx = x0 + (x1 - x0) * u
            by = y0 + (y1 - y0) * v
            # 六角感偏移
            if j % 2 == 1:
                bx += (x1 - x0) / (cols - 1) * 0.5
            # 热振动（确定性）
            phase = i * 0.7 + j * 1.3
            jitter_x = math.sin(t * 6.0 + phase) * 1.2
            jitter_y = math.cos(t * 5.3 + phase * 1.1) * 1.2
            pts.append((bx + jitter_x, by + jitter_y))
    return pts


# ---------- 电子轨迹（确定性） ----------
def _electron_positions(
    width: int,
    height: int,
    t: float,
    n: int = 34,
    drift_progress: float = 0.0,
) -> List[Tuple[float, float]]:
    """
    每个电子：
      x(t) = x0 + 热运动(高频小振幅) + drift_progress * drift_speed
    drift_progress 在 0..1 之间，由外部根据时间窗口计算。
    方向：drift 为负 x（电子向“左”漂移，与常规电流方向相反）。
    """
    positions = []
    for k in range(n):
        # 用确定性伪随机种子（k）而不是 random
        rx = (math.sin(k * 12.9898) * 43758.5453) % 1.0
        ry = (math.sin(k * 78.233) * 12543.123) % 1.0
        x0 = width * (0.18 + 0.64 * rx)
        y0 = height * (0.32 + 0.42 * ry)

        # 热运动：高频、小振幅、非同步
        phase_x = k * 1.7
        phase_y = k * 2.3 + 1.1
        freq = 7.0 + (k % 5) * 0.6
        thermal_x = math.sin(t * freq + phase_x) * 7.0
        thermal_y = math.cos(t * (freq * 0.9) + phase_y) * 5.0

        # 净漂移：电子向负 x 方向
        drift_px = -drift_progress * 90.0

        positions.append((x0 + thermal_x + drift_px, y0 + thermal_y))
    return positions


# ---------- 主渲染函数 ----------
def render_frame(
    timestamp: float,
    total_duration: float,
    segments: List[Segment],
    width: int = 1280,
    height: int = 720,
    draft: bool = False,
) -> Image.Image:
    """
    返回一张 RGB 图像。任意 timestamp 可独立渲染。
    """
    img = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(img, "RGBA")

    # 全局进度
    t = timestamp
    progress = _clamp01(t / max(total_duration, 1e-6))

    # 背景径向暗角 + 轻微噪点（draft 模式省略）
    if not draft:
        yy, xx = np.mgrid[0:height, 0:width]
        cx, cy = width / 2, height / 2
        dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
        vignette = np.clip(1.0 - dist / (max(width, height) * 0.72), 0.55, 1.0)[..., None]
        base = np.array(BG, dtype=np.float32)[None, None, :]
        arr = base * vignette
        # 轻微颗粒
        rng = np.random.default_rng(12345)
        noise = rng.normal(0, 1.2, (height, width, 1)).astype(np.float32)
        arr = np.clip(arr + noise, 0, 255).astype(np.uint8)
        img = Image.fromarray(arr, "RGB")
        draw = ImageDraw.Draw(img, "RGBA")

    # ---------- 阶段窗口 ----------
    # 0-3s 靠近导线 / 3-5.2 晶格 / 5.2-7.6 电子 / 7.6-9.4 电压 / 9.4-11.4 漂移 / 11.4+ 拉远与结论
    zoom = _ease_in_out(_clamp01(t / 3.0))          # 0→1
    reveal = _ease_in_out(_clamp01((t - 2.2) / 1.4))  # 透明化
    lattice_alpha = _ease_in_out(_clamp01((t - 2.6) / 1.0))
    electron_alpha = _ease_in_out(_clamp01((t - 4.6) / 1.0))
    field_alpha = _ease_in_out(_clamp01((t - 7.4) / 0.8))
    drift_alpha = _ease_in_out(_clamp01((t - 9.2) / 0.9))
    pullback = _ease_in_out(_clamp01((t - 11.2) / 2.2))

    # ---------- 导线几何 ----------
    wire_y = height * 0.52
    wire_h = height * 0.16 * (1.0 - 0.55 * reveal) * (1.0 - 0.7 * pullback)
    wire_h = max(wire_h, height * 0.04)
    x0 = width * 0.08
    x1 = width * 0.92

    # 导线外壁
    if pullback < 1:
        # 拉远前：导线占据画面；拉远后变成细线
        copper_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        cd = ImageDraw.Draw(copper_layer)
        # 金属高光渐变（用多条横线近似）
        for dy in range(-int(wire_h), int(wire_h), 2):
            ratio = 1 - abs(dy) / max(wire_h, 1)
            col = tuple(
                int(COPPER[i] * (0.35 + 0.65 * ratio) + COPPER_LIGHT[i] * (0.15 * ratio))
                for i in range(3)
            )
            cd.line([(x0, wire_y + dy), (x1, wire_y + dy)], fill=col + (255,), width=2)
        # 端面
        cd.ellipse(
            [x0 - 12, wire_y - wire_h, x0 + 12, wire_y + wire_h],
            fill=(120, 70, 35, 255),
        )
        cd.ellipse(
            [x1 - 12, wire_y - wire_h, x1 + 12, wire_y + wire_h],
            fill=(120, 70, 35, 255),
        )
        copper_layer = copper_layer.filter(ImageFilter.GaussianBlur(0.6 if draft else 1.2))
        img.paste(copper_layer, (0, 0), copper_layer)

    # 导线内部透明区域
    inner_x0 = x0 + 20
    inner_x1 = x1 - 20
    inner_y0 = wire_y - wire_h * 0.82
    inner_y1 = wire_y + wire_h * 0.82
    if inner_y1 > inner_y0 + 4:
        draw.rectangle(
            [inner_x0, inner_y0, inner_x1, inner_y1],
            fill=(10, 14, 22, int(230 * reveal)),
        )

    # ---------- 晶格 ----------
    if lattice_alpha > 0.01:
        pts = _lattice_points(width, height, t)
        ion_r = 3.2 if not draft else 2.0
        for (px, py) in pts:
            # 铜离子核心：暖金圆点 + 微弱光晕
            a = int(235 * lattice_alpha)
            draw.ellipse(
                [px - ion_r * 2.2, py - ion_r * 2.2, px + ion_r * 2.2, py + ion_r * 2.2],
                fill=(COPPER_LIGHT[0], COPPER_LIGHT[1], COPPER_LIGHT[2], int(a * 0.18)),
            )
            draw.ellipse(
                [px - ion_r, py - ion_r, px + ion_r, py + ion_r],
                fill=(COPPER_LIGHT[0], COPPER_LIGHT[1], COPPER_LIGHT[2], a),
            )
            # 离子符号 +
            if not draft and ion_r > 2.5:
                f = _font(9, bold=True)
                draw.text((px, py - 0.5), "+", font=f, fill=(60, 30, 10, a), anchor="mm")

        # 晶格连线（极淡）
        if not draft and len(pts) > 1:
            line_alpha = int(28 * lattice_alpha)
            # 只连相邻点，避免 O(n²)
            cols, rows = 13, 7
            for j in range(rows):
                for i in range(cols):
                    idx = j * cols + i
                    if i + 1 < cols:
                        p1, p2 = pts[idx], pts[idx + 1]
                        draw.line([p1, p2], fill=(180, 140, 80, line_alpha), width=1)
                    if j + 1 < rows:
                        p1, p2 = pts[idx], pts[idx + cols]
                        draw.line([p1, p2], fill=(180, 140, 80, line_alpha), width=1)

    # ---------- 电子 ----------
    if electron_alpha > 0.01:
        drift_progress = _ease_in_out(_clamp01((t - 9.2) / 1.8))
        positions = _electron_positions(width, height, t, n=34, drift_progress=drift_progress)
        for k, (ex, ey) in enumerate(positions):
            a = int(230 * electron_alpha)
            # 电子拖尾（漂移阶段更明显）
            trail = drift_alpha * 14.0
            if trail > 1 and not draft:
                draw.line(
                    [(ex, ey), (ex + trail, ey + math.sin(t * 8 + k) * 1.5)],
                    fill=(BLUE[0], BLUE[1], BLUE[2], int(a * 0.25)),
                    width=2,
                )
            # 光晕
            draw.ellipse(
                [ex - 7, ey - 7, ex + 7, ey + 7],
                fill=(BLUE[0], BLUE[1], BLUE[2], int(a * 0.16)),
            )
            # 核心
            draw.ellipse(
                [ex - 2.6, ey - 2.6, ex + 2.6, ey + 2.6],
                fill=(BLUE_SOFT[0], BLUE_SOFT[1], BLUE_SOFT[2], a),
            )
            # 负号
            if not draft and electron_alpha > 0.5:
                f = _font(8, bold=True)
                draw.text((ex, ey - 0.5), "−", font=f, fill=(10, 30, 60, a), anchor="mm")

    # ---------- 电压 / 电场指示 ----------
    if field_alpha > 0.01:
        # 电池符号在导线左端上方
        bat_x = x0 + 55
        bat_y = wire_y - wire_h - 46
        a = int(230 * field_alpha)
        draw.rounded_rectangle(
            [bat_x - 26, bat_y - 12, bat_x + 26, bat_y + 12],
            radius=5,
            outline=(GOLD[0], GOLD[1], GOLD[2], a),
            width=2,
        )
        draw.line(
            [(bat_x - 8, bat_y - 18), (bat_x - 8, bat_y + 18)],
            fill=(GOLD[0], GOLD[1], GOLD[2], a),
            width=2,
        )
        draw.line(
            [(bat_x + 8, bat_y - 10), (bat_x + 8, bat_y + 10)],
            fill=(GOLD[0], GOLD[1], GOLD[2], a),
            width=4,
        )
        f_small = _font(18, bold=True)
        draw.text(
            (bat_x, bat_y - 34),
            "VOLTAGE",
            font=f_small,
            fill=(GOLD[0], GOLD[1], GOLD[2], int(255 * field_alpha)),
            anchor="mm",
        )

        # 电场箭头（指向电子漂移反方向 = 常规电流方向：向右）
        if drift_alpha > 0.01:
            arrow_alpha = int(200 * drift_alpha)
            y = wire_y - wire_h * 0.45
            for x in np.linspace(inner_x0 + 60, inner_x1 - 120, 5):
                x = float(x)
                draw.line(
                    [(x, y), (x + 46, y)],
                    fill=(GOLD[0], GOLD[1], GOLD[2], arrow_alpha),
                    width=2,
                )
                draw.polygon(
                    [(x + 46, y), (x + 36, y - 5), (x + 36, y + 5)],
                    fill=(GOLD[0], GOLD[1], GOLD[2], arrow_alpha),
                )
            f_tiny = _font(16, bold=True)
            draw.text(
                (inner_x0 + 60, y - 22),
                "CONVENTIONAL CURRENT  →",
                font=f_tiny,
                fill=(GOLD[0], GOLD[1], GOLD[2], int(220 * drift_alpha)),
                anchor="lm",
            )
            # 电子漂移方向提示（向左）
            draw.text(
                (inner_x0 + 60, y + 22),
                "←  ELECTRON DRIFT",
                font=f_tiny,
                fill=(BLUE_SOFT[0], BLUE_SOFT[1], BLUE_SOFT[2], int(220 * drift_alpha)),
                anchor="lm",
            )

    # ---------- 关键词叠加 ----------
    for seg in segments:
        if seg.keyword and seg.start <= t <= seg.end:
            local = _clamp01((t - seg.start) / 0.55)
            local_out = _clamp01((seg.end - t) / 0.55)
            a = _ease_in_out(min(local, local_out))
            if a <= 0.01:
                continue
            scale = 0.92 + 0.08 * _ease_in_out(local)
            tracking = 1.0 + 2.0 * (1 - _ease_in_out(local))
            color = GOLD if seg.keyword_color == "gold" else BLUE
            f = _font(int(34 * scale), bold=True)
            # 手动 tracking：逐字符绘制
            text = seg.keyword
            total_w = 0
            widths = []
            for ch in text:
                bbox = draw.textbbox((0, 0), ch, font=f)
                w = bbox[2] - bbox[0] + tracking
                widths.append(w)
                total_w += w
            x = (width - total_w) / 2
            y = height * 0.16
            for ch, w in zip(text, widths):
                _draw_glow_text(draw, (x, y), ch, f, color, a, anchor="lm")
                x += w

    # ---------- 字幕 ----------
    # 取当前 t 落入的 narration 段（非 keyword 段）
    current_sub = None
    for seg in segments:
        if not seg.keyword and seg.start <= t <= seg.end and seg.subtitle_hi:
            current_sub = seg
            break
    if current_sub is not None:
        f_sub = _font(30, bold=False)
        hi = current_sub.subtitle_hi
        en = current_sub.subtitle_en
        # 自动换行
        max_w = width - 120
        lines = _wrap_text(draw, hi, f_sub, max_w)
        y0 = height - 36 - len(lines) * 36
        for i, line in enumerate(lines):
            draw.text(
                (width / 2, y0 + i * 36),
                line,
                font=f_sub,
                fill=(IVORY[0], IVORY[1], IVORY[2], 235),
                anchor="mm",
            )
        if en:
            f_en = _font(21, bold=True)
            draw.text(
                (width / 2, y0 + len(lines) * 36 + 26),
                en.upper(),
                font=f_en,
                fill=(GOLD[0], GOLD[1], GOLD[2], 220),
                anchor="mm",
            )

    # ---------- 开头 / 结尾标题 ----------
    if t < 2.2:
        a = _ease_in_out(_clamp01(t / 0.8)) * _ease_in_out(_clamp01((2.2 - t) / 0.8))
        if a > 0.01:
            f_title = _font(40, bold=True)
            _draw_glow_text(
                draw, (width / 2, height * 0.20), "COPPER WIRE", f_title, GOLD, a
            )
            f_sub2 = _font(22, bold=False)
            _draw_glow_text(
                draw,
                (width / 2, height * 0.20 + 42),
                "MICROSCOPIC SCALE",
                f_sub2,
                IVORY,
                a * 0.9,
            )

    if t > total_duration - 3.0:
        a = _ease_in_out(_clamp01((t - (total_duration - 3.0)) / 1.2))
        if a > 0.01:
            f_end = _font(46, bold=True)
            _draw_glow_text(
                draw,
                (width / 2, height * 0.78),
                "ELECTRIC CURRENT",
                f_end,
                GOLD,
                a,
            )

    # ---------- 底部小字 ----------
    f_note = _font(13, bold=False)
    draw.text(
        (width - 28, height - 16),
        "Conceptual visualization — not to scale.",
        font=f_note,
        fill=(180, 175, 165, 150),
        anchor="rs",
    )

    return img


def _wrap_text(draw, text: str, font, max_width: float) -> List[str]:
    words = text.split()
    lines = []
    cur = ""
    for w in words:
        test = (cur + " " + w).strip()
        if draw.textlength(test, font=font) <= max_width:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines or [text]