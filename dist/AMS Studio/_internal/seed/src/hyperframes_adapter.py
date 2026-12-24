"""Trusted HTML compositions only. No creative data is interpreted as JavaScript."""
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def hyperframes_command():
    # Prefer an explicitly selected CLI or a local installation on PATH.
    selected = os.environ.get("AMS_HYPERFRAMES_BIN")
    binary = shutil.which(selected or "hyperframes")
    if binary:
        return [str(Path(binary).absolute())]
    if selected:
        raise FileNotFoundError(selected)
    local = ROOT / "node_modules/.bin" / ("hyperframes.cmd" if os.name == "nt" else "hyperframes")
    if local.is_file():
        return [str(local)]
    return [shutil.which("npx") or "npx", "--offline", "hyperframes@0.10.37"]


def stage_composition(source, temp, command):
    """Use HyperFrames' own matching GSAP bundle for the standalone ad."""
    url = "https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"
    html = (source / "index.html").read_text(encoding="utf-8")
    if url not in html:
        return source
    package = Path(command[0]).resolve().parents[1]
    vendor = "dist/vendor/npm/gsap@3.14.2/dist/gsap.min.js"
    candidates = (package / vendor, ROOT / "node_modules/hyperframes" / vendor)
    script = next((path for path in candidates if path.is_file()), None)
    if not script:
        raise FileNotFoundError("Install HyperFrames 0.10.37 locally or set AMS_HYPERFRAMES_BIN")
    stage = temp / "composition"
    shutil.copytree(source, stage, ignore=shutil.ignore_patterns("node_modules", ".hyperframes", ".git"))
    local = "vendor/gsap@3.14.2/dist/gsap.min.js"
    (stage / local).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(script, stage / local)
    (stage / "index.html").write_text(html.replace(url, local), encoding="utf-8")
    return stage


def render_visual(source, temp, visual, fps):
    env = os.environ.copy()
    env.setdefault("HYPERFRAMES_NO_TELEMETRY", "1")
    env.setdefault("HYPERFRAMES_CACHE_DIR", str(temp / "hf-cache")
                   if env.get("HYPERFRAMES_BROWSER_PATH")
                   else str(Path.home() / ".hyperframes-cache"))
    command = hyperframes_command()
    composition = stage_composition(source, temp, command)
    subprocess.run([
        *command,
        "render",
        "--output", str(visual),
        "--fps", str(fps),
        "--workers", "1",
        "--quality", "draft",
        "--low-memory-mode",
        "--strict"
    ], cwd=composition,
       env=env, check=True)
