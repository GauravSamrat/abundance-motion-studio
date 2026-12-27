"""AMS Studio v2. Run: python studio2/server.py   Check: python studio2/server.py --check"""
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from scene import evaluated_scene, validate
from shot_cache import ShotCache, assemble_contiguous_preview, compute_second_status
from tm_integration import TM_CACHE_DIR, TM_PREVIEW_DIR, default_tm_shots, render_tm_shot

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
OUT = ROOT / "out"
PROJECT = ROOT / "projects" / "lab3d_default.json"
HILL = ROOT.parent / "projects" / "hill_kumaon"   # shared motion files + timeline (single source)
HILL_TIMELINE = HILL / "timeline.json"
HILL_SCENE = HILL / "hill_scene.py"
HILL_RENDER_DIR = OUT / "hill_render"
HILL_PNG = OUT / "hill_render.png"          # last single-frame hill render (served at /hill_render.png)
HILL_TIMEOUT = float(os.environ.get("AMS_HILL_TIMEOUT", "600"))
PORT = int(os.environ.get("AMS_PORT", "8771"))
LOCK = threading.Lock()  # one Blender render at a time
TM_STATE = {
    "total_seconds": 8,
    "fps": 24,
    "shots": default_tm_shots(),
    "preview_version": 0,
    "preview_url": None,
}


def _tm_payload():
    seconds = compute_second_status(TM_STATE["shots"], TM_STATE["total_seconds"], TM_STATE["fps"])
    return {
        "total_seconds": TM_STATE["total_seconds"],
        "fps": TM_STATE["fps"],
        "shots": TM_STATE["shots"],
        "seconds": seconds,
        "preview_url": TM_STATE["preview_url"],
    }

STATIC = {
    "/": (WEB / "index.html", "text/html; charset=utf-8"),
    "/index.html": (WEB / "index.html", "text/html; charset=utf-8"),
    "/styles.css": (WEB / "styles.css", "text/css; charset=utf-8"),
    "/app.js": (WEB / "app.js", "text/javascript; charset=utf-8"),
    "/tm_timeline.js": (WEB / "tm_timeline.js", "text/javascript; charset=utf-8"),
    "/hill": (WEB / "hill.html", "text/html; charset=utf-8"),
    "/hill.html": (WEB / "hill.html", "text/html; charset=utf-8"),
    "/hill.js": (WEB / "hill.js", "text/javascript; charset=utf-8"),
    "/motion.js": (HILL / "motion.js", "text/javascript; charset=utf-8"),
    "/presets.json": (HILL / "presets.json", "application/json; charset=utf-8"),
    "/hill_render.png": (HILL_PNG, "image/png"),
}


def load_hill_timeline():
    return json.loads(HILL_TIMELINE.read_text(encoding="utf-8-sig"))


def validate_hill_timeline(data):
    """Hill timeline v2: must carry camera keys and a positive frame count."""
    if not isinstance(data, dict):
        raise ValueError("timeline must be a JSON object")
    if not isinstance(data.get("camera_keys"), list):
        raise ValueError("timeline needs a camera_keys list")
    frames = data.get("frames")
    if not isinstance(frames, (int, float)) or not 1 <= frames <= 200000:
        raise ValueError("timeline needs frames between 1 and 200000")
    if not isinstance(data.get("fps", 24), (int, float)) or not 1 <= data.get("fps", 24) <= 240:
        raise ValueError("fps must be 1..240")
    clean = json.loads(json.dumps(data))
    clean["frames"] = int(round(clean["frames"]))
    clean.setdefault("fps", 24)
    clean.setdefault("version", 2)
    return clean


def save_hill_timeline(data):
    clean = validate_hill_timeline(data)
    tmp = HILL_TIMELINE.with_suffix(".tmp")
    tmp.write_text(json.dumps(clean, indent=2) + "\n", encoding="utf-8")
    tmp.replace(HILL_TIMELINE)
    return clean


def empty_project():
    return {"name": "My First 3D Scene", "fps": 24, "frame": 0,
            "render": {"width": 640, "height": 360}, "objects": []}


def load_project():
    if PROJECT.exists():
        return validate(json.loads(PROJECT.read_text(encoding="utf-8")))
    return validate(empty_project())


def save_project(data):
    clean = validate(data)
    PROJECT.parent.mkdir(parents=True, exist_ok=True)
    tmp = PROJECT.with_suffix(".tmp")
    tmp.write_text(json.dumps(clean, indent=2), encoding="utf-8")
    tmp.replace(PROJECT)
    return clean


def render(data):
    blender = os.environ.get("AMS_BLENDER") or shutil.which("blender")
    if not blender:
        raise RuntimeError("Blender not found. Add it to PATH or set AMS_BLENDER.")
    scene = evaluated_scene(data)
    OUT.mkdir(exist_ok=True)
    job, png = OUT / "scene.json", OUT / "preview.png"
    job.write_text(json.dumps(scene, indent=2), encoding="utf-8")
    png.unlink(missing_ok=True)
    start = time.time()
    run = subprocess.run(
        [blender, "--background", "--factory-startup", "--python-exit-code", "1",
         "--python", str(ROOT / "blender_job.py"), "--", str(job), str(png)],
        capture_output=True, text=True, errors="replace", timeout=180)
    if run.returncode != 0 or not png.exists():
        raise RuntimeError("Blender failed:\n" + (run.stdout + run.stderr)[-1500:])
    return round(time.time() - start, 1)


def render_hill(data):
    """Render one frame of a Hill Kumaon timeline with Blender (hill_scene.py).
    Needs Blender on this machine (run Studio 2 on Colab with AMS_BLENDER set). The PNG is
    copied to out/hill_render.png and returned as {png: '/hill_render.png?t=...'}."""
    if not isinstance(data, dict):
        raise ValueError("request must be a JSON object")
    tl = validate_hill_timeline(data.get("timeline"))
    frame = data.get("frame", 0)
    if isinstance(frame, bool) or not isinstance(frame, (int, float)) or frame != int(frame):
        raise ValueError("frame must be a whole number")
    frame = max(0, min(tl["frames"] - 1, int(frame)))
    engine = str(data.get("engine") or "CYCLES").upper()
    if engine not in ("CYCLES", "EEVEE"):
        raise ValueError("engine must be CYCLES or EEVEE")
    samples = data.get("samples")
    if samples is not None:
        if isinstance(samples, bool) or not isinstance(samples, (int, float)):
            raise ValueError("samples must be a number")
        samples = max(1, min(512, int(round(samples))))
    scale = data.get("scale")
    if scale is not None:
        if isinstance(scale, bool) or not isinstance(scale, (int, float)) or not 0.1 <= float(scale) <= 1.0:
            raise ValueError("scale must be between 0.1 and 1.0")
        scale = round(float(scale), 3)
    blender = os.environ.get("AMS_BLENDER") or shutil.which("blender")
    if not blender:
        raise RuntimeError(
            "Blender not found. Run Studio 2 where Blender is installed (Colab) and set AMS_BLENDER, "
            "e.g. /content/blender-4.2.3-linux-x64/blender - see projects/hill_kumaon/PHASE_G_COLAB.md.")
    OUT.mkdir(exist_ok=True)
    tmp_tl = OUT / "hill_render_timeline.json"
    tmp_tl.write_text(json.dumps(tl, indent=2), encoding="utf-8")
    HILL_RENDER_DIR.mkdir(exist_ok=True)
    frame_png = HILL_RENDER_DIR / ("frame_%04d.png" % frame)
    frame_png.unlink(missing_ok=True)          # never return a stale frame
    cmd = [blender, "--background", "--factory-startup", "--python-exit-code", "1",
           "--python", str(HILL_SCENE), "--",
           "--timeline", str(tmp_tl), "--out", str(HILL_RENDER_DIR), "--engine", engine,
           "--frame", str(frame), "--overwrite"]
    if samples is not None:
        cmd += ["--samples", str(samples)]
    if scale is not None:
        cmd += ["--scale", str(scale)]
    start = time.time()
    run = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=HILL_TIMEOUT)
    seconds = round(time.time() - start, 1)
    if run.returncode != 0 or not frame_png.exists():
        raise RuntimeError("Blender hill render failed:\n" + (run.stdout + run.stderr)[-1500:])
    tmp_png = HILL_PNG.with_suffix(".tmp")
    shutil.copyfile(frame_png, tmp_png)
    tmp_png.replace(HILL_PNG)
    return {"seconds": seconds, "frame": frame, "engine": engine, "samples": samples, "scale": scale,
            "png": "/hill_render.png?t=%d" % int(time.time() * 1000)}


class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, kind="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def json_body(self):
        if self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
            raise PermissionError("send application/json")
        length = int(self.headers.get("Content-Length", 0))
        if not 0 < length <= 200_000:
            raise ValueError("request is empty or too large")
        return json.loads(self.rfile.read(length))

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in STATIC:
            fp, kind = STATIC[path]
            if fp.is_file():
                return self.send(200, fp.read_bytes(), kind)
            return self.send(404, {"error": "missing file: " + fp.name})
        if path == "/preview.png":
            fp = OUT / "preview.png"
            if fp.is_file():
                return self.send(200, fp.read_bytes(), "image/png")
            return self.send(404, {"error": "no preview yet"})
        if path == "/api/hill/timeline":
            try:
                return self.send(200, load_hill_timeline())
            except (ValueError, OSError) as err:
                return self.send(500, {"error": str(err)})
        if path == "/api/project":
            try:
                return self.send(200, load_project())
            except (ValueError, OSError) as err:
                return self.send(500, {"error": str(err)})
        if path == "/api/tm/timeline":
            return self.send(200, _tm_payload())
        if path.startswith("/api/tm/preview/"):
            name = Path(path).name
            fp = TM_PREVIEW_DIR / name
            if fp.is_file() and fp.suffix == ".mp4":
                return self.send(200, fp.read_bytes(), "video/mp4")
            return self.send(404, {"error": "preview not found"})
        return self.send(404, {"error": "not found"})

    def do_POST(self):
        path = self.path.split("?")[0]
        if path not in ("/api/render", "/api/project", "/api/hill/timeline", "/api/hill/render",
                        "/api/tm/render_shot", "/api/tm/edit_shot"):
            return self.send(404, {"error": "not found"})
        # JSON only: other web pages cannot send this to us without permission
        try:
            body = self.json_body()
        except PermissionError as err:
            return self.send(415, {"error": str(err)})
        except ValueError as err:
            return self.send(400, {"error": str(err)})
        if path == "/api/hill/timeline":
            try:
                clean = save_hill_timeline(body)
            except ValueError as err:
                return self.send(400, {"error": str(err)})
            return self.send(200, {"ok": True, "frames": clean["frames"],
                                   "camera_keys": len(clean["camera_keys"]),
                                   "objects": len(clean.get("objects") or []),
                                   "note": clean.get("note")})
        if path == "/api/hill/render":
            if not LOCK.acquire(blocking=False):
                return self.send(409, {"error": "a render is already running - wait for it to finish"})
            try:
                return self.send(200, render_hill(body))
            except ValueError as err:
                return self.send(400, {"error": str(err)})
            except (RuntimeError, OSError, subprocess.TimeoutExpired) as err:
                return self.send(500, {"error": str(err)})
            finally:
                LOCK.release()
        if path == "/api/tm/render_shot":
            shot_id = body.get("shot_id")
            shot = next((s for s in TM_STATE["shots"] if s["shot_id"] == shot_id), None)
            if not shot:
                return self.send(404, {"error": f"unknown shot_id: {shot_id}"})
            cache = ShotCache(TM_CACHE_DIR)
            res = render_tm_shot(shot, cache)
            TM_STATE["preview_version"] += 1
            preview = assemble_contiguous_preview(
                TM_STATE["shots"], cache, TM_PREVIEW_DIR, TM_STATE["preview_version"]
            )
            TM_STATE["preview_url"] = f"/api/tm/preview/{preview.name}" if preview else None
            return self.send(200, {"result": res, "timeline": _tm_payload()})
        if path == "/api/tm/edit_shot":
            shot_id = body.get("shot_id")
            shot = next((s for s in TM_STATE["shots"] if s["shot_id"] == shot_id), None)
            if not shot:
                return self.send(404, {"error": f"unknown shot_id: {shot_id}"})
            if "lens_mm" in body:
                shot["camera"]["lens_mm"] = int(body["lens_mm"])
            shot["status"] = "needs_rerender"
            shot["cache_reason"] = "camera_changed"
            return self.send(200, {"timeline": _tm_payload()})
        if path == "/api/project":
            try:
                clean = save_project(body)
            except ValueError as err:
                return self.send(400, {"error": str(err)})
            return self.send(200, {"ok": True, "objects": len(clean["objects"])})
        try:
            data = validate(body)
        except ValueError as err:
            return self.send(400, {"error": str(err)})
        if not LOCK.acquire(blocking=False):
            return self.send(409, {"error": "a render is already running"})
        try:
            return self.send(200, {"seconds": render(data), "frame": data["frame"]})
        except (RuntimeError, OSError, subprocess.TimeoutExpired, ValueError) as err:
            return self.send(500, {"error": str(err)})
        finally:
            LOCK.release()


if __name__ == "__main__":
    if "--check" in sys.argv:
        sample = validate({"objects": [{"type": t, "location": [x, 0, 0]} for t, x in
                                        (("line", -4.5), ("circle", -1.5), ("sphere", 1.5), ("cube", 4))]})
        print(f"OK: rendered in {render(sample)} s -> {OUT / 'preview.png'}")
    else:
        print(f"AMS Studio v2: http://127.0.0.1:{PORT}  (Ctrl+C to stop)")
        ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
