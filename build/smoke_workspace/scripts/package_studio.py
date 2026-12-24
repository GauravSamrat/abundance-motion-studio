#!/usr/bin/env python3
"""Build the standalone AMS Studio desktop app with PyInstaller (S5).

Usage (from the repository root, in the project venv):
    python scripts/package_studio.py            # build + smoke-test + zip
    python scripts/package_studio.py --no-zip   # skip the portable zip
    python scripts/package_studio.py --skip-build   # smoke-test existing build

Output:
    dist/AMS Studio/AMS Studio.exe   (portable onedir desktop app)
    dist/AMS-Studio-<version>-win64.zip

The PyInstaller build itself installs nothing; PyInstaller must already be
available in the venv (`python -m pip install pyinstaller`). The script stages
a read-only workspace seed from src, scripts, ui, projects, assets and audio;
on first launch the app copies that seed to
%LOCALAPPDATA%\\AMS Studio\\workspace (override with AMS_STUDIO_WORKSPACE).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
import studio_workspace  # noqa: E402

APP_NAME = "AMS Studio"
BUILD_DIR = ROOT / "build"
PYINSTALLER_DIR = BUILD_DIR / "pyinstaller"
SEED_DIR = BUILD_DIR / "studio_seed"
SMOKE_DIR = BUILD_DIR / "smoke_workspace"
SMOKE_REPORT = BUILD_DIR / "smoke_report.json"


def engine_version() -> str:
    text = (ROOT / "src" / "engine.py").read_text(encoding="utf-8")
    match = re.search(r'^VERSION\s*=\s*"([^"]+)"', text, re.M)
    return match.group(1) if match else "0.0.0"


def check_pyinstaller() -> str:
    try:
        out = subprocess.run(
            [sys.executable, "-m", "PyInstaller", "--version"],
            cwd=str(ROOT), capture_output=True, text=True, timeout=60,
        )
    except OSError as exc:
        raise SystemExit(f"PyInstaller not available: {exc}")
    if out.returncode != 0:
        raise SystemExit(
            "PyInstaller is not installed in this Python environment.\n"
            "Run: python -m pip install pyinstaller\n" + (out.stderr or out.stdout or "").strip()
        )
    return (out.stdout or "").strip().splitlines()[-1]


def hidden_imports() -> list[str]:
    names: list[str] = []
    src = ROOT / "src"
    for path in sorted(src.glob("*.py")):
        if path.stem != "__init__":
            names.append(path.stem)
    for package in sorted(p for p in src.iterdir() if p.is_dir() and (p / "__init__.py").is_file()):
        if package.name == "__pycache__":
            continue
        names.append(package.name)
        for path in sorted(package.glob("*.py")):
            if path.stem != "__init__":
                names.append(f"{package.name}.{path.stem}")
    return names


def stage_seed() -> tuple[int, int]:
    count = studio_workspace.stage_workspace(ROOT, SEED_DIR)
    required = (
        "src/engine.py", "scripts/studio_ui.py", "scripts/studio_app.py",
        "scripts/studio_launcher.py", "scripts/make_brand_art.py",
        "ui/index.html", "projects/electronics_ep01.json",
    )
    missing = [rel for rel in required if not (SEED_DIR / rel).is_file()]
    if missing:
        raise SystemExit("Seed staging is incomplete: " + ", ".join(missing))
    size = sum(path.stat().st_size for path in SEED_DIR.rglob("*") if path.is_file())
    return count, size


def build(pyinstaller_version: str) -> Path:
    for target in (PYINSTALLER_DIR, ROOT / "dist" / APP_NAME):
        if target.exists():
            shutil.rmtree(target)
    counts, size = stage_seed()
    print(f"Staged {counts} seed files ({size / (1024 * 1024):.1f} MB) -> {SEED_DIR.relative_to(ROOT)}")
    command = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onedir", "--windowed",
        "--name", APP_NAME,
        "--distpath", str(ROOT / "dist"),
        "--workpath", str(PYINSTALLER_DIR),
        "--specpath", str(PYINSTALLER_DIR),
        "--paths", str(SCRIPTS),
        "--paths", str(ROOT / "src"),
        "--add-data", f"{SEED_DIR}{os.pathsep}seed",
        "--exclude-module", "tkinter",
        "--exclude-module", "pytest",
        "--exclude-module", "torch",
        "--exclude-module", "IPython",
    ]
    # The frozen app runs workspace copies of src/*.py and scripts/*.py via
    # runpy; hidden imports make PyInstaller analyse them now so their stdlib
    # and third-party dependencies (wave, PIL, numpy, ...) are bundled.
    for name in hidden_imports():
        command += ["--hidden-import", name]
    command.append(str(SCRIPTS / "studio_launcher.py"))
    print(f"PyInstaller {pyinstaller_version}: building {APP_NAME} ...")
    started = time.time()
    proc = subprocess.run(command, cwd=str(ROOT))
    if proc.returncode != 0:
        raise SystemExit(f"PyInstaller failed with exit code {proc.returncode}")
    exe = ROOT / "dist" / APP_NAME / f"{APP_NAME}.exe"
    bundled_seed = exe.parent / "_internal" / "seed"
    if not exe.is_file():
        raise SystemExit(f"Build finished but executable is missing: {exe}")
    if not (bundled_seed / "scripts" / "studio_ui.py").is_file():
        raise SystemExit(f"Bundled seed missing under {bundled_seed}")
    print(f"Built {exe} in {time.time() - started:.1f} s")
    return exe


def smoke_test(exe: Path) -> dict:
    if not exe.is_file():
        raise SystemExit(f"Executable not found: {exe}")
    if SMOKE_DIR.exists():
        shutil.rmtree(SMOKE_DIR)
    if SMOKE_REPORT.exists():
        SMOKE_REPORT.unlink()
    SMOKE_DIR.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, AMS_STUDIO_WORKSPACE=str(SMOKE_DIR))
    started = time.time()
    proc = subprocess.run(
        [str(exe), "--smoke", "--smoke-report", str(SMOKE_REPORT)],
        cwd=str(exe.parent), env=env, timeout=240,
    )
    if proc.returncode != 0:
        detail = SMOKE_REPORT.read_text(encoding="utf-8") if SMOKE_REPORT.is_file() else "(no report)"
        raise SystemExit(f"Packaged app smoke test failed (exit {proc.returncode}):\n{detail}")
    try:
        report = json.loads(SMOKE_REPORT.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Smoke report missing or invalid: {exc}")
    required = ("ok", "frozen", "workspace", "project", "scenes", "home_has_doctype", "gallery_total")
    missing = [key for key in required if key not in report]
    if missing or not report.get("ok"):
        raise SystemExit("Smoke report failed checks: " + json.dumps(report, ensure_ascii=False))
    if not report.get("frozen") or not report.get("home_has_doctype"):
        raise SystemExit("Smoke report unexpected values: " + json.dumps(report, ensure_ascii=False))
    print(
        f"Smoke OK in {time.time() - started:.1f} s: frozen={report['frozen']} "
        f"project={report.get('project')} scenes={report.get('scenes')} "
        f"gallery={report.get('gallery_total')} workspace={report.get('workspace')}"
    )
    return report


def make_zip(version: str) -> Path:
    dist = ROOT / "dist"
    archive_base = dist / f"AMS-Studio-{version}-win64"
    archive = archive_base.with_suffix(".zip")
    if archive.exists():
        archive.unlink()
    made = shutil.make_archive(str(archive_base), "zip", root_dir=str(dist), base_dir=APP_NAME)
    path = Path(made)
    print(f"Portable zip: {path} ({path.stat().st_size / (1024 * 1024):.1f} MB)")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Package AMS Studio as a standalone Windows desktop app (S5).")
    parser.add_argument("--no-zip", action="store_true", help="do not create the portable zip archive")
    parser.add_argument("--skip-build", action="store_true", help="reuse the existing dist/AMS Studio build")
    parser.add_argument("--skip-smoke", action="store_true", help="do not launch the packaged app for a smoke test")
    args = parser.parse_args(argv)
    exe = ROOT / "dist" / APP_NAME / f"{APP_NAME}.exe"
    version = engine_version()
    if not args.skip_build:
        pyinstaller_version = check_pyinstaller()
        exe = build(pyinstaller_version)
    elif not exe.is_file():
        raise SystemExit(f"--skip-build requested but {exe} does not exist")
    if not args.skip_smoke:
        smoke_test(exe)
    if not args.no_zip:
        make_zip(version)
    print(f"Package ready: {exe}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
