"""Headless Chrome helpers for Devanagari text (correct shaping without Pillow RAQM)."""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

from config import FONT_FILE

WORK = Path(tempfile.gettempdir()) / "ep02_work"
WORK.mkdir(parents=True, exist_ok=True)
FONT_URI = FONT_FILE.as_uri()

CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
]


def find_chrome() -> str:
    for c in CHROME_CANDIDATES:
        if Path(c).exists():
            return c
    found = shutil.which("chrome") or shutil.which("chromium") or shutil.which("google-chrome") or shutil.which("msedge")
    if not found:
        raise RuntimeError(
            "No Chrome/Edge/Chromium found for Devanagari text rendering. "
            "On Colab install chromium (see COLAB.md)."
        )
    return found


CHROME = find_chrome()


def chrome_run(args, timeout=180):
    cmd = [
        CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
        "--no-first-run", "--disable-extensions", "--disable-background-networking",
        "--user-data-dir=" + str(WORK / "_chrome_profile"),
    ] + args
    return subprocess.run(cmd, capture_output=True, timeout=timeout)


def chrome_png(page_html: str, tag: str, width: int, height: int) -> Image.Image:
    """Render HTML page to transparent RGBA screenshot."""
    safe = "".join(c if c.isalnum() or c in "_-" else "_" for c in tag)
    hp = WORK / f"{safe}.html"
    pp = WORK / f"{safe}.png"
    hp.write_text(page_html, encoding="utf-8")
    if pp.exists():
        pp.unlink()
    res = chrome_run([
        f"--window-size={width},{height}", "--force-device-scale-factor=1",
        "--default-background-color=00000000", f"--screenshot={pp}", hp.as_uri(),
    ])
    if not pp.exists():
        raise RuntimeError(
            f"Chrome screenshot failed for {tag}:\n" + res.stderr.decode("utf-8", "replace")[-800:]
        )
    img = Image.open(pp).convert("RGBA")
    if img.size != (width, height):
        img = img.resize((width, height), Image.LANCZOS)
    return img


def text_sprite(text: str, width: int, height: int, size: int, colour: str, tag: str,
                align: str = "center", left: int = 0, top: int = 0,
                line_height: float | None = None, weight: str = "normal") -> Image.Image:
    """Render one or more lines of Devanagari text to a transparent RGBA sprite."""
    lh = int(round(size * (line_height or 1.35)))
    if align == "center":
        box_css = f"left:0;top:{top}px;width:{width}px;text-align:center;"
    elif align == "right":
        box_css = f"left:0;top:{top}px;width:{width - left}px;padding-right:{left}px;text-align:right;"
    else:
        box_css = f"left:{left}px;top:{top}px;text-align:left;"
    escaped = (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
               .replace("\n", "<br>"))
    page = f"""<!doctype html><html><head><meta charset="utf-8"><style>
@font-face {{ font-family:'Tiro'; src:url('{FONT_URI}'); }}
html,body {{ margin:0;padding:0;width:{width}px;height:{height}px;background:transparent;overflow:hidden; }}
.t {{ position:absolute; {box_css} font-family:'Tiro'; font-weight:{weight}; font-size:{size}px;
      line-height:{lh}px; color:{colour}; white-space:nowrap; }}
</style></head><body><div class="t">{escaped}</div></body></html>"""
    return chrome_png(page, tag, width, height)
