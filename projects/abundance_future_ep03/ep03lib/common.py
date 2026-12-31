"""Shared paths and helpers. Episode 01 and 02 are read only."""
import json
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
ROOT = PROJECT.parents[1]
REL = "projects/abundance_future_ep03"
EP01 = ROOT / "projects" / "magic_of_words_ep01_dialogue"
EP02 = ROOT / "projects" / "abundance_future_ep02"
FONT = EP01 / "fonts" / "TiroDevanagariHindi-Regular.ttf"
ART, TEXT, AUDIO = PROJECT / "art" / "ep03", PROJECT / "assets" / "text", PROJECT / "audio"
NARRATION = AUDIO / "narration"
W, H, FPS, SR = 1080, 1920, 30, 48000


def load_shots():
    return json.loads((PROJECT / "config" / "shots.json").read_text(encoding="utf-8"))


def save_json(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def plate_path(ref):
    kind, name = ref.split(":")
    if kind == "new":
        return ART / f"{name}.png"
    return EP01 / "art" / "bg_brand.png" if name == "brand" else EP01 / "art" / "gen" / f"{name}.png"


def rel(path):
    return Path(path).resolve().relative_to(ROOT).as_posix()
