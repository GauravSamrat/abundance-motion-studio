"""Focused tests for Studio 2 ShotCache and Time Machine Ch1 integration."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STUDIO2 = ROOT / "studio2"
if str(STUDIO2) not in sys.path:
    sys.path.insert(0, str(STUDIO2))

from shot_cache import (  # noqa: E402
    ShotCache,
    assemble_contiguous_preview,
    build_shot_fingerprint,
    compute_second_status,
)
from tm_integration import default_tm_shots, render_tm_shot  # noqa: E402


def test_fingerprint_isolation_and_dependencies():
    shots = default_tm_shots()
    s1, s2 = shots[0], shots[1]
    fp1_before = build_shot_fingerprint(s1)
    fp2_before = build_shot_fingerprint(s2)

    # Changing Shot 1 camera must only change Shot 1 fingerprint
    s1["camera"]["lens_mm"] = 85
    fp1_after = build_shot_fingerprint(s1)
    fp2_after = build_shot_fingerprint(s2)

    assert fp1_after != fp1_before
    assert fp2_after == fp2_before


def test_second_by_second_status_mapping():
    shots = [
        {"shot_id": "s1", "start_frame": 1, "end_frame": 48, "status": "cached"},
        {"shot_id": "s2", "start_frame": 49, "end_frame": 72, "status": "needs_rerender"},
        {"shot_id": "s3", "start_frame": 73, "end_frame": 96, "status": "planned"},
    ]
    secs = compute_second_status(shots, total_seconds=5, fps=24)
    assert [s["status"] for s in secs] == [
        "cached",
        "cached",
        "needs_rerender",
        "planned",
        "not_planned",
    ]
    assert secs[0]["label"] == "00:00"
    assert secs[4]["label"] == "00:04"


def test_failed_or_corrupt_render_never_cached(tmp_path):
    cache = ShotCache(tmp_path / "cache")
    key = "deadbeef" * 8
    cache.mp4_path(key).write_bytes(b"not a valid mp4")
    cache.sha_path(key).write_text("badsha", encoding="utf-8")
    cache.meta_path(key).write_text("{}", encoding="utf-8")

    mp4, meta = cache.lookup(key, fps=24, expected_frames=24)
    assert mp4 is None
    assert meta is None


def test_tm_real_shots_cache_reuse_and_contiguous_preview(tmp_path):
    cache = ShotCache(tmp_path / "tm_cache")
    preview_dir = tmp_path / "previews"
    shots = default_tm_shots()

    # 1. First render of Shot 1 & Shot 2 -> cache miss, rendered
    r1 = render_tm_shot(shots[0], cache)
    r2 = render_tm_shot(shots[1], cache)
    assert r1["cached"] is False and shots[0]["status"] == "rendered"
    assert r2["cached"] is False and shots[1]["status"] == "rendered"
    assert r1["meta"]["reason"] == "cache_miss_rendered"

    p1 = assemble_contiguous_preview(shots, cache, preview_dir, version=1)
    assert p1 is not None and p1.is_file()

    # 2. Second render of Shot 1 & Shot 2 -> cache hit, reused
    r1_hit = render_tm_shot(shots[0], cache)
    r2_hit = render_tm_shot(shots[1], cache)
    assert r1_hit["cached"] is True and shots[0]["status"] == "cached"
    assert r2_hit["cached"] is True and shots[1]["status"] == "cached"
    assert shots[0]["cache_reason"] == "cache_hit"

    # 3. Edit Shot 1 camera -> only Shot 1 re-renders; Shot 2 remains cached
    shots[0]["camera"]["lens_mm"] = 35
    r1_edit = render_tm_shot(shots[0], cache)
    r2_still_cached = render_tm_shot(shots[1], cache)
    assert r1_edit["cached"] is False and shots[0]["status"] == "rendered"
    assert r2_still_cached["cached"] is True and shots[1]["status"] == "cached"

    # 4. Versioned preview does not overwrite v1
    p2 = assemble_contiguous_preview(shots, cache, preview_dir, version=2)
    assert p2 is not None and p2.is_file()
    assert p1.is_file() and p2.name == "preview_v2.mp4"
