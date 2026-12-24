"""Minimal local control panel + render queue + outputs gallery for AMS projects."""
from __future__ import annotations

import copy
import hashlib
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

from PIL import Image

_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))
from studio_workspace import resolve_root

ROOT = resolve_root(__file__)
os.chdir(ROOT)
sys.path.insert(0, str(ROOT / "src"))

from audio_timeline import render_audio, validate_audio
from scenes.atom import render as render_atom
from scenes.text_flow import render as render_text_flow
from scenes.ad_scene import render as render_ad_scene
from scenes.cinematic_s01 import render as render_cinematic_s01
from validator import validate_project
import ad_scene_editor
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))
import make_brand_art as brand_art
import studio_recipe

UI = ROOT / "ui" / "index.html"
PREVIEW_W, PREVIEW_H = 540, 960
PREVIEW_WIDE = (960, 540)


def preview_size(project):
    """Landscape projects (16:9 YouTube) preview at 960x540, reels at 540x960."""
    cfg = (project or {}).get("project", {})
    try:
        wide = float(cfg.get("width", 0)) > float(cfg.get("height", 0))
    except (TypeError, ValueError):
        wide = False
    return PREVIEW_WIDE if wide else (PREVIEW_W, PREVIEW_H)


RENDERERS = {"text_flow": render_text_flow, "atom_visual": render_atom,
             "ad_scene": render_ad_scene, "cinematic_s01": render_cinematic_s01}
PROJECT = STEM = DRAFT = None
OUTPUTS = {}

# Outputs gallery (S1): add/modify groups here; the UI builds filter chips + sections
# from this list, so a new folder of saved outputs only needs one entry.
GALLERY_GROUPS = [
    {
        "id": "covers", "title": "Covers & Shorts art",
        "note": "YouTube Shorts / channel covers",
        "dir": "assets/youtube", "patterns": ["*.png", "*.jpg", "*.jpeg", "*.webp"],
        "source": "Studio → Art → Cover (scripts/make_brand_art.py --only cover)",
    },
    {
        "id": "brand", "title": "Brand kit",
        "note": "Logo variants, avatar, banner",
        "dir": "assets/brand", "patterns": ["*.png", "*.jpg"],
        "source": "Studio → Art → Banner / Brand kit (scripts/make_brand_art.py --only banner / mark banner)",
    },
    {
        "id": "plates", "title": "Salon plates",
        "note": "Abundance Makeover — editorial plates",
        "dir": "assets/ad_scene", "patterns": ["*.png", "*.jpg"],
        "exclude": ["placeholder_*"],
        "source": "scripts/make_salon_art.py",
    },
    {
        "id": "episodes", "title": "Episode art",
        "note": "Electronics & AI — scene artwork",
        "dir": "assets/images", "patterns": ["*.png", "*.jpg"],
        "source": "scripts/make_ep01_assets.py · make_ep01_visuals.py · make_ep02_visuals.py",
    },
    {
        "id": "renders", "title": "Rendered videos",
        "note": "Draft & final renders (newest first)",
        "dir": "output", "patterns": ["**/*.mp4"], "sort": "newest",
        "source": "Studio → Render Draft / Render Final",
    },
]
GALLERY_ROOTS = tuple((ROOT / group["dir"]).resolve() for group in GALLERY_GROUPS)
THUMB_DIR = ROOT / "cache" / "gallery_thumbs"


def configure_project(path):
    global PROJECT, STEM, DRAFT, OUTPUTS
    candidate = Path(path)
    PROJECT = (candidate if candidate.is_absolute() else ROOT / candidate).resolve()
    STEM = PROJECT.stem[:-6] if PROJECT.stem.endswith("_draft") else PROJECT.stem
    DRAFT = PROJECT.with_name(STEM + "_draft.json")
    OUTPUTS = {
        "draft": ROOT / "output" / (STEM + "_draft"),
        "final": ROOT / "output" / (STEM + "_final"),
    }


configure_project(sys.argv[1] if len(sys.argv) > 1 else "projects/electronics_ep01.json")
JOB = {"running": False, "ok": None, "mode": None, "log": [], "started": 0.0, "output": ""}
LOCK = threading.Lock()
SERVER = None

# Art job (S2): cover / banner / brand-kit generation runs in a worker thread and
# streams generator output; results are collected from the gallery folders afterwards.
ART_JOB = {"running": False, "ok": None, "kind": None, "log": [], "started": 0.0,
           "outputs": [], "error": ""}
ART_LOCK = threading.Lock()
ART_KINDS = ("cover", "banner", "brand")
BRAND_MARK_FILES = ("logo_gold.png", "logo_black.png", "logo_cream.png",
                    "mark_gold_cream.png", "avatar_gold_cream.png")


def load_project():
    return json.loads(PROJECT.read_text(encoding="utf-8"))


def list_projects():
    """Electronics episodes plus any project that uses the ad_scene template."""
    items = []
    for file in sorted((ROOT / "projects").glob("*.json")):
        if file.stem.endswith("_draft"):
            continue
        try:
            data = json.loads(file.read_text(encoding="utf-8"))
        except Exception:
            continue
        scenes = data.get("scenes", [])
        templates = {s.get("template") for s in scenes if isinstance(s, dict)}
        if not (file.name.startswith("electronics_ep") or "ad_scene" in templates
                or "cinematic_s01" in templates):
            continue
        meta = data.get("project", {})
        items.append({
            "path": file.relative_to(ROOT).as_posix(),
            "name": meta.get("name") or file.stem,
            "scenes": len(scenes),
            "duration": round(sum(float(s.get("duration", 0)) for s in scenes), 2),
        })
    return items


def ad_scene_catalog():
    return ad_scene_editor.catalog()


def edit_ad_scene(payload):
    """Apply one ad_scene editor operation; returns the updated project."""
    project = payload["project"]
    scene_index = int(payload.get("scene", 0))
    element_index = int(payload.get("element", 0))
    op = payload.get("op")
    if op == "keyframe":
        return ad_scene_editor.upsert_keyframe(
            project, scene_index, element_index,
            payload.get("property"), payload.get("t"), payload.get("value"))
    if op == "remove_keyframe":
        return ad_scene_editor.remove_keyframe(
            project, scene_index, element_index,
            payload.get("property"), payload.get("t"))
    if op == "transform":
        return ad_scene_editor.apply_transform(
            project, scene_index, element_index,
            payload.get("t", 0), payload.get("values"))
    if op == "add_element":
        return ad_scene_editor.add_element(
            project, scene_index, payload.get("kind"), ad_scene_catalog())
    if op == "delete_element":
        return ad_scene_editor.delete_element(project, scene_index, element_index)
    raise ValueError(f"unknown edit operation: {op!r}")


def draft_name():
    return STEM + "_draft.mp4"


def final_name():
    try:
        project = load_project().get("project", {})
        return project.get("output") or (STEM + ".mp4")
    except Exception:
        return STEM + ".mp4"


def check_project(project):
    validate_project(project, PROJECT.parent)
    if "audio" in project:
        validate_audio(project["audio"], PROJECT.parent)


def render_frame(project, scene_index, t):
    scene = project["scenes"][scene_index]
    renderer = RENDERERS.get(scene.get("template"))
    if renderer is None:
        raise ValueError(f"Unsupported preview template: {scene.get('template')}")
    w, h = preview_size(project)
    ctx = {"width": w, "height": h,
           "brand": project["brand"], "draft": True}
    return renderer(scene, max(0.0, float(t)), ctx)


_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _worker_command(script_rel, args, log_path=None):
    """Command for an engine/art worker (source script or frozen --ams-worker)."""
    if getattr(sys, "frozen", False):
        cmd = [sys.executable, "--ams-worker", script_rel]
        if log_path is not None:
            cmd += ["--ams-log", str(log_path)]
        return cmd + list(args)
    return [sys.executable, str(ROOT / script_rel), *args]


def _launch_worker(script_rel, args, prefix):
    """Start a worker; frozen builds stream output through a log file because
    the packaged windowed exe has no stdio handles."""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1",
               PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    if getattr(sys, "frozen", False):
        log_path = ROOT / "cache" / "worker_logs" / f"{prefix}-{time.time_ns()}.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        if log_path.exists():
            log_path.unlink()
        proc = subprocess.Popen(
            _worker_command(script_rel, args, log_path), cwd=str(ROOT), env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=_NO_WINDOW,
        )
        return proc, log_path
    proc = subprocess.Popen(
        _worker_command(script_rel, args), cwd=str(ROOT), env=env,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        encoding="utf-8", errors="replace", bufsize=1, creationflags=_NO_WINDOW,
    )
    return proc, None


def _iter_worker_lines(proc, log_path=None):
    """Yield decoded worker output lines from a pipe or a growing log file."""
    if log_path is None:
        if proc.stdout is None:
            return
        for line in proc.stdout:
            yield line.rstrip("\r\n")
        return
    pos = 0
    pending = ""

    def drain():
        nonlocal pos, pending
        if not log_path.exists():
            return []
        try:
            with log_path.open("rb") as handle:
                handle.seek(pos)
                raw = handle.read()
        except OSError:
            return []
        if not raw:
            return []
        pos += len(raw)
        pending += raw.decode("utf-8", "replace")
        out = []
        while "\n" in pending:
            line, pending = pending.split("\n", 1)
            out.append(line.rstrip("\r"))
        return out

    while True:
        for line in drain():
            yield line
        if proc.poll() is not None:
            for _ in range(3):
                time.sleep(0.04)
                fresh = drain()
                if not fresh:
                    break
                for line in fresh:
                    yield line
            break
        time.sleep(0.08)
    if pending:
        yield pending.rstrip("\r")


def _cleanup_worker_log(log_path):
    if log_path is not None:
        try:
            log_path.unlink()
        except OSError:
            pass


def run_render(project, mode):
    log_path = None
    try:
        if mode == "draft":
            draft = copy.deepcopy(project)
            title = str(project.get("project", {}).get("name") or STEM)
            if not title.endswith("Draft"):
                title += " Draft"
            dw, dh = preview_size(project)
            draft["project"].update(name=title, width=dw, height=dh,
                                    output=draft_name())
            _write_tracked(
                DRAFT, json.dumps(draft, indent=2, ensure_ascii=False) + "\n")
            json_path = DRAFT
        else:
            json_path = PROJECT
        args = ["render", str(json_path), "--output", str(OUTPUTS[mode])]
        if mode == "final":
            args += ["--profile", "final"]
        proc, log_path = _launch_worker("src/engine.py", args, "render")
        lines = []
        for line in _iter_worker_lines(proc, log_path):
            lines.append(line.rstrip())
            with LOCK:
                JOB["log"] = lines[-40:]
        code = proc.wait()
        filename = draft_name() if mode == "draft" else final_name()
        out_file = OUTPUTS[mode] / filename
        with LOCK:
            JOB["running"] = False
            JOB["ok"] = code == 0 and out_file.is_file()
            JOB["output"] = str(out_file.relative_to(ROOT)) if out_file.is_file() else ""
            if code != 0:
                JOB["log"] = (lines + [f"engine exit code {code}"])[-40:]
    except Exception as exc:
        with LOCK:
            JOB.update(running=False, ok=False,
                       log=JOB["log"][-8:] + [f"error: {exc}"])
    finally:
        _cleanup_worker_log(log_path)


# ------------------------------------------------------------------ outputs gallery (S1)
_VIDEO_EXT = (".mp4", ".mov", ".webm")
_IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp", ".bmp")
_DURATION_CACHE = {}


def _pretty_title(stem, ext, siblings):
    pretty = {"ep01": "EP01", "ep02": "EP02", "ai": "AI", "hd": "HD", "3d": "3D", "ui": "UI"}
    words = [w for w in re.split(r"[_\-\s]+", stem) if w]
    title = " ".join(pretty.get(w.lower(), w if w.isdigit() else w[:1].upper() + w[1:]) for w in words)
    if len(siblings) > 1:
        title += " (" + ext.lstrip(".").upper() + ")"
    return title


def _gallery_files(group):
    base = (ROOT / group["dir"]).resolve()
    files, seen = [], set()
    if base.is_dir():
        for pattern in group["patterns"]:
            excludes = group.get("exclude", ())
            for path in base.glob(pattern):
                if not path.is_file():
                    continue
                rp = path.resolve()
                if rp in seen or rp.suffix.lower() not in _IMAGE_EXT + _VIDEO_EXT:
                    continue
                if any(rp.match(rule) for rule in excludes):
                    continue
                seen.add(rp)
                files.append(rp)
    if group.get("sort") == "newest":
        files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    else:
        files.sort(key=lambda p: p.name.lower())
    return files


def _safe_gallery_path(rel):
    raw = str(rel or "").strip()
    if not raw:
        raise ValueError("missing path")
    target = (ROOT / raw).resolve()
    if not any(target == root or root in target.parents for root in GALLERY_ROOTS):
        raise ValueError("path is not inside a gallery folder")
    if not target.is_file():
        raise FileNotFoundError("file not found")
    return target


def _image_size(path):
    try:
        with Image.open(path) as image:
            return int(image.size[0]), int(image.size[1])
    except Exception:
        return None


def _video_duration(path):
    stat = path.stat()
    key = (str(path), stat.st_mtime_ns, stat.st_size)
    if key in _DURATION_CACHE:
        return _DURATION_CACHE[key]
    ffprobe = shutil.which("ffprobe")
    duration = None
    if ffprobe:
        try:
            out = subprocess.run(
                [ffprobe, "-v", "error", "-show_entries", "format=duration",
                 "-of", "default=nw=1:nk=1", str(path)],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                timeout=8, creationflags=_NO_WINDOW,
            ).stdout.strip()
            duration = round(float(out), 2) if out else None
        except Exception:
            duration = None
    _DURATION_CACHE[key] = duration
    return duration


def _gallery_item(group, path, siblings):
    stat = path.stat()
    rel = path.relative_to(ROOT).as_posix()
    ext = path.suffix.lower()
    kind = "video" if ext in _VIDEO_EXT else "image"
    quoted = quote(rel, safe="/")
    stamp = str(int(stat.st_mtime))
    item = {
        "id": rel, "group": group["id"], "name": path.name,
        "title": _pretty_title(path.stem, ext, siblings.get(path.stem.lower(), set())),
        "path": rel, "abs": str(path), "kind": kind, "ext": ext.lstrip("."),
        "size": stat.st_size, "mtime": int(stat.st_mtime),
        "date": time.strftime("%d %b %Y, %I:%M %p", time.localtime(stat.st_mtime)),
        "thumb": "/api/thumb?path=" + quoted + "&v=" + stamp,
        "url": "/api/file?path=" + quoted,
        "download": "/api/file?path=" + quoted + "&download=1",
    }
    if kind == "image":
        size = _image_size(path)
        if size:
            item["width"], item["height"] = size
    else:
        duration = _video_duration(path)
        if duration:
            item["duration"] = duration
        item["subtitle"] = path.parent.name
    return item


def build_gallery():
    """Scan the configured gallery folders on disk and return the manifest."""
    groups, total = [], 0
    for group in GALLERY_GROUPS:
        files = _gallery_files(group)
        siblings = {}
        for file in files:
            siblings.setdefault(file.stem.lower(), set()).add(file.suffix.lower())
        items = []
        for file in files:
            try:
                items.append(_gallery_item(group, file, siblings))
            except OSError:
                continue
        total += len(items)
        groups.append({
            "id": group["id"], "title": group["title"], "note": group.get("note", ""),
            "source": group.get("source", ""), "dir": group["dir"],
            "count": len(items), "items": items,
        })
    return {"groups": groups, "total": total, "built": int(time.time())}


def _thumb_path(rel, width, stamp):
    key = hashlib.sha1(f"{rel}|{width}".encode("utf-8")).hexdigest()[:16]
    return THUMB_DIR / f"{key}_{stamp}_{width}.png"


def make_thumb(rel, width=560):
    """Build (or reuse) a PNG preview for an image or a video frame."""
    target = _safe_gallery_path(rel)
    width = max(160, min(2600, int(width or 560)))
    stamp = int(target.stat().st_mtime)
    out = _thumb_path(rel, width, stamp)
    if out.is_file():
        return out
    THUMB_DIR.mkdir(parents=True, exist_ok=True)
    ext = target.suffix.lower()
    tmp = out.with_name(f"{out.name}.{threading.get_ident()}.tmp")
    if ext in _IMAGE_EXT:
        with Image.open(target) as image:
            frame = image.convert("RGBA")
    elif ext in _VIDEO_EXT:
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            raise RuntimeError("ffmpeg not found on PATH")
        data = b""
        for seek in ("1", "0"):
            proc = subprocess.run(
                [ffmpeg, "-v", "error", "-ss", seek, "-i", str(target), "-frames:v", "1",
                 "-f", "image2pipe", "-vcodec", "png", "-"],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=40,
                creationflags=_NO_WINDOW)
            data = proc.stdout or b""
            if data:
                break
        if not data:
            raise RuntimeError("could not extract a video frame")
        frame = Image.open(BytesIO(data)).convert("RGBA")
    else:
        raise ValueError("unsupported file type")
    scale = min(1.0, width / max(frame.size))
    if scale < 1.0:
        frame = frame.resize(
            (max(1, round(frame.size[0] * scale)), max(1, round(frame.size[1] * scale))),
            Image.LANCZOS,
        )
    backdrop = Image.new("RGBA", frame.size, (12, 20, 34, 255))
    backdrop.alpha_composite(frame)
    try:
        backdrop.convert("RGB").save(tmp, "PNG", optimize=True)
        os.replace(tmp, out)
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass
        if not out.is_file():
            raise
    return out


# ------------------------------------------------------------------ brand & cover studio (S2)
def art_defaults():
    """Editable defaults shown by the Studio Art view."""
    cover = dict(brand_art.COVER_DEFAULTS)
    cover["overwrite"] = False
    return {
        "cover": cover,
        "banner": dict(brand_art.BANNER_DEFAULTS),
        "limits": {"badge": 12, "line1": 20, "line2": 20, "word": 36, "tagline": 64},
        "sizes": {"cover": "2160×3840 (9:16)", "banner": "2560×1440",
                  "brand": "mark 1600×1600 · avatar 1024×1024 · banner 2560×1440"},
    }


def normalize_art_request(kind, raw):
    """Validate an /api/art/generate payload and return (kind, spec)."""
    if kind not in ART_KINDS:
        raise ValueError(f"kind must be one of {', '.join(ART_KINDS)}")
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ValueError("spec must be a JSON object")
    if kind == "cover":
        return kind, brand_art.normalize_cover_spec(raw)
    spec = brand_art.normalize_banner_spec(raw)
    if kind == "brand":
        spec["overwrite"] = True  # mark assets are always rewritten; banner follows stem
    return kind, spec


def art_output_rels(kind, spec):
    """Repo-relative files a successful art job writes (in display order)."""
    if kind == "cover":
        return [f"assets/youtube/{spec['stem']}.png", f"assets/youtube/{spec['stem']}.jpg"]
    if kind == "banner":
        return [f"assets/brand/{spec['stem']}.png"]
    return [f"assets/brand/{name}" for name in BRAND_MARK_FILES] + [f"assets/brand/{spec['stem']}.png"]


def art_precheck(kind, spec):
    """Fail fast (400) when an existing file would be overwritten without opt-in."""
    if kind in ("cover", "banner") and not spec.get("overwrite"):
        existing = [rel for rel in art_output_rels(kind, spec) if (ROOT / rel).exists()]
        if existing:
            names = " / ".join(Path(rel).name for rel in existing)
            hint = "change Output name or tick overwrite"
            if kind == "banner":
                hint = "change Output name or tick overwrite (default banner overwrites)"
            raise FileExistsError(f"{names} already exists - {hint}")


def _art_items(rels):
    """Gallery manifest entries for the given repo-relative files (fresh mtimes)."""
    data = build_gallery()
    index = {item["path"]: item for group in data["groups"] for item in group["items"]}
    return [index[rel] for rel in rels if rel in index]


def _art_status():
    with ART_LOCK:
        elapsed = round(time.time() - ART_JOB["started"], 1) if ART_JOB["running"] else 0
        return {
            "running": ART_JOB["running"], "ok": ART_JOB["ok"], "kind": ART_JOB["kind"],
            "log": ART_JOB["log"][-16:], "elapsed": elapsed, "error": ART_JOB["error"],
            "outputs": list(ART_JOB["outputs"]),
        }


def run_art_job(kind, spec):
    """Worker: run scripts/make_brand_art.py as a CLI job and collect its outputs."""
    tmp = ROOT / "cache" / "art_jobs"
    log_path = None
    try:
        tmp.mkdir(parents=True, exist_ok=True)
        spec_file = tmp / f"{kind}.json"
        spec_file.write_text(json.dumps({kind: spec}, ensure_ascii=False), encoding="utf-8")
        only = ["cover"] if kind == "cover" else (["banner"] if kind == "banner" else ["mark", "banner"])
        args = ["--only", *only, "--spec", str(spec_file)]
        proc, log_path = _launch_worker("scripts/make_brand_art.py", args, "art")
        lines = [f"generating {kind} ..."]
        with ART_LOCK:
            ART_JOB["log"] = list(lines)
        for line in _iter_worker_lines(proc, log_path):
            lines.append(line.rstrip())
            with ART_LOCK:
                ART_JOB["log"] = lines[-40:]
        code = proc.wait()
        rels = art_output_rels(kind, spec)
        items = _art_items(rels) if code == 0 else []
        missing = [rel for rel in rels if rel not in {item["path"] for item in items}] if code == 0 else []
        with ART_LOCK:
            ART_JOB["running"] = False
            ART_JOB["ok"] = code == 0 and not missing
            ART_JOB["outputs"] = items
            if code != 0:
                ART_JOB["error"] = f"generator exit code {code}"
                ART_JOB["log"] = (lines + [f"generator exit code {code}"])[-40:]
            elif missing:
                ART_JOB["error"] = "missing output: " + ", ".join(missing)
                ART_JOB["log"] = (lines + ["error: " + ART_JOB["error"]])[-40:]
            else:
                ART_JOB["error"] = ""
    except Exception as exc:
        with ART_LOCK:
            ART_JOB.update(running=False, ok=False, error=str(exc),
                           log=(ART_JOB["log"][-8:] + [f"error: {exc}"]))
    finally:
        _cleanup_worker_log(log_path)


# ------------------------------------------------------------------ recipe + live edit (S3/S4)
class BusyError(RuntimeError):
    """Raised when a code save is attempted while a render or art job is active."""


class ConflictError(RuntimeError):
    """Raised when a file on disk changed after the drawer opened it."""


WATCH_ADAPTER_ORDER = [
    "library", "rig2d", "scenes.atom_renderer", "scenes.atom_vertical",
    "scenes.atom", "scenes.text_flow", "scenes.ad_scene", "scenes.cinematic_s01",
    "ad_scene_editor", "scenes",
]
WATCH_GLOBS = (
    "projects/*.json", "src/*.py", "src/scenes/*.py", "scripts/*.py", "ui/index.html",
)
WATCH_INTERVAL = 0.5
WATCH = {
    "started": False, "seq": 0, "events": [], "snapshot": None,
    "last_scan": 0.0, "last_reload": None, "last_error": "",
}
WATCH_LOCK = threading.Lock()
WATCH_THREAD = None
_ADAPTER_LOCK = threading.Lock()
_CODE_RULES = (
    ("src/", (".py",)),
    ("scripts/", (".py",)),
    ("tests/", (".py",)),
    ("ui/", (".html",)),
    ("projects/", (".json",)),
)


def _write_tracked(path, text):
    """Write a watched file and update the watcher snapshot atomically so our own
    saves are never mistaken for external edits by background watcher ticks."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with WATCH_LOCK:
        path.write_text(text, encoding="utf-8")
        try:
            rel = path.resolve().relative_to(ROOT).as_posix()
        except ValueError:
            return
        snapshot = WATCH.get("snapshot")
        if snapshot is not None:
            try:
                stat = path.stat()
            except OSError:
                snapshot.pop(rel, None)
            else:
                snapshot[rel] = (stat.st_mtime_ns, stat.st_size)


def _watch_files():
    files = {}
    for pattern in WATCH_GLOBS:
        for path in ROOT.glob(pattern):
            if not path.is_file() or path.name.endswith("_draft.json"):
                continue
            try:
                stat = path.stat()
            except OSError:
                continue
            files[path.relative_to(ROOT).as_posix()] = (stat.st_mtime_ns, stat.st_size)
    return files


def _watch_kind(rel):
    if rel.startswith("projects/"):
        return "project"
    if rel == "ui/index.html":
        return "ui"
    if rel.startswith("src/"):
        return "code"
    return "script"


def _code_kind(rel):
    if rel.startswith("projects/"):
        return "project"
    if rel == "ui/index.html":
        return "ui"
    return "code"


def _watch_push_locked(event):
    WATCH["seq"] += 1
    event = dict(event)
    event["seq"] = WATCH["seq"]
    event["time"] = round(time.time(), 3)
    event["stamp"] = time.strftime("%H:%M:%S")
    WATCH["events"].append(event)
    if len(WATCH["events"]) > 120:
        WATCH["events"] = WATCH["events"][-120:]
    if event.get("kind") == "code" and event.get("action") != "removed":
        WATCH["last_reload"] = {
            key: event.get(key) for key in
            ("ok", "path", "error", "failed", "reloaded", "action", "own", "stamp", "seq")
        }
    return event


def _reload_adapters(changed_rels=()):
    """Reload scene renderer modules after a source edit; return a result dict."""
    global studio_recipe
    result = {"ok": True, "error": "", "path": "", "reloaded": []}
    if "scripts/studio_recipe.py" in changed_rels:
        try:
            studio_recipe = importlib.reload(studio_recipe)
        except Exception as exc:
            result.update(ok=False, error=f"{type(exc).__name__}: {exc}",
                          path="scripts/studio_recipe.py")
            return result
    for name in list(WATCH_ADAPTER_ORDER):
        module = sys.modules.get(name)
        try:
            if module is None:
                importlib.import_module(name)
            else:
                importlib.reload(module)
        except Exception as exc:
            result.update(ok=False, error=f"{type(exc).__name__}: {exc}", path=name)
            return result
        if name != "scenes":
            result["reloaded"].append(name)
    try:
        import scenes as scenes_pkg
        custom = getattr(scenes_pkg, "CUSTOM_SCENES", None)
        if custom is not None and hasattr(custom, "_loaded"):
            custom._loaded.clear()
        RENDERERS["text_flow"] = scenes_pkg.text_flow.render
        RENDERERS["atom_visual"] = scenes_pkg.atom.render
        RENDERERS["ad_scene"] = scenes_pkg.ad_scene.render
        RENDERERS["cinematic_s01"] = scenes_pkg.cinematic_s01.render
    except Exception as exc:
        result.update(ok=False, error=f"{type(exc).__name__}: {exc}", path="renderers")
    return result


def reload_adapters(changed_rels=()):
    with _ADAPTER_LOCK:
        return _reload_adapters(changed_rels)


def scan_watches():
    """Compare watched file signatures with the last snapshot, reload changed
    Python modules and queue events for the Studio UI.  Returns new events."""
    with WATCH_LOCK:
        current = _watch_files()
        WATCH["last_scan"] = time.time()
        previous = WATCH["snapshot"]
        if previous is None:
            WATCH["snapshot"] = current
            return []
        if current == previous:
            return []
        changed = []
        for rel in sorted(set(previous) | set(current)):
            old, new = previous.get(rel), current.get(rel)
            if old == new:
                continue
            action = "added" if old is None else ("removed" if new is None else "changed")
            changed.append({"kind": _watch_kind(rel), "path": rel, "action": action,
                            "own": False, "ok": True})
        WATCH["snapshot"] = current
    code_rels = [ev["path"] for ev in changed if ev["kind"] == "code" and ev["action"] != "removed"]
    reload_result = reload_adapters(code_rels) if code_rels else None
    if changed:
        studio_recipe.clear_source_cache()
    events = []
    with WATCH_LOCK:
        for ev in changed:
            if ev["kind"] == "code" and ev["action"] != "removed" and reload_result:
                ev["reload"] = reload_result
                ev["ok"] = bool(reload_result.get("ok"))
                if not reload_result.get("ok"):
                    ev["error"] = reload_result.get("error", "reload failed")
                    ev["failed"] = reload_result.get("path", "")
            events.append(_watch_push_locked(ev))
    return events


def _watch_loop():
    while True:
        try:
            scan_watches()
        except Exception as exc:
            with WATCH_LOCK:
                WATCH["last_error"] = f"{type(exc).__name__}: {exc}"
        time.sleep(max(0.05, float(WATCH_INTERVAL)))


def start_watcher(interval=None):
    global WATCH_THREAD
    if interval is not None:
        WATCH_INTERVAL = float(interval)
    if WATCH_THREAD is not None and WATCH_THREAD.is_alive():
        return WATCH_THREAD
    with WATCH_LOCK:
        WATCH["snapshot"] = _watch_files()
        WATCH["started"] = True
        WATCH["last_scan"] = time.time()
        WATCH["last_error"] = ""
    WATCH_THREAD = threading.Thread(target=_watch_loop, name="ams-watch", daemon=True)
    WATCH_THREAD.start()
    return WATCH_THREAD


def watch_state(since=0):
    try:
        since = int(since or 0)
    except (TypeError, ValueError):
        since = 0
    with WATCH_LOCK:
        events = [dict(ev) for ev in WATCH["events"] if ev.get("seq", 0) > since]
        snapshot = WATCH.get("snapshot") or {}
        return {
            "ok": True, "running": bool(WATCH["started"]), "seq": WATCH["seq"],
            "events": events, "files": len(snapshot),
            "interval": WATCH_INTERVAL, "last_scan": round(WATCH["last_scan"], 2),
            "last_reload": WATCH["last_reload"], "last_error": WATCH["last_error"],
        }


def _safe_code_path(rel):
    raw = str(rel or "").strip().replace("\\", "/")
    if not raw:
        raise ValueError("missing path")
    if raw.startswith("/") or ":" in raw:
        raise ValueError("path must be relative to the studio folder")
    target = (ROOT / raw).resolve()
    try:
        relpath = target.relative_to(ROOT).as_posix()
    except ValueError:
        raise ValueError("path is outside the studio folder") from None
    if relpath.startswith("projects/"):
        rest = relpath[len("projects/"):]
        if "/" in rest:
            raise ValueError("nested project paths are not allowed")
        if rest.endswith("_draft.json"):
            raise ValueError("draft project files are generated, not edited here")
    allowed = []
    for prefix, exts in _CODE_RULES:
        if relpath.startswith(prefix):
            allowed = list(exts)
            break
    if not allowed or target.suffix.lower() not in allowed:
        raise ValueError("not an editable Studio source, project or UI file")
    if relpath.startswith("ui/") and relpath != "ui/index.html":
        raise ValueError("only ui/index.html is editable in the ui folder")
    if not target.is_file():
        raise FileNotFoundError("file not found: " + relpath)
    if target.stat().st_size > 2_500_000:
        raise ValueError("file is too large for the inline editor")
    return target, relpath


def read_code(rel):
    target, relpath = _safe_code_path(rel)
    stat = target.stat()
    try:
        # decode from bytes so CRLF line endings reach the drawer unchanged
        text = target.read_bytes().decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError(f"file is not UTF-8 text: {relpath}") from exc
    return {
        "ok": True, "path": relpath, "text": text, "line_count": len(text.splitlines()),
        # mtime_ns (~1.8e18) exceeds JS Number.MAX_SAFE_INTEGER, so it travels as a string
        "mtime_ns": str(stat.st_mtime_ns), "size": stat.st_size, "kind": _code_kind(relpath),
    }


def _encode_for_file(text, old_bytes):
    """Encode drawer text (browsers submit LF), preserving the saved file's BOM
    and CRLF/LF line endings so inline edits never rewrite a whole file."""
    if text.startswith("\ufeff"):
        text = text[1:]
    newline = "\r\n" if b"\r\n" in old_bytes else "\n"
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    if newline != "\n":
        normalized = normalized.replace("\n", newline)
    data = normalized.encode("utf-8")
    if old_bytes.startswith(b"\xef\xbb\xbf"):
        data = b"\xef\xbb\xbf" + data
    return data


def save_code(payload):
    """Inline drawer save: validate size/type/syntax, write atomically for the
    watcher, hot reload renderer modules and return a save result + event."""
    with LOCK:
        render_busy = JOB["running"]
    with ART_LOCK:
        art_busy = ART_JOB["running"]
    if render_busy or art_busy:
        raise BusyError("render or art job is running — wait for it to finish before editing code")
    target, relpath = _safe_code_path(payload.get("path"))
    text = payload.get("text")
    if not isinstance(text, str):
        raise ValueError("text must be a string")
    stat = target.stat()
    sent = payload.get("mtime_ns")
    if sent is not None and str(sent).strip() != "":
        try:
            sent_ns = int(str(sent).strip())
        except (TypeError, ValueError):
            raise ValueError("mtime_ns must be an integer nanosecond timestamp") from None
        if sent_ns != stat.st_mtime_ns:
            raise ConflictError("file changed on disk after the drawer opened it — reload it first")
    ext = target.suffix.lower()
    if ext == ".py":
        try:
            compile(text.lstrip("\ufeff"), relpath, "exec")
        except SyntaxError as exc:
            raise ValueError(f"Python syntax error at line {exc.lineno}: {exc.msg}") from None
    elif ext == ".json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"JSON error at line {exc.lineno}: {exc.msg}") from None
        if relpath.startswith("projects/"):
            if not isinstance(data, dict) or ("scenes" in data and not isinstance(data["scenes"], list)):
                raise ValueError("project JSON must be an object with a scenes list")
    elif ext == ".html":
        if "<html" not in text.lower() or "</html>" not in text.lower():
            raise ValueError("HTML file looks incomplete — need <html>…</html>")
    old_bytes = target.read_bytes()
    encoded = _encode_for_file(text, old_bytes)
    with WATCH_LOCK:
        target.write_bytes(encoded)
        snapshot = WATCH.get("snapshot")
        if snapshot is not None:
            new_stat = target.stat()
            snapshot[relpath] = (new_stat.st_mtime_ns, new_stat.st_size)
    kind = _code_kind(relpath)
    reload_result = None
    if kind == "code" and relpath.startswith("src/"):
        reload_result = reload_adapters([relpath])
    elif relpath == "scripts/studio_recipe.py":
        reload_result = reload_adapters([relpath])
    ok = True if reload_result is None else bool(reload_result.get("ok"))
    error = "" if reload_result is None else reload_result.get("error", "")
    studio_recipe.clear_source_cache()
    event = {
        "kind": kind, "path": relpath, "action": "saved", "own": True, "ok": ok,
        "reload": reload_result or {}, "error": error,
    }
    if reload_result and not reload_result.get("ok"):
        event["failed"] = reload_result.get("path", "")
    with WATCH_LOCK:
        _watch_push_locked(event)
    new_stat = target.stat()
    return {
        "ok": True, "path": relpath, "kind": kind, "mtime_ns": str(new_stat.st_mtime_ns),
        "line_count": len(text.splitlines()), "size": new_stat.st_size,
        "reload": reload_result or {"ok": True, "reloaded": []}, "error": error,
        "warning": "" if ok else f"saved, but hot reload failed: {error}",
    }


def open_code_in_editor(rel, line=1):
    target, relpath = _safe_code_path(rel)
    try:
        line = max(1, int(line or 1))
    except (TypeError, ValueError):
        line = 1
    candidates = []
    override = os.environ.get("AMS_EDITOR_CMD")
    if override:
        candidates.append([override])
    local = os.environ.get("LOCALAPPDATA", "")
    if local:
        exe = Path(local) / "Programs" / "Microsoft VS Code" / "Code.exe"
        if exe.is_file():
            candidates.append([str(exe)])
    for base in (os.environ.get("ProgramFiles", ""), os.environ.get("ProgramFiles(x86)", "")):
        if base:
            exe = Path(base) / "Microsoft VS Code" / "Code.exe"
            if exe.is_file():
                candidates.append([str(exe)])
    code_cmd = shutil.which("code")
    if code_cmd:
        candidates.append([code_cmd])
    for cmd in candidates:
        try:
            subprocess.Popen(
                cmd + ["--goto", f"{target}:{line}"], cwd=str(ROOT),
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return {"ok": True, "path": relpath, "line": line, "editor": cmd[-1]}
        except OSError:
            continue
    if sys.platform == "win32":
        try:
            os.startfile(str(target))
            return {"ok": True, "path": relpath, "line": 1, "editor": "default app"}
        except OSError:
            pass
    raise RuntimeError("No code editor found — install VS Code or set AMS_EDITOR_CMD")


def scene_recipe(project, scene_index=0, t=0.0):
    pw, ph = preview_size(project)
    data = studio_recipe.build_scene_recipe(
        project, int(scene_index), float(t), pw, ph)
    data["preview"] = {"width": pw, "height": ph}
    return data


def artifact_recipe(kind, name=None):
    return studio_recipe.build_output_recipe(kind, name)


def _file_type(path):
    return {
        ".mp4": "video/mp4", ".webm": "video/webm", ".mov": "video/quicktime",
        ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
        ".webp": "image/webp",
    }.get(path.suffix.lower(), "application/octet-stream")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, code, body, content_type):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data, code=200):
        self._send(code, json.dumps(data, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def _send_file(self, target, download=False, range_header=None):
        size = target.stat().st_size
        start, end, status = 0, size - 1, 200
        if range_header and range_header.startswith("bytes="):
            spec = range_header[6:].split(",")[0].strip()
            try:
                first, _, last = spec.partition("-")
                if first == "":
                    start = max(0, size - int(last))
                    end = size - 1
                else:
                    start = int(first)
                    end = int(last) if last else size - 1
                end = min(end, size - 1)
                if start < 0 or start > end or start >= size:
                    raise ValueError("bad range")
                status = 206
            except ValueError:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
        length = max(0, end - start + 1)
        self.send_response(status)
        self.send_header("Content-Type", _file_type(target))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        if download:
            self.send_header("Content-Disposition", f'attachment; filename="{target.name}"')
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if not length:
            return
        with target.open("rb") as handle:
            handle.seek(start)
            remaining = length
            while remaining > 0:
                chunk = handle.read(min(262144, remaining))
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                    break
                remaining -= len(chunk)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path in ("/", "/index.html"):
            self._send(200, UI.read_bytes(), "text/html; charset=utf-8")
        elif parsed.path == "/api/projects":
            self._json({"items": list_projects(),
                        "active": PROJECT.relative_to(ROOT).as_posix()})
        elif parsed.path == "/api/ad_scene/catalog":
            self._json(ad_scene_catalog())
        elif parsed.path == "/api/project":
            self._json({"project": load_project(), "path": PROJECT.relative_to(ROOT).as_posix()})
        elif parsed.path == "/api/render/status":
            with LOCK:
                elapsed = round(time.time() - JOB["started"], 1) if JOB["running"] else 0
                data = {"running": JOB["running"], "ok": JOB["ok"], "mode": JOB["mode"],
                        "output": JOB["output"], "log": JOB["log"][-16:], "elapsed": elapsed}
            self._json(data)
        elif parsed.path == "/api/video":
            mode = parse_qs(parsed.query).get("mode", ["draft"])[0]
            name = draft_name() if mode == "draft" else final_name()
            target = OUTPUTS.get(mode, OUTPUTS["draft"]) / name
            if target.is_file():
                self._send(200, target.read_bytes(), "video/mp4")
            else:
                self._json({"error": "video not found"}, 404)
        elif parsed.path == "/api/art/state":
            self._json({"defaults": art_defaults(), "job": _art_status()})
        elif parsed.path == "/api/art/status":
            self._json(_art_status())
        elif parsed.path == "/api/watch":
            query = parse_qs(parsed.query)
            self._json(watch_state((query.get("since") or ["0"])[0]))
        elif parsed.path == "/api/code":
            query = parse_qs(parsed.query)
            try:
                data = read_code((query.get("path") or [""])[0])
                raw_line = (query.get("line") or ["0"])[0]
                data["line"] = int(raw_line) if str(raw_line).strip() not in ("", "None") else None
            except FileNotFoundError as exc:
                self._json({"ok": False, "error": str(exc)}, 404)
            except ValueError as exc:
                self._json({"ok": False, "error": str(exc)}, 400)
            else:
                self._json(data)
        elif parsed.path == "/api/recipe":
            query = parse_qs(parsed.query)
            try:
                kind = (query.get("kind") or ["scene"])[0].strip().lower()
                if kind in ("", "scene"):
                    data = scene_recipe(
                        load_project(), int((query.get("scene") or ["0"])[0]),
                        float((query.get("t") or ["0"])[0]))
                else:
                    data = artifact_recipe(kind, (query.get("name") or [None])[0])
            except Exception as exc:
                self._json({"ok": False, "error": str(exc)}, 400)
            else:
                self._json(data)
        elif parsed.path == "/api/outputs":
            self._json(build_gallery())
        elif parsed.path == "/api/thumb":
            try:
                query = parse_qs(parsed.query)
                thumb = make_thumb((query.get("path") or [""])[0],
                                   int((query.get("w") or ["560"])[0] or 560))
                self._send(200, thumb.read_bytes(), "image/png")
            except FileNotFoundError as exc:
                self._json({"error": str(exc)}, 404)
            except (ValueError, RuntimeError, OSError) as exc:
                self._json({"error": str(exc)}, 400)
        elif parsed.path == "/api/file":
            query = parse_qs(parsed.query)
            try:
                target = _safe_gallery_path((query.get("path") or [""])[0])
            except FileNotFoundError as exc:
                self._json({"error": str(exc)}, 404)
                return
            except ValueError as exc:
                self._json({"error": str(exc)}, 400)
                return
            self._send_file(target, download=bool(query.get("download")),
                            range_header=self.headers.get("Range"))
        else:
            self._json({"error": "Not found"}, 404)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
            if self.path == "/api/open":
                rel = str(payload.get("path", ""))
                target = (ROOT / rel).resolve()
                if target.parent != (ROOT / "projects").resolve() or not target.is_file():
                    raise ValueError("unknown project path")
                with LOCK:
                    if JOB["running"]:
                        self._json({"ok": False, "error": "render running"}, 409)
                        return
                    configure_project(target)
                    JOB.update(ok=None, mode=None, log=[], started=0.0, output="")
                    data = load_project()
                self._json({"ok": True, "project": data,
                            "path": PROJECT.relative_to(ROOT).as_posix()})
            elif self.path == "/api/ad_scene/edit":
                updated = edit_ad_scene(payload)
                self._json({"ok": True, "project": updated})
            elif self.path == "/api/preview":
                image = render_frame(payload["project"], int(payload["scene"]), float(payload["t"]))
                buffer = BytesIO()
                image.convert("RGB").save(buffer, format="PNG")
                self._send(200, buffer.getvalue(), "image/png")
            elif self.path == "/api/art/generate":
                kind, spec = normalize_art_request(payload.get("kind"), payload.get("spec"))
                art_precheck(kind, spec)
                with LOCK:
                    render_busy = JOB["running"]
                if render_busy:
                    self._json({"ok": False, "error": "a render is running - wait for it to finish"}, 409)
                    return
                with ART_LOCK:
                    if ART_JOB["running"]:
                        self._json({"ok": False, "error": "an art job is already running"}, 409)
                        return
                    ART_JOB.update(running=True, ok=None, kind=kind,
                                   log=[f"starting {kind} ..."], started=time.time(),
                                   outputs=[], error="")
                threading.Thread(target=run_art_job, args=(kind, spec), daemon=True).start()
                self._json({"ok": True, "kind": kind, "spec": spec})
            elif self.path in ("/api/save", "/api/validate"):
                project = payload["project"]
                check_project(project)
                if self.path == "/api/save":
                    _write_tracked(
                        PROJECT, json.dumps(project, indent=2, ensure_ascii=False) + "\n")
                self._json({"ok": True})
            elif self.path == "/api/audio":
                project = payload["project"]
                validate_project(project, PROJECT.parent)
                if "audio" not in project:
                    raise ValueError("project has no audio block")
                validate_audio(project["audio"], PROJECT.parent)
                duration = sum(float(s["duration"]) for s in project["scenes"])
                target = ROOT / "cache" / "preview_mix.wav"
                target.parent.mkdir(parents=True, exist_ok=True)
                render_audio(project["audio"], PROJECT.parent, duration, target)
                self._send(200, target.read_bytes(), "audio/wav")
            elif self.path == "/api/reveal":
                target = _safe_gallery_path(payload.get("path", ""))
                action = payload.get("action", "select")
                if sys.platform != "win32":
                    raise ValueError("reveal is Windows-only")
                if action == "open":
                    os.startfile(str(target))
                elif action in ("select", "folder"):
                    subprocess.Popen(f'explorer /select,"{target}"')
                else:
                    raise ValueError(f"unknown reveal action: {action!r}")
                self._json({"ok": True, "path": str(target)})
            elif self.path == "/api/recipe":
                try:
                    kind = str(payload.get("kind") or "scene").strip().lower()
                    if kind in ("", "scene"):
                        project = payload.get("project") or load_project()
                        data = scene_recipe(project, payload.get("scene", 0), payload.get("t", 0))
                    else:
                        data = artifact_recipe(kind, payload.get("name"))
                except Exception as exc:
                    self._json({"ok": False, "error": str(exc)}, 400)
                else:
                    self._json(data)
            elif self.path == "/api/code":
                self._json(save_code(payload))
            elif self.path == "/api/open_code":
                self._json(open_code_in_editor(payload.get("path"), payload.get("line", 1)))
            elif self.path == "/api/watch":
                action = payload.get("action", "scan")
                if action == "scan":
                    events = scan_watches()
                    state = watch_state(payload.get("since", 0))
                    state["scan"] = events
                    self._json(state)
                elif action == "reset":
                    with WATCH_LOCK:
                        WATCH["snapshot"] = _watch_files()
                        WATCH["last_scan"] = time.time()
                    self._json(watch_state(payload.get("since", 0)))
                else:
                    raise ValueError(f"unknown watch action: {action!r}")
            elif self.path == "/api/quit":
                with LOCK:
                    busy = JOB["running"]
                if busy:
                    self._json({"ok": False, "error": "render running"}, 409)
                else:
                    self._json({"ok": True})
                    if SERVER is not None:
                        threading.Thread(target=SERVER.shutdown, daemon=True).start()
            elif self.path == "/api/render":
                project = payload["project"]
                mode = payload.get("mode", "draft")
                if mode not in ("draft", "final"):
                    raise ValueError("mode must be draft or final")
                with ART_LOCK:
                    art_busy = ART_JOB["running"]
                if art_busy:
                    self._json({"ok": False, "error": "art generation is running - wait for it to finish"}, 409)
                    return
                with LOCK:
                    if JOB["running"]:
                        self._json({"ok": False, "error": "a render is already running"}, 409)
                        return
                check_project(project)
                with LOCK:
                    JOB.update(running=True, ok=None, mode=mode,
                               log=["starting " + mode + " render..."],
                               started=time.time(), output="")
                _write_tracked(
                    PROJECT, json.dumps(project, indent=2, ensure_ascii=False) + "\n")
                threading.Thread(target=run_render, args=(project, mode), daemon=True).start()
                self._json({"ok": True, "mode": mode})
            else:
                self._json({"error": "Not found"}, 404)
        except FileNotFoundError as exc:
            self._json({"ok": False, "error": str(exc)}, 404)
        except (BusyError, ConflictError) as exc:
            self._json({"ok": False, "error": str(exc)}, 409)
        except Exception as exc:
            self._json({"ok": False, "error": str(exc)}, 400)


if __name__ == "__main__":
    print(f"AMS UI -> http://127.0.0.1:8770  ({PROJECT.relative_to(ROOT)})")
    start_watcher()
    SERVER = ThreadingHTTPServer(("127.0.0.1", 8770), Handler)
    SERVER.serve_forever()

