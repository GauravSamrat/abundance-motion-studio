"""Independent 3D/tool-agnostic ShotCache for AMS Studio 2.

Does NOT modify or depend on 2D SceneCache state. Reuses hash_file/hash_data
principles and FFmpeg probe_video validation.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import time
import uuid
from fractions import Fraction
from pathlib import Path

import sys
SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from cache import hash_data, hash_file  # noqa: E402
from encoder import probe_video  # noqa: E402


def build_shot_fingerprint(shot_spec: dict) -> str:
    """Compute deterministic SHA-256 fingerprint for a shot and all its dependencies."""
    assets_hashed = {}
    for key, path_str in sorted((shot_spec.get("assets") or {}).items()):
        p = Path(path_str)
        assets_hashed[key] = hash_file(p) if p.is_file() else f"missing:{path_str}"

    scripts_hashed = {}
    for key, path_str in sorted((shot_spec.get("scripts") or {}).items()):
        p = Path(path_str)
        scripts_hashed[key] = hash_file(p) if p.is_file() else f"missing:{path_str}"

    payload = {
        "cache_version": 1,
        "shot_id": shot_spec["shot_id"],
        "tool": shot_spec.get("tool", "blender"),
        "start_frame": int(shot_spec["start_frame"]),
        "end_frame": int(shot_spec["end_frame"]),
        "fps": int(shot_spec.get("fps", 24)),
        "camera": shot_spec.get("camera") or {},
        "animation": shot_spec.get("animation") or {},
        "materials": shot_spec.get("materials") or {},
        "render_settings": shot_spec.get("render_settings") or {},
        "engine_version": shot_spec.get("engine_version", "unknown"),
        "assets": assets_hashed,
        "scripts": scripts_hashed,
    }
    return hash_data(payload)


class ShotCache:
    """Content-addressed cache for rendered 3D/2D/CAD shots."""

    def __init__(self, directory: str | Path):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)

    def mp4_path(self, key: str) -> Path:
        return self.directory / f"{key}.mp4"

    def sha_path(self, key: str) -> Path:
        return self.directory / f"{key}.sha256"

    def meta_path(self, key: str) -> Path:
        return self.directory / f"{key}.meta.json"

    def valid_clip(self, path: Path, fps: int, expected_frames: int) -> bool:
        try:
            meta = probe_video(path)
            streams = meta.get("streams", [])
            v = next(s for s in streams if s.get("codec_type") == "video")
            return (
                v.get("codec_name") == "h264"
                and v.get("pix_fmt") == "yuv420p"
                and Fraction(v["avg_frame_rate"]) == Fraction(fps)
                and int(v.get("nb_frames", 0)) == expected_frames
            )
        except Exception:
            return False

    def lookup(self, key: str, fps: int, expected_frames: int) -> tuple[Path | None, dict | None]:
        mp4 = self.mp4_path(key)
        sha = self.sha_path(key)
        meta_p = self.meta_path(key)
        if not (mp4.is_file() and sha.is_file() and meta_p.is_file()):
            return None, None
        if sha.read_text(encoding="utf-8").strip() != hash_file(mp4):
            return None, None
        if not self.valid_clip(mp4, fps, expected_frames):
            return None, None
        meta = json.loads(meta_p.read_text(encoding="utf-8"))
        return mp4, meta

    def store(self, key: str, source_mp4: str | Path, meta: dict) -> tuple[Path, dict]:
        source = Path(source_mp4)
        if not source.is_file():
            raise FileNotFoundError(f"Source clip missing: {source}")
        target = self.mp4_path(key)
        tmp = self.directory / f"{key}.{uuid.uuid4().hex}.tmp.mp4"
        try:
            shutil.copy2(source, tmp)
            checksum = hash_file(tmp)
            tmp.replace(target)
            self.sha_path(key).write_text(checksum, encoding="utf-8")
            full_meta = {
                **meta,
                "fingerprint": key,
                "sha256": checksum,
                "stored_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
            self.meta_path(key).write_text(json.dumps(full_meta, indent=2), encoding="utf-8")
        finally:
            tmp.unlink(missing_ok=True)
        return target, full_meta


def compute_second_status(shots: list[dict], total_seconds: int, fps: int = 24) -> list[dict]:
    """Map actual shot frame ranges to second-by-second UI status (0..total_seconds-1)."""
    out = []
    for sec in range(total_seconds):
        s_start = sec * fps + 1
        s_end = (sec + 1) * fps
        overlapping = [
            sh for sh in shots
            if not (sh["end_frame"] < s_start or sh["start_frame"] > s_end)
        ]
        if not overlapping:
            status = "not_planned"
        else:
            statuses = [sh.get("status", "planned") for sh in overlapping]
            if "failed" in statuses:
                status = "failed"
            elif "rendering" in statuses:
                status = "rendering"
            elif "needs_rerender" in statuses:
                status = "needs_rerender"
            elif all(st == "approved" for st in statuses):
                status = "approved"
            elif all(st in ("rendered", "cached", "approved") for st in statuses):
                status = "cached" if all(st == "cached" for st in statuses) else "rendered"
            else:
                status = "planned"
        out.append({
            "second": sec,
            "label": f"{sec // 60:02d}:{sec % 60:02d}",
            "status": status,
            "shot_ids": [sh["shot_id"] for sh in overlapping],
        })
    return out


def assemble_contiguous_preview(
    shots: list[dict],
    cache: ShotCache,
    out_dir: str | Path,
    version: int,
) -> Path | None:
    """Concatenate contiguous ready shots starting from shot 0 into a versioned MP4."""
    ready_paths: list[Path] = []
    for sh in sorted(shots, key=lambda s: s["start_frame"]):
        if sh.get("status") not in ("rendered", "cached", "approved"):
            break
        key = sh.get("fingerprint")
        if not key:
            break
        expected = sh["end_frame"] - sh["start_frame"] + 1
        mp4, _ = cache.lookup(key, sh.get("fps", 24), expected)
        if mp4 is None:
            break
        ready_paths.append(mp4)

    if not ready_paths:
        return None

    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    target = out_path / f"preview_v{version}.mp4"
    tmp_target = out_path / f"preview_v{version}.{uuid.uuid4().hex}.tmp.mp4"
    concat_list = out_path / f"concat_v{version}.{uuid.uuid4().hex}.txt"

    try:
        lines = [f"file '{p.resolve().as_posix()}'" for p in ready_paths]
        concat_list.write_text("\n".join(lines) + "\n", encoding="utf-8")
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-f", "concat", "-safe", "0",
                "-i", str(concat_list),
                "-c", "copy",
                "-movflags", "+faststart",
                str(tmp_target),
            ],
            check=True,
            timeout=120,
        )
        tmp_target.replace(target)
    finally:
        concat_list.unlink(missing_ok=True)
        tmp_target.unlink(missing_ok=True)

    return target
