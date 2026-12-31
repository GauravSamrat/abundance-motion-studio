"""Dialogue-first revision of The Magic of Words, Episode 01.

episode_dialogue.json -> Hindi text PNGs (rendered with headless Chrome so
Devanagari shaping is correct even when Pillow has no RAQM), Supertonic 3
narration from the romanized "say" lines, synthesised sound stems, the AMS
project, timeline.json and PLAN.md.

Run from the AMS root with the venv that has supertonic + numpy + Pillow:

    "<venv python>" projects/magic_of_words_ep01_dialogue/build_dialogue.py

Nothing is installed automatically; the Supertonic model cache is used offline
unless MOW_TTS_AUTODOWNLOAD=1 (for a fresh Colab runtime). MOW_CHROME can point
to a non-standard Chromium/Chrome binary.
"""
from __future__ import annotations

import hashlib
import html
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EP = json.loads((HERE / "episode_dialogue.json").read_text(encoding="utf-8"))
IMG, AUD, ART, FONTS = HERE / "assets", HERE / "audio", HERE / "art", HERE / "fonts"
IMG.mkdir(exist_ok=True)
(AUD / "narration").mkdir(parents=True, exist_ok=True)
WORK = Path(tempfile.gettempdir()) / "mow_dialogue_work"
WORK.mkdir(parents=True, exist_ok=True)

W, H, SR, FPS = 1080, 1920, 48000, EP["fps"]
INK, IVORY, GOLD, DEEPGOLD = (43, 42, 40), (244, 238, 223), (217, 178, 105), (138, 94, 22)
# colours used while a word is being spoken (highlight overlay)
HI_DARK, HI_LIGHT = "#FFD98A", "#B23A12"
LIGHT_BG = {"page", "title"}
# fire-bed level per background: off on paper / brand / black cards, low on the dark closing plates
NO_FIRE = {"title", "page", "brand", "black"}
LOW_FIRE = {"quiet", "n11_embers", "n12_paradox", "e01_machine", "e02_traveller", "e03_machine"}
GEN = ART / "gen"
PAD_L, TEXT_W = 90, 900
FONT_FILE = FONTS / "TiroDevanagariHindi-Regular.ttf"
FONT_URI = FONT_FILE.as_uri()
FORCE_NARRATION = os.environ.get("MOW_RESYNTH", "") == "1"

CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    "/usr/bin/google-chrome",
    "/usr/bin/google-chrome-stable",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
]


def find_chrome() -> str:
    override = os.environ.get("MOW_CHROME", "").strip()
    if override and Path(override).exists():
        return override
    for c in CHROME_CANDIDATES:
        if Path(c).exists():
            return c
    for name in ("chrome", "google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "msedge"):
        found = shutil.which(name)
        if found:
            return found
    sys.exit("No Chrome/Chromium/Edge found for Devanagari text rendering. "
             "Install Chromium or set MOW_CHROME to the browser binary.")


CHROME = find_chrome()


def chrome_run(args, timeout=180):
    cmd = [CHROME, "--headless=new", "--no-sandbox", "--disable-dev-shm-usage",
           "--disable-gpu", "--hide-scrollbars",
           "--no-first-run", "--disable-extensions", "--disable-background-networking",
           "--user-data-dir=" + str(WORK / "_chrome_profile")] + args
    return subprocess.run(cmd, capture_output=True, timeout=timeout)


# ---------------------------------------------------------------- text rendering
def measure_shots(shots):
    """One Chrome round-trip: wrap every shot's Hindi text at its chosen size
    and measure the on-page box of every word (for spoken-word highlights)."""
    payload = json.dumps([{"id": s["id"], "hi": s["hi"], "size": s["size"],
                           "centre": s["treatment"] in ("title", "word", "phrase")} for s in shots], ensure_ascii=False)
    page = """<!doctype html><html><head><meta charset="utf-8"><style>
@font-face { font-family: 'Tiro'; src: url('%s'); }
html,body { margin:0; padding:0; }
.line { position:absolute; left:0; width:%dpx; box-sizing:border-box; font-family:'Tiro'; white-space:nowrap; color:#F4EEDF; }
.left { padding-left:%dpx; text-align:left; }
.center { text-align:center; }
#host { position:absolute; left:0; top:0; width:%dpx; }
</style></head><body><div id="host"></div><pre id="out">pending</pre><script>
const shots = %s;
const PAD_L = %d, TEXT_W = %d, W = %d;
(async () => {
  const c = document.createElement('canvas').getContext('2d');
  const loaded = new Set();
  const host = document.getElementById('host');
  const out = {};
  for (const s of shots) {
    let size = s.size;
    while (true) {
      if (!loaded.has(size)) { await document.fonts.load(size + 'px Tiro'); loaded.add(size); }
      c.font = size + 'px Tiro';
      const lines = [];
      for (const para of s.hi.split('\\n')) {
        const words = para.trim().split(/\\s+/).filter(Boolean);
        let cur = [];
        for (const w of words) {
          const test = cur.concat([w]).join(' ');
          if (cur.length && c.measureText(test).width > TEXT_W) { lines.push(cur); cur = [w]; }
          else cur.push(w);
        }
        if (cur.length) lines.push(cur);
      }
      const step = Math.round(size * 1.62);
      if (lines.length * step <= 1180 || size <= 44) {
        host.innerHTML = '';
        const boxes = [];
        const cls = s.centre ? 'center' : 'left';
        lines.forEach((words, n) => {
          const d = document.createElement('div');
          d.className = 'line ' + cls;
          d.style.top = (n * step) + 'px';
          d.style.height = (step + 40) + 'px';
          d.style.lineHeight = step + 'px';
          d.style.fontSize = size + 'px';
          d.innerHTML = words.map(w => '<span class="w">' + w.replace(/&/g, '&amp;').replace(/</g, '&lt;') + '</span>').join(' ');
          host.appendChild(d);
          const row = [];
          d.querySelectorAll('span.w').forEach(sp => {
            const r = sp.getBoundingClientRect();
            row.push({x: Math.round(r.left * 100) / 100, w: Math.round(r.width * 100) / 100});
          });
          boxes.push(row);
        });
        out[s.id] = {size: size, step: step, lines: lines, boxes: boxes};
        break;
      }
      size -= 2;
    }
  }
  host.innerHTML = '';
  document.getElementById('out').textContent = JSON.stringify(out);
})();
</script></body></html>""" % (FONT_URI, W, PAD_L, W, payload, PAD_L, TEXT_W, W)
    p = WORK / "measure.html"
    p.write_text(page, encoding="utf-8")
    res = chrome_run(["--virtual-time-budget=15000", "--dump-dom", p.as_uri()])
    dom = res.stdout.decode("utf-8", "replace")
    m = re.search(r'<pre id="out">(.*?)</pre>', dom, re.S)
    if not m or m.group(1).strip() == "pending":
        sys.exit("Chrome text measurement failed.\n" + dom[-800:])
    data = json.loads(html.unescape(m.group(1)))
    for sid, d in data.items():
        if d["size"] < 44:
            sys.exit(f"{sid}: text too long for a phone at 44 px; split the shot")
    return data


def emphasis_flags(words, emphasis):
    """Mark every word touched by any emphasis string (single word or phrase)."""
    flags = [False] * len(words)
    offsets, pos = [], 0
    for w in words:
        offsets.append((pos, pos + len(w)))
        pos += len(w) + 1
    joined = " ".join(words)
    for e in emphasis or []:
        e = (e or "").strip()
        if not e:
            continue
        start = 0
        while True:
            k = joined.find(e, start)
            if k < 0:
                break
            end = k + len(e)
            for wi, (a, b) in enumerate(offsets):
                if a < end and b > k:
                    flags[wi] = True
            start = k + 1
    return flags


def line_html(words, flags, light):
    base = INK if light else IVORY
    accent = DEEPGOLD if light else GOLD
    parts = []
    for w, em in zip(words, flags):
        esc = html.escape(w)
        parts.append(f'<span style="color:{accent if em else base}">{esc}</span>' if em else esc)
    return " ".join(parts)


def chrome_png(page, tag, wid=W, hei=H):
    """Render an HTML page to a transparent full-frame RGBA screenshot."""
    hp = WORK / f"{tag}.html"
    pp = WORK / f"{tag}.png"
    hp.write_text(page, encoding="utf-8")
    if pp.exists():
        pp.unlink()
    res = chrome_run([f"--window-size={wid},{hei}", "--force-device-scale-factor=1",
                      "--default-background-color=00000000", f"--screenshot={pp}", hp.as_uri()])
    if not pp.exists():
        sys.exit(f"Chrome screenshot failed for {tag}:\n" + res.stderr.decode('utf-8', 'replace')[-600:])
    full = Image.open(pp).convert("RGBA")
    if full.size != (W, H):
        full = full.resize((W, H), Image.LANCZOS)
    return full


def text_top(shot, nlines, step):
    top = (H - nlines * step) // 2 - (120 if shot["bg"] not in ("page", "quiet", "title") else 0)
    return max(250, top)


def add_glow(strip, colour=(8, 6, 5), blur=10, gain=2.0):
    a = strip.getchannel("A").filter(ImageFilter.GaussianBlur(blur)).point(lambda v: min(255, v * gain))
    sh = Image.new("RGBA", strip.size, colour + (0,))
    sh.putalpha(a)
    return Image.alpha_composite(sh, strip)


def render_text_for_shot(shot, spec):
    """Base line PNGs (ivory/ink, emphasis words in gold) + one highlight PNG
    per word (bright gold/rust) used as timed overlays while the word is spoken."""
    light = shot["bg"] in LIGHT_BG
    size, step, lines, boxes = spec["size"], spec["step"], spec["lines"], spec["boxes"]
    centred = shot["treatment"] in ("title", "word", "phrase")
    top = text_top(shot, len(lines), step)
    sid = shot["id"]

    divs = []
    for n, words in enumerate(lines):
        flags = emphasis_flags(words, shot.get("emphasis"))
        y = top + n * step
        cls = "center" if centred else "left"
        divs.append(
            f'<div class="line {cls}" style="top:{y}px;height:{step + 40}px;line-height:{step}px;font-size:{size}px">{line_html(words, flags, light)}</div>'
        )
    page = f"""<!doctype html><html><head><meta charset="utf-8"><style>
@font-face {{ font-family: 'Tiro'; src: url('{FONT_URI}'); }}
html,body {{ margin:0; padding:0; width:{W}px; height:{H}px; background:transparent; overflow:hidden; }}
.line {{ position:absolute; left:0; width:{W}px; box-sizing:border-box; font-family:'Tiro'; color:{'#2B2A28' if light else '#F4EEDF'}; white-space:nowrap; }}
.left {{ padding-left:{PAD_L}px; text-align:left; }}
.center {{ text-align:center; }}
</style></head><body>{''.join(divs)}</body></html>"""
    full = chrome_png(page, sid)

    # word-positioned highlight frame (only the spoken words, one colour)
    hi_colour = HI_LIGHT if light else HI_DARK
    hdivs = []
    for n, (words, row) in enumerate(zip(lines, boxes)):
        y = top + n * step
        for wi, (word, box) in enumerate(zip(words, row)):
            hdivs.append(
                f'<div class="hw" style="left:{box["x"]}px;top:{y}px;height:{step + 40}px;line-height:{step}px;font-size:{size}px;color:{hi_colour}">{html.escape(word)}</div>'
            )
    hpage = f"""<!doctype html><html><head><meta charset="utf-8"><style>
@font-face {{ font-family: 'Tiro'; src: url('{FONT_URI}'); }}
html,body {{ margin:0; padding:0; width:{W}px; height:{H}px; background:transparent; overflow:hidden; }}
.hw {{ position:absolute; font-family:'Tiro'; white-space:nowrap; }}
</style></head><body>{''.join(hdivs)}</body></html>"""
    hfull = chrome_png(hpage, sid + "_hi")

    # remove stale PNGs from a previous run of this shot
    for old in list(IMG.glob(f"{sid}_line*.png")) + list(IMG.glob(f"{sid}_hi*.png")):
        old.unlink()

    # crop exactly one line box tall: the next line's glyphs start below this
    # box, so neither the base strip nor a word crop can pick up a neighbour.
    out, hi = [], []
    for n in range(len(lines)):
        y = top + n * step
        yb = min(H, y + step)
        strip = full.crop((0, y, W, yb))
        if not light:
            strip = add_glow(strip, blur=7, gain=1.8)
        p = IMG / f"{sid}_line{n:02d}.png"
        strip.save(p)
        out.append({"path": p, "y": y, "h": yb - y})
        for wi, (word, box) in enumerate(zip(lines[n], boxes[n])):
            x0 = max(0, int(math.floor(box["x"])) - 8)
            x1 = min(W, int(math.ceil(box["x"] + box["w"])) + 8)
            if x1 - x0 < 4:
                continue
            cut = hfull.crop((x0, y, x1, yb))
            if not light:
                cut = add_glow(cut, colour=(255, 170, 60), blur=6, gain=1.6)
            hp = IMG / f"{sid}_hi{n:02d}_{wi:02d}.png"
            cut.save(hp)
            hi.append({"path": hp, "x": x0, "y": y, "w": x1 - x0, "h": yb - y,
                       "line": n, "wi": wi, "word": word})
    return {"lines": out, "hi": hi}


# ---------------------------------------------------------------- backgrounds
def zoom_crop(im: Image.Image, zoom: float, cx: float, cy: float) -> Image.Image:
    w, h = im.size
    cw, ch = int(w / zoom), int(h / zoom)
    x0 = int(min(max(cx - cw / 2, 0), w - cw))
    y0 = int(min(max(cy - ch / 2, 0), h - ch))
    return im.crop((x0, y0, x0 + cw, y0 + ch)).resize((w, h), Image.LANCZOS)


def dim_centre(im: Image.Image, strength: float = 0.42) -> Image.Image:
    """Calm darker oval behind the text area (centre of the frame)."""
    a = np.asarray(im).astype(np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - 540.0) / 560.0) ** 2 + ((yy - 900.0) / 520.0) ** 2)
    t = np.clip((r - 0.30) / 0.95, 0.0, 1.0)
    mask = 1.0 - (t * t * (3 - 2 * t))          # 1 at centre, 0 outside
    a *= (1.0 - strength * mask)[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


# variant -> (zoom, cx, cy, brightness, extra_blur, dim_strength)
# every dark variant is a different "motif" crop of our own room plate so each
# shot shows the thing the line is talking about (lamp, fire, glass, chairs...).
DARK_VARIANTS = {
    "room":       (1.02, 540, 960, 0.95, 0.0, 0.30),
    "chairs":     (1.55, 540, 1190, 0.95, 0.0, 0.30),
    "fire":       (2.05, 540, 1165, 1.00, 0.0, 0.26),
    "flames":     (3.00, 540, 1195, 1.05, 0.0, 0.22),
    "glass":      (3.10, 790, 1112, 1.00, 0.0, 0.24),
    "lamp":       (2.50, 905, 815, 1.05, 0.0, 0.30),
    "painting":   (2.35, 550, 748, 1.00, 0.0, 0.26),
    "mantel":     (1.90, 540, 905, 0.98, 0.0, 0.28),
    "traveller":  (1.90, 185, 1245, 0.98, 0.0, 0.28),
    "traveller2": (2.30, 190, 1250, 0.95, 0.0, 0.28),
    "filby":      (1.95, 930, 1250, 0.98, 0.0, 0.28),
    "medical":    (2.15, 790, 1155, 0.96, 0.0, 0.30),
    "quiet":      (1.00, 540, 960, 0.32, 6.0, 0.18),
}


def backgrounds():
    """v3: every dark background is its own story plate in art/gen/<name>.png
    (rendered from the 3D previz cast by tools/render_plates.py, then graded and
    dimmed behind the text by tools/post_plates.py). Paper plates stay in art/."""
    names = {s["bg"] for s in EP["shots"]} | {s.get("bg2") for s in EP["shots"] if s.get("bg2")}
    for name in sorted(n for n in names if n):
        dst = IMG / f"bg_{name}.png"
        if name in LIGHT_BG or name == "brand":
            src = ART / f"bg_{name}.png"   # paper title plate + generated dark brand card
        else:
            src = GEN / f"{name}.png"
        if not src.exists():
            sys.exit(f"missing art plate {src}")
        im = Image.open(src).convert("RGB")
        if im.size != (W, H):
            im = im.resize((W, H), Image.LANCZOS)
        im.save(dst)


# ---------------------------------------------------------------- sound stems
def write_wav(path: Path, x: np.ndarray, sr: int = SR):
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(sr)
        f.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def smooth(x, k):
    return np.convolve(x, np.ones(k) / k, "same")


def stems(timeline, total):
    rng = np.random.default_rng(5)
    n = int(total * SR)
    fire, music, sfx = np.zeros(n), np.zeros(n), np.zeros(n)
    t = np.arange(n) / SR

    def put(buf, x, at):
        i = int(at * SR)
        m = min(len(x), n - i)
        if m > 0 and i >= 0:
            buf[i:i + m] += x[:m]

    firebed = smooth(rng.normal(0, 1, n), 120) * 0.12
    pad = sum(np.sin(2 * np.pi * f * t) + 0.2 * np.sin(4 * np.pi * f * t) for f in (98.0, 146.83, 196.0)) / 3
    pad *= 0.10 * (0.8 + 0.2 * np.sin(2 * np.pi * t / 9))
    fg, mg = np.zeros(n), np.zeros(n)
    for s in timeline:
        a, b = int(s["start"] * SR), int((s["start"] + s["duration"]) * SR)
        fg[a:b] = 0 if s["bg"] in NO_FIRE else (0.40 if s["bg"] in LOW_FIRE else 1)
        mg[a:b] = s["music"]
        for kind, at in s["sfx"]:
            if kind == "page":
                m = int(0.6 * SR)
                x = np.diff(rng.normal(0, 1, m + 1)) * np.sin(np.linspace(0, math.pi, m)) ** 2 * 0.05
            elif kind == "swell":
                # subtle low cinematic swell: filtered breath of noise under a soft low tone
                m = int(2.6 * SR)
                tt = np.arange(m) / SR
                env = np.minimum(1.0, tt / 0.55) * np.exp(-np.maximum(0.0, tt - 0.7) * 2.4)
                breath = smooth(rng.normal(0, 1, m), 500) * 6.0
                low = 0.55 * np.sin(2 * np.pi * 55.0 * tt) + 0.25 * np.sin(2 * np.pi * 82.5 * tt)
                x = (breath + low) * env * 0.075
            else:
                m = int(2 * SR)
                tt = np.arange(m) / SR
                x = (np.sin(2 * np.pi * 1568 * tt) + 0.5 * np.sin(2 * np.pi * 2349 * tt)) * np.exp(-3 * tt) * 0.08 * np.minimum(1, tt * 200)
            put(sfx, x, s["start"] + at)
    for at in np.sort(rng.uniform(0, total, int(total * 5))):
        m = int(rng.uniform(0.004, 0.02) * SR)
        put(firebed, rng.normal(0, 1, m) * np.exp(-np.linspace(0, 6, m)) * rng.uniform(0.03, 0.14), at)
    ramp = int(1.2 * SR)

    def ramped(g):
        c = np.concatenate(([0.0], np.cumsum(g)))
        i = np.arange(n)
        return (c[np.minimum(n, i + ramp // 2)] - c[np.maximum(0, i - ramp // 2)]) / ramp

    fire = firebed * ramped(fg)
    music = pad * ramped(mg)
    for name, x in (("fire", fire), ("music", music), ("sfx", sfx)):
        write_wav(AUD / f"{name}.wav", x)


# ---------------------------------------------------------------- narration (Supertonic 3)
def resample_linear(x: np.ndarray, sr_in: int, sr_out: int) -> np.ndarray:
    if sr_in == sr_out:
        return x
    n_out = int(round(len(x) * sr_out / sr_in))
    return np.interp(np.linspace(0, len(x) - 1, n_out), np.arange(len(x)), x)


def narrate_all(shots):
    """Returns {id: speech_duration_s}. Cached by (say, voice, speed)."""
    cache_path = AUD / "narration" / "_cache.json"
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
    tts = None
    styles = {}
    out = {}
    for s in shots:
        say = (s.get("say") or "").strip()
        if not say:
            out[s["id"]] = 0.0
            continue
        key = hashlib.sha1(json.dumps([say, s["voice"], s.get("speed", 1.0), "hi", 8]).encode("utf-8")).hexdigest()
        wav_path = AUD / "narration" / f"{s['id']}.wav"
        if not FORCE_NARRATION and cache.get(s["id"], {}).get("key") == key and wav_path.exists():
            out[s["id"]] = cache[s["id"]]["speech"]
            print(f"  narration {s['id']}: cached {out[s['id']]:.2f}s")
            continue
        if tts is None:
            from supertonic import TTS
            tts = TTS(auto_download=os.environ.get("MOW_TTS_AUTODOWNLOAD") == "1")
        sr_native = int(tts.sample_rate)
        if s["voice"] not in styles:
            styles[s["voice"]] = tts.get_voice_style(s["voice"])
        started = time.time()
        wav, _rep = tts.synthesize(say, voice_style=styles[s["voice"]], total_steps=8,
                                   speed=float(s.get("speed", 1.0)), lang="hi")
        x = np.asarray(wav, dtype=np.float32).reshape(-1).astype(np.float64)
        peak = float(np.abs(x).max()) or 1.0
        idx = np.flatnonzero(np.abs(x) > max(peak * 0.02, 0.0015))
        if len(idx):
            a = max(0, idx[0] - int(0.05 * sr_native))
            b = min(len(x), idx[-1] + int(0.08 * sr_native))
            x = x[a:b]
        x = x / (np.abs(x).max() or 1.0) * 0.88
        y = resample_linear(x, sr_native, SR)
        f = int(0.012 * SR)
        if len(y) > 2 * f:
            y[:f] *= np.linspace(0, 1, f)
            y[-f:] *= np.linspace(1, 0, f)
        write_wav(wav_path, y)
        out[s["id"]] = round(len(y) / SR, 3)
        cache[s["id"]] = {"key": key, "speech": out[s["id"]], "voice": s["voice"], "say": say}
        cache_path.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"  narration {s['id']}: {s['voice']} {out[s['id']]:.2f}s ({time.time() - started:.1f}s synth)")
    return out


# ---------------------------------------------------------------- project assembly
def rel(p: Path) -> str:
    return p.relative_to(ROOT).as_posix()


def stamp(t: float) -> str:
    return f"{int(t // 60)}:{t % 60:04.1f}"


def camera_zoom(cam: str) -> float:
    if cam.strip().lower() == "still":
        return 1.0
    m = re.search(r"to\s+(\d+\.\d+)", cam)
    return float(m.group(1)) if m else 1.06


def main():
    shots = EP["shots"]
    print("backgrounds...")
    backgrounds()

    print("text layout (Chrome)...")
    specs = measure_shots(shots)
    lines_for = {}
    for s in shots:
        lines_for[s["id"]] = render_text_for_shot(s, specs[s["id"]])
        print(f"  {s['id']}: size {specs[s['id']]['size']}px, {len(specs[s['id']]['lines'])} line(s), "
              f"{len(lines_for[s['id']]['hi'])} highlight words")

    print("narration (Supertonic 3)...")
    speech = narrate_all(shots)

    scenes, timeline, tracks, t0 = [], [], [], 0.0
    lead_default = EP.get("lead_default", 0.3)
    # Scene i covers its own local time [0, dur]; an outgoing transition of
    # ov seconds overlaps the tail of scene i with the head of scene i+1, so
    # the next scene's local time 0 starts at t0 + dur - ov (see timeline.py).
    for idx, s in enumerate(shots):
        sp = speech[s["id"]]
        lead = s.get("lead", lead_default)
        hold = s["hold"]
        dur = math.ceil((lead + sp + hold) * FPS) / FPS
        zoom = camera_zoom(s["camera"])
        els = [{"kind": "photo", "path": rel(IMG / f"bg_{s['bg']}.png"), "x": 0, "y": 0, "width": W, "height": H,
                "keyframes": {"zoom": [[0, 1.0], [dur, zoom]]}}]
        if s.get("bg2"):
            # second story plate inside the same shot: dissolves in at bg2_at over the first
            # plate and stays until the shot ends (text and highlights ride on top of both).
            # zoom keyframes are in scene time, so the second plate starts at 1.0 when it dissolves in
            els.append({"kind": "photo", "path": rel(IMG / f"bg_{s['bg2']}.png"), "x": 0, "y": 0, "width": W, "height": H,
                        "keyframes": {"zoom": [[round(float(s["bg2_at"]), 3), 1.0], [dur, zoom]]},
                        "start": round(float(s["bg2_at"]), 3), "in": 0.55, "end": round(dur + 0.5, 3), "out": 0.0})
        text = lines_for[s["id"]]
        lines, hi = text["lines"], text["hi"]

        # --- speech timing per word (character-proportional over the wav length)
        word_time, cum, total_w = {}, 0.0, 0.0
        for w in hi:
            total_w += max(1.0, len(w["word"]) + (0.6 if w["word"] not in ("—", "–") else 0.0))
        for w in hi:
            wt = max(1.0, len(w["word"]) + (0.6 if w["word"] not in ("—", "–") else 0.0))
            word_time[(w["line"], w["wi"])] = (lead + sp * cum / total_w) if (sp and total_w) else None
            cum += wt

        # base lines fade in just before their first word is spoken
        for i, li in enumerate(lines):
            firsts = [word_time[(w["line"], w["wi"])] for w in hi if w["line"] == i]
            firsts = [t for t in firsts if t is not None]
            if firsts:
                start = max(0.05, min(firsts) - 0.06)
            else:   # silent shot: staggered reveal
                start = max(0.05, lead - 0.05) + i * min(0.45, max(sp, 2.0) / max(len(lines), 1) * 0.5)
            start = min(start, max(0.05, dur - 0.4))
            els.append({"kind": "photo", "path": rel(li["path"]), "x": 0, "y": li["y"], "width": W, "height": li["h"],
                        "start": round(start, 2), "in": 0.35, "end": round(dur, 3), "out": 0.35})

        # highlight overlays: each word lights up when it is spoken and stays lit
        for w in hi:
            t = word_time[(w["line"], w["wi"])]
            if t is None:
                continue
            t = max(0.05, min(t, dur - 0.3))
            els.append({"kind": "photo", "path": rel(w["path"]), "x": w["x"], "y": w["y"], "width": w["w"], "height": w["h"],
                        "start": round(t, 3), "in": 0.14, "end": round(dur, 3), "out": 0.25})

        scene = {"id": s["id"], "template": "ad_scene", "duration": round(dur, 4), "elements": els}
        ov = 0.0
        if idx < len(shots) - 1 and s.get("trans"):
            kind, tdur = s["trans"]
            frames = max(2, round(tdur * FPS))
            ov = frames / FPS
            scene["transition"] = {"type": kind, "duration": round(ov, 6)}
        scenes.append(scene)
        if sp:
            tracks.append({"role": "narration", "wav": f"audio/narration/{s['id']}.wav", "start": round(t0 + lead, 4),
                           "processing": {"eq": True, "compression": True, "normalize": True, "limit": True}})
        timeline.append({"id": s["id"], "treatment": s["treatment"], "bg": s["bg"], "bg2": s.get("bg2", ""),
                         "bg2_at": s.get("bg2_at", 0.0), "speed": s.get("speed", 1.0),
                         "speaker": s.get("speaker", ""),
                         "voice": s["voice"], "start": round(t0, 3), "duration": round(dur, 3),
                         "transition": scene.get("transition", {}).get("type", ""),
                         "lead": lead, "speech": round(sp, 2), "hold": hold, "music": s["music"],
                         "sfx": s["sfx"], "camera": s["camera"], "size": specs[s["id"]]["size"],
                         "emphasis": s.get("emphasis", []), "hi": s["hi"], "en": s.get("en", ""),
                         "say": s.get("say", ""), "why": s.get("why", "")})
        t0 += dur - ov
    total = t0   # after the last scene (no outgoing overlap) this is the full length

    print("sound stems...")
    stems(timeline, total)
    tracks = [{"role": "music", "wav": "audio/music.wav", "gain": 0.8},
              {"role": "sfx", "wav": "audio/fire.wav", "gain": 0.6},
              {"role": "sfx", "wav": "audio/sfx.wav", "gain": 0.8}] + tracks
    project = {"uss_version": "0.1",
               "project": {"name": "Magic of Words Ep01 - dialogue v3", "width": W, "height": H, "fps": FPS,
                           "output": "mow_ep01_dialogue_v3.mp4"},
               "brand": {"background": "#191614", "foreground": "#F4EEDF", "accent": "#D9B269"},
               "scenes": scenes,
               "audio": {"tracks": tracks, "ducking": {"duck_gain": 0.35}}}
    (HERE / "ams_project.json").write_text(json.dumps(project, ensure_ascii=False, indent=1), encoding="utf-8")
    (HERE / "timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=1), encoding="utf-8")
    write_plan(timeline, total)
    print(f"shots {len(timeline)}  total {stamp(total)} ({total:.1f}s)")
    voiced = [s["speech"] for s in timeline if s["speech"]]
    print(f"voiced lines: {len(voiced)}, speech {sum(voiced):.1f}s, silent shots: {sum(1 for s in timeline if not s['speech'])}")


def write_plan(tl, total):
    o = ["# The Magic of Words · Episode 01 · dialogue revision v3",
         "",
         "Brand line, book title, the opening paragraph cut into one idea at a time, the dialogue",
         "scene with the Time Traveller, Filby and the Medical Man, then a short curiosity ending.",
         "Text is rendered by headless Chrome with Tiro Devanagari Hindi; narration is",
         "Supertonic 3 from Devanagari Hindi ('say' field, lang=hi). Please audit pronunciation by ear.",
         "",
         "## Typography & motion",
         "Tiro Devanagari Hindi; ivory #F4EEDF / ink #2B2A28, gold accent #D9B269 / deep gold #8A5E16.",
         "Left-aligned prose, centred single ideas; 44 px minimum on 1080 px frame. Lines fade in.",
         "Every word gets a bright highlight overlay (#FFD98A on dark, #B23A12 on paper) timed to the",
         "synthesised speech length, so text lights up while it is spoken. Every line now has its own",
         "story plate (a vertical shot rendered from the 3D cast: the Traveller's face and eyes, his",
         "hand, the model, the lever, Filby, the Doctor, the flames, the glasses, the machine), graded",
         "warm-amber/charcoal with a calm dark oval behind the text and a slow camera push. Long lines",
         "carry a second plate that dissolves in mid-shot (bg2). Scenes are joined by",
         "dissolve/zoom/slide/fade_black transitions (narration starts are compensated for the overlap).",
         "",
         "## Narration speed",
         "1.10x on every main line; the two ending hook sentences use 1.15x so the ending stays short.",
         "No line is faster than 1.15x. Clarity of pronunciation comes first.",
         "",
         "## Voices (Supertonic 3, synthetic; spoken from Devanagari 'say' lines, lang=hi)",
         "Narrator: F5 · Time Traveller: M5 · Filby: M3 · Doctor: M4.",
         "",
         f"## Storyboard ({stamp(total)} total)",
         ""]
    for s in tl:
        voice = f"{s['speaker'] or 'Narrator'} ({s['voice']})" if s["speech"] else "silent"
        o.append(f"### {s['id']} · {stamp(s['start'])}–{stamp(s['start'] + s['duration'])} · {s['treatment']}")
        o.append(f"- Hindi: {s['hi'].replace(chr(10), ' / ')}")
        o.append(f"- English: {s['en']}")
        bg2 = f" -> {s['bg2']} at {s['bg2_at']}s" if s.get("bg2") else ""
        o.append(f"- Background: {s['bg']}{bg2}; camera: {s['camera']}; out-transition: {s.get('transition') or 'none'}")
        o.append(f"- Emphasis: {', '.join(s['emphasis']) or 'none'}; type size {s['size']} px")
        o.append(f"- Voice: {voice}; narration {s['speech']} s at {s.get('speed', 1.0)}x, lead {s['lead']} s, hold {s['hold']} s")
        o.append(f"- Say (Devanagari, lang=hi): {s['say'] or '—'}")
        o.append(f"- Why: {s['why']}")
        o.append("")
    o += ["## Sound timeline", "| Time | Sound | Length | Level | Layer | Purpose |", "|---|---|---|---|---|---|"]
    prev = None
    for s in tl:
        for kind, at in s["sfx"]:
            label = {"page": ("page rustle", "0.6 s", "turn to reading"), "swell": ("low swell", "2.6 s", "brand / sign-off air"), "chime": ("glass chime", "2 s", "light on glass")}[kind]
            o.append(f"| {stamp(s['start'] + at)} | {label[0]} | {label[1]} | soft | foreground | {label[2]} |")
        fire = "off" if s["bg"] in NO_FIRE else ("low" if s["bg"] in LOW_FIRE else "normal")
        state = (fire, s["music"])
        if state != prev:
            o.append(f"| {stamp(s['start'])} | fire {fire}, music {s['music']} | until next row | quiet | background | {s['why']} |")
            prev = state
    (HERE / "PLAN.md").write_text("\n".join(o) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
