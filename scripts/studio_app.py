"""Open AMS Studio in its own desktop window (no browser tabs).

Usage:
    pythonw scripts/studio_app.py            # Edge/Chrome app window
    python scripts/studio_app.py --native    # native window via pywebview
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from ctypes import wintypes
from pathlib import Path

_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))
from studio_workspace import resolve_root

ROOT = resolve_root(__file__)
PORT = 8770
URL = f"http://127.0.0.1:{PORT}/"
TITLE = "AMS Studio"
LOG = ROOT / "cache" / "studio_app.log"
PROFILE = Path(os.environ.get("LOCALAPPDATA", str(ROOT))) / "AMS Studio" / "window"

user32 = ctypes.windll.user32


def log(message: str) -> None:
    line = time.strftime("[%H:%M:%S] ") + str(message) + "\n"
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as handle:
            handle.write(line)
    except OSError:
        pass
    if sys.stdout is not None:
        print(message, flush=True)


def port_open(port: int = PORT) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.4):
            return True
    except OSError:
        return False


def wait_ready(timeout: float = 30.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if port_open():
            try:
                with urllib.request.urlopen(URL + "api/project", timeout=1.0) as response:
                    response.read(1)
                return True
            except Exception:
                pass
        time.sleep(0.2)
    return False


def running_project():
    try:
        with urllib.request.urlopen(URL + "api/project", timeout=1.0) as response:
            payload = json.loads(response.read().decode("utf-8"))
        return (ROOT / str(payload.get("path", ""))).resolve()
    except Exception:
        return None


def stop_server():
    request = urllib.request.Request(
        URL + "api/quit", data=b"{}",
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=2.0) as response:
            response.read()
    except Exception:
        return False
    deadline = time.time() + 10.0
    while time.time() < deadline:
        if not port_open():
            return True
        time.sleep(0.2)
    return not port_open()


def start_server(project):
    from http.server import ThreadingHTTPServer

    sys.argv = ["studio_ui.py"] + ([project] if project else [])
    import studio_ui

    server = ThreadingHTTPServer(("127.0.0.1", PORT), studio_ui.Handler)
    studio_ui.SERVER = server
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def find_browser():
    roots = [
        os.environ.get("ProgramFiles(x86)"),
        os.environ.get("ProgramFiles"),
        os.environ.get("LocalAppData"),
    ]
    rels = (
        "Microsoft/Edge/Application/msedge.exe",
        "Google/Chrome/Application/chrome.exe",
    )
    for root in roots:
        if not root:
            continue
        for rel in rels:
            candidate = Path(root) / rel
            if candidate.is_file():
                return candidate
    return None


def work_area():
    rect = wintypes.RECT()
    if user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):
        return rect.right - rect.left, rect.bottom - rect.top
    return 1920, 1040


def window_titles():
    titles = []
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def visit(hwnd, _param):
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length:
            buffer = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buffer, length + 1)
            titles.append(buffer.value)
        return True

    user32.EnumWindows(callback_type(visit), 0)
    return titles


def wait_for_window(timeout: float = 30.0, exact: bool = True) -> bool:
    def present() -> bool:
        titles = window_titles()
        if exact:
            # The UI updates document.title to "AMS Studio - <project name>" once
            # a project loads, so an exact match drops the window after ~2 s.
            return any(title == TITLE or title.startswith(TITLE + " ") for title in titles)
        return any(title.startswith(TITLE) for title in titles)

    deadline = time.time() + timeout
    while time.time() < deadline:
        if present():
            break
        time.sleep(0.4)
    else:
        log("app window did not appear")
        return False

    log("app window is open")
    missing = 0
    while True:
        if present():
            missing = 0
        else:
            missing += 1
            if missing >= 3:
                log("app window closed")
                return True
        time.sleep(0.7)


def open_app_window(browser: Path) -> None:
    PROFILE.mkdir(parents=True, exist_ok=True)
    work_w, work_h = work_area()
    width = max(960, min(1500, work_w - 120))
    height = max(600, min(940, work_h - 120))
    args = [
        f"--app={URL}",
        f"--user-data-dir={PROFILE}",
        f"--window-size={width},{height}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-features=Translate,MediaRouter",
    ]
    log(f"opening app window {width}x{height} via {browser.name}")
    subprocess.Popen([str(browser), *args], cwd=str(ROOT))


def run_native() -> None:
    try:
        import webview
    except ImportError:
        log("pywebview is not installed (run: pip install pywebview)")
        return
    webview.create_window(TITLE, URL, width=1500, height=940, min_size=(1080, 720))
    webview.start()


def main() -> int:
    parser = argparse.ArgumentParser(description="AMS Studio desktop launcher")
    parser.add_argument("project", nargs="?", help="project JSON (default: electronics_ep01)")
    parser.add_argument("--native", action="store_true", help="use pywebview instead of an Edge window")
    args = parser.parse_args()

    server = None
    wanted = (ROOT / (args.project or "projects/electronics_ep01.json")).resolve()
    if port_open():
        current = running_project()
        if current is not None and current != wanted:
            log("switching AMS server from " + str(current) + " to " + str(wanted))
            if not stop_server():
                log("ERROR: could not stop the existing AMS server")
                return 1
            log("starting AMS server...")
            server = start_server(args.project)
            if not wait_ready():
                log("ERROR: server did not start")
                server.shutdown()
                server.server_close()
                return 1
            log("server ready")
        else:
            log("AMS server already running on port 8770")
    else:
        log("starting AMS server...")
        server = start_server(args.project)
        if not wait_ready():
            log("ERROR: server did not start")
            server.shutdown()
            server.server_close()
            return 1
        log("server ready")

    try:
        if args.native:
            run_native()
        else:
            browser = find_browser()
            if browser is None:
                log("Edge/Chrome not found, opening the default browser")
                os.startfile(URL)
                wait_for_window(exact=False)
            else:
                open_app_window(browser)
                wait_for_window()
    except KeyboardInterrupt:
        pass
    finally:
        if server is not None:
            log("shutting down server")
            server.shutdown()
            server.server_close()
    return 0


if __name__ == "__main__":
    try:
        code = main()
    except SystemExit:
        raise
    except Exception:
        import traceback
        log(traceback.format_exc())
        code = 1
    raise SystemExit(code)
