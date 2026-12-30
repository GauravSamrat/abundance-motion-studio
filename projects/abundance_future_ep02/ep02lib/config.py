"""Episode 02 configuration, paths and validation.

Source of truth is config/scene_timeline.json (copied verbatim from the
attached package) plus config/asset_manifest.json (logical asset IDs mapped
to verified Episode 01 plates or new Episode 02 drawings).
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = PROJECT_DIR.parents[1]
EP01_DIR = REPO_ROOT / "projects" / "magic_of_words_ep01_dialogue"
CONFIG_DIR = PROJECT_DIR / "config"
ART_DIR = PROJECT_DIR / "art" / "ep02"
HELPERS_DIR = ART_DIR / "helpers"
LABELS_DIR = ART_DIR / "labels"
ASSETS_DIR = PROJECT_DIR / "assets"
TEXT_DIR = ASSETS_DIR / "text"
AUDIO_DIR = PROJECT_DIR / "audio"
NARRATION_DIR = AUDIO_DIR / "narration"
STEMS_DIR = AUDIO_DIR / "stems"
PREVIEWS_DIR = PROJECT_DIR / "previews"
FRAMES_DIR = PREVIEWS_DIR / "draft_frames"

TIMELINE_PATH = CONFIG_DIR / "scene_timeline.json"
MANIFEST_PATH = CONFIG_DIR / "asset_manifest.json"
FONT_FILE = EP01_DIR / "fonts" / "TiroDevanagariHindi-Regular.ttf"

# Episode 01 intro is REUSED as is (brand card + title card, read-only).
INTRO_REUSE = {
    "intro.brand": EP01_DIR / "art" / "bg_brand.png",
    "intro.title": EP01_DIR / "art" / "bg_title.png",
}

W, H, FPS, SR = 1080, 1920, 30, 48000
DRAFT_SIZE = (540, 960)
FINAL_SIZE = (1080, 1920)
TTS_SPEED_MAX = 1.20
DEFAULT_SPEED = 1.10
VOICE = "F5"                 # Episode 01 narrator voice (Supertonic 3)
TTS_LANG = "hi"
TTS_STEPS = 8
DEFAULT_PAUSE = 0.5
NARRATION_LEAD = 0.12        # visual lead before speech, taken out of pause_after

# Brand name is the only Latin text allowed on screen.
BRAND_LATIN = "Abundance Future"
ALLOWED_PUNCT = set(" \n\t.,;:!?।॥“”\"'‘’()[]—–-…%+×/")
DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")


class ConfigError(ValueError):
    """Configuration or content violates the Episode 02 brief."""


def load_timeline(path: Path | None = None) -> dict:
    path = path or TIMELINE_PATH
    data = json.loads(path.read_text(encoding="utf-8"))
    validate_timeline(data)
    return data


def load_manifest(path: Path | None = None) -> dict:
    path = path or MANIFEST_PATH
    data = json.loads(path.read_text(encoding="utf-8"))
    ids = [a["id"] for a in data.get("assets", [])]
    if len(ids) != len(set(ids)):
        raise ConfigError("Duplicate asset IDs in asset_manifest.json")
    return data


def is_devanagari_screen_text(text: str) -> bool:
    """True if text only uses Devanagari + allowed punctuation (+ brand)."""
    if text is None:
        return False
    cleaned = text.replace(BRAND_LATIN, "")
    for ch in cleaned:
        if ch in ALLOWED_PUNCT:
            continue
        if DEVANAGARI_RE.match(ch):
            continue
        # combining marks attached to Devanagari are inside the block above;
        # any other letter/digit (Latin, Arabic, etc.) is rejected.
        if unicodedata.category(ch).startswith(("L", "N")):
            return False
        if ch.isspace():
            continue
        # allow zero-width joiners / nukta style format characters
        if unicodedata.category(ch) == "Cf":
            continue
        return False
    return bool(DEVANAGARI_RE.search(cleaned)) or cleaned.strip() == ""


def _validate_speed(value: float, label: str) -> None:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise ConfigError(f"{label}: speed must be a number")
    if value <= 0 or value > TTS_SPEED_MAX + 1e-9:
        raise ConfigError(f"{label}: TTS speed {value} exceeds hard limit {TTS_SPEED_MAX}")


def validate_timeline(data: dict) -> None:
    if not isinstance(data, dict):
        raise ConfigError("scene_timeline.json must be an object")
    segments = data.get("segments")
    if not isinstance(segments, list) or not segments:
        raise ConfigError("scene_timeline.json has no segments")
    _validate_speed(data.get("tts_speed", DEFAULT_SPEED), "timeline.tts_speed")
    _validate_speed(data.get("tts_speed_max", TTS_SPEED_MAX), "timeline.tts_speed_max")

    intro = data.get("intro", {})
    for line in intro.get("lines", []):
        if not is_devanagari_screen_text(line):
            raise ConfigError(f"Intro line is not Devanagari (brand excepted): {line!r}")

    ids = [s.get("id") for s in segments]
    if len(ids) != len(set(ids)):
        dupes = sorted({i for i in ids if ids.count(i) > 1})
        raise ConfigError(f"Duplicate segment IDs: {dupes}")
    if len(segments) != 33:
        raise ConfigError(f"Expected 33 segments, found {len(segments)}")

    for s in segments:
        sid = s.get("id")
        if not sid:
            raise ConfigError("Segment without id")
        if not s.get("visual_id") or not s.get("visual"):
            raise ConfigError(f"{sid}: missing visual mapping")
        if not s.get("assets"):
            raise ConfigError(f"{sid}: no assets listed")
        narration = s.get("narration")
        if narration is not None and not is_devanagari_screen_text(narration):
            raise ConfigError(f"{sid}: narration must be Devanagari: {narration!r}")
        screen = s.get("screen_text")
        if not is_devanagari_screen_text(screen):
            raise ConfigError(f"{sid}: screen_text must be Devanagari (brand excepted): {screen!r}")
        pause = s.get("pause_after")
        if not isinstance(pause, (int, float)) or pause < 0:
            raise ConfigError(f"{sid}: invalid pause_after")
        _validate_speed(s.get("speed", data.get("tts_speed", DEFAULT_SPEED)), sid)
        for tr_key in ("transition_in",):
            tr = s.get(tr_key, {})
            if tr.get("type") not in ("cut", "fade", "dissolve", "zoom", "slide_left", "slide_right"):
                raise ConfigError(f"{sid}: unknown transition {tr.get('type')!r}")
            if tr.get("seconds", 0) < 0:
                raise ConfigError(f"{sid}: negative transition seconds")


def validate_asset_references(timeline: dict, manifest: dict) -> None:
    by_id = {a["id"]: a for a in manifest["assets"]}
    for s in timeline["segments"]:
        for asset_id in s["assets"]:
            if asset_id not in by_id:
                raise ConfigError(f"{s['id']}: asset {asset_id!r} is not in asset_manifest.json")
    # every manifest entry should be used somewhere
    used = {a for s in timeline["segments"] for a in s["assets"]}
    for aid in by_id:
        if aid not in used:
            raise ConfigError(f"Manifest asset {aid!r} is not used by any segment")


def rel_to_root(path: Path) -> str:
    return Path(path).resolve().relative_to(REPO_ROOT.resolve()).as_posix()
