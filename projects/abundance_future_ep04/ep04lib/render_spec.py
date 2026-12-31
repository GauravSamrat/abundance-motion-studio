"""Declarative render manifest for Episode 04 (camera moves, overlays, transitions, presets).

This module is data + tiny pure helpers.  It is imported by ``render_episode.py``
(renderer and ``--plan`` validator) and contains no video rendering code itself.

Coordinates are always given in 1920x1080 plate pixels; the renderer scales them
to the chosen output preset (draft 960x540 or final 1920x1080).
"""
from __future__ import annotations

FPS = 30
W, H = 1920, 1080
TOTAL_FRAMES = 13441
DURATION_S = TOTAL_FRAMES / FPS            # 448.033333 s
CAPTION_BAND_TOP = 887                     # top of the caption sprites (lower band)
GRAPHIC_TEXT_ANCHOR_Y = 756                # 70 % from top (0.70 * 1080)
END_CARD_CLEAR_X = int(W * 0.45)           # right 55 % of the frame must stay clear (x >= 864)
END_CARD_CLEAR_PCT = 55

PRESETS = {
    "draft": {
        "width": 960, "height": 540, "crf": 23, "x264_preset": "veryfast",
        "audio_bitrate": "192k", "transform_resample": "bilinear",
        "output": "output/draft/abundance_future_ep04_draft.mp4",
    },
    "final": {
        "width": 1920, "height": 1080, "crf": 17, "x264_preset": "medium",
        "audio_bitrate": "256k", "transform_resample": "bicubic",
        "output": "output/final/abundance_future_ep04_final.mp4",
    },
}

# --------------------------------------------------------------------------- camera
# keys: [position 0..1 of the shot, zoom (>=1), focus_x, focus_y, rotation_deg]
# Eased (smoothstep) between keys.  A cover factor is applied automatically whenever
# the frame is rotated so no black corners can appear.
CAMERA = {
    "S01_01": {"keys": [[0, 1.000, 960, 540, 0], [1, 1.025, 960, 548, 0]], "move": "static, tiny push"},
    "S01_02": {"keys": [[0, 1.000, 900, 540, 0], [1, 1.060, 850, 540, 0]], "move": "slow push 1.00-1.06"},
    "S01_03": {"keys": [[0, 1.050, 960, 720, 0], [1, 1.050, 960, 410, 0]], "move": "tilt up from feet to face"},
    "S01_04": {"keys": [[0, 1.020, 800, 540, 0], [1, 1.060, 1120, 540, 0]], "move": "pan across the two (rack stand-in)"},
    "S01_05": {"keys": [[0, 1.000, 960, 540, 0], [1, 1.040, 960, 532, 0]], "move": "very slow push"},
    "S02_01": {"keys": [], "move": "brand intro animation (see BRAND_INTRO)"},
    "S03_01": {"keys": [[0, 1.065, 800, 540, 0], [1, 1.065, 1120, 540, 0]], "move": "slow pan left to right"},
    "S03_02": {"keys": [[0, 1.000, 960, 560, 0], [1, 1.050, 960, 600, 0]], "move": "gentle push"},
    "S03_03": {"keys": [[0, 1.000, 960, 540, 0], [1, 1.000, 960, 540, 0]], "move": "static"},
    "S03_04": {"keys": [[0, 1.000, 960, 540, 0], [1, 1.040, 960, 536, 0]], "move": "small push"},
    "S03_05": {"keys": [[0, 1.045, 820, 540, 0], [1, 1.045, 1100, 540, 0]], "move": "slow pan between them"},
    "S03_06": {"keys": [[0, 1.000, 960, 540, 0], [1, 1.000, 960, 540, 0]], "move": "static"},
    "S03_07": {"keys": [[0, 1.000, 960, 540, 0], [1, 1.050, 950, 530, 0]], "move": "slow push"},
    "S04_01": {"keys": [[0, 1.000, 960, 540, 0], [0.45, 1.000, 960, 540, 0], [1, 1.040, 960, 536, 0]],
               "move": "hold, then 1.00-1.04"},
    "S04_02": {"keys": [[0, 1.000, 960, 540, 0], [1, 1.000, 960, 540, 0]], "move": "static"},
    "S04_03": {"keys": [[0, 1.000, 960, 540, 0], [1, 1.000, 960, 540, 0]], "move": "static"},
    "S04_04": {"keys": [[0, 1.000, 960, 540, 0], [1, 1.045, 960, 536, 0]], "move": "slow push"},
    "S04_05": {"keys": [[0, 1.050, 960, 700, 0], [1, 1.050, 960, 420, 0]], "move": "tilt up from plate to face"},
    "S05_01": {"keys": [[0, 1.000, 960, 540, 0], [1, 1.000, 960, 540, 0]], "move": "static"},
    "S05_02": {"keys": [[0, 1.000, 960, 540, 0], [1, 1.060, 960, 548, 0]], "move": "push"},
    "S05_03": {"keys": [[0, 1.000, 960, 540, 0], [1, 1.000, 960, 540, 0]], "move": "static"},
    "S05_04": {"keys": [[0, 1.000, 960, 560, 0], [0.55, 1.045, 960, 560, 0], [1, 1.065, 960, 440, 0]],
               "move": "push, then tilt up"},
    "S05_05": {"keys": [[0, 1.000, 960, 540, 0], [1, 1.045, 960, 536, 0]], "move": "slow push"},
    "S05_06": {"keys": [[0, 1.080, 960, 540, 0], [1, 1.000, 960, 540, 0]], "move": "pull back 1.08-1.00"},
    "S06_01": {"keys": [[0, 1.000, 1000, 560, 0], [1, 1.050, 1000, 556, 0]], "move": "slow push"},
    "S06_02": {"keys": [[0, 1.000, 960, 540, 0], [1, 1.000, 960, 540, 0]], "move": "static"},
    "S06_03": {"keys": [[0, 1.050, 960, 600, 0], [1, 1.050, 960, 520, 0]], "move": "rise slightly"},
    "S06_04": {"keys": [[0, 1.000, 960, 540, 0], [1, 1.000, 960, 540, 0]], "move": "static"},
    "S06_05": {"keys": [[0, 1.020, 960, 560, 0], [1, 1.080, 960, 566, 0]], "move": "push"},
    "S06_06": {"keys": [[0, 1.000, 960, 540, 0], [1, 1.000, 960, 540, 0]], "move": "static"},
    "S07_01": {"keys": [[0, 1.075, 960, 540, 0], [1, 1.075, 960, 540, -2.0]], "move": "slow rotation 0 to -2 degrees"},
    "S07_02": {"keys": [[0, 1.045, 960, 660, 0], [1, 1.045, 960, 470, 0]], "move": "tilt up"},
    "S07_03": {"keys": [[0, 1.050, 960, 540, 0], [1, 1.050, 960, 540, 0]], "move": "shake, then settle",
               "shake": {"amp_px": 22.0, "decay_s": 2.2, "freq_hz": 7.2, "rot_deg": 1.4, "dur_s": 6.0}},
    "S07_04": {"keys": [[0, 1.070, 780, 540, 0], [1, 1.070, 1140, 540, 0]], "move": "lateral pan"},
    "S07_05": {"keys": [[0, 1.000, 960, 540, 0], [1, 1.000, 960, 540, 0]], "move": "static"},
    "S07_06": {"keys": [[0, 1.000, 960, 520, 0], [1, 1.070, 960, 508, 0]], "move": "push"},
    "S07_07": {"keys": [[0, 1.070, 960, 540, 0], [1, 1.000, 960, 540, 0]], "move": "pull back"},
    "S08_01": {"keys": [[0, 1.000, 960, 500, 0], [1, 1.050, 960, 500, 0]], "move": "slow push"},
    "S08_02": {"keys": [[0, 1.010, 900, 540, 0], [1, 1.060, 1020, 540, 0]], "move": "dissolve between (slow push + drift)"},
    "S08_03": {"keys": [[0, 1.000, 960, 560, 0], [0.25, 1.050, 940, 590, 0], [0.50, 1.005, 960, 560, 0],
                        [0.78, 1.070, 980, 600, 0], [1, 1.085, 980, 600, 0]], "move": "alternate two push-ins"},
    "S08_04": {"keys": [[0, 1.000, 960, 540, 0], [0.12, 1.150, 960, 548, 0], [1, 1.150, 960, 548, 0]],
               "move": "snap push 1.00-1.15, then frozen frame"},
    "S08_05": {"keys": [[0, 1.070, 960, 570, 8.0], [0.34, 1.035, 960, 556, 0.0], [1, 1.010, 960, 548, 0.0]],
               "move": "canted 8 degrees, settle"},
    "S09_01": {"keys": [[0, 1.000, 960, 540, 0], [1, 1.000, 960, 540, 0]], "move": "static"},
    "S09_02": {"keys": [[0, 1.050, 960, 700, 0], [1, 1.050, 960, 420, 0]], "move": "slow tilt up"},
    "S09_03": {"keys": [[0, 1.000, 960, 500, 0], [1, 1.040, 960, 480, 0]], "move": "very slow push"},
    "S09_04": {"keys": [[0, 1.000, 960, 560, 0], [1, 1.060, 960, 600, 0]], "move": "push"},
    "S09_05": {"keys": [[0, 1.000, 960, 540, 0], [0.45, 1.000, 960, 540, 0], [1, 1.050, 960, 536, 0]],
               "move": "static, then slow push"},
    "S09_06": {"keys": [[0, 1.050, 960, 680, 0], [1, 1.050, 960, 440, 0]], "move": "tilt up to face"},
    "S09_07": {"keys": [[0, 1.070, 960, 540, 0], [1, 1.000, 960, 540, 0]], "move": "pull back"},
    "S10_01": {"keys": [[0, 1.000, 960, 540, 0], [1, 1.030, 960, 538, 0]], "move": "very slow push"},
    "S10_02": {"keys": [[0, 1.000, 960, 540, 0], [1, 1.000, 960, 540, 0]], "move": "static"},
    "S10_03": {"keys": [[0, 1.000, 960, 540, 0], [1, 1.040, 960, 536, 0]], "move": "small push"},
    "S10_04": {"keys": [[0, 1.000, 960, 520, 0], [1, 1.060, 960, 512, 0]], "move": "push"},
    "S10_05": {"keys": [[0, 1.045, 960, 650, 0], [1, 1.045, 960, 505, 0]], "move": "tilt with the hand"},
    "S11_01": {"keys": [[0, 1.000, 960, 540, 0], [1, 1.050, 960, 536, 0]], "move": "slow push"},
    "S11_02": {"keys": [[0, 1.000, 960, 540, 0], [1, 1.000, 960, 540, 0]], "move": "static"},
    "S11_03": {"keys": [[0, 1.000, 960, 540, 0], [0.50, 1.050, 960, 536, 0], [1, 1.060, 960, 534, 0]],
               "move": "slow push, hold"},
    "S12_01": {"keys": [[0, 1.000, 960, 540, 0], [1, 1.020, 960, 540, 0]], "move": "slow push 1.00-1.02"},
}

# Fraction of the shot that is held as a frozen frame at the end (S08_04: 0.8 s silence)
FREEZE_TAIL_S = {"S08_04": 0.8}

# --------------------------------------------------------------------------- brand intro (S02_01)
BRAND_INTRO = {
    "shot": "S02_01",
    "duration_s": 7.0,
    "assets": {
        "bg": "art/brand/brand_bg.png",
        "logo": "art/brand/brand_logo.png",
        "sheen": None,
    },
    "logo_reveal": {"t0": 0.0, "t1": 2.5, "scale0": 0.96, "scale1": 1.00, "wipe": "left_to_right_soft_edge",
                    "note": "logo layer reveals left to right along the infinity mark; leaf sprig (right side) opens last"},
    "sheen": {"t0": 4.5, "t1": 5.15, "angle_deg": 24.0, "gain": 0.55, "note": "one soft gold sheen crossing the mark once at 4.5 s"},
    "wipe_out": {"t0": 6.6, "t1": 7.0, "to": "S03_01", "style": "gold_edge_wipe_left_to_right"},
}

# --------------------------------------------------------------------------- transitions & effects
# Keyed by the boundary "LAST_SHOT_OF_SCENE->FIRST_SHOT_OF_NEXT_SCENE".
TRANSITIONS = {
    "S01_05->S02_01": {"type": "hard_cut", "duration_s": 0.0, "frames": 0,
                       "note": "hard cut to the brand ident at 22.0 s; audio cello ends 21.9 s"},
    "S02_01->S03_01": {"type": "gold_sheen_wipe", "duration_s": 0.4, "frames": 12,
                       "window_in_from_shot_s": [6.6, 7.0], "to_shot": "S03_01",
                       "note": "gold-edged wipe from the brand card into the fireplace plate of S03"},
    "S03_07->S04_01": {"type": "hard_cut", "duration_s": 0.0, "frames": 0,
                       "note": "cut on Filby's laugh / door creak (same room, new angle)"},
    "S04_05->S05_01": {"type": "hard_cut", "duration_s": 0.0, "frames": 0,
                       "note": "cut on knife and fork being set down"},
    "S05_06->S06_01": {"type": "match_cut", "duration_s": 0.0, "frames": 0,
                       "note": "match cut mantel clock face -> laboratory clock face"},
    "S06_06->S07_01": {"type": "smear_dissolve", "duration_s": 0.3, "frames": 9,
                       "window_in_from_shot_s": [6.7, 7.0], "to_shot": "S07_01",
                       "note": "housekeeper blur smears across frame into the time stream (horizontal smear + dissolve)"},
    "S07_07->S08_01": {"type": "hard_cut", "duration_s": 0.0, "frames": 0,
                       "note": "pad cuts to the single high tone on a hard cut"},
    "S08_04->S08_05": {"type": "hard_cut", "duration_s": 0.0, "frames": 0,
                       "note": "cut out of the 0.8 s frozen silent frame into the impact; S08_05 opens with a white flash"},
    "S08_05->S09_01": {"type": "hard_cut", "duration_s": 0.0, "frames": 0,
                       "note": "silence, then the first hailstone (hard cut to the hail plate)"},
    "S09_07->S10_01": {"type": "hard_cut", "duration_s": 0.0, "frames": 0,
                       "note": "cut from the sphinx's blank eyes to TT's eyes in the drawing room"},
    "S10_05->S11_01": {"type": "cross_dissolve", "duration_s": 0.5, "frames": 15,
                       "window_in_from_shot_s": [8.5, 9.0], "to_shot": "S11_01",
                       "note": "white flower dissolves into the dusk lawn"},
    "S11_03->S12_01": {"type": "fade_to_black_cut", "duration_s": 0.7, "frames": 21,
                       "window_in_from_shot_s": [7.3, 8.0], "to_shot": "S12_01",
                       "note": "fade to black on the laugh, then the end card fades in from black"},
}

# In-shot executable effects (besides camera keys / transitions above).
EFFECTS = [
    {"id": "fx_s08_04_freeze", "shot": "S08_04", "type": "freeze_frame",
     "window_s": [4.2, 5.0], "frames": 24,
     "note": "last 0.8 s is a frozen silent frame (camera time clamped at 4.2 s); matches the 0.8 s total audio silence before impact"},
    {"id": "fx_s08_05_flash", "shot": "S08_05", "type": "white_flash",
     "window_s": [0.0, 0.2], "frames": 6, "peak_alpha": 0.85,
     "note": "one white flash at impact, 0.20 s (< 0.3 s); decays over 6 frames"},
    {"id": "fx_s10_05_dissolve", "shot": "S10_05", "type": "cross_dissolve_to_next",
     "window_s": [8.5, 9.0], "frames": 15, "next_shot": "S11_01",
     "note": "dissolve into S11_01 first frame (see TRANSITIONS S10_05->S11_01)"},
    {"id": "fx_s06_06_smear", "shot": "S06_06", "type": "smear_dissolve_to_next",
     "window_s": [6.7, 7.0], "frames": 9, "next_shot": "S07_01", "smear_px": 140,
     "note": "horizontal motion smear + dissolve into S07_01 first frame (see TRANSITIONS S06_06->S07_01)"},
    {"id": "fx_s11_03_fade_out", "shot": "S11_03", "type": "fade_to_black",
     "window_s": [7.3, 8.0], "frames": 21,
     "note": "fade to black on the laugh, before the end card"},
    {"id": "fx_s12_01_fade_in", "shot": "S12_01", "type": "fade_from_black",
     "window_s": [0.0, 0.35], "frames": 11, "note": "end card fades up from black"},
    {"id": "fx_s12_01_fade_out", "shot": "S12_01", "type": "fade_to_black",
     "window_s": [15.3, 16.0], "frames": 21, "note": "final fade to black"},
]

# --------------------------------------------------------------------------- 16 logical text sprites
# Every sprite in build/text_sprites.json has at least one explicit use below.
# mode "brand_intro": drawn by the S02 brand-intro animation (sprite cropped to alpha).
# mode "overlay":     drawn by the generic overlay compositor on the given shot.
# placement: cx, cy = centre of the cropped sprite canvas in 1920x1080 plate pixels.
SPRITE_USES = {
    "brand_title1": {
        "text": "ABUNDANCE INDIA STUDIO",
        "uses": [{
            "id": "brand_title1@S02", "mode": "brand_intro", "shot": "S02_01",
            "windows": [[2.55, 4.50]], "fade_in_s": 0.55, "fade_out_s": 0.25,
            "cx": 960, "cy": 700, "scale": 1.0, "crop_to_alpha": True,
            "motion": "tracking settle: scale 1.03 -> 1.00 over the fade-in",
            "purpose": "studio name on the espresso brand card",
        }],
    },
    "brand_present": {
        "text": "प्रस्तुत करता है",
        "uses": [
            {
                "id": "brand_present@S02", "mode": "brand_intro", "shot": "S02_01",
                "windows": [[3.05, 4.50]], "fade_in_s": 0.45, "fade_out_s": 0.22,
                "cx": 960, "cy": 782, "scale": 0.95, "crop_to_alpha": True,
                "purpose": "gold presenter credit stacked under the studio name",
            },
            {
                "id": "brand_present@S02_final", "mode": "brand_intro", "shot": "S02_01",
                "windows": [[5.60, 6.95]], "fade_in_s": 0.40, "fade_out_s": 0.20,
                "cx": 640, "cy": 760, "scale": 0.90, "crop_to_alpha": True,
                "purpose": "presenter credit to the left of the final episode row (position from brand_layers.json brand_line2b_present_left)",
            },
        ],
    },
    "brand_series": {
        "text": "Abundance Future",
        "uses": [{
            "id": "brand_series@S02", "mode": "brand_intro", "shot": "S02_01",
            "windows": [[4.55, 5.55]], "fade_in_s": 0.40, "fade_out_s": 0.25,
            "cx": 960, "cy": 700, "scale": 1.0, "crop_to_alpha": True,
            "purpose": "series name, second text beat of the brand ident",
        }],
    },
    "ep_label": {
        "text": "Episode 04",
        "uses": [{
            "id": "ep_label@S02", "mode": "brand_intro", "shot": "S02_01",
            "windows": [[5.60, 7.00]], "fade_in_s": 0.40, "fade_out_s": 0.0,
            "cx": 760, "cy": 700, "scale": 0.90, "crop_to_alpha": True,
            "purpose": "episode number in the final brand row (position from brand_layers.json)",
        }],
    },
    "brand_title3": {
        "text": "आठ दिन",
        "uses": [{
            "id": "brand_title3@S02", "mode": "brand_intro", "shot": "S02_01",
            "windows": [[5.70, 7.00]], "fade_in_s": 0.40, "fade_out_s": 0.0,
            "cx": 1070, "cy": 700, "scale": 1.0, "crop_to_alpha": True,
            "purpose": "episode title in the final brand row (position from brand_layers.json brand_line4_title_right)",
        }],
    },
    "note": {
        "text": "आज रात मुझे देर होगी। / सात बजे तक न लौटा, / तो खाना शुरू कर दीजिए।",
        "uses": [{
            "id": "note@S03_02", "mode": "overlay", "shot": "S03_02",
            "windows": [[0.35, 5.65]], "fade_in_s": 0.45, "fade_out_s": 0.45,
            "cx": 878, "cy": 704, "scale": 0.82, "crop_to_alpha": True,
            "purpose": "handwritten note on the blank ruled paper of S03_02 (left of the hand, top-left at 706,620)",
        }],
    },
    "clock_1001": {
        "text": "10:01",
        "uses": [{
            "id": "clock_1001@S06_05", "mode": "overlay", "shot": "S06_05",
            "windows": [[0.30, 2.45]], "fade_in_s": 0.25, "fade_out_s": 0.20,
            "cx": 960, "cy": 750, "scale": 1.55, "crop_to_alpha": True,
            "purpose": "10:01 readout on the blank cream label panel of the laboratory clock",
        }],
    },
    "clock_0330": {
        "text": "3:30",
        "uses": [{
            "id": "clock_0330@S06_05", "mode": "overlay", "shot": "S06_05",
            "windows": [[2.30, 4.85]], "fade_in_s": 0.20, "fade_out_s": 0.20,
            "cx": 960, "cy": 750, "scale": 1.55, "crop_to_alpha": True,
            "purpose": "crossfades in on the same label as the clock dissolves 10:01 -> 3:30",
        }],
    },
    "clock_0730": {
        "text": "7:30",
        "uses": [{
            "id": "clock_0730@S03_01", "mode": "overlay", "shot": "S03_01",
            "windows": [[0.55, 5.40]], "fade_in_s": 0.35, "fade_out_s": 0.35,
            "cx": 210, "cy": 110, "scale": 1.0, "crop_to_alpha": True,
            "backing": {"x": 85, "y": 68, "w": 250, "h": 84, "radius": 18, "fill": "#F2E8D2",
                        "outline": "#1E1B17", "width": 5},
            "purpose": "ivory time-stamp chip (dinner at 7:30 pm) in the top-left corner of the S03 dinner wide; backing panel keeps the dark dial text readable",
        }],
    },
    "year_802701": {
        "text": "8 02 701",
        "uses": [
            {
                "id": "year_802701@S07_05", "mode": "overlay", "shot": "S07_05",
                "windows": [[0.35, 6.65]], "fade_in_s": 0.25, "fade_out_s": 0.25,
                "cx": 960, "cy": 756, "scale": 1.35, "crop_to_alpha": True,
                "motion": {"type": "race", "jitter_px": 7, "alpha_lo": 0.70, "freq_hz": 7.3, "settle_at_s": None},
                "purpose": "racing year readout on the cream panel of the S07_05 dial insert (70 % anchor y=756)",
            },
            {
                "id": "year_802701@S09_04", "mode": "overlay", "shot": "S09_04",
                "windows": [[0.35, 8.60]], "fade_in_s": 0.30, "fade_out_s": 0.25,
                "cx": 960, "cy": 756, "scale": 1.35, "crop_to_alpha": True,
                "motion": {"type": "race", "jitter_px": 7, "alpha_lo": 0.70, "freq_hz": 7.3, "settle_at_s": 1.2},
                "purpose": "year readout on the same panel; jitter settles to the exact year 8,02,701 in the first 1.2 s (70 % anchor y=756)",
            },
        ],
    },
    "year_802701_hi": {
        "text": "आठ लाख, दो हज़ार, सात सौ एक",
        "uses": [{
            "id": "year_802701_hi@S09_04", "mode": "overlay", "shot": "S09_04",
            "windows": [[1.25, 8.65]], "fade_in_s": 0.45, "fade_out_s": 0.30,
            "cx": 960, "cy": 850, "scale": 0.95, "crop_to_alpha": True,
            "purpose": "Hindi reading of the year in cream under the brass panel (sits above the caption band top y=887)",
        }],
    },
    "next_ep_hi": {
        "text": "अगली कड़ी: वे कौन थे?",
        "uses": [{
            "id": "next_ep_hi@S11_03", "mode": "overlay", "shot": "S11_03",
            "windows": [[3.60, 7.40]], "fade_in_s": 0.50, "fade_out_s": 0.40,
            "cx": 960, "cy": 712, "scale": 1.0, "crop_to_alpha": True, "drift_y_px": 10,
            "purpose": "teaser lock-up after the last spoken line ends at 3.31 s local, above the caption band",
        }],
    },
    "next_ep_cont": {
        "text": "जारी रहेगा…",
        "uses": [{
            "id": "next_ep_cont@S11_03", "mode": "overlay", "shot": "S11_03",
            "windows": [[3.95, 7.40]], "fade_in_s": 0.50, "fade_out_s": 0.40,
            "cx": 960, "cy": 790, "scale": 0.95, "crop_to_alpha": True, "drift_y_px": 8,
            "purpose": "second line of the teaser lock-up under next_ep_hi",
        }],
    },
    "end_title": {
        "text": "अगली कड़ी",
        "uses": [{
            "id": "end_title@S12_01", "mode": "overlay", "shot": "S12_01",
            "windows": [[0.45, 16.00]], "fade_in_s": 0.60, "fade_out_s": 0.0,
            "cx": 330, "cy": 352, "scale": 0.95, "crop_to_alpha": True, "drift_y_px": 10,
            "purpose": "small gold 'next episode' label, end-card left third",
        }],
    },
    "end_question": {
        "text": "वे कौन थे?",
        "uses": [{
            "id": "end_question@S12_01", "mode": "overlay", "shot": "S12_01",
            "windows": [[0.65, 16.00]], "fade_in_s": 0.70, "fade_out_s": 0.0,
            "cx": 372, "cy": 478, "scale": 0.94, "crop_to_alpha": True, "drift_y_px": 14,
            "purpose": "large cream question, end-card left third",
        }],
    },
    "end_continue": {
        "text": "जारी रहेगा…",
        "uses": [{
            "id": "end_continue@S12_01", "mode": "overlay", "shot": "S12_01",
            "windows": [[1.00, 16.00]], "fade_in_s": 0.70, "fade_out_s": 0.0,
            "cx": 340, "cy": 640, "scale": 0.92, "crop_to_alpha": True, "drift_y_px": 10,
            "purpose": "gold continuation line under the gold rule, end-card left third",
        }],
    },
}

# Decorative shapes drawn by the renderer (not text sprites).
DECOR = [
    {"id": "deco_end_rule", "shot": "S12_01", "type": "hline", "window": [0.90, 16.00],
     "fade_in_s": 0.55, "x0": 194, "x1": 520, "y": 584, "width": 4, "colour": "#D6A454",
     "purpose": "gold rule between the question and 'जारी रहेगा…' on the end card"},
]

# Regions of the clean 3D plates that the readout overlays must sit inside (1920x1080 px).
# Used by --plan validation to prove the dark dial text lands on the cream label panels.
PLATE_PANELS = {
    "S06_05": {"rect": [752, 697, 1167, 797], "sprites": ["clock_1001", "clock_0330"]},
    "S07_05": {"rect": [116, 668, 1803, 811], "sprites": ["year_802701"]},
    "S09_04": {"rect": [116, 668, 1803, 811], "sprites": ["year_802701"]},
}

# Overlay soft-locks: overlay text must stay above the caption band on shots that carry captions.
CAPTION_BAND_RULE = {"top_y": CAPTION_BAND_TOP, "shots": "all"}


def smoothstep(u: float) -> float:
    u = 0.0 if u < 0.0 else (1.0 if u > 1.0 else u)
    return u * u * (3.0 - 2.0 * u)


def ease_out(u: float) -> float:
    u = 0.0 if u < 0.0 else (1.0 if u > 1.0 else u)
    return 1.0 - (1.0 - u) ** 3
