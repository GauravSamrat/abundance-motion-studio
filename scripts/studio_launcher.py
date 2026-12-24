#!/usr/bin/env python3
"""Entry point for the standalone AMS Studio desktop app (S5).

Modes
-----
    AMS Studio.exe [project] [--native]      open the desktop window (default)
    AMS Studio.exe --smoke [--smoke-report PATH]
                                             start the local server, hit the
                                             API and write a JSON smoke report
    AMS Studio.exe --ams-worker <script> [--ams-log PATH] [args...]
                                             internal worker used by the frozen
                                             app to run engine / art jobs

Development runs use scripts/studio_app.py directly; this launcher is also
usable as `python scripts/studio_launcher.py` from the repository root.
"""
from __future__ import annotations

import json
import os
import runpy
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import studio_workspace  # noqa: E402


def _configure_paths(workspace: Path) -> Path:
    workspace = Path(workspace).resolve()
    os.environ["AMS_STUDIO_WORKSPACE"] = str(workspace)
    os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    os.environ.setdefault("PYTHONUTF8", "1")
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    os.chdir(workspace)
    for rel in ("scripts", "src"):
        folder = str(workspace / rel)
        if folder in sys.path:
            sys.path.remove(folder)
        sys.path.insert(0, folder)
    return workspace


def _run_worker(argv: list[str]) -> int:
    if not argv:
        raise SystemExit("usage: --ams-worker <script> [--ams-log PATH] [args...]")
    script_rel = argv[0]
    rest = argv[1:]
    log_path: Path | None = None
    if rest[:1] == ["--ams-log"] and len(rest) >= 2:
        log_path = Path(rest[1])
        rest = rest[2:]
    workspace = _configure_paths(studio_workspace.prepare_workspace())
    target = (workspace / script_rel).resolve()
    try:
        target.relative_to(workspace)
    except ValueError:
        raise SystemExit(f"worker script outside workspace: {script_rel}")
    if not target.is_file():
        raise SystemExit(f"worker script not found: {script_rel}")

    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        handle = log_path.open("a", encoding="utf-8", buffering=1)
    else:
        handle = open(os.devnull, "w", encoding="utf-8")
    sys.stdout = handle
    sys.stderr = handle
    sys.argv = [str(target), *rest]
    try:
        runpy.run_path(str(target), run_name="__main__")
    except SystemExit as exc:
        code = exc.code
        if code is None:
            return 0
        return code if isinstance(code, int) else 1
    finally:
        try:
            handle.flush()
            handle.close()
        except OSError:
            pass
    return 0


def _worker_check(workspace: Path, script_rel: str, args: list[str],
                  name: str, required_outputs: tuple[str, ...] = ()) -> dict[str, object]:
    """Run one frozen worker end-to-end (engine validate / art mark)."""
    log_path = workspace / "cache" / "worker_logs" / f"smoke-{name}.log"
    if log_path.exists():
        log_path.unlink()
    env = dict(os.environ, AMS_STUDIO_WORKSPACE=str(workspace))
    base_cmd = ([sys.executable, "--ams-worker"] if getattr(sys, "frozen", False)
                else [sys.executable, str(HERE / "studio_launcher.py"), "--ams-worker"])
    try:
        proc = subprocess.run(
            [*base_cmd, script_rel, "--ams-log", str(log_path), *args],
            cwd=str(workspace), env=env, timeout=180,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        text = log_path.read_text(encoding="utf-8", errors="replace") if log_path.is_file() else ""
        missing = [rel for rel in required_outputs if not (workspace / rel).is_file()]
        tail = [line for line in text.splitlines() if line.strip()][-3:]
        return {
            "ok": proc.returncode == 0 and not missing and bool(text.strip()),
            "exit": proc.returncode,
            "missing": missing,
            "tail": tail,
        }
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}


def _run_smoke(rest: list[str], report_path: str | None) -> int:
    workspace = _configure_paths(studio_workspace.prepare_workspace())
    project_arg = next((a for a in rest if not a.startswith("-")), None)
    sys.argv = ["studio_app.py"] + ([project_arg] if project_arg else [])
    result: dict[str, object] = {
        "ok": False,
        "frozen": bool(getattr(sys, "frozen", False)),
        "executable": sys.executable,
        "workspace": str(workspace),
    }
    server = None
    try:
        import studio_ui
        from http.server import ThreadingHTTPServer

        server = ThreadingHTTPServer(("127.0.0.1", 0), studio_ui.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        port = server.server_address[1]
        base = f"http://127.0.0.1:{port}"
        with urllib.request.urlopen(base + "/api/project", timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8"))
        with urllib.request.urlopen(base + "/", timeout=10) as response:
            home = response.read(256).decode("utf-8", "replace")
        with urllib.request.urlopen(base + "/api/outputs", timeout=20) as response:
            gallery = json.loads(response.read().decode("utf-8"))
        project = payload.get("project") or {}
        if not home.lstrip("\ufeff \t\r\n").lower().startswith("<!doctype html>"):
            raise RuntimeError("UI index.html did not start with a doctype")
        engine_check = _worker_check(
            workspace, "src/engine.py", ["validate", str(studio_ui.PROJECT)], "engine",
        )
        art_check = _worker_check(
            workspace, "scripts/make_brand_art.py", ["--only", "mark"], "art",
            ("assets/brand/logo_gold.png", "assets/brand/logo_cream.png"),
        )
        result.update(
            ok=True,
            project=payload.get("path"),
            scenes=len(project.get("scenes") or []),
            home_has_doctype=True,
            gallery_total=gallery.get("total"),
            worker_engine=engine_check,
            worker_art=art_check,
            source="live server on an ephemeral loopback port",
        )
        if not engine_check.get("ok") or not art_check.get("ok"):
            result["ok"] = False
    except Exception as exc:  # report the failure instead of crashing silently
        result["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        if server is not None:
            server.shutdown()
            server.server_close()
    target = Path(report_path).expanduser() if report_path else workspace / "cache" / "smoke-report.json"
    if not target.is_absolute():
        target = workspace / target
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if result.get("ok") else 1


def _strip_flags(argv: list[str]) -> tuple[str | None, list[str]]:
    """Remove launcher-only --smoke / --smoke-report flags from argv."""
    report: str | None = None
    rest: list[str] = []
    index = 0
    while index < len(argv):
        item = argv[index]
        if item == "--smoke":
            report = report or ""
            index += 1
        elif item == "--smoke-report":
            if index + 1 >= len(argv):
                raise SystemExit("--smoke-report needs a path")
            report = argv[index + 1]
            index += 2
        elif item.startswith("--smoke-report="):
            report = item.split("=", 1)[1]
            index += 1
        else:
            rest.append(item)
            index += 1
    return report, rest


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] == ["--ams-worker"]:
        return _run_worker(args[1:])
    report, rest = _strip_flags(args)
    if report is not None:
        return _run_smoke(rest, report or None)
    workspace = _configure_paths(studio_workspace.prepare_workspace())
    # Imported lazily: PyInstaller still discovers studio_app/studio_ui here.
    import studio_app

    studio_app.ROOT = workspace
    sys.argv = ["studio_app.py", *rest]
    return studio_app.main()


if __name__ == "__main__":
    raise SystemExit(main())
