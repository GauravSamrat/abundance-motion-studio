"""A3 + A4 Academy web features (stdlib only).

A3 (interactive + progress):
  * Three procedural interactive demos embedded via ```demo fences in canonical
    content: keyframe-motion, pivot-rotation, contrast-check. No images, no
    external libraries - inline canvas/DOM driven by one shared inline script.
  * Local-only progress + bookmarks in localStorage (key ``ams-academy-v1``);
    no accounts, no network. Works on the static site and offline.
A4 (tutorial video embed):
  * HTML5 video feature block + captions for tutorials whose canonical
    ``video_status`` is ``recorded``. Media files are produced by
    ``scripts/academy_video.py`` and copied into ``academy/media/tutorials/``.
"""
from __future__ import annotations

import json
import math
from typing import Any

WEB_PREFIX = "/academy"
DEMO_IDS = ("keyframe-motion", "pivot-rotation", "contrast-check")

# ---------------------------------------------------------------------------
# Shared CSS (appended to BASE_CSS)
# ---------------------------------------------------------------------------

INTERACTIVE_CSS = r"""
.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
.learn-bar{display:flex;flex-wrap:wrap;align-items:center;gap:.45rem .65rem;margin:0 0 1.2rem;padding:.7rem .85rem;background:#1a1512;border:1px solid var(--line);border-radius:12px}
.learn-state{font-size:.82rem;letter-spacing:.04em;text-transform:uppercase;color:var(--gold);font-weight:700}
.learn-btn{cursor:pointer;font:inherit;font-size:.88rem;font-weight:600;color:var(--ink);background:#241c16;border:1px solid #4a3b2c;border-radius:999px;padding:.34rem .8rem;line-height:1.4}
.learn-btn:hover{border-color:var(--gold);color:var(--gold2)}
.learn-btn[aria-pressed="true"]{background:var(--gold);border-color:var(--gold);color:#1a1208}
.learn-next{margin-left:auto;font-size:.88rem;font-weight:600}
.learn-count{font-size:.8rem;color:var(--muted)}
.demo{margin:1.4rem 0;padding:1rem 1.1rem 1.1rem;background:linear-gradient(180deg,#1c1613,#141110);border:1px solid #4a3a24;border-radius:var(--radius);box-shadow:inset 0 0 0 1px #2a2018}
.demo-head{display:flex;flex-wrap:wrap;align-items:center;gap:.5rem;margin-bottom:.35rem}
.demo-badge{font-size:.68rem;letter-spacing:.12em;text-transform:uppercase;font-weight:700;color:#1a1208;background:var(--gold);border-radius:5px;padding:.08rem .42rem}
.demo h3{margin:0;border:0;padding:0;font-size:1.1rem;color:var(--gold2)}
.demo p{margin:.35rem 0 .7rem;color:var(--sub);font-size:.94rem}
.demo-controls{display:flex;flex-wrap:wrap;gap:.55rem .95rem;margin:.4rem 0 .75rem}
.demo-controls label{display:flex;flex-wrap:wrap;align-items:center;gap:.4rem;font-size:.86rem;color:var(--sub);background:#191411;border:1px solid var(--line);border-radius:10px;padding:.35rem .6rem}
.demo-controls input[type="range"]{width:8.5rem;accent-color:var(--gold)}
.demo-controls select{background:#241c16;color:var(--ink);border:1px solid #4a3b2c;border-radius:6px;padding:.18rem .35rem;font:inherit;font-size:.85rem}
.demo-controls input[type="color"]{width:2.4rem;height:1.7rem;background:none;border:1px solid #4a3b2c;border-radius:6px;padding:0}
.demo-controls output{min-width:3.6rem;font-weight:700;color:var(--gold2);font-variant-numeric:tabular-nums}
.demo-readout{display:flex;flex-wrap:wrap;gap:.35rem .8rem;margin:.2rem 0 .7rem;font-size:.9rem;color:var(--sub)}
.demo-readout span{background:#191411;border:1px solid var(--line);border-radius:8px;padding:.25rem .55rem}
.demo-readout strong{color:var(--gold2);font-variant-numeric:tabular-nums}
.demo-canvas{display:block;width:100%;height:auto;background:#120f0d;border:1px solid var(--line);border-radius:10px}
.contrast-preview{display:grid;place-items:center;min-height:5.5rem;border-radius:10px;border:1px solid var(--line);padding:1rem;text-align:center;font-family:Georgia,"Times New Roman",serif;font-size:1.45rem;font-weight:700}
.demo-static{margin:1.2rem 0;padding:.8rem 1rem;background:#191411;border:1px dashed #4a3b2c;border-radius:12px;color:var(--sub);font-size:.92rem}
.my-learning{margin:1rem 0 1.6rem;padding:1rem 1.1rem;background:#1a1512;border:1px solid #4a3a24;border-radius:var(--radius)}
.my-learning h2{margin:0 0 .35rem;border:0;padding:0;font-size:1.25rem}
.meter{height:.55rem;background:#0f0d0c;border:1px solid var(--line);border-radius:999px;overflow:hidden;margin:.5rem 0 .7rem}
.meter span{display:block;height:100%;width:0;background:linear-gradient(90deg,var(--gold),var(--gold2));transition:width .25s ease}
.my-learning .link-list{margin:.4rem 0 .2rem}
.video-feature{margin:0 0 1.4rem;padding:1rem 1.05rem;background:#1a1512;border:1px solid #4a3a24;border-radius:var(--radius)}
.video-feature h2{margin:0 0 .5rem;border:0;padding:0;font-size:1.15rem;display:flex;flex-wrap:wrap;gap:.5rem;align-items:baseline}
.video-time{font-family:system-ui,sans-serif;font-size:.78rem;font-weight:600;color:var(--muted);letter-spacing:.04em}
.tutorial-video{display:block;width:100%;height:auto;aspect-ratio:16/9;background:#0f0d0c;border:1px solid var(--line);border-radius:10px}
.video-note{margin:.5rem 0 0;color:var(--muted);font-size:.86rem}
"""

# ---------------------------------------------------------------------------
# Interactive demo markup (procedural, no images)
# ---------------------------------------------------------------------------

KEYFRAME_X0, KEYFRAME_T0, KEYFRAME_T1 = 100.0, 0.25, 2.75
TOTAL_SECONDS = 4.0


def _ease_val(u: float, mode: str) -> float:
    return u * u * (3.0 - 2.0 * u) if mode == "smoothstep" else u


def keyframe_x(t: float, end: float = 500.0, ease: str = "linear") -> float:
    if t <= KEYFRAME_T0:
        return KEYFRAME_X0
    if t >= KEYFRAME_T1:
        return end
    return KEYFRAME_X0 + (end - KEYFRAME_X0) * _ease_val((t - KEYFRAME_T0) / (KEYFRAME_T1 - KEYFRAME_T0), ease)


def keyframe_alpha(t: float) -> float:
    fade_in = min(1.0, max(0.0, (t - 0.25) / 0.25))
    fade_out = min(1.0, max(0.0, (TOTAL_SECONDS - t) / 0.3))
    return min(fade_in, fade_out)


def _srgb_linear(channel: float) -> float:
    c = max(0.0, min(1.0, channel / 255.0))
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(hex_colour: str) -> float:
    raw = hex_colour.strip().lstrip("#")
    if len(raw) == 3:
        raw = "".join(ch * 2 for ch in raw)
    if len(raw) != 6:
        return 0.0
    r, g, b = (int(raw[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _srgb_linear(r) + 0.7152 * _srgb_linear(g) + 0.0722 * _srgb_linear(b)


def contrast_ratio(fg: str, bg: str) -> float:
    l1, l2 = relative_luminance(fg), relative_luminance(bg)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def _demo_keyframe() -> str:
    t, end, ease = 1.5, 500.0, "linear"
    x = keyframe_x(t, end, ease)
    speed = (end - KEYFRAME_X0) / (KEYFRAME_T1 - KEYFRAME_T0)
    alpha = keyframe_alpha(t)
    return (
        '<section class="demo" data-demo="keyframe-motion" aria-labelledby="demo-keyframe-motion-title">\n'
        '<div class="demo-head"><span class="demo-badge">Interactive demo</span>'
        '<h3 id="demo-keyframe-motion-title">Keyframes: linear vs smoothstep</h3></div>\n'
        '<p>Time slider ghumao aur dekho ki do keyframes <code>[[0.25, 100], [2.75, 500]]</code> se '
        "position kaise nikalta hai. <code>End key</code> badal kar practice challenge bhi try karo.</p>\n"
        '<div class="demo-controls">'
        f'<label>Time <code>t</code> <input type="range" min="0" max="4" step="0.05" value="{t:.2f}" data-demo-input="t">'
        f'<output data-demo-out="t">{t:.2f} s</output></label>'
        f'<label>End key <code>x</code> <input type="range" min="400" max="650" step="10" value="{end:.0f}" data-demo-input="end">'
        f'<output data-demo-out="end">{end:.0f}</output></label>'
        '<label>Ease <select data-demo-input="ease">'
        '<option value="linear" selected>linear</option><option value="smoothstep">smoothstep</option>'
        "</select></label></div>\n"
        '<div class="demo-readout" aria-live="polite">'
        f'<span><code>x(t)</code> = <strong data-demo-out="x">{x:.1f}</strong> px</span>'
        f'<span>avg speed = <strong data-demo-out="speed">{speed:.1f}</strong> px/s</span>'
        f'<span>alpha = <strong data-demo-out="alpha">{alpha:.2f}</strong></span></div>\n'
        '<canvas class="demo-canvas" width="640" height="240" role="img" '
        'aria-label="Keyframe motion graph: dot position x at the current time">'
        "Keyframe motion graph (x 50 se 700 px, t 0 se 4 s).</canvas>\n"
        "</section>"
    )


def _demo_pivot() -> str:
    px, py, ox, oy, angle = 150.0, 330.0, 160.0, 30.0, -3.0
    rad = math.radians(angle)
    cos_t, sin_t = math.cos(rad), math.sin(rad)
    tx = ox - cos_t * px + sin_t * py
    ty = oy - sin_t * px - cos_t * py
    return (
        '<section class="demo" data-demo="pivot-rotation" aria-labelledby="demo-pivot-rotation-title">\n'
        '<div class="demo-head"><span class="demo-badge">Interactive demo</span>'
        '<h3 id="demo-pivot-rotation-title">Pivot ke around rotation</h3></div>\n'
        '<p>Pivot <code>(150, 330)</code> aur offset <code>(160, 30)</code> fixed hain. Angle badlo: '
        "local point pivot ke around ghumta hai aur affine matrix ka <code>(tx, ty)</code> badalta hai. "
        "Pivot khud hamesha offset par land karta hai.</p>\n"
        '<div class="demo-controls">'
        f'<label>Angle <code>\u03b8</code> <input type="range" min="-180" max="180" step="1" value="{angle:.0f}" data-demo-input="angle">'
        f'<output data-demo-out="angle">{angle:.0f}\u00b0</output></label></div>\n'
        '<div class="demo-readout" aria-live="polite">'
        f'<span><code>cos \u03b8</code> = <strong data-demo-out="cos">{cos_t:.5f}</strong></span>'
        f'<span><code>sin \u03b8</code> = <strong data-demo-out="sin">{sin_t:.5f}</strong></span>'
        f'<span><code>tx</code> = <strong data-demo-out="tx">{tx:.2f}</strong></span>'
        f'<span><code>ty</code> = <strong data-demo-out="ty">{ty:.2f}</strong></span>'
        '<span>pivot \u2192 offset = <strong>(160.0, 30.0)</strong></span></div>\n'
        '<canvas class="demo-canvas" width="640" height="240" role="img" '
        'aria-label="Local arm rotating around the pivot by angle theta">'
        "Local arm rotating around pivot (150, 330) by angle theta.</canvas>\n"
        "</section>"
    )


def _demo_contrast() -> str:
    fg, bg = "#d6a84e", "#141110"
    l1, l2 = relative_luminance(fg), relative_luminance(bg)
    ratio = contrast_ratio(fg, bg)
    return (
        '<section class="demo" data-demo="contrast-check" aria-labelledby="demo-contrast-check-title">\n'
        '<div class="demo-head"><span class="demo-badge">Interactive demo</span>'
        '<h3 id="demo-contrast-check-title">WCAG contrast checker</h3></div>\n'
        '<p>Do colours chuno aur relative luminance se WCAG 2.2 contrast ratio live dekho '
        "(sRGB channels pehle linear light mein convert hote hain).</p>\n"
        '<div class="demo-controls">'
        f'<label>Text <input type="color" value="{fg}" data-demo-input="fg"></label>'
        f'<label>Background <input type="color" value="{bg}" data-demo-input="bg"></label></div>\n'
        f'<div class="contrast-preview" data-demo-preview style="color:{fg};background:{bg}">'
        "Abundance India Studio \u2014 Aa</div>\n"
        '<div class="demo-readout" aria-live="polite">'
        f'<span>L<sub>text</sub> = <strong data-demo-out="l1">{l1:.4f}</strong></span>'
        f'<span>L<sub>bg</sub> = <strong data-demo-out="l2">{l2:.4f}</strong></span>'
        f'<span>ratio = <strong data-demo-out="ratio">{ratio:.2f} : 1</strong></span>'
        '<span>AA normal text (4.5:1) = <strong data-demo-out="aa">'
        f'{"Pass" if ratio >= 4.5 else "Fail"}</strong></span>'
        '<span>AA large text (3:1) = <strong data-demo-out="aalarge">'
        f'{"Pass" if ratio >= 3.0 else "Fail"}</strong></span></div>\n'
        "</section>"
    )


DEMO_BUILDERS = {
    "keyframe-motion": _demo_keyframe,
    "pivot-rotation": _demo_pivot,
    "contrast-check": _demo_contrast,
}

DEMO_OFFLINE_LABELS = {
    "keyframe-motion": "Keyframes: linear vs smoothstep (interactive graph public Academy page par).",
    "pivot-rotation": "Pivot ke around rotation (interactive angle slider public Academy page par).",
    "contrast-check": "WCAG contrast checker (interactive colour picker public Academy page par).",
}


def interactive_demo_html(demo_id: str) -> str:
    try:
        return DEMO_BUILDERS[demo_id]()
    except KeyError:
        raise KeyError(f"unknown demo id: {demo_id!r}") from None


def offline_demo_html(demo_id: str) -> str:
    label = DEMO_OFFLINE_LABELS.get(demo_id, demo_id)
    return (
        f'<div class="demo-static" data-demo-offline="{demo_id}"><strong>Interactive demo:</strong> '
        f"{label} Offline Helpbook mein scripts nahi chalte.</div>"
    )


# ---------------------------------------------------------------------------
# Progress + bookmarks (localStorage) shared inline app script
# ---------------------------------------------------------------------------

APP_JS = r"""(function () {
  "use strict";
  var ITEMS = __ITEMS__;
  var KEY = "ams-academy-v1";
  var state = { done: {}, bookmarks: {}, seen: {} };
  var LABELS = { path: "Path", lesson: "Lesson", tutorial: "Tutorial", project: "Project", science: "Science" };

  function byId(id) {
    for (var i = 0; i < ITEMS.length; i += 1) { if (ITEMS[i].id === id) { return ITEMS[i]; } }
    return null;
  }
  function load() {
    try {
      var raw = window.localStorage.getItem(KEY);
      if (!raw) { return; }
      var parsed = JSON.parse(raw);
      if (!parsed || typeof parsed !== "object") { return; }
      if (parsed.done && typeof parsed.done === "object") { state.done = parsed.done; }
      if (parsed.bookmarks && typeof parsed.bookmarks === "object") { state.bookmarks = parsed.bookmarks; }
      if (parsed.seen && typeof parsed.seen === "object") { state.seen = parsed.seen; }
    } catch (err) { /* storage blocked: progress stays in memory for this visit */ }
  }
  function save() {
    try { window.localStorage.setItem(KEY, JSON.stringify(state)); } catch (err) { /* ignore */ }
  }
  function counts() {
    var done = 0, marks = 0;
    ITEMS.forEach(function (it) {
      if (state.done[it.id]) { done += 1; }
      if (state.bookmarks[it.id]) { marks += 1; }
    });
    return { done: done, marks: marks, total: ITEMS.length };
  }
  function nextItem() {
    var i, id;
    for (i = 0; i < ITEMS.length; i += 1) {
      id = ITEMS[i].id;
      if (state.seen[id] && !state.done[id]) { return ITEMS[i]; }
    }
    for (i = 0; i < ITEMS.length; i += 1) {
      if (!state.done[ITEMS[i].id]) { return ITEMS[i]; }
    }
    return ITEMS[0] || null;
  }
  function setText(root, sel, text) {
    var el = root.querySelector(sel);
    if (el) { el.textContent = text; }
  }
  function render() {
    var page = document.body.getAttribute("data-ams-page") || "";
    var c = counts();
    var next = nextItem();
    var toolbars = document.querySelectorAll("[data-ams-toolbar]");
    for (var i = 0; i < toolbars.length; i += 1) {
      var bar = toolbars[i];
      var id = bar.getAttribute("data-ams-item") || page;
      var done = !!state.done[id];
      var marked = !!state.bookmarks[id];
      setText(bar, "[data-ams-state]", done ? "Completed" : (state.seen[id] ? "In progress" : "Not started"));
      var bDone = bar.querySelector('[data-ams-action="complete"]');
      if (bDone) {
        bDone.setAttribute("aria-pressed", done ? "true" : "false");
        bDone.textContent = done ? "Completed \u2713" : "Mark complete";
      }
      var bMark = bar.querySelector('[data-ams-action="bookmark"]');
      if (bMark) {
        bMark.setAttribute("aria-pressed", marked ? "true" : "false");
        bMark.textContent = marked ? "Bookmarked \u2605" : "Bookmark";
      }
      setText(bar, "[data-ams-count]", c.done + " / " + c.total + " complete");
      var cont = bar.querySelector("[data-ams-continue]");
      if (cont && next) { cont.setAttribute("href", next.url); }
    }
    var panels = document.querySelectorAll("[data-ams-progress]");
    for (var k = 0; k < panels.length; k += 1) {
      var panel = panels[k];
      setText(panel, "[data-ams-summary]", c.done + " of " + c.total + " pages complete \u00b7 " + c.marks + " bookmarked. Ye data sirf isi browser mein save hota hai.");
      var pct = c.total ? Math.round((c.done / c.total) * 100) : 0;
      var meter = panel.querySelector("[data-ams-meter]");
      if (meter) { meter.setAttribute("aria-valuenow", String(pct)); }
      var fill = panel.querySelector("[data-ams-meter-fill]");
      if (fill) { fill.style.width = pct + "%"; }
      var cont2 = panel.querySelector("[data-ams-continue]");
      if (cont2 && next) {
        cont2.setAttribute("href", next.url);
        cont2.textContent = c.done >= c.total ? ("Revise from start: " + next.title) : ("Continue: " + next.title);
      }
      var list = panel.querySelector("[data-ams-bookmarks]");
      if (list) {
        while (list.firstChild) { list.removeChild(list.firstChild); }
        var any = false;
        ITEMS.forEach(function (it) {
          if (!state.bookmarks[it.id]) { return; }
          any = true;
          var li = document.createElement("li");
          var a = document.createElement("a");
          a.setAttribute("href", it.url);
          a.textContent = it.title;
          li.appendChild(a);
          var tag = document.createElement("span");
          tag.className = "tag";
          tag.textContent = LABELS[it.type] || it.type;
          li.appendChild(tag);
          if (state.done[it.id]) {
            var d = document.createElement("span");
            d.className = "muted";
            d.textContent = "completed";
            li.appendChild(d);
          }
          list.appendChild(li);
        });
        if (!any) {
          var empty = document.createElement("li");
          empty.className = "muted";
          empty.textContent = "Abhi koi bookmark nahi - kisi bhi page par Bookmark dabao.";
          list.appendChild(empty);
        }
      }
    }
  }
  function announce(msg) {
    var live = document.querySelector("[data-ams-live]");
    if (live) { live.textContent = msg; }
  }
  function initProgress() {
    load();
    var page = document.body.getAttribute("data-ams-page") || "";
    if (page && page !== "home" && byId(page)) {
      if (!state.seen[page]) { state.seen[page] = Date.now(); save(); }
    }
    document.addEventListener("click", function (ev) {
      var target = ev.target;
      var btn = target && target.closest ? target.closest("[data-ams-action]") : null;
      if (!btn) { return; }
      var bar = btn.closest("[data-ams-toolbar]");
      var id = (bar && bar.getAttribute("data-ams-item")) || page;
      if (!id || !byId(id)) { return; }
      var action = btn.getAttribute("data-ams-action");
      if (action === "complete") {
        if (state.done[id]) { delete state.done[id]; announce("Page marked as not complete."); }
        else { state.done[id] = Date.now(); announce("Page marked complete."); }
      } else if (action === "bookmark") {
        if (state.bookmarks[id]) { delete state.bookmarks[id]; announce("Bookmark removed."); }
        else { state.bookmarks[id] = Date.now(); announce("Bookmark added."); }
      } else { return; }
      state.seen[id] = state.seen[id] || Date.now();
      save();
      render();
    });
    render();
  }

  function fmt(v, digits) { return Number(v).toFixed(digits); }
  function clamp01(v) { return Math.max(0, Math.min(1, v)); }
  function easeValue(u, mode) { return mode === "smoothstep" ? u * u * (3 - 2 * u) : u; }

  function initKeyframeDemo(root) {
    function q(name) { return root.querySelector('[data-demo-input="' + name + '"]'); }
    function o(name) { return root.querySelector('[data-demo-out="' + name + '"]'); }
    var tIn = q("t"), endIn = q("end"), easeIn = q("ease");
    var canvas = root.querySelector("canvas");
    var ctx = canvas ? canvas.getContext("2d") : null;
    function xAt(t, end, ease) {
      if (t <= 0.25) { return 100; }
      if (t >= 2.75) { return end; }
      return 100 + (end - 100) * easeValue((t - 0.25) / 2.5, ease);
    }
    function alphaAt(t) {
      return Math.min(clamp01((t - 0.25) / 0.25), clamp01((4.0 - t) / 0.3));
    }
    function draw() {
      var t = Number(tIn.value), end = Number(endIn.value), ease = easeIn.value;
      var x = xAt(t, end, ease), alpha = alphaAt(t);
      var avg = (end - 100) / 2.5;
      o("t").textContent = fmt(t, 2) + " s";
      o("end").textContent = fmt(end, 0);
      o("x").textContent = fmt(x, 1);
      o("speed").textContent = fmt(ease === "smoothstep" ? avg * 1.5 : avg, 1);
      o("alpha").textContent = fmt(alpha, 2);
      if (!ctx) { return; }
      var W = canvas.width, H = canvas.height, pad = 46, xMin = 50, xMax = 700, i;
      var mapX = function (v) { return pad + (v - xMin) / (xMax - xMin) * (W - pad * 2); };
      var mapT = function (v) { return pad + (v / 4.0) * (W - pad * 2); };
      ctx.clearRect(0, 0, W, H);
      ctx.fillStyle = "#120f0d"; ctx.fillRect(0, 0, W, H);
      ctx.lineWidth = 1; ctx.strokeStyle = "#3b2f25";
      ctx.beginPath(); ctx.moveTo(mapX(xMin), 150); ctx.lineTo(mapX(xMax), 150); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(mapT(0), 64); ctx.lineTo(mapT(4), 64); ctx.stroke();
      ctx.fillStyle = "#3b2f25";
      [100, 300, 500, 650].forEach(function (tick) {
        var cx = mapX(tick);
        ctx.fillRect(cx - 0.5, 144, 1, 12);
      });
      [0.25, 2.75].forEach(function (kt) {
        var tx = mapT(kt);
        ctx.fillRect(tx - 1, 56, 2, 16);
        ctx.fillStyle = "#d6a84e";
        ctx.beginPath(); ctx.arc(tx, 64, 4.5, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = "#3b2f25";
      });
      ctx.fillStyle = "#b9a58e"; ctx.font = "15px Segoe UI, Arial, sans-serif";
      ctx.fillText("time t (0..4 s)", mapT(0), 34);
      ctx.fillText("0.25", mapT(0.25) - 12, 100);
      ctx.fillText("2.75", mapT(2.75) - 12, 100);
      ctx.fillText("x position (50..700 px)", mapX(xMin), 196);
      ctx.fillText("100", mapX(100) - 10, 216);
      ctx.fillText("300", mapX(300) - 10, 216);
      ctx.fillText("500", mapX(500) - 10, 216);
      ctx.fillText("650", mapX(650) - 10, 216);
      var now = mapT(t);
      ctx.strokeStyle = "#f0cd8a"; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(now, 64); ctx.lineTo(now, 150); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(mapX(100), 150); ctx.lineTo(mapX(end), 150); ctx.stroke();
      ctx.globalAlpha = 0.25 + 0.75 * alpha;
      ctx.fillStyle = "#f0cd8a";
      ctx.beginPath(); ctx.arc(mapX(x), 150, 9, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#1a1208";
      ctx.beginPath(); ctx.arc(mapX(x), 150, 3, 0, Math.PI * 2); ctx.fill();
      ctx.globalAlpha = 1;
      ctx.fillStyle = "#f5eedd"; ctx.font = "bold 15px Segoe UI, Arial, sans-serif";
      ctx.fillText("x = " + fmt(x, 1) + " px", Math.min(W - 128, Math.max(8, mapX(x) - 34)), 136);
    }
    [tIn, endIn, easeIn].forEach(function (el) {
      if (!el) { return; }
      el.addEventListener("input", draw);
      el.addEventListener("change", draw);
    });
    draw();
  }

  function initPivotDemo(root) {
    function q(name) { return root.querySelector('[data-demo-input="' + name + '"]'); }
    function o(name) { return root.querySelector('[data-demo-out="' + name + '"]'); }
    var angleIn = q("angle");
    var canvas = root.querySelector("canvas");
    var ctx = canvas ? canvas.getContext("2d") : null;
    var px = 150, py = 330, ox = 160, oy = 30, tipX = 240, tipY = 290;
    function draw() {
      var angle = Number(angleIn.value), rad = angle * Math.PI / 180;
      var cosT = Math.cos(rad), sinT = Math.sin(rad);
      var tx = ox - cosT * px + sinT * py;
      var ty = oy - sinT * px - cosT * py;
      o("angle").textContent = fmt(angle, 0) + "\u00b0";
      o("cos").textContent = fmt(cosT, 5);
      o("sin").textContent = fmt(sinT, 5);
      o("tx").textContent = fmt(tx, 2);
      o("ty").textContent = fmt(ty, 2);
      if (!ctx) { return; }
      var W = canvas.width, H = canvas.height;
      var dx = tipX - px, dy = tipY - py;
      var rlx = px + cosT * dx - sinT * dy, rly = py + sinT * dx + cosT * dy;
      var cx = function (lx) { return 220 + (lx - px) * 1.8; };
      var cy = function (ly) { return 160 + (ly - py) * 1.15; };
      ctx.clearRect(0, 0, W, H);
      ctx.fillStyle = "#120f0d"; ctx.fillRect(0, 0, W, H);
      ctx.strokeStyle = "#2a2018"; ctx.lineWidth = 1;
      for (var gx = 60; gx < W; gx += 40) { ctx.beginPath(); ctx.moveTo(gx, 0); ctx.lineTo(gx, H); ctx.stroke(); }
      for (var gy = 20; gy < H; gy += 40) { ctx.beginPath(); ctx.moveTo(0, gy); ctx.lineTo(W, gy); ctx.stroke(); }
      ctx.fillStyle = "#b9a58e"; ctx.font = "15px Segoe UI, Arial, sans-serif";
      ctx.fillText("local space: pivot (150, 330) maps to affine offset (160, 30)", 24, 28);
      ctx.fillText("angle \u03b8 = " + fmt(angle, 0) + "\u00b0", 24, 218);
      ctx.strokeStyle = "#7d6a55"; ctx.lineWidth = 2; ctx.setLineDash([6, 5]);
      ctx.beginPath(); ctx.moveTo(cx(px), cy(py)); ctx.lineTo(cx(tipX), cy(tipY)); ctx.stroke();
      ctx.setLineDash([]);
      ctx.strokeStyle = "#f0cd8a"; ctx.lineWidth = 4; ctx.lineCap = "round";
      ctx.beginPath(); ctx.moveTo(cx(px), cy(py)); ctx.lineTo(cx(rlx), cy(rly)); ctx.stroke();
      ctx.lineCap = "butt";
      ctx.fillStyle = "#d6a84e";
      ctx.beginPath(); ctx.arc(cx(px), cy(py), 7, 0, Math.PI * 2); ctx.fill();
      ctx.beginPath(); ctx.arc(cx(rlx), cy(rly), 8, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#1a1208";
      ctx.beginPath(); ctx.arc(cx(px), cy(py), 2.5, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#f5eedd"; ctx.font = "bold 14px Segoe UI, Arial, sans-serif";
      ctx.fillText("pivot", cx(px) - 18, cy(py) + 26);
      ctx.fillText("rotated tip (" + fmt(rlx, 1) + ", " + fmt(rly, 1) + ")", cx(rlx) - 40, cy(rly) - 16);
      ctx.fillStyle = "#b9a58e"; ctx.font = "13px Segoe UI, Arial, sans-serif";
      ctx.fillText("dashed = before rotation", W - 210, 28);
    }
    if (angleIn) {
      angleIn.addEventListener("input", draw);
      angleIn.addEventListener("change", draw);
    }
    draw();
  }

  function toLinear(channel) {
    var c = clamp01(channel / 255);
    return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
  }
  function luminance(hex) {
    var raw = String(hex || "#000000").replace("#", "");
    if (raw.length === 3) { raw = raw[0] + raw[0] + raw[1] + raw[1] + raw[2] + raw[2]; }
    if (raw.length !== 6) { return 0; }
    var r = parseInt(raw.slice(0, 2), 16), g = parseInt(raw.slice(2, 4), 16), b = parseInt(raw.slice(4, 6), 16);
    return 0.2126 * toLinear(r) + 0.7152 * toLinear(g) + 0.0722 * toLinear(b);
  }
  function initContrastDemo(root) {
    function q(name) { return root.querySelector('[data-demo-input="' + name + '"]'); }
    function o(name) { return root.querySelector('[data-demo-out="' + name + '"]'); }
    var fgIn = q("fg"), bgIn = q("bg");
    var preview = root.querySelector("[data-demo-preview]");
    function draw() {
      var fg = fgIn.value, bg = bgIn.value;
      var l1 = luminance(fg), l2 = luminance(bg);
      var ratio = (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
      o("l1").textContent = fmt(l1, 4);
      o("l2").textContent = fmt(l2, 4);
      o("ratio").textContent = fmt(ratio, 2) + " : 1";
      o("aa").textContent = ratio >= 4.5 ? "Pass" : "Fail";
      o("aalarge").textContent = ratio >= 3.0 ? "Pass" : "Fail";
      if (preview) { preview.style.color = fg; preview.style.backgroundColor = bg; }
    }
    [fgIn, bgIn].forEach(function (el) {
      if (!el) { return; }
      el.addEventListener("input", draw);
      el.addEventListener("change", draw);
    });
    draw();
  }

  function initDemos() {
    var roots = document.querySelectorAll("[data-demo]");
    for (var i = 0; i < roots.length; i += 1) {
      var root = roots[i], id = root.getAttribute("data-demo");
      if (id === "keyframe-motion") { initKeyframeDemo(root); }
      else if (id === "pivot-rotation") { initPivotDemo(root); }
      else if (id === "contrast-check") { initContrastDemo(root); }
    }
  }

  function boot() { initProgress(); initDemos(); }
  if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", boot); }
  else { boot(); }
})();"""


def app_items(canon: Any) -> list[dict[str, str]]:
    return [
        {"id": it.id, "title": it.title, "url": it.url, "type": it.type}
        for it in canon.items
    ]


def app_script(canon: Any) -> str:
    payload = json.dumps(app_items(canon), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    js = APP_JS.replace("__ITEMS__", payload)
    return f"<script data-ams-app=\"academy\">\n{js}\n</script>"


def _js_json(canon: Any) -> str:
    return json.dumps(app_items(canon), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def busy_inline_script(canon: Any) -> str:
    return app_script(canon)


def next_after(canon: Any, item_id: str) -> str:
    items = app_items(canon)
    for idx, row in enumerate(items):
        if row["id"] == item_id and idx + 1 < len(items):
            return items[idx + 1]["url"]
    return items[0]["url"] if items else WEB_PREFIX


def learning_toolbar(canon: Any, item: Any) -> str:
    return (
        f'<div class="learn-bar" data-ams-toolbar data-ams-item="{_esc(item.id)}" aria-label="Learning controls">\n'
        '<span class="learn-state" data-ams-state>Not started</span>\n'
        '<button type="button" class="learn-btn" data-ams-action="complete" aria-pressed="false">Mark complete</button>\n'
        '<button type="button" class="learn-btn" data-ams-action="bookmark" aria-pressed="false">Bookmark</button>\n'
        f'<a class="learn-next" data-ams-continue href="{_esc(next_after(canon, item.id))}">Continue learning</a>\n'
        f'<span class="learn-count" data-ams-count>0 / {len(canon.items)} complete</span>\n'
        '<span class="sr-only" role="status" aria-live="polite" data-ams-live></span>\n'
        "</div>"
    )


def home_progress_panel(canon: Any) -> str:
    first = canon.items[0] if canon.items else None
    href = first.url if first is not None else WEB_PREFIX
    label = ("Continue: " + first.title) if first is not None else "Continue learning"
    return (
        '<section class="my-learning" id="my-learning" aria-labelledby="my-learning-title" data-ams-progress>\n'
        '<p class="kicker">Local only \u00b7 no account</p>\n'
        '<h2 id="my-learning-title">Your progress &amp; bookmarks</h2>\n'
        f'<p data-ams-summary>0 of {len(canon.items)} pages complete \u00b7 0 bookmarked. '
        "Ye data sirf isi browser mein save hota hai.</p>\n"
        '<div class="meter" role="progressbar" aria-label="Academy completion" aria-valuemin="0" '
        'aria-valuemax="100" aria-valuenow="0" data-ams-meter><span data-ams-meter-fill></span></div>\n'
        f'<p><a data-ams-continue href="{_esc(href)}">{_esc(label)}</a></p>\n'
        '<h3>Bookmarks</h3>\n'
        '<ul class="link-list" data-ams-bookmarks><li class="muted">Abhi koi bookmark nahi - kisi bhi page par Bookmark dabao.</li></ul>\n'
        "<noscript><p class=\"muted\">Progress aur bookmarks ke liye JavaScript on karo; data sirf is browser mein rehta hai.</p></noscript>\n"
        "</section>"
    )


def _esc(value: Any) -> str:
    import html

    return html.escape(str(value), quote=True)


# ---------------------------------------------------------------------------
# A4: tutorial video embed + captions
# ---------------------------------------------------------------------------

def tutorial_video_rel(slug: str) -> str:
    return f"media/tutorials/{slug}/tutorial.mp4"


def tutorial_captions_rel(slug: str) -> str:
    return f"media/tutorials/{slug}/captions-hi.vtt"


def tutorial_video_html(item: Any, total_seconds: int) -> str:
    slug = item.slug
    video_url = f"{WEB_PREFIX}/{tutorial_video_rel(slug)}"
    captions_url = f"{WEB_PREFIX}/{tutorial_captions_rel(slug)}"
    mins, secs = divmod(int(total_seconds), 60)
    clock = f"{mins}:{secs:02d}"
    return (
        '<section class="video-feature" aria-labelledby="tutorial-video-title">\n'
        f'<h2 id="tutorial-video-title">Tutorial video <span class="video-time">{clock} \u00b7 1280\u00d7720 \u00b7 Hinglish captions</span></h2>\n'
        '<video class="tutorial-video" controls preload="metadata" playsinline width="1280" height="720">\n'
        f'<source src="{_esc(video_url)}" type="video/mp4">\n'
        f'<track kind="captions" src="{_esc(captions_url)}" srclang="hi" label="Hinglish" default>\n'
        f'Browser HTML5 video support nahi karta. <a href="{_esc(video_url)}">tutorial.mp4 download karo</a>.\n'
        "</video>\n"
        '<p class="video-note">Procedural visual explainer (no AI images) \u00b7 narration caption track on hai \u00b7 '
        f'<a href="{_esc(captions_url)}">captions-hi.vtt</a> \u00b7 '
        f'<a href="{_esc(video_url)}" download>MP4 download</a></p>\n'
        "</section>"
    )


def video_jsonld(item: Any, base_url: str, total_seconds: int) -> dict[str, Any]:
    video_url = base_url + f"{WEB_PREFIX}/{tutorial_video_rel(item.slug)}"
    return {
        "@context": "https://schema.org",
        "@type": "VideoObject",
        "name": item.title,
        "description": item.seo_description,
        "contentUrl": video_url,
        "encodingFormat": "video/mp4",
        "duration": f"PT{int(total_seconds)}S",
        "inLanguage": "hi-IN",
        "uploadDate": item.updated,
        "isPartOf": {"@type": "WebPage", "@id": base_url + item.url},
        "publisher": {"@type": "Organization", "name": "Abundance India Studio", "url": base_url},
    }
