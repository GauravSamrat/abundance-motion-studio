"""Episode 04 configuration and paths (no rendering here)."""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
REPO = PROJECT.parents[1]
SPEC_PATH = PROJECT / "EP04_PRODUCTION_SPEC.json"

FPS = 30
W, H = 1920, 1080
DRAFT_W, DRAFT_H = 960, 540
SR = 48000
CHANNELS = 2

ART = PROJECT / "art"
VOICES = PROJECT / "audio" / "voices"
STEMS = PROJECT / "audio" / "stems"
CAPTIONS = PROJECT / "captions"
BUILD = PROJECT / "build"
PREVIEWS = PROJECT / "previews"

TARGET_LUFS = -14.0
TRUE_PEAK_DB = -1.0

# Reference facts from the repo (checked in M0).
BRAND_BG = (30, 27, 23)        # #1E1B17 espresso
BRAND_CREAM = (244, 238, 227)  # #F4EEE3
BRAND_GOLD = (214, 164, 84)


def load_spec() -> dict:
    return json.loads(SPEC_PATH.read_text(encoding="utf-8"))


def dump_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def rel_to_project(path: Path) -> str:
    try:
        return path.resolve().relative_to(PROJECT.resolve()).as_posix()
    except ValueError:
        return str(path)
