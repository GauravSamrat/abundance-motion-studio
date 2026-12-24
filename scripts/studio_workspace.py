"""Workspace bootstrap for the packaged AMS Studio desktop app (S5).

Standard library only. A frozen build ships a read-only seed copy of the
working folders (src, scripts, ui, projects, assets, audio). On first launch
(or after an app update) the seed is copied into a writable workspace under
%LOCALAPPDATA%\\AMS Studio\\workspace so renders, covers and cache files never
need administrator rights inside the install folder.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import sys
from pathlib import Path

SEED_DIRS = ("src", "scripts", "ui", "projects", "assets", "audio")
IGNORE_DIR_NAMES = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
IGNORE_SUFFIXES = {".pyc", ".pyo"}
SEED_MARKER = ".ams_seed"


def _ignored(path: Path, root: Path) -> bool:
    rel = path.relative_to(root)
    if any(part in IGNORE_DIR_NAMES for part in rel.parts[:-1]):
        return True
    return path.suffix.lower() in IGNORE_SUFFIXES


def iter_seed_files(source: Path, dirs=SEED_DIRS):
    """Yield (relative_posix_path, absolute_path) for every seed file."""
    for name in dirs:
        root = source / name
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*")):
            if path.is_file() and not _ignored(path, source):
                yield path.relative_to(source).as_posix(), path


def stage_workspace(source_root: Path, target: Path, dirs=SEED_DIRS) -> int:
    """Copy the seed folders into a clean staging directory for packaging."""
    source_root = Path(source_root)
    target = Path(target)
    if target.exists():
        shutil.rmtree(target)
    count = 0
    for rel, path in iter_seed_files(source_root, dirs):
        out = target / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, out)
        count += 1
    return count


def seed_signature(bundle_root: Path, dirs=SEED_DIRS) -> str:
    """Cheap change fingerprint for the bundled workspace seed."""
    digest = hashlib.sha256()
    bundle_root = Path(bundle_root)
    for rel, path in iter_seed_files(bundle_root, dirs):
        stat = path.stat()
        digest.update(f"{rel}|{stat.st_size}|{stat.st_mtime_ns}\n".encode("utf-8"))
    return digest.hexdigest()


def seed_workspace(bundle_root: Path, workspace: Path, dirs=SEED_DIRS, *,
                   force: bool = False) -> Path:
    """Create/refresh the writable workspace from the bundled seed."""
    bundle_root = Path(bundle_root)
    workspace = Path(workspace)
    workspace.mkdir(parents=True, exist_ok=True)
    marker = workspace / SEED_MARKER
    signature = seed_signature(bundle_root, dirs)
    current = ""
    if marker.is_file():
        try:
            current = marker.read_text(encoding="utf-8").strip()
        except OSError:
            current = ""
    if force or current != signature:
        for rel, path in iter_seed_files(bundle_root, dirs):
            out = workspace / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, out)
        marker.write_text(signature + "\n", encoding="utf-8")
    (workspace / "cache").mkdir(parents=True, exist_ok=True)
    (workspace / "output").mkdir(parents=True, exist_ok=True)
    return workspace


def default_workspace() -> Path:
    override = os.environ.get("AMS_STUDIO_WORKSPACE", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    return (Path(base) / "AMS Studio" / "workspace").resolve()


def resolve_root(script_file: str | Path) -> Path:
    """Return the active workspace/repository root for a scripts/*.py module.

    Frozen builds carry the workspace path in AMS_STUDIO_WORKSPACE (set by
    studio_launcher.py); development runs keep using the repository root.
    """
    override = os.environ.get("AMS_STUDIO_WORKSPACE", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    if getattr(sys, "frozen", False):
        return default_workspace()
    return Path(script_file).resolve().parent.parent


def bundle_root() -> Path:
    """Folder that contains the bundled seed in a frozen build."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass).resolve()
    return Path(__file__).resolve().parent.parent


def prepare_workspace() -> Path:
    """Seed (frozen only) and return the active workspace path."""
    override = os.environ.get("AMS_STUDIO_WORKSPACE", "").strip()
    if getattr(sys, "frozen", False):
        workspace = default_workspace()
        seed = bundle_root() / "seed"
        if not seed.is_dir():
            raise RuntimeError(f"Bundled workspace seed missing: {seed}")
        seed_workspace(seed, workspace)
    elif override:
        workspace = Path(override).expanduser().resolve()
        workspace.mkdir(parents=True, exist_ok=True)
    else:
        workspace = Path(__file__).resolve().parent.parent
    os.environ["AMS_STUDIO_WORKSPACE"] = str(workspace)
    return workspace
