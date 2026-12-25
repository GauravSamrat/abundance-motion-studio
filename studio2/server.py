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

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
OUT = ROOT / "out"
PROJECT = ROOT / "projects" / "lab3d_default.json"
PORT = int(os.environ.get("AMS_PORT", "8771"))
LOCK = threading.Lock()  # one Blender render at a time

STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}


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
            name, kind = STATIC[path]
            fp = WEB / name
            if fp.is_file():
                return self.send(200, fp.read_bytes(), kind)
            return self.send(404, {"error": "missing file: " + name})
        if path == "/preview.png":
            fp = OUT / "preview.png"
            if fp.is_file():
                return self.send(200, fp.read_bytes(), "image/png")
            return self.send(404, {"error": "no preview yet"})
        if path == "/api/project":
            try:
                return self.send(200, load_project())
            except (ValueError, OSError) as err:
                return self.send(500, {"error": str(err)})
        return self.send(404, {"error": "not found"})

    def do_POST(self):
        path = self.path.split("?")[0]
        if path not in ("/api/render", "/api/project"):
            return self.send(404, {"error": "not found"})
        # JSON only: other web pages cannot send this to us without permission
        try:
            body = self.json_body()
        except PermissionError as err:
            return self.send(415, {"error": str(err)})
        except ValueError as err:
            return self.send(400, {"error": str(err)})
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
