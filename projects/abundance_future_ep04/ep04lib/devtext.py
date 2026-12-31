"""Shaped Devanagari text sprites via headless Chrome + Tiro Devanagari Hindi.

Pillow in this environment has no HarfBuzz, so every Devanagari string (captions,
note, brand title, end card, dial labels) is rendered by Chromium's text shaper.
Sprites are cached in ``art/text`` and reused by the Colab renderer.
"""
from __future__ import annotations

import hashlib
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
REPO = PROJECT.parents[1]
FONT = REPO / "projects" / "magic_of_words_ep01_dialogue" / "fonts" / "TiroDevanagariHindi-Regular.ttf"
FONT_URI = FONT.as_uri()
TEXT_DIR = PROJECT / "art" / "text"
WORK = Path(tempfile.gettempdir()) / "ep04_chrome"
WORK.mkdir(parents=True, exist_ok=True)

CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser",
]


def find_chrome() -> str:
    for c in CHROME_CANDIDATES:
        if Path(c).exists():
            return c
    found = shutil.which("chrome") or shutil.which("chromium") or shutil.which("google-chrome") or shutil.which("msedge")
    if not found:
        raise RuntimeError("Chrome/Chromium/Edge not found (needed only to pre-render Devanagari sprites; "
                           "sprites are already committed in art/text once built).")
    return found


def _chrome_run(args, timeout=120):
    cmd = [find_chrome(), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
           "--disable-extensions", "--disable-background-networking",
           "--user-data-dir=" + str(WORK / "_profile")] + args
    return subprocess.run(cmd, capture_output=True, timeout=timeout)


def render_html_png(html: str, tag: str, width: int, height: int) -> Image.Image:
    key = hashlib.sha1(html.encode("utf-8")).hexdigest()[:16]
    png = WORK / f"{tag}_{key}.png"
    hp = WORK / f"{tag}_{key}.html"
    if not png.exists():
        hp.write_text(html, encoding="utf-8")
        res = _chrome_run([f"--window-size={width},{height}", "--force-device-scale-factor=1",
                           "--default-background-color=00000000", f"--screenshot={png}", hp.as_uri()])
        if not png.exists():
            raise RuntimeError(f"Chrome screenshot failed for {tag}: "
                               + res.stderr.decode("utf-8", "replace")[-600:])
    img = Image.open(png).convert("RGBA")
    if img.size != (width, height):
        img = img.resize((width, height), Image.Resampling.LANCZOS)
    return img


def _page(body: str, css: str, width: int, height: int) -> str:
    return (f"<!doctype html><html><head><meta charset='utf-8'><style>"
            f"@font-face{{font-family:'Tiro';src:url('{FONT_URI}');}}"
            f"html,body{{margin:0;padding:0;width:{width}px;height:{height}px;background:transparent;overflow:hidden;}}"
            f"{css}</style></head><body>{body}</body></html>")


def caption_sprite(line_id: str, text: str, width: int = 1920, height: int = 1080,
                    size: int = 54, bottom: int = 92, colour: str = "#F4EEE3") -> Path:
    """One caption PNG: lower band, centred, auto-wraps to at most two lines."""
    TEXT_DIR.mkdir(parents=True, exist_ok=True)
    out = TEXT_DIR / f"cap_{line_id}.png"
    esc = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    body = f"<div class='band'><div class='cap'>{esc}</div></div>"
    css = (
        ".band{position:absolute;left:0;right:0;bottom:%dpx;display:flex;justify-content:center;}"
        ".cap{max-width:%dpx;text-align:center;font-family:'Tiro';font-size:%dpx;line-height:1.34;"
        "color:%s;white-space:normal;padding:10px 26px;border-radius:18px;"
        "background:rgba(14,10,8,0.62);text-shadow:0 2px 4px rgba(0,0,0,.9),0 0 14px rgba(0,0,0,.75);}"
    ) % (bottom, width - 260, size, colour,)
    page = _page(body, css, width, height)
    # force re-render if text changed (key includes html)
    key = hashlib.sha1(page.encode("utf-8")).hexdigest()[:16]
    png = WORK / f"cap_{line_id}_{key}.png"
    hp = WORK / f"cap_{line_id}_{key}.html"
    if not png.exists():
        for old in WORK.glob(f"cap_{line_id}_*.png"):
            old.unlink(missing_ok=True)
        hp.write_text(page, encoding="utf-8")
        res = _chrome_run([f"--window-size={width},{height}", "--force-device-scale-factor=1",
                           "--default-background-color=00000000", f"--screenshot={png}", hp.as_uri()])
        if not png.exists():
            raise RuntimeError(f"caption render failed {line_id}: " + res.stderr.decode("utf-8", "replace")[-500:])
    img = Image.open(png).convert("RGBA")
    if img.size != (width, height):
        img = img.resize((width, height), Image.Resampling.LANCZOS)
    img.save(out)
    return out


def text_sprite(name: str, text: str, width: int, height: int, size: int, colour: str,
                align: str = "left", left: int = 0, top: int = 0, nowrap: bool = False,
                line_height: float = 1.30, weight: str = "normal", family: str = "Tiro",
                extra_css: str = "") -> Path:
    """General transparent text sprite saved to art/text/{name}.png."""
    TEXT_DIR.mkdir(parents=True, exist_ok=True)
    out = TEXT_DIR / f"{name}.png"
    esc = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br>")
    fam = "Tiro" if family == "Tiro" else "sans"
    font_css = (f"font-family:'Tiro';" if family == "Tiro" else
                "font-family:'Poppins','Hind','Segoe UI',sans-serif;")
    css = (f".t{{position:absolute;left:{left}px;top:{top}px;"
           f"width:{width - left - (left if align == 'right' else 0)}px;"
           f"text-align:{align};{font_css}font-weight:{weight};font-size:{size}px;"
           f"line-height:{int(round(size * line_height))}px;color:{colour};"
           f"{'white-space:nowrap;' if nowrap else 'white-space:normal;'} {extra_css}}}")
    page = _page(f"<div class='t'>{esc}</div>", css, width, height)
    key = hashlib.sha1(page.encode("utf-8")).hexdigest()[:16]
    png = WORK / f"txt_{name}_{key}.png"
    hp = WORK / f"txt_{name}_{key}.html"
    if not png.exists():
        hp.write_text(page, encoding="utf-8")
        res = _chrome_run([f"--window-size={width},{height}", "--force-device-scale-factor=1",
                           "--default-background-color=00000000", f"--screenshot={png}", hp.as_uri()])
        if not png.exists():
            raise RuntimeError(f"text render failed {name}: " + res.stderr.decode("utf-8", "replace")[-500:])
    img = Image.open(png).convert("RGBA")
    if img.size != (width, height):
        img = img.resize((width, height), Image.Resampling.LANCZOS)
    img.save(out)
    return out
