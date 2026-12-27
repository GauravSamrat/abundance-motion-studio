"""Time Machine Chapter I integration with Studio 2 ShotCache."""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

from shot_cache import ShotCache, assemble_contiguous_preview, build_shot_fingerprint, compute_second_status

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
TM_DIR = REPO / "projects" / "time_machine_ch1"
TM_INT = TM_DIR / "integration"
TM_FRAMES = TM_INT / "output" / "frames"
TM_CACHE_DIR = ROOT / "out" / "tm_shot_cache"
TM_PREVIEW_DIR = ROOT / "out" / "tm_previews"


def default_tm_shots() -> list[dict]:
    """3 real Time Machine Ch1 integration shots (8s total @ 24fps = 192 frames)."""
    assets = {
        "character_blend": str(TM_DIR / "characters" / "assets" / "time_traveller" / "time_traveller.blend"),
        "scene_config": str(TM_DIR / "assets" / "background" / "scene_config.json"),
    }
    scripts = {
        "build_integration": str(TM_INT / "build_integration.py"),
        "tt_motion": str(TM_INT / "tt_motion.py"),
        "tt_rig": str(TM_INT / "tt_rig.py"),
        "build_scene": str(TM_DIR / "assets" / "background" / "build_scene.py"),
    }
    base_render = {"width": 540, "height": 960, "samples": 8, "engine": "CYCLES"}
    return [
        {
            "shot_id": "tm_shot_01",
            "name": "Room & Walk In",
            "tool": "blender",
            "start_frame": 1,
            "end_frame": 72,
            "fps": 24,
            "camera": {"lens_mm": 50, "angle": "wide_room"},
            "animation": {"action": "TT_Test_WalkLookGesture", "segment": "walk_in"},
            "materials": {"preset": "victorian_ink"},
            "render_settings": dict(base_render),
            "engine_version": "Blender 4.2.18 LTS",
            "assets": dict(assets),
            "scripts": dict(scripts),
            "status": "planned",
            "cache_reason": None,
            "fingerprint": None,
            "error": None,
        },
        {
            "shot_id": "tm_shot_02",
            "name": "Turn & Look",
            "tool": "blender",
            "start_frame": 73,
            "end_frame": 120,
            "fps": 24,
            "camera": {"lens_mm": 50, "angle": "mid_turn"},
            "animation": {"action": "TT_Test_WalkLookGesture", "segment": "turn_look"},
            "materials": {"preset": "victorian_ink"},
            "render_settings": dict(base_render),
            "engine_version": "Blender 4.2.18 LTS",
            "assets": dict(assets),
            "scripts": dict(scripts),
            "status": "planned",
            "cache_reason": None,
            "fingerprint": None,
            "error": None,
        },
        {
            "shot_id": "tm_shot_03",
            "name": "Gesture & Hold",
            "tool": "blender",
            "start_frame": 121,
            "end_frame": 192,
            "fps": 24,
            "camera": {"lens_mm": 65, "angle": "close_gesture"},
            "animation": {"action": "TT_Test_WalkLookGesture", "segment": "gesture_hold"},
            "materials": {"preset": "victorian_ink"},
            "render_settings": dict(base_render),
            "engine_version": "Blender 4.2.18 LTS",
            "assets": dict(assets),
            "scripts": dict(scripts),
            "status": "planned",
            "cache_reason": None,
            "fingerprint": None,
            "error": None,
        },
    ]


def _encode_frame_range(start_frame: int, end_frame: int, fps: int, out_mp4: Path) -> None:
    """Encode real Time Machine rendered PNG frames into a shot MP4."""
    count = end_frame - start_frame + 1
    with tempfile.TemporaryDirectory(prefix="tm_shot_") as tmp:
        tmp_dir = Path(tmp)
        for idx, fnum in enumerate(range(start_frame, end_frame + 1), start=1):
            src = TM_FRAMES / f"frame_{fnum:04d}.png"
            if not src.is_file():
                raise FileNotFoundError(f"Missing Time Machine frame: {src}")
            dst = tmp_dir / f"f_{idx:04d}.png"
            dst.write_bytes(src.read_bytes())

        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-framerate", str(fps),
                "-i", str(tmp_dir / "f_%04d.png"),
                "-frames:v", str(count),
                "-c:v", "libx264",
                "-pix_fmt", "yuv420p",
                "-r", str(fps),
                "-movflags", "+faststart",
                str(out_mp4),
            ],
            check=True,
            timeout=120,
        )


def render_tm_shot(shot: dict, cache: ShotCache) -> dict:
    """Render or reuse a Time Machine shot via ShotCache."""
    fp = build_shot_fingerprint(shot)
    expected_frames = shot["end_frame"] - shot["start_frame"] + 1
    fps = int(shot.get("fps", 24))

    hit_mp4, hit_meta = cache.lookup(fp, fps, expected_frames)
    if hit_mp4 is not None:
        shot["fingerprint"] = fp
        shot["status"] = "cached"
        shot["cache_reason"] = "cache_hit"
        shot["error"] = None
        return {"shot": shot, "meta": hit_meta, "cached": True}

    try:
        with tempfile.TemporaryDirectory(prefix="tm_enc_") as tmp:
            tmp_mp4 = Path(tmp) / f"{shot['shot_id']}.mp4"
            _encode_frame_range(shot["start_frame"], shot["end_frame"], fps, tmp_mp4)
            meta = {
                "shot_id": shot["shot_id"],
                "name": shot["name"],
                "tool": shot.get("tool", "blender"),
                "start_frame": shot["start_frame"],
                "end_frame": shot["end_frame"],
                "frames": expected_frames,
                "fps": fps,
                "reason": "cache_miss_rendered",
            }
            _, stored_meta = cache.store(fp, tmp_mp4, meta)
        shot["fingerprint"] = fp
        shot["status"] = "rendered"
        shot["cache_reason"] = "cache_miss_rendered"
        shot["error"] = None
        return {"shot": shot, "meta": stored_meta, "cached": False}
    except Exception as exc:
        shot["status"] = "failed"
        shot["error"] = str(exc)
        shot["cache_reason"] = "render_failed"
        return {"shot": shot, "meta": None, "cached": False}
