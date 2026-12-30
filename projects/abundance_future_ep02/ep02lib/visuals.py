"""Episode 02 shot design: camera, baked plates, overlays and text specs.

All coordinates are on the 1080x1920 design canvas (the engine scales the
whole design to 540x960 draft or 1080x1920 final). Every asset is referenced
by its logical ID from config/asset_manifest.json; no raw paths here.
"""
from __future__ import annotations

from config import ART_DIR, HELPERS_DIR


def F(frac):
    return f"f:{frac}"


def W_(word, offset=0.0):
    return f"w:{word}:{offset}"


def cam(z0, z1, fx=None, fy=None, fx1=None, fy1=None):
    k = {"zoom": [[0, z0], ["DUR", z1]]}
    if fx is not None:
        k["focal_x"] = [[0, fx], ["DUR", fx if fx1 is None else fx1]]
    if fy is not None:
        k["focal_y"] = [[0, fy], ["DUR", fy if fy1 is None else fy1]]
    return k


def direct(asset, variant=None, camera=None, grade=None):
    return {"mode": "direct", "asset": asset, "variant": variant,
            "camera": camera or cam(1.0, 1.0), "grade": grade}


def baked(base, static=(), camera=None, decor=None):
    return {"mode": "bake", "base": base, "static": list(static),
            "camera": camera or cam(1.0, 1.0), "decor": decor}


def fg(asset, x, y, w, h, variant=None, start=0.0, end="DUR", **kw):
    out = {"asset": asset, "variant": variant, "x": x, "y": y, "w": w, "h": h,
           "start": start, "end": end}
    out.update(kw)
    return out


# static layer: (asset, variant, x, y, w, h)
def sl(asset, x, y, w, h, variant=None):
    return {"asset": asset, "variant": variant, "x": x, "y": y, "w": w, "h": h}


def _map_dot_frames(n_dir=10):
    """dot keyframes following the A->B bezier, back, then forward again."""
    import numpy as np

    def pt(u):
        p0, p1, p2 = np.array([240, 390]), np.array([420, 90]), np.array([660, 220])
        q = (1 - u) ** 2 * p0 + 2 * (1 - u) * u * p1 + u ** 2 * p2
        return float(90 + q[0] - 20), float(340 + q[1] - 20)

    xs, ys = [], []
    # 0.45 -> 2.45 A to B, hold to 3.0, return to A by 4.5, forward again by DUR
    xs.append([0.45, pt(0)[0]]); ys.append([0.45, pt(0)[1]])
    for i in range(1, n_dir + 1):
        t = 0.45 + 2.0 * i / n_dir
        px, py = pt(i / n_dir)
        xs.append([t, px]); ys.append([t, py])
    xs.append([3.0, pt(1)[0]]); ys.append([3.0, pt(1)[1]])
    for i in range(1, 6):
        t = 3.0 + 1.5 * i / 5
        px, py = pt(1 - i / 5)
        xs.append([t, px]); ys.append([t, py])
    xs.append(["DUR", pt(0.85)[0]]); ys.append(["DUR", pt(0.85)[1]])
    return xs, ys


_DOT_X, _DOT_Y = _map_dot_frames()

def _walk_cycle(x, y, w, h):
    """alternating leg poses so the silhouette walks while the camera tracks."""
    times = [(0.15, 0.62), (0.62, 1.08), (1.08, 1.54), (1.54, 2.00), (2.00, 2.46), (2.46, 3.2)]
    els = []
    for i, (a, b) in enumerate(times):
        variant = None if i % 2 == 0 else "step_b"
        end = b if b < 3.2 else "DUR"
        els.append(fg("char.walker", x, y, w, h, variant=variant, start=a, end=end,
                      **{"in": 0.12, "out": 0.1}))
    return els


def _clock_cycle(x, y, w, h):
    """four hand positions, hands move forward only (t0 -> t1 -> t2 -> t3)."""
    els = []
    bounds = [(0.0, 1.6, None), (1.6, 3.2, "t1"), (3.2, 4.8, "t2"), (4.8, "DUR", "t3")]
    for i, (a, b, variant) in enumerate(bounds):
        els.append(fg("prop.clock", x, y, w, h, variant=variant, start=a, end=b,
                      **{"in": 0.08 if i else 0.25, "out": 0.08 if b != "DUR" else 0.0}))
    return els


SHOTS = {
    # ------------------------------------------------------------ intro (reused from Ep01)
    "b00": {
        "visual": direct("intro.brand", camera=cam(1.0, 1.03)),
        "text": {"size": 76, "align": "center", "light": False, "top": 860,
                 "emphasis": ["Abundance", "Future"], "mode": "static"},
    },
    "t00": {
        "visual": direct("intro.title", camera=cam(1.0, 1.04)),
        "text": {"size": 72, "min_size": 60, "max_lines": 3, "align": "center", "light": True,
                 "top": 740, "emphasis": ["टाइम", "मशीन"], "mode": "highlight"},
    },
    # ------------------------------------------------------------ S1
    "S1_01": {
        "visual": direct("env.room", "wide", cam(1.0, 1.06)),
        "text": {"size": 54, "emphasis": ["टाइम", "ट्रैवलर"]},
    },
    "S1_02": {
        "visual": direct("char.time_traveller", "talk", cam(1.30, 1.38, 0.36, 0.42, 0.40, 0.42)),
        "text": {"size": 54},
    },
    "S1_03": {
        "visual": direct("char.time_traveller", "talk", cam(1.24, 1.26, 0.36, 0.44)),
        "fg": [fg("fx.axes3", 400, 300, 560, 560, start=W_("तीन"), **{"in": 1.0})],
        "text": {"size": 50},
    },
    "S1_04": {
        "visual": baked(("helper", "stage_dark"), camera=cam(1.0, 1.06)),
        "fg": [fg("fx.axes3", 240, 380, 600, 600, start=0.05, **{"in": 0.5}),
               fg("fx.axis_time", 240, 380, 600, 600, start=0.65, **{"in": 1.0})],
        "text": {"size": 58, "emphasis": ["चौथा", "आयाम"]},
    },
    "S1_05": {
        "visual": baked(("helper", "stage_dark"), camera=cam(1.0, 1.0)),
        "fg": [fg("fx.axes3", 240, 380, 600, 600, start=0.0, **{"in": 0.4}),
               fg("fx.axis_time", 240, 380, 600, 600, start=0.15, **{"in": 0.6})],
        "text": {"size": 60, "emphasis": ["समय"]},
    },
    # ------------------------------------------------------------ S2
    "S2_01": {
        "visual": baked(("helper", "stage_table"), static=[sl("prop.box", 190, 350, 700, 560)],
                        camera=cam(1.0, 1.05)),
        "text": {"size": 54, "emphasis": ["तीन", "दिशाओं"]},
    },
    "S2_02": {
        "visual": baked(("helper", "stage_table"), static=[sl("prop.box", 190, 350, 700, 560)],
                        camera=cam(1.0, 1.0)),
        "fg": [fg("fx.dim_labels", 0, 0, 1080, 1920, variant="length", start=W_("लंबाई"), **{"in": 0.35}),
               fg("fx.dim_labels", 0, 0, 1080, 1920, variant="width", start=W_("चौड़ाई"), **{"in": 0.35}),
               fg("fx.dim_labels", 0, 0, 1080, 1920, variant="height", start=W_("ऊँचाई"), **{"in": 0.35})],
        "text": {"size": 58, "emphasis": ["लंबाई", "चौड़ाई", "ऊँचाई"]},
    },
    "S2_03": {
        "visual": baked(("helper", "stage_table"),
                        static=[sl("fx.timeline", 0, 900, 1080, 280)],
                        camera=cam(1.10, 1.10, 0.44, 0.5, 0.56, 0.5)),
        "fg": [fg("prop.box", 20, 520, 340, 272, start=0.1, **{"in": 0.5}),
               fg("prop.box_aged", 370, 480, 340, 272, variant="worn", start=W_("समय"), **{"in": 0.5}),
               fg("prop.box_aged", 720, 520, 340, 272, variant="old", start=W_("आयाम"), **{"in": 0.5})],
        "text": {"size": 48},
    },
    "S2_04": {
        "visual": direct("env.path", camera=cam(1.16, 1.16, 0.43, 0.42, 0.57, 0.42)),
        "fg": _walk_cycle(440, 650, 240, 453),
        "text": {"size": 58, "emphasis": ["आगे"]},
    },
    "S2_05": {
        "visual": direct("env.path", camera=cam(1.06, 1.06, 0.50, 0.42)),
        "fg": [fg("char.walker", 250, 660, 240, 453, variant="lookback", start=0.05, **{"in": 0.25}),
               fg("fx.footprints", 120, 1040, 820, 328, start=0.55, **{"in": 0.6})],
        "text": {"size": 56, "emphasis": ["पीछे"]},
    },
    "S2_06": {
        "visual": baked(("helper", "stage_dark"),
                        static=[sl("fx.timeline", 0, 520, 1080, 280, variant="leftdim")],
                        camera=cam(1.0, 1.0)),
        "fg": [fg("fx.timeline", 540 - 22, 606, 44, 44, variant="dot", start=0.25, **{"in": 0.25},
                  keyframes={"x": [[F(0.08), 540 - 22], [F(0.82), 880 - 22], ["DUR", 890 - 22]]})],
        "text": {"size": 54, "emphasis": ["आगे"]},
    },
    "S2_07": {
        "visual": baked(("helper", "stage_dark"),
                        static=[sl("fx.timeline", 0, 880, 1080, 280)],
                        camera=cam(1.06, 1.0)),
        "fg": [fg("prop.life_stages", 0, 400, 1080, 520, start=0.2, **{"in": 0.6})],
        "text": {"size": 52, "emphasis": ["अनुभव"]},
    },
    # ------------------------------------------------------------ S3
    "S3_01": {
        "visual": direct("char.time_traveller", "eyes", cam(1.02, 1.10, 0.5, 0.45)),
        "text": {"size": 68, "align": "center", "top": 1500},
    },
    "S3_02": {
        "visual": baked(("helper", "stage_dark"), static=[sl("fx.map_ab", 90, 340, 900, 620)],
                        camera=cam(1.0, 1.0)),
        "fg": [fg("fx.map_ab", 0, 0, 40, 40, variant="dot", start=0.4, **{"in": 0.25},
                  keyframes={"x": _DOT_X, "y": _DOT_Y})],
        "text": {"size": 52, "emphasis": ["स्पेस"]},
    },
    "S3_03": {
        "visual": baked(("helper", "stage_dark"),
                        static=[sl("fx.map_ab", 170, 190, 740, 510),
                                sl("fx.timeline", 0, 760, 1080, 280, variant="leftdim")],
                        camera=cam(1.0, 1.0)),
        "fg": [fg("fx.timeline", 765 - 22, 846, 44, 44, variant="dot", start=0.4, **{"in": 0.25},
                  keyframes={"x": [[F(0.08), 765 - 22], [F(0.25), 620 - 22], [F(0.38), 600 - 22],
                                   [F(0.46), 670 - 22], ["DUR", 670 - 22]]}),
               fg("fx.question", 800, 150, 220, 263, start=W_("असंभव"), **{"in": 0.5})],
        "text": {"size": 50},
    },
    "S3_04": {
        "visual": baked(("helper", "stage_dark"), static=[sl("fx.map_ab", 40, 330, 520, 358)],
                        camera=cam(1.0, 1.05), decor="split"),
        "fg": _clock_cycle(695, 330, 330, 488) + [
            fg("fx.question", 575, 760, 230, 274, start=0.3, **{"in": 0.5})],
        "text": {"size": 50},
    },
    # ------------------------------------------------------------ S4
    "S4_01": {
        "visual": direct("char.filby", "react", cam(1.02, 1.06, 0.5, 0.42)),
        "fg": [fg("char.doctor", 0, 0, 1080, 1920, variant="react", start=W_("हैरानी"), **{"in": 0.02},
                  keyframes={"zoom": [[W_("हैरानी"), 1.02], ["DUR", 1.06]]})],
        "text": {"size": 54, "emphasis": ["हैरानी"]},
    },
    "S4_02": {
        "visual": direct("char.guests", "chairs", cam(1.0, 1.07, 0.42, 0.50)),
        "text": {"size": 54, "emphasis": ["दिलचस्प"]},
    },
    "S4_03": {
        "visual": direct("char.filby", "react", cam(1.02, 1.04, 0.42, 0.44), grade={"exposure": 0.86}),
        "text": {"size": 54, "emphasis": ["कल्पना"]},
    },
    "S4_04": {
        "visual": direct("env.room", "wide", cam(1.12, 1.12, 0.45, 0.5, 0.55, 0.5),
                         grade={"exposure": 0.74}),
        "fg": _clock_cycle(95, 250, 220, 325) + [
            fg("prop.chair", 650, 1000, 330, 393, start=0.1, **{"in": 0.5})],
        "text": {"size": 50},
    },
    # ------------------------------------------------------------ S5
    "S5_01": {
        "visual": direct("char.time_traveller", "stand", cam(1.0, 1.06, 0.48, 0.46)),
        "text": {"size": 54},
    },
    "S5_02": {
        "visual": direct("char.time_traveller", "face", cam(1.02, 1.05, 0.5, 0.45)),
        "fg": [fg("fx.haze", 0, 0, 1080, 1920, start=0.05, **{"in": 0.3},
                  keyframes={"opacity": [[0.05, 0.95], [1.6, 0.0], ["DUR", 0.0]]})],
        "text": {"size": 52, "emphasis": ["कल्पना"]},
    },
    "S5_03": {
        "visual": direct("char.time_traveller", "talk", cam(1.08, 1.08, 0.5, 0.5)),
        "text": {"size": 54},
    },
    "S5_04": {
        "visual": direct("char.time_traveller", "hand", cam(1.0, 1.05, 0.52, 0.48)),
        "fg": [fg("prop.cabinet", 600, 760, 400, 467, start=0.35, **{"in": 0.5})],
        "text": {"size": 52},
    },
    "S5_05": {
        "visual": baked(("helper", "stage_dark"),
                        static=[sl("fx.timeline", 0, 930, 1080, 280),
                                sl("prop.machine_concept", 200, 370, 680, 529)],
                        camera=cam(1.0, 1.06)),
        "text": {"size": 48, "emphasis": ["मशीन"]},
    },
    "S5_06": {
        "visual": direct("env.room", "wide", cam(1.10, 1.10, 0.52, 0.5, 0.44, 0.5)),
        "fg": [fg("fx.sepia", 0, 0, 1080, 1920, start=0.05, **{"in": 0.3},
                  keyframes={"opacity": [[0.05, 0.0], [0.95, 0.90], ["DUR", 0.95]]}),
               fg("fx.timeline", 0, 980, 1080, 280, variant="leftdim", start=0.3, **{"in": 0.5}),
               fg("fx.timeline", 540 - 22, 1066, 44, 44, variant="dot", start=0.35, **{"in": 0.3},
                  keyframes={"x": [[F(0.08), 540 - 22], [F(0.72), 330 - 22], ["DUR", 320 - 22]]})],
        "text": {"size": 52, "emphasis": ["बीते"]},
    },
    "S5_07": {
        "visual": direct("env.future", camera=cam(1.10, 1.10, 0.45, 0.42, 0.55, 0.42)),
        "fg": [fg("fx.timeline", 0, 960, 1080, 280, start=0.3, **{"in": 0.5}),
               fg("fx.timeline", 540 - 22, 1046, 44, 44, variant="dot", start=0.35, **{"in": 0.3},
                  keyframes={"x": [[F(0.08), 540 - 22], [F(0.78), 880 - 22], ["DUR", 890 - 22]]})],
        "text": {"size": 54, "emphasis": ["आने", "वाले", "कल"]},
    },
    # ------------------------------------------------------------ END
    "END_01": {
        "visual": direct("char.guests", "chairs", cam(1.05, 1.0, 0.5, 0.5)),
        "text": {"size": 50},
    },
    "END_02": {
        "visual": direct("char.time_traveller", "smile", cam(1.0, 1.06, 0.45, 0.45)),
        "text": {"size": 54},
    },
    "END_03": {
        "visual": baked(("helper", "stage_table"),
                        static=[sl("prop.covered", 160, 380, 760, 520)],
                        camera=cam(1.0, 1.05)),
        "text": {"size": 56, "emphasis": ["प्रयोग"]},
    },
    "END_04": {
        "visual": baked(("helper", "stage_table"), camera=cam(1.0, 1.06)),
        "fg": [fg("prop.covered", 160, 380, 760, 520, start=0.05, end=W_("रहस्य", 0.25), **{"in": 0.3, "out": 0.3}),
               fg("prop.covered", 160, 380, 760, 520, variant="slipped", start=W_("रहस्य"), **{"in": 0.4}),
               fg("prop.machine_partial", 110, 420, 800, 551, start=W_("रहस्य", 0.15), **{"in": 0.8},
                  keyframes={"opacity": [[W_("रहस्य", 0.15), 0.0], [W_("रहस्य", 1.2), 0.92], ["DUR", 0.92]]})],
        "text": {"size": 46},
    },
    "END_05": {
        "visual": baked(("helper", "black"), camera=cam(1.0, 1.0)),
        "fg": [fg("prop.machine_partial", 120, 420, 840, 579, start=0.05, **{"in": 0.8, "opacity": 0.95})],
        "text": {"size": 48, "emphasis": ["मशीन", "गायब"]},
    },
    "END_06": {
        "visual": direct("ui.endcard", camera=cam(1.0, 1.0)),
        "text": {"size": 68, "align": "center", "top": 900, "mode": "static",
                 "colour": "#E8B966", "out": 0.9},
    },
}


def shot_ids():
    return list(SHOTS.keys())
