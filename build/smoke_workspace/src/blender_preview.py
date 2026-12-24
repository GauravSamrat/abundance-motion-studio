"""Shared CPU preview settings for standalone Blender scripts."""

import os
from pathlib import Path


def configure_preview(scene):
    # Blender 4 exposes the build flag through its Cycles extension.
    # Unknown builds can still produce a noisy preview without a denoiser.
    import _cycles

    scene.cycles.use_denoising = bool(getattr(_cycles, "with_openimagedenoise", False))
    if not scene.cycles.use_denoising:
        print("AMS preview: OpenImageDenoise unavailable, using raw samples")
    cpu_count = getattr(os, "process_cpu_count", os.cpu_count)
    threads = cpu_count() or 1
    if hasattr(os, "sched_getaffinity"):
        threads = min(threads, len(os.sched_getaffinity(0)))
    scene.render.threads_mode = "FIXED"
    scene.render.threads = max(1, min(2, threads))


def output_root(root):
    path = Path(os.environ.get("AMS_BLENDER_OUTPUT", root / "output")).resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


def render_stage_preview():
    """Skip intermediate stills when the source-based world build is running."""
    if os.environ.get("AMS_SKIP_PREVIEWS") != "1":
        import bpy
        bpy.ops.render.render(write_still=True)


def ensure_numpy(root):
    """Prefer Blender's distribution; allow an explicitly configured compatible fallback."""
    import sys
    try:
        import numpy
    except ModuleNotFoundError as exc:
        fallback_value = os.environ.get("AMS_BLENDER_NUMPY_PATH")
        fallback = Path(fallback_value).expanduser().resolve() if fallback_value else None
        if (exc.name != "numpy" or sys.version_info[:2] != (3, 12)
                or sys.platform != "linux" or fallback is None
                or not (fallback / "numpy").is_dir()):
            raise RuntimeError("Blender needs NumPy. See STABILIZATION.md") from exc
        sys.path.insert(0, str(fallback))
        import numpy
    return numpy.__version__
