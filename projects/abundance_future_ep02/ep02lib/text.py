"""Devanagari text layout and sprite rendering via headless Chrome (Tiro).

Ported from the Episode 01 dialogue builder: text is measured and rendered
by Chrome so conjuncts and matras shape correctly, split into at most
`max_lines` lines per page (chunk), and each word also gets a highlight PNG
that is lit when the word is spoken.
"""
from __future__ import annotations

import html
import json
import math
import re
from pathlib import Path

from PIL import Image, ImageFilter

from chrome import WORK, chrome_png, chrome_run
from config import FONT_FILE, W

FONT_URI = FONT_FILE.as_uri()
PAD_L = 90
TEXT_W = 900

INK = "#2B2A28"
IVORY = "#F4EEDF"
EMPH_DARK = "#E8B966"
EMPH_LIGHT = "#9A5A1E"
HI_DARK = "#FFD36B"
HI_LIGHT = "#9C3B1E"

_PUNCT = ".,;:!?।॥“”\"'‘’()[]—–-…"


def norm_word(word: str) -> str:
    return word.strip(_PUNCT + " ")


def emphasis_flags(words, emphasis):
    emph = {norm_word(e) for e in (emphasis or [])}
    return [norm_word(w) in emph for w in words]


def add_glow(strip: Image.Image, colour=(8, 6, 5), blur=10, gain=2.0) -> Image.Image:
    a = strip.getchannel("A").filter(ImageFilter.GaussianBlur(blur)).point(
        lambda v: min(255, int(v * gain)))
    sh = Image.new("RGBA", strip.size, colour + (0,))
    sh.putalpha(a)
    return Image.alpha_composite(sh, strip)


def measure_shots(shots) -> dict:
    """shots: [{id, text, size, min_size, max_lines, centre}] -> layout map."""
    payload = json.dumps([
        {"id": s["id"], "text": s["text"], "size": s.get("size", 56),
         "min_size": s.get("min_size", 44), "max_lines": s.get("max_lines", 2),
         "align": s.get("align", "left")}
        for s in shots
    ], ensure_ascii=False)
    page = """<!doctype html><html><head><meta charset="utf-8"><style>
@font-face { font-family: 'Tiro'; src: url('%s'); }
html,body { margin:0; padding:0; }
.line { position:absolute; left:0; width:%dpx; box-sizing:border-box; font-family:'Tiro'; white-space:nowrap; color:#fff; }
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
    let size = s.size, lines, chunks, boxes;
    while (true) {
      if (!loaded.has(size)) { await document.fonts.load(size + 'px Tiro'); loaded.add(size); }
      c.font = size + 'px Tiro';
      lines = [];
      for (const para of s.text.split('\\n')) {
        const words = para.trim().split(/\\s+/).filter(Boolean);
        let cur = [];
        for (const w of words) {
          const test = cur.concat([w]).join(' ');
          if (cur.length && c.measureText(test).width > TEXT_W) { lines.push(cur); cur = [w]; }
          else cur.push(w);
        }
        if (cur.length) lines.push(cur);
      }
      chunks = [];
      for (let i = 0; i < lines.length; i += s.max_lines) {
        chunks.push({a: i, b: Math.min(lines.length, i + s.max_lines)});
      }
      if (chunks.length <= 1 || size <= s.min_size) break;
      size -= 2;
    }
    const step = Math.round(size * 1.56);
    host.innerHTML = '';
    boxes = [];
    lines.forEach((words, n) => {
      const d = document.createElement('div');
      d.className = 'line ' + (s.align === 'center' ? 'center' : 'left');
      d.style.top = (n * step) + 'px';
      d.style.height = (step + 44) + 'px';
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
    out[s.id] = {size: size, step: step, lines: lines, chunks: chunks, boxes: boxes};
  }
  host.innerHTML = '';
  document.getElementById('out').textContent = JSON.stringify(out);
})();
</script></body></html>""" % (FONT_URI, W, PAD_L, W, payload, PAD_L, TEXT_W, W)
    p = WORK / "ep02_measure.html"
    p.write_text(page, encoding="utf-8")
    res = chrome_run(["--virtual-time-budget=20000", "--dump-dom", p.as_uri()])
    dom = res.stdout.decode("utf-8", "replace")
    m = re.search(r'<pre id="out">(.*?)</pre>', dom, re.S)
    if not m or html.unescape(m.group(1)).strip() == "pending":
        raise RuntimeError("Chrome text measurement failed:\n" + dom[-800:])
    return json.loads(html.unescape(m.group(1)))


def _line_html(words, flags, light):
    base = EMPH_LIGHT if light else EMPH_DARK
    parts = []
    for w, em in zip(words, flags):
        esc = html.escape(w)
        if em:
            parts.append(f'<span style="color:{base}">{esc}</span>')
        else:
            parts.append(esc)
    return " ".join(parts)


def render_shot(shot_id: str, text: str, spec: dict, top: int, img_dir: Path,
                light: bool = False, align: str = "left", emphasis=None,
                colour: str | None = None) -> dict:
    """Write base line PNGs + per-word highlight PNGs. Returns element info."""
    size, step, lines, boxes, chunks = (spec["size"], spec["step"], spec["lines"],
                                        spec["boxes"], spec["chunks"])
    cls = "center" if align == "center" else "left"
    base_colour = colour or (INK if light else IVORY)
    divs = []
    for n, words in enumerate(lines):
        flags = emphasis_flags(words, emphasis)
        y = top + n * step
        divs.append(
            f'<div class="line {cls}" style="top:{y}px;height:{step + 44}px;line-height:{step}px;font-size:{size}px">'
            f'{_line_html(words, flags, light)}</div>'
        )
    page = f"""<!doctype html><html><head><meta charset="utf-8"><style>
@font-face {{ font-family: 'Tiro'; src: url('{FONT_URI}'); }}
html,body {{ margin:0; padding:0; width:{W}px; height:1920px; background:transparent; overflow:hidden; }}
.line {{ position:absolute; left:0; width:{W}px; box-sizing:border-box; font-family:'Tiro'; color:{base_colour}; white-space:nowrap; }}
.left {{ padding-left:{PAD_L}px; text-align:left; }}
.center {{ text-align:center; }}
</style></head><body>{''.join(divs)}</body></html>"""
    full = chrome_png(page, shot_id + "_base", W, 1920)

    hi_colour = HI_LIGHT if light else HI_DARK
    hdivs = []
    for n, (words, row) in enumerate(zip(lines, boxes)):
        y = top + n * step
        for wi, (word, box) in enumerate(zip(words, row)):
            hdivs.append(
                f'<div class="hw" style="left:{box["x"]}px;top:{y}px;height:{step + 44}px;line-height:{step}px;'
                f'font-size:{size}px;color:{hi_colour}">{html.escape(word)}</div>'
            )
    hpage = f"""<!doctype html><html><head><meta charset="utf-8"><style>
@font-face {{ font-family: 'Tiro'; src: url('{FONT_URI}'); }}
html,body {{ margin:0; padding:0; width:{W}px; height:1920px; background:transparent; overflow:hidden; }}
.hw {{ position:absolute; font-family:'Tiro'; white-space:nowrap; }}
</style></head><body>{''.join(hdivs)}</body></html>"""
    hfull = chrome_png(hpage, shot_id + "_hi", W, 1920)

    img_dir.mkdir(parents=True, exist_ok=True)
    for old in list(img_dir.glob(f"{shot_id}_line*.png")) + list(img_dir.glob(f"{shot_id}_hi*.png")):
        old.unlink()

    out, hi = [], []
    for n in range(len(lines)):
        y = top + n * step
        yb = min(1920, y + step)
        strip = full.crop((0, y, W, yb))
        if not light:
            strip = add_glow(strip, blur=7, gain=1.8)
        p = img_dir / f"{shot_id}_line{n:02d}.png"
        strip.save(p)
        # which chunk (page) this line belongs to
        chunk_idx = next(i for i, ch in enumerate(chunks) if ch["a"] <= n < ch["b"])
        out.append({"path": p, "y": y, "h": yb - y, "line": n, "chunk": chunk_idx})
        for wi, (word, box) in enumerate(zip(lines[n], boxes[n])):
            x0 = max(0, int(math.floor(box["x"])) - 8)
            x1 = min(W, int(math.ceil(box["x"] + box["w"])) + 8)
            if x1 - x0 < 4:
                continue
            cut = hfull.crop((x0, y, x1, yb))
            if not light:
                cut = add_glow(cut, colour=(255, 200, 90), blur=6, gain=1.6)
            hp = img_dir / f"{shot_id}_hi{n:02d}_{wi:02d}.png"
            cut.save(hp)
            hi.append({"path": hp, "x": x0, "y": y, "w": x1 - x0, "h": yb - y,
                       "line": n, "wi": wi, "word": word, "chunk": chunk_idx})
    return {"size": size, "step": step, "lines": out, "hi": hi,
            "chunks": chunks, "n_lines": len(lines)}
