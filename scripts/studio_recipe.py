"""S3 "How it's made" recipes for AMS Studio.

Every recipe is resolved from the current source files with ``ast`` so line
numbers stay correct after edits and hot reloads.  Scene recipes also evaluate
the project data at the requested time ``t`` to say which pipeline steps and
elements are contributing to that exact frame.
"""
from __future__ import annotations

import ast
import math
import re
import time
from pathlib import Path
from typing import Any, Mapping

ROOT = Path(__file__).resolve().parent.parent
_MISSING = object()
_SOURCE_CACHE: dict[str, dict[str, Any]] = {}

FX_DETAILS = {
    "drift": "drifting grid + 38 motes + 2 breathing orbs + diagonal light sweep",
    "scan": "vertical scanlines + travelling scan band + 24 motes + orbs",
    "pulse": "3 expanding concentric rings + 20 motes + orbs",
    "warp": "28 rotating radial streaks + 18 motes + orbs",
    "tunnel": "20 spokes + 4 receding frames + 26 motes + orbs",
}

TEXT_FLOW_ELEMENT_SYMBOLS = {
    "text": "_draw_text_element",
    "image": "_draw_image_element",
    "chips": "_draw_chips_element",
    "rule": "_draw_rule_element",
    "cast": "_draw_cast_element",
    "dialogue": "_draw_dialogue_element",
    "flow": "_draw_flow_element",
}

# --------------------------------------------------------------------- source index
def _literal(node):
    try:
        return ast.literal_eval(node)
    except Exception:
        return _MISSING


def _read_source(rel: str):
    rel = rel.replace("\\", "/")
    path = (ROOT / rel).resolve()
    try:
        stat = path.stat()
    except OSError:
        return None
    key = (rel, stat.st_mtime_ns, stat.st_size)
    cached = _SOURCE_CACHE.get(rel)
    if cached and cached["key"] == key:
        return cached
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    info = {
        "key": key, "rel": rel, "path": path, "text": text,
        "lines": text.splitlines(), "functions": {}, "assignments": {},
        "parse_error": None,
    }
    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        info["parse_error"] = f"line {exc.lineno}: {exc.msg}"
        tree = None
    if tree is not None:
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                info["functions"].setdefault(node.name, {
                    "line": node.lineno, "end": getattr(node, "end_lineno", None) or node.lineno,
                })
            elif isinstance(node, ast.Assign):
                value = _literal(node.value)
                elts = node.value.elts if isinstance(node.value, (ast.Tuple, ast.List)) else None
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        info["assignments"].setdefault(target.id, {
                            "line": node.lineno,
                            "end": getattr(node, "end_lineno", None) or node.lineno,
                            "value": value,
                        })
                    elif isinstance(target, (ast.Tuple, ast.List)) and elts is not None \
                            and len(elts) == len(target.elts):
                        for t_el, v_el in zip(target.elts, elts):
                            if isinstance(t_el, ast.Name):
                                info["assignments"].setdefault(t_el.id, {
                                    "line": node.lineno,
                                    "end": getattr(node, "end_lineno", None) or node.lineno,
                                    "value": _literal(v_el),
                                })
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                info["assignments"].setdefault(node.target.id, {
                    "line": node.lineno,
                    "end": getattr(node, "end_lineno", None) or node.lineno,
                    "value": _literal(node.value) if node.value is not None else _MISSING,
                })
    _SOURCE_CACHE[rel] = info
    return info


def _find_snippet(src, snippet: str):
    needle = snippet.strip()
    if not src or not needle:
        return None
    for lineno, line in enumerate(src["lines"], 1):
        if needle in line:
            return lineno
    return None


def anchor(rel: str, *, symbol: str | None = None, snippet: str | None = None,
           label: str | None = None) -> dict[str, Any]:
    """Resolve a function or code snippet to its current 1-based line number."""
    src = _read_source(rel)
    line, end, found = 1, 1, False
    if symbol and src and symbol in src["functions"]:
        item = src["functions"][symbol]
        line, end, found = item["line"], item["end"], True
    elif snippet and src:
        hit = _find_snippet(src, snippet)
        if hit is not None:
            line = end = hit
            found = True
    if label is None:
        label = f"{symbol}()" if symbol else (snippet or rel)
    return {
        "label": label, "file": rel, "line": line, "end": end,
        "symbol": symbol or "", "snippet": snippet or "", "found": found,
    }


def _format_value(value, name: str = "") -> str:
    if value is _MISSING:
        return "runtime value"
    if isinstance(value, bool):
        return "True" if value else "False"
    if isinstance(value, (int, float)):
        return f"{value:g}" if isinstance(value, float) else str(value)
    if isinstance(value, str):
        return value if len(value) <= 60 else value[:57] + "..."
    if isinstance(value, (tuple, list)):
        if value and all(isinstance(v, (int, float)) for v in value) and len(value) <= 5:
            return "(" + ", ".join(f"{v:g}" if isinstance(v, float) else str(v) for v in value) + ")"
        return f"{len(value)} items"
    if isinstance(value, dict):
        if value and len(value) <= 6 and all(
                isinstance(v, (int, float, bool, str)) for v in value.values()):
            return " · ".join(f"{k} {_format_value(v)}" for k, v in value.items())
        return f"{len(value)} keys"
    return str(value)[:60]


def constant(rel: str, name: str, note: str = "") -> dict[str, Any]:
    src = _read_source(rel)
    item = src["assignments"].get(name) if src else None
    return {
        "name": name, "file": rel, "note": note,
        "line": item["line"] if item else 1,
        "value": _format_value(item["value"], name) if item else "not found",
        "found": bool(item),
    }


def _sources(entries) -> list[dict[str, Any]]:
    out = []
    for rel, role, symbol in entries:
        src = _read_source(rel)
        out.append({
            "file": rel, "role": role,
            "exists": bool(src), "parse_error": src.get("parse_error") if src else None,
            "line": (src["functions"].get(symbol, {}).get("line", 1) if src and symbol else 1),
        })
    return out


def _step(sid: str, label: str, detail: str, anc: Mapping[str, Any],
          state: str = "done", **extra) -> dict[str, Any]:
    data = {
        "id": sid, "label": label, "detail": detail, "state": state,
        "file": anc["file"], "line": anc["line"], "end": anc["end"],
        "symbol": anc.get("symbol", ""), "found": bool(anc.get("found")),
    }
    data.update(extra)
    return data


def _number(steps):
    for index, step in enumerate(steps, 1):
        step["n"] = index
    return steps


def _fmt_time(value: Any) -> str:
    try:
        return f"{float(value):g}s"
    except (TypeError, ValueError):
        return str(value)


def _trim(text: Any, limit: int = 34) -> str:
    value = " ".join(str(text or "").split())
    return value if len(value) <= limit else value[: limit - 1] + "…"


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def _shape_payload(template: str, label: str, summary: str, entry, steps, elements,
                   constants, sources, scene, idx, t, duration, extra=None):
    steps = _number(steps)
    data = {
        "ok": True, "kind": "scene", "template": template, "template_label": label,
        "scene": idx, "scene_id": scene.get("id", ""), "t": round(float(t), 3),
        "duration": round(float(duration), 3), "summary": summary,
        "entry": entry, "steps": steps, "elements": elements,
        "constants": constants, "sources": sources,
        "live_elements": [e["index"] for e in elements if e.get("active")],
        "stamp": int(time.time() * 1000),
    }
    if extra:
        data.update(extra)
    return data


# --------------------------------------------------------------------- text_flow
def _text_flow_element(el: Mapping[str, Any], index: int, t: float, duration: float,
                       file: str) -> dict[str, Any]:
    kind = el.get("kind", "text")
    start = float(el.get("start", 0) or 0)
    end = float(el.get("end", duration) or duration)
    active = start <= t <= end
    pending = t < start
    symbol = TEXT_FLOW_ELEMENT_SYMBOLS.get(kind, "render")
    origin = anchor(file, symbol=symbol)
    params: list[dict[str, str]] = []
    take = lambda *keys: [
        {"k": key, "v": _trim(el.get(key, ""), 28)} for key in keys if key in el
    ]

    if kind == "text":
        text = str(el.get("text", ""))
        title = _trim(text, 30) or "(empty text)"
        anim = el.get("anim", "fade")
        slide = el.get("slide", 24 if anim == "fade" else 16)
        if anim == "typewriter":
            reveal = float(el.get("duration", el.get("in", 1.1)) or 1.1)
            summary = f"typewriter reveal over {_fmt_time(reveal)} + blinking gold cursor"
        elif anim == "words":
            summary = (f"word-by-word reveal · stagger {_fmt_time(el.get('stagger', 0.075))}"
                       f" · slide {slide}px")
        elif anim == "slide":
            summary = (f"fade + horizontal slide {el.get('slide_x', 80)}px"
                       f" · in {_fmt_time(el.get('in', 0.35))}")
        else:
            summary = f"fade in {_fmt_time(el.get('in', 0.35))} + vertical slide {slide}px"
        summary += f" · {el.get('color', 'text')} · {el.get('size', 64)}px"
        if active:
            alpha = _clamp01((t - start) / max(float(el.get("in", 0.35) or 0.35), 1e-6))
            summary = summary + f" · reveal {int(round(alpha * 100))}%"
        params = take("text", "anim", "x", "y", "size", "color", "start", "width", "tracking")
    elif kind == "image":
        raw = str(el.get("path", ""))
        title = Path(raw).name if raw else "image"
        summary = (f"open PNG asset → bob ±{el.get('bob', 0)}px"
                   f" → glow orb ({el.get('glow_color', 'blue')}) → composite")
        params = take("path", "x", "y", "width", "start", "bob", "glow_color")
    elif kind == "chips":
        items = el.get("items") or []
        labels = [str(item.get("text") if isinstance(item, dict) else item) for item in items]
        title = _trim(" · ".join(labels), 30) or "chips"
        summary = f"{len(items)} chips revealed with {_fmt_time(el.get('stagger', 0.1))} stagger"
        params = take("items", "x", "y", "size", "start", "stagger", "color")
    elif kind == "rule":
        title = "accent rule"
        summary = f"tracked rule {el.get('width', 420)}px wide · {el.get('color', 'gold')}"
        params = take("x", "y", "width", "start", "color")
    elif kind == "cast":
        title = "character cast"
        summary = "character cards in a row · avatar circle + name plate"
        params = take("x", "y", "card_width", "height", "gap", "start")
    elif kind == "dialogue":
        title = _trim(el.get("text", "dialogue"), 30) or "dialogue bubble"
        summary = (f"speaker card + word-by-word dialogue (stagger {_fmt_time(el.get('word_stagger', 0.06))})"
                   f" · {el.get('width', 948)}×{el.get('height', 216)}")
        params = take("speaker", "text", "x", "y", "width", "height", "start", "end")
    elif kind == "flow":
        title = "energy flow"
        summary = "glowing particles travelling along authored flow points"
        params = take("points", "start", "color", "width")
    else:
        title = kind
        summary = f"generic {kind} element"
        params = take("x", "y", "start")

    state = "active" if active else ("pending" if pending else "idle")
    return {
        "index": index, "kind": kind, "title": title, "summary": summary,
        "active": active, "state": state, "start": start, "end": end,
        "origin": {"label": origin["label"], "file": origin["file"],
                   "line": origin["line"], "symbol": symbol, "found": origin["found"]},
        "params": params[:7],
        "progress": round(_clamp01((t - start) / max(end - start, 1e-6)), 3),
    }


def _text_flow_recipe(project, scene, idx, t, duration, width, height):
    file = "src/scenes/text_flow.py"
    brand = project.get("brand", {})
    elements = list(scene.get("elements") or [])
    fx = scene.get("fx", "drift")
    fx_on = not (fx is False or fx == "none")
    preset = fx if isinstance(fx, str) else "drift"
    el_recipes = [
        _text_flow_element(el, i, t, duration, file) for i, el in enumerate(elements)
    ]
    live = [e for e in el_recipes if e["active"]]
    scale = min(width / 1080.0, height / 1920.0)
    steps = [
        _step(
            "bg", "Background gradient + glows",
            f"base {brand.get('background', '#0B1220')} → vertical shade + blue/gold radial glows"
            f" at {width}×{height} (scale {scale:.2f})",
            anchor(file, symbol="_background"), "done",
        ),
        _step(
            "fx", "Animated atmosphere (fx)",
            (f"preset {preset} · seed {scene.get('fx_seed', 7)} · "
             f"{FX_DETAILS.get(preset, 'procedural overlay')}")
            if fx_on else "fx is disabled for this scene (fx = none)",
            anchor(file, symbol="_draw_fx"), "active" if fx_on else "skip",
        ),
    ]
    for info in el_recipes:
        steps.append(_step(
            f"el-{info['index']}",
            f"Element {info['index'] + 1} · {info['kind']} · {info['title']}",
            info["summary"], anchor(file, symbol=info["origin"]["symbol"]),
            info["state"], element=info["index"],
        ))
    steps.append(_step(
        "frame", "Composite frame → return",
        f"{len(live)}/{len(el_recipes)} elements visible at t={t:.2f}s · "
        f"{width}×{height} frame returned to Studio",
        anchor(file, symbol="render"), "done",
    ))
    summary = (f"Background → fx {preset if fx_on else 'off'} → "
               f"{len(el_recipes)} element(s), {len(live)} live → frame")
    constants = [
        constant(file, "DESIGN_W", "design canvas width"),
        constant(file, "DESIGN_H", "design canvas height"),
        constant(file, "_FONT_CANDIDATES", "bold/regular font fallback chains"),
    ]
    constants = [c for c in constants if c.get("found")]
    entry = anchor(file, symbol="render", label="text_flow.render()")
    sources = _sources([(file, "kinetic typography renderer", "render")])
    return _shape_payload(
        "text_flow", "Kinetic Typography (text_flow)", summary, entry, steps,
        el_recipes, constants, sources, scene, idx, t, duration,
        extra={"fx": {"on": fx_on, "preset": preset, "seed": scene.get("fx_seed", 7),
                      "file": file, "line": anchor(file, symbol="_draw_fx")["line"],
                      "detail": FX_DETAILS.get(preset, "")}},
    )


# --------------------------------------------------------------------- atom_visual
LABEL_STARTS = [
    (5.4, "PROTON (+)"), (5.8, "NEUTRON (0)"), (6.2, "NUCLEUS ring"),
    (6.7, "ELECTRON (−)"), (7.2, "ELECTRON CLOUD"),
]
CARD_STARTS = [(2.5, "PROTON (+)"), (4.8, "ELECTRON (−)"), (7.0, "NEUTRON (0)")]


def _atom_recipe(project, scene, idx, t, duration, width, height):
    vertical = height > width
    hl = 10.0 / max(float(duration), 1e-6)
    tl = t * hl
    adapter_file = "src/scenes/atom.py"
    renderer = "src/scenes/atom_vertical.py" if vertical else "src/scenes/atom_renderer.py"
    base_file = "src/scenes/atom_renderer.py"
    electrons = int(scene.get("electrons", 6))
    protons = int(scene.get("protons", 6))
    neutrons = int(scene.get("neutrons", 6))
    show_labels = bool(scene.get("show_labels", True))
    cloud_points = int(scene.get("cloud_points", 5200))

    steps = [
        _step(
            "adapter", "Template adapter → brand/scene mapping",
            f"atom.render() picks {'atom_vertical' if vertical else 'atom_renderer'}.render_frame · "
            f"draft caps cloud_points {cloud_points}→2200 and dust→50",
            anchor(adapter_file, symbol="render"), "done",
        ),
        _step(
            "background", "Background gradient + opening fade",
            f"base {project.get('brand', {}).get('background', '#1B1D1E')} + blue radial glow; "
            f"fade-in over timeline {max(0.0, 10 - tl * 10 / 10):.1f}s span (tl 0→0.8)",
            anchor(base_file, symbol="background"), "done",
        ),
        _step(
            "dust", "Dust particles",
            f"{min(int(scene.get('dust_particles', 110)), 50)} motes drifting upward in preview · "
            f"reveal tl 0→1.2",
            anchor(renderer, symbol="draw_dust"),
            "active" if tl < 1.2 else "done",
        ),
        _step(
            "cloud", "Electron probability cloud",
            f"{electrons} electron(s) · {min(cloud_points, 2200)} sampled points in preview · "
            f"haze + points revealed by expanding front over tl 3.7→6.3"
            + ("" if electrons > 0 else " · skipped (electrons = 0)"),
            anchor(renderer, symbol="draw_cloud"),
            "skip" if electrons <= 0 else ("pending" if tl < 3.7 else ("active" if tl < 6.3 else "done")),
        ),
        _step(
            "nucleus", "Nucleus: glow → nucleons pop in",
            f"{protons} protons + {neutrons} neutrons · golden halo, seed flash hands over to "
            f"nucleons with ease-out-back (tl 0.9→4.0)",
            anchor(renderer, symbol="draw_nucleus"),
            "pending" if tl < 0.9 else ("active" if tl < 4.0 else "done"),
        ),
    ]
    if vertical:
        titles_active = tl < 2.8
        steps.append(_step(
            "titles", "Title, element counts, disclaimer",
            f"{_trim(scene.get('title', 'INSIDE AN ATOM'), 38)} · "
            f"kicker + {protons}P/{neutrons}N/{electrons}E counts + disclaimer",
            anchor(renderer, symbol="draw_titles"), "active" if titles_active else "done",
        ))
        visible = [name for start, name in CARD_STARTS if tl >= start]
        next_card = next(((start, name) for start, name in CARD_STARTS if tl < start), None)
        cards_state = "skip" if not show_labels else ("pending" if tl < 2.5 else ("active" if tl < 7.7 else "done"))
        detail = (f"{len(visible)}/3 particle cards visible" + (f" ({', '.join(visible)})" if visible else "")
                  + (f" · next: {next_card[1]} at tl {next_card[0]}" if next_card else " · all cards placed"))
        if not show_labels:
            detail = "show_labels is False — cards skipped"
        steps.append(_step("cards", "Particle cards (proton / electron / neutron)",
                           detail, anchor(renderer, symbol="draw_cards"), cards_state))
        constants = [
            constant(renderer, "CENTER", "vertical atom centre (1080×1920 canvas)"),
            constant(renderer, "CLOUD_PX", "design pixels per model unit"),
            constant(renderer, "NUCLEON_SCALE", "nucleon scale vs horizontal renderer"),
            constant(adapter_file, "_DRAFT_CLOUD_POINTS", "preview cloud point cap"),
            constant(adapter_file, "_DRAFT_DUST_PARTICLES", "preview dust cap"),
        ]
    else:
        visible_labels = [name for start, name in LABEL_STARTS if show_labels and tl >= start]
        next_label = next(((start, name) for start, name in LABEL_STARTS if tl < start), None)
        label_state = "skip" if not show_labels else ("pending" if tl < 5.4 else ("active" if tl < 8.0 else "done"))
        detail = (f"{len(visible_labels)}/{len(LABEL_STARTS)} labels visible"
                  + (f" ({', '.join(visible_labels)})" if visible_labels else "")
                  + (f" · next: {next_label[1]} at tl {next_label[0]}" if next_label else " · all labels placed"))
        if not show_labels:
            detail = "show_labels is False — leader labels skipped"
        steps.append(_step("labels", "Leader labels (proton → cloud)",
                           detail, anchor(renderer, symbol="draw_labels"), label_state))
        constants = [
            constant(renderer, "CENTER", "horizontal atom centre (1280×720 canvas)"),
            constant(renderer, "CLOUD_PX", "design pixels per model unit"),
            constant(renderer, "NUCLEON_R", "base nucleon radius"),
            constant(adapter_file, "_DRAFT_CLOUD_POINTS", "preview cloud point cap"),
            constant(adapter_file, "_DRAFT_DUST_PARTICLES", "preview dust cap"),
        ]
    steps.append(_step(
        "frame", "Opening fade + final frame",
        f"blend from flat brand colour (fade < 1) · RGBA frame returned"
        + (" · transparent background requested" if scene.get("transparent_background") else ""),
        anchor(renderer, symbol="render_frame"), "done",
    ))
    entry = anchor(renderer, symbol="render_frame",
                   label=f"atom.render() → {'atom_vertical' if vertical else 'atom_renderer'}.render_frame()")
    summary = (f"Adapter → background → dust → cloud (tl {tl:.1f}/10) → nucleus → "
               f"{'cards' if vertical else 'labels'} → frame")
    elements = [{
        "index": 0, "kind": "atom_model", "title": scene.get("element", "Atom"),
        "summary": f"{protons} protons · {neutrons} neutrons · {electrons} electrons · fixed choreography",
        "active": True, "state": "active", "start": 0.0, "end": duration,
        "origin": {"label": "render_frame()", "file": renderer,
                   "line": anchor(renderer, symbol="render_frame")["line"],
                   "symbol": "render_frame", "found": True},
        "params": [{"k": "protons", "v": str(protons)}, {"k": "neutrons", "v": str(neutrons)},
                   {"k": "electrons", "v": str(electrons)}, {"k": "seed", "v": str(scene.get("seed", 12))}],
        "progress": round(_clamp01(t / max(duration, 1e-6)), 3),
        "choreography": True,
    }]
    sources = _sources([
        (adapter_file, "AMS template adapter (brand + draft caps)", "render"),
        (renderer, "vertical layout renderer" if vertical else "horizontal renderer", "render_frame"),
        (base_file, "probability cloud / nucleus / title primitives", "render_frame"),
    ]) if not vertical else _sources([
        (adapter_file, "AMS template adapter (brand + draft caps)", "render"),
        (renderer, "vertical 9:16 layout renderer", "render_frame"),
        (base_file, "probability cloud / nucleus / background primitives", "render_frame"),
    ])
    return _shape_payload(
        "atom_visual", "Inside an Atom (atom_visual)", summary, entry, steps, elements,
        [c for c in constants if c.get("found")], sources, scene, idx, t, duration,
        extra={"normalized_tl": round(tl, 2), "vertical": vertical},
    )


# --------------------------------------------------------------------- cinematic_s01
def _cinematic_s01_recipe(project, scene, idx, t, duration, width, height):
    file = "src/scenes/cinematic_s01.py"

    def prog(start, end):
        if end <= start:
            return 1.0 if t >= end else 0.0
        x = _clamp01((t - start) / (end - start))
        return x * x * (3.0 - 2.0 * x)

    def window(start, end, done_end=None):
        if t < start:
            return "pending"
        if t < (done_end if done_end is not None else end):
            return "active"
        return "done"

    zoom = 0.68 * (1.0 + 0.08 * prog(2.0, 8.0) + 1.25 * prog(10.0, 20.0))
    render_anchor = anchor(file, symbol="render", label="cinematic_s01.render()")
    steps = [
        _step(
            "grid", "Gradient background + panning grid",
            "brand background -> vertical gradient + 120px grid with slow pan "
            "(pan 22px * sin, scroll 80px over the shot)",
            anchor(file, snippet="spacing = 120"), "done",
        ),
        _step(
            "phone", "Phone frame + scan wipe reveal",
            f"rounded phone outline, inner screen and chip (copper) revealed by the "
            f"scan mask over 2.0-5.0s; push zoom now {zoom:.2f}x",
            anchor(file, snippet="scan = progress(t, 2.0, 5.0)"),
            window(2.0, 5.0),
        ),
        _step(
            "flow", "Energy flow particles",
            "14 cyan electrons travelling along the battery-to-chip paths on the "
            "power rails, additive blur glow",
            anchor(file, snippet="flow = progress(t, 6.0, 7.5)"),
            "skip" if t < 6.0 else ("active" if t < 7.5 else "done"),
        ),
        _step(
            "wake", "Chip wake pulse",
            "chip outline switches copper to cyan with a 4 rad/s pulse",
            anchor(file, snippet="wake = progress(t, 10.0, 12.0)"),
            window(10.0, 12.0),
        ),
        _step(
            "inside", "12x12 logic grid inside the chip",
            "deterministic ON/OFF cells flicker as the camera pushes into the chip",
            anchor(file, snippet="inside = progress(t, 15.0, 17.0)"),
            window(15.0, 17.0),
        ),
        _step(
            "text", "Hook, step cards and end title",
            "hook 0-2.8s · STEP 1 battery card 5.8-10.6s · STEP 2 chip card "
            "11.0-15.2s · ON/OFF 16.2-19.0s · title band from 18.6s",
            anchor(file, snippet="hook = 1.0 - progress(t, 1.8, 2.8)"),
            "active" if (t < 2.8 or 5.8 <= t <= 19.0 or t > 18.6) else "done",
        ),
        _step(
            "fade", "Final fade to brand background",
            "last 0.35s blend back to the flat brand colour",
            anchor(file, snippet="final_fade = clamp((20.0 - t) / 0.35)"),
            "active" if t > 19.65 else "pending",
        ),
    ]
    title = scene.get("title", "CHIP SE ATOM TAK")
    elements = [{
        "index": 0, "kind": "cinematic_scene", "title": title,
        "summary": f"Procedural 16:9 YouTube shot (1920x1080) · {duration:g}s · phone -> chip -> atom hook",
        "active": True, "state": "active", "start": 0.0, "end": duration,
        "origin": {"label": "render()", "file": file,
                   "line": render_anchor["line"], "symbol": "render", "found": True},
        "params": [
            {"k": "template", "v": "cinematic_s01"},
            {"k": "duration", "v": f"{duration:g}s"},
            {"k": "zoom", "v": f"{zoom:.2f}x"},
            {"k": "title", "v": _trim(title, 28)},
        ],
        "progress": round(_clamp01(t / max(duration, 1e-6)), 3),
        "choreography": True,
    }]
    constants = [
        constant(file, "CYAN", "accent glow / electrons"),
        constant(file, "COPPER", "battery + chip traces"),
        constant(file, "LIME", "active logic cells / ON-OFF"),
        constant(file, "VW", "design width"),
        constant(file, "VH", "design height"),
    ]
    sources = _sources([
        (file, "Chip to Atom scene 01 renderer", "render"),
    ])
    summary = "Gradient -> grid -> phone scan -> energy flow -> chip wake -> inside grid -> cards -> fade"
    return _shape_payload(
        "cinematic_s01", "Chip to Atom (cinematic_s01)", summary, render_anchor,
        steps, elements, [c for c in constants if c.get("found")], sources,
        scene, idx, t, duration,
        extra={"zoom": round(zoom, 3)},
    )


# --------------------------------------------------------------------- ad_scene
def _ad_prop(el, key, t, default):
    frames = (el.get("keyframes") or {}).get(key)
    if not frames:
        return float(el.get(key, default))
    linear = el.get("ease") == "linear"
    if t <= frames[0][0]:
        return float(frames[0][1])
    if t >= frames[-1][0]:
        return float(frames[-1][1])
    for (t0, v0), (t1, v1) in zip(frames, frames[1:]):
        if t0 <= t <= t1:
            u = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
            if not linear:
                u = u * u * (3.0 - 2.0 * u)
            return float(v0) + (float(v1) - float(v0)) * u
    return float(el.get(key, default))


def _ad_alpha(el, t, duration):
    start = float(el.get("start", 0.0))
    end = float(el.get("end", duration))
    if t < start or t > end:
        return 0.0
    alpha = 1.0
    ease = lambda u: (lambda x: x * x * (3.0 - 2.0 * x))(max(0.0, min(1.0, u)))
    fade_in = float(el.get("in", 0.0))
    fade_out = float(el.get("out", 0.0))
    if fade_in > 0:
        alpha = min(alpha, ease((t - start) / fade_in))
    if fade_out > 0:
        alpha = min(alpha, ease((end - t) / fade_out))
    return max(0.0, min(1.0, alpha * _ad_prop(el, "opacity", t, 1.0)))


def _ad_element(el, index, t, duration, file):
    kind = el.get("kind", "text")
    start = float(el.get("start", 0.0))
    end = float(el.get("end", duration))
    alpha = _ad_alpha(el, t, duration)
    active = alpha > 0.002
    state = "active" if active else ("pending" if t < start else "idle")
    symbol = {"photo": "_draw_photo", "rig": "_draw_rig", "text": "_draw_text"}.get(kind, "render")
    origin = anchor(file, symbol=symbol)
    keys = sorted((el.get("keyframes") or {}).keys())
    params = []
    if kind == "photo":
        title = Path(str(el.get("path", "photo"))).name
        shape = el.get("shape", "rect")
        zoom = _ad_prop(el, "zoom", t, 1.0)
        summary = (f"focal crop → zoom {zoom:.2f}× → grade (exp {el.get('exposure', 1.0)}, "
                   f"con {el.get('contrast', 1.0)}, sat {el.get('saturation', 1.0)}) → "
                   f"grain {el.get('grain', 0)} · vignette {el.get('vignette', 0)} → {shape} mask")
        params = [{"k": "path", "v": title}, {"k": "width", "v": str(el.get("width", ""))},
                  {"k": "height", "v": str(el.get("height", ""))},
                  {"k": "shape", "v": str(shape)}, {"k": "alpha", "v": f"{alpha:.2f}"}]
    elif kind == "rig":
        title = f"{el.get('asset', 'rig')} · {el.get('pose', 'pose')}"
        summary = (f"library rig → pose {el.get('pose', '')} / {el.get('expression', '')} → "
                   f"x {_ad_prop(el, 'x', t, 0):.0f} · y {_ad_prop(el, 'y', t, 0):.0f} · "
                   f"scale {_ad_prop(el, 'scale', t, 1.0):.2f} · rot {_ad_prop(el, 'rotation', t, 0):.1f}°")
        params = [{"k": "asset", "v": str(el.get("asset", ""))}, {"k": "pose", "v": str(el.get("pose", ""))},
                  {"k": "alpha", "v": f"{alpha:.2f}"}]
    else:
        raw = str(el.get("text", ""))
        title = _trim(raw, 30) or "text"
        summary = (f"wrap ≤{el.get('max_width', 'auto')}px → {el.get('size', 48)}px "
                   f"{el.get('family', 'sans')} {el.get('weight', 'regular')} · "
                   f"{el.get('align', 'left')}/{el.get('valign', 'top')} · tracking {el.get('tracking', 0)}"
                   f" · leading {el.get('leading', 1.1)}")
        params = [{"k": "text", "v": title}, {"k": "size", "v": str(el.get("size", ""))},
                  {"k": "color", "v": str(el.get("colour", el.get("color", "")))},
                  {"k": "alpha", "v": f"{alpha:.2f}"}]
    if keys:
        summary += f" · keyframes: {', '.join(keys)}"
        params.append({"k": "keyframes", "v": ", ".join(keys)})
    return {
        "index": index, "kind": kind, "title": title, "summary": summary,
        "active": active, "state": state, "start": start, "end": end,
        "alpha": round(alpha, 3),
        "origin": {"label": origin["label"], "file": origin["file"],
                   "line": origin["line"], "symbol": symbol, "found": origin["found"]},
        "params": params[:6],
        "progress": round(_clamp01((t - start) / max(end - start, 1e-6)), 3),
    }


def _ad_recipe(project, scene, idx, t, duration, width, height):
    file = "src/scenes/ad_scene.py"
    elements = list(scene.get("elements") or [])
    el_recipes = [_ad_element(el, i, t, duration, file) for i, el in enumerate(elements)]
    live = [e for e in el_recipes if e["active"]]
    steps = [
        _step(
            "bg", "Background gradient",
            f"vertical gradient {scene.get('background', '#1B1D1E')} → "
            f"{scene.get('background_bottom', scene.get('background', '#1B1D1E'))}",
            anchor(file, symbol="_background"), "done",
        ),
    ]
    for info in el_recipes:
        steps.append(_step(
            f"el-{info['index']}",
            f"Element {info['index'] + 1} · {info['kind']} · {info['title']}",
            info["summary"], anchor(file, symbol=info["origin"]["symbol"]),
            info["state"], element=info["index"],
        ))
    steps.append(_step(
        "frame", "Composite in list order → RGB frame",
        f"{len(live)}/{len(el_recipes)} elements visible at t={t:.2f}s · later elements draw on top",
        anchor(file, symbol="render"), "done",
    ))
    summary = (f"Background gradient → {len(el_recipes)} element(s) "
               f"(photo crop/grade · rig transform · text wrap), {len(live)} live")
    if not el_recipes:
        summary = "Background gradient → no elements in this scene"
    constants = [
        constant(file, "DESIGN_W", "design canvas width"),
        constant(file, "DESIGN_H", "design canvas height"),
        constant(file, "_DEFAULT_GRADE", "default photo grade"),
    ]
    entry = anchor(file, symbol="render", label="ad_scene.render()")
    sources = _sources([
        (file, "ad_scene compositor", "render"),
        ("src/library.py", "character asset lookup", None),
        ("src/rig2d.py", "character rig renderer", None),
    ])
    return _shape_payload(
        "ad_scene", "Ad Scene / Image Studio (ad_scene)", summary, entry, steps,
        el_recipes, [c for c in constants if c.get("found")], sources, scene, idx, t, duration,
    )


# --------------------------------------------------------------------- artifacts
ARTIFACT_DEFS: dict[str, dict[str, Any]] = {
    "cover": {
        "title": "Shorts cover · 2160×3840",
        "file": "scripts/make_brand_art.py",
        "entry": ("make_cover", "make_cover()"),
        "summary": "Procedural 9:16 Shorts cover — gradient sky, tilted phone, chip + fractal lightning, Devanagari typography, bloom/grain.",
        "steps": [
            ("bg", "Background gradient + glows + noise + vignette",
             "3-stop navy gradient, cool/warm radial glows, soft cloud noise, vignette",
             {"symbol": "make_cover"}, {"snippet": "# ---------- background"}),
            ("traces", "Faint PCB traces + dust",
             "22 procedural trace polylines + 170 blended dust motes behind the phone",
             {"snippet": "# faint PCB-style traces / dust behind the phone"}, None),
            ("metal", "Metal phone frame + side buttons",
             "metal_frame() brushed vertical gradient, warm right-edge bounce, bezel + side keys",
             {"symbol": "metal_frame"}, None),
            ("screen", "Screen: navy gradient + halo + reflections + traces",
             "screen halo gradients, diagonal reflections, 36 radiating circuit traces",
             {"snippet": "# screen background: navy gradient + halo glows"}, None),
            ("chip", "Chip: pins → body → die → pad matrix → core",
             "11 pins per side, rounded body, 9×9 pad ring, centre core",
             {"snippet": "# chip pins"}, None),
            ("bolt", "Fractal lightning + branches + crackle + sparks",
             "_draw_bolt(): midpoint-displaced fractal bolt (depth 5, 6 branches), embers, glow stack",
             {"symbol": "_draw_bolt"}, None),
            ("assemble", "Assemble phone: glow stack → rotate -13°",
             "wide/soft/mid bolt glows, spark layer, then clockwise rotation and ambient halo",
             {"snippet": "# assemble phone layer"}, None),
            ("badge", "Badge pill (EP n) + glow + rim",
             "rounded pill, gaussian glow, inner rim highlight, tracked label",
             {"snippet": "# Badge pill (kept inside"}, None),
            ("headline", "Headline line 1: hindi_mask → colorize → shadow",
             "hindi_mask() renders Devanagari via browser/Edge, then auto-fits to 1880×533",
             {"symbol": "hindi_mask"}, {"snippet": "# ---------- headline lines"}),
            ("highlight", "Highlight line 2 + warm glow + underline",
             "second hindi_mask, warm glow layers, soft shadow, rounded underline + glow",
             {"snippet": "# warm glow behind line 2"}, None),
            ("finish", "Finishing: bloom → bokeh → vignette → grain → contrast",
             "3-radius bloom on highlights, 26 foreground bokeh discs, vignette, gaussian grain, contrast 1.045",
             {"snippet": "# ---------- finishing: bloom"}, None),
            ("save", "Save PNG + JPG",
             "out.save(...) PNG optimize + JPEG quality 93 (4:4:4) into assets/youtube/",
             {"snippet": 'out.save(dst, "PNG"'} , None),
        ],
        "constants": [
            ("DEFAULT_ACCENT", "default accent colour"), ("DEFAULT_HIGHLIGHT", "default highlight colour"),
            ("COVER_DEFAULTS", "editable cover defaults"),
        ],
        "sources": [("scripts/make_brand_art.py", "parametric brand & cover art generator", "make_cover")],
    },
    "banner": {
        "title": "Wordmark banner · 2560×1440",
        "file": "scripts/make_brand_art.py",
        "entry": ("make_banner", "make_banner()"),
        "summary": "Cream-paper banner: flowing gold ribbons, sparkles + icons, gold mark, auto-fitted wordmark and tagline.",
        "steps": [
            ("paper", "Cream paper base", "_cream_paper() procedural fibre paper, seeded 31",
             {"symbol": "_cream_paper"}, {"snippet": "base = Image.fromarray(_cream_paper"}),
            ("ribbons", "Flowing ribbons + bands + dotted trails",
             "4 bezier ribbons with variable-width bands, fading strokes, dotted trails",
             {"snippet": "# flowing ribbons sweeping across the banner"}, None),
            ("sparkles", "Sparkles + line icons", "34 sparkle stars and 5 line icons placed on the ribbons",
             {"snippet": "# tiny sparkles"}, {"snippet": "# line icons placed on the ribbons"}),
            ("mark", "Gold mark: mask → foil shade → shadow",
             "_mark_mask() → _shade_mark('gold') → 540 px wide mark with soft shadow",
             {"snippet": "# mark"}, None),
            ("wordmark", "Wordmark auto-fit + tracked draw",
             "_fit_word_size() shrinks the brand name to fit W-240; tracked bold letters in espresso",
             {"snippet": "# wordmark (tracked, auto-fitted"}, None),
            ("tagline", "Tagline (optional)", "light sans tagline, auto-shrunk to fit the banner width",
             {"snippet": "# tagline"}, None),
            ("save", "Save PNG", "RGB PNG optimize into assets/brand/<stem>.png",
             {"snippet": 'out.save(dst, "PNG"'}, None),
        ],
        "constants": [("BANNER_DEFAULTS", "editable banner defaults")],
        "sources": [("scripts/make_brand_art.py", "parametric brand & cover art generator", "make_banner")],
    },
    "brand": {
        "title": "Brand kit · marks + avatar + banner",
        "file": "scripts/make_brand_art.py",
        "entry": ("make_mark_assets", "make_mark_assets() + make_banner()"),
        "summary": "Full logo kit: infinity + leaf mark in gold/black/cream, cream card, avatar, then the wordmark banner.",
        "steps": [
            ("mask", "Mark mask: infinity ribbon + leaf sprig",
             "_mark_mask(): 520-point ribbon loop, 4 leaves, cut-out midribs, supersampled 3×",
             {"symbol": "_mark_mask"}, None),
            ("shade", "Foil shading (gold / black / cream)",
             "_shade_mark(): gold gradient + grain + edge sheen, or flat espresso/cream",
             {"symbol": "_shade_mark"}, None),
            ("marks", "Marks, card + avatar",
             "make_mark_assets(): logo_gold/black/cream, mark_gold_cream, avatar_gold_cream (1024)",
             {"symbol": "make_mark_assets"}, None),
            ("banner", "Wordmark banner",
             "make_banner(): cream paper → ribbons/icons → mark → auto-fit wordmark → tagline",
             {"symbol": "make_banner"}, None),
            ("save", "Save onto assets/brand/",
             "1600 px transparent marks, cream card, 1024 px avatar + banner PNG",
             {"snippet": "def make_mark_assets(): "}, None),
        ],
        "constants": [("CREAM", "cream paper"), ("GOLD_STOPS", "foil gradient stops")],
        "sources": [("scripts/make_brand_art.py", "parametric brand & cover art generator", "make_mark_assets")],
    },
    "render": {
        "title": "Rendered video · engine pipeline",
        "file": "src/compiler.py",
        "entry": ("render_cached", "ProjectCompiler.render_cached()"),
        "summary": "Validate → plan timeline → per-scene cache lookup → renderer + ffmpeg encode → audio mix + mux → verify + publish.",
        "steps": [
            ("validate", "Validate project + audio block",
             "validate_project(): schema, assets, scene durations; validate_audio() checks tracks/ducking",
             {"file": "src/validator.py", "symbol": "validate_project"}, None),
            ("timeline", "Plan timeline segments",
             "plan_timeline(): frames per scene, transition overlaps, total duration",
             {"file": "src/timeline.py", "symbol": "plan_timeline"}, None),
            ("cache", "Scene cache lookup", "SceneCache.lookup() by fingerprint → CACHE HIT / CACHE MISS",
             {"symbol": "render_cached"}, None),
            ("render", "Render scene frames", "render_segment() calls SCENES[template](scene, t, ctx) per frame",
             {"file": "src/timeline.py", "symbol": "render_segment"}, None),
            ("encode", "Encode clip frames", "VideoEncoder: rawvideo RGB → ffmpeg libx264 yuv420p faststart",
             {"file": "src/encoder.py", "symbol": "VideoEncoder"}, None),
            ("mux", "Mix audio + mux", "render_audio() → ducked WAV; mux_audio() joins it to the video",
             {"file": "src/muxer.py", "symbol": "mux_audio"}, None),
            ("verify", "Verify + publish + report", "_publish(): ffprobe checks, atomic replace, .report.json",
             {"symbol": "_publish"}, None),
        ],
        "constants": [("PROFILES", "draft/final render profiles", "src/cinematic.py")],
        "sources": [
            ("src/compiler.py", "timeline → clips → mux compiler", "render_cached"),
            ("src/timeline.py", "segment planning + frame iteration", "plan_timeline"),
            ("src/encoder.py", "ffmpeg rawvideo encoder", "VideoEncoder"),
            ("src/muxer.py", "audio muxer", "mux_audio"),
        ],
    },
}

PLATE_FUNCS = {"hero_portrait", "hair_ritual", "skin_ritual", "interior", "product_still"}


def _artifact_steps(kind: str) -> list[dict[str, Any]]:
    definition = ARTIFACT_DEFS[kind]
    steps = []
    for sid, label, detail, primary, fallback in definition["steps"]:
        a = anchor(primary.get("file", definition["file"]),
                   symbol=primary.get("symbol"), snippet=primary.get("snippet"))
        if fallback and not a["found"]:
            a = anchor(fallback.get("file", definition["file"]),
                       symbol=fallback.get("symbol"), snippet=fallback.get("snippet"),
                       label=a["label"])
        steps.append(_step(sid, label, detail, a, "done"))
    return _number(steps)


def _artifact(kind: str, title: str, entry, summary: str, steps, constants, sources):
    return {
        "ok": True, "kind": kind, "template": "artifact", "template_label": title,
        "title": title, "summary": summary, "entry": entry, "steps": _number(steps),
        "elements": [], "constants": [c for c in constants if c.get("found")], "sources": sources,
        "live_elements": [], "stamp": int(time.time() * 1000),
    }


def _plate_recipe(name: str | None):
    file = "scripts/make_salon_art.py"
    stem = Path(str(name or "")).stem
    func = stem[6:] if stem.startswith("salon_") else stem
    entry = anchor(file, symbol=func if func in PLATE_FUNCS else "finish",
                   label=f"{func}()" if func in PLATE_FUNCS else "make_salon_art.py")
    steps = [
        _step("helpers", "Procedural paint kit",
              "fbm noise, splines, masks, SDF lighting, metal/revolve shading, cloth/hair strands",
              anchor(file, symbol="spline"), "done"),
    ]
    if func in PLATE_FUNCS:
        steps.append(_step("subject", f"Plate composition · {func}()",
                           f"editable procedural plate for assets/ad_scene/{stem or 'salon_*.png'}",
                           anchor(file, symbol=func), "done"))
    else:
        steps.append(_step("subject", "Plate composition",
                           "Salon editorial plates: hero portrait, hair ritual, skin ritual, interior, product still",
                           anchor(file, snippet="def hero_portrait():"), "done"))
    steps += [
        _step("finish", "Finishing grade",
              "finish(): bloom, vignette, film grain + exposure", anchor(file, symbol="finish"), "done"),
        _step("save", "Save PNG", "PNG optimize into assets/ad_scene/",
              anchor(file, snippet="fn().save(OUT /"), "done"),
    ]
    constants = [constant(file, "SS", "edge supersampling"), constant(file, "KEY", "key light direction")]
    sources = _sources([(file, "Abundance Makeover procedural plate painter", "finish")])
    return _artifact(
        "plate", "Salon editorial plate · procedural paint",
        anchor(file, symbol=func if func in PLATE_FUNCS else "finish"),
        "Layered procedural illustration (no photo/AI image): paint kit → subject build → grade → PNG.",
        steps, constants, sources,
    )


EPISODE_SCRIPTS = [
    ("scripts/make_ep01_assets.py", "Episode 1 hero assets (phone, chip, resistor icons)", "make_phone"),
    ("scripts/make_ep01_visuals.py", "Episode 1 procedural visuals", "make_circuit"),
    ("scripts/make_ep02_visuals.py", "Episode 2 cast + science visuals", "make_portrait"),
]


def _first_anchor(rel: str, candidates, label: str | None = None):
    """Try several anchor specs (symbol/snippet) in order, then fall back to line 1."""
    for cand in candidates:
        a = anchor(rel, symbol=cand.get("symbol"), snippet=cand.get("snippet"),
                   label=cand.get("label") or label)
        if a["found"]:
            return a
    return anchor(rel, symbol=candidates[0].get("symbol") if candidates else None,
                  snippet=candidates[0].get("snippet") if candidates else None, label=label)


def _episode_recipe(name: str | None):
    stem = Path(str(name or "")).stem.lower()
    tokens = [t for t in re.split(r"[_\-]+", stem) if t and not re.fullmatch(r"ep\d+", t)]
    hit_file = hit_func = None
    # 1) explicit function name match: ep01_phone -> make_phone, ep01_nucleus -> make_nucleus
    for rel, _role, _default in EPISODE_SCRIPTS:
        src = _read_source(rel)
        if not src:
            continue
        for cand in ["make_" + "_".join(tokens)] if tokens else []:
            if cand in src["functions"]:
                hit_file, hit_func = rel, cand
                break
        if hit_file:
            break
        for tok in tokens:
            for fn in src["functions"]:
                if fn.startswith("make_") and tok in fn:
                    hit_file, hit_func = rel, fn
                    break
            if hit_file:
                break
        if hit_file:
            break
    # 2) fall back to the default function of the episode's script (ep02_* -> make_portrait)
    if not hit_file:
        prefix = stem.split("_", 1)[0] if stem else ""
        default_rel = {"ep01": "scripts/make_ep01_assets.py",
                       "ep02": "scripts/make_ep02_visuals.py"}.get(prefix)
        if default_rel == "scripts/make_ep01_assets.py":
            hit_file, hit_func = "scripts/make_ep01_visuals.py", "make_circuit"
        elif default_rel:
            src = _read_source(default_rel)
            if src:
                funcs = [n for n in src["functions"] if n.startswith("make_")]
                hit_file = default_rel
                hit_func = "make_portrait" if "make_portrait" in funcs else (funcs[0] if funcs else None)
    if hit_file and hit_func and hit_func in (_read_source(hit_file) or {}).get("functions", {}):
        canvas_a = _first_anchor(hit_file, [
            {"symbol": "new_canvas"}, {"symbol": "gradient"}, {"symbol": "sc"},
            {"symbol": hit_func},
        ])
        subject_a = anchor(hit_file, symbol=hit_func)
        save_a = _first_anchor(hit_file, [
            {"symbol": "save", "label": "save()"},
            {"snippet": ".save(", "label": "save(...)"},
            {"symbol": hit_func, "label": f"{hit_func}()"},
        ])
        steps = [
            _step("canvas", "Canvas + palette helpers",
                  "new_canvas(), sc() scaling, gradient fills, rounded gradient layers",
                  canvas_a, "done"),
            _step("subject", f"Subject artwork · {hit_func}()",
                  f"procedural Pillow/NumPy artwork for {stem}",
                  subject_a, "done"),
            _step("save", "Save PNG", "save() → assets/images/", save_a, "done"),
        ]
        entry = subject_a
        title = f"Episode art · {stem or 'procedural visual'}"
        summary = f"{hit_func}() draws this PNG procedurally; scenes composite it via text_flow _draw_image_element()."
        constants = []
        for key in ("PROTON", "NEUTRON", "BLUE", "GOLD", "INK", "CREAM", "COPPER", "TEAL"):
            c = constant(hit_file, key, "episode art palette")
            if c.get("found"):
                constants.append(c)
        sources = _sources([
            (hit_file, "episode artwork generator", hit_func),
            ("src/scenes/text_flow.py", "composites PNG in scenes", "_draw_image_element"),
        ])
        return _artifact("episode", title, entry, summary, steps, constants, sources)
    # 3) unknown image name: describe the whole procedural episode art family
    steps = []
    for rel, role, default in EPISODE_SCRIPTS:
        src = _read_source(rel)
        funcs = [n for n in (src or {}).get("functions", {}) if n.startswith("make_")]
        func = default if default in funcs else (funcs[0] if funcs else None)
        a = anchor(rel, symbol=func, label=f"{func}()" if func else rel)
        steps.append(_step(Path(rel).stem, role, f"procedural PNG source · {rel}", a, "done"))
    use_a = anchor("src/scenes/text_flow.py", symbol="_draw_image_element")
    steps.append(_step("use", "Used inside scenes",
                       "text_flow.render() → _draw_image_element(): load PNG → bob → glow → composite",
                       use_a, "done"))
    constants = [c for c in [constant("src/scenes/text_flow.py", "DESIGN_W", "design width")] if c.get("found")]
    sources = _sources([
        ("scripts/make_ep01_assets.py", "Episode 1 hero assets (phone, chip, icons)", "make_phone"),
        ("scripts/make_ep01_visuals.py", "Episode 1 procedural visuals", "make_circuit"),
        ("scripts/make_ep02_visuals.py", "Episode 2 cast + science visuals", "make_portrait"),
        ("src/scenes/text_flow.py", "composites PNG in scenes", "_draw_image_element"),
    ])
    return _artifact("episode", "Episode art · procedural PNG kit", use_a,
                     "Procedurally drawn PNG artwork (no AI images), composited as image elements in scenes.",
                     steps, constants, sources)


def build_output_recipe(kind: str, name: str | None = None) -> dict[str, Any]:
    kind = str(kind or "").strip().lower()
    if kind in ("mark", "brandkit"):
        kind = "brand"
    if kind in ARTIFACT_DEFS:
        definition = ARTIFACT_DEFS[kind]
        entry = anchor(definition["file"], symbol=definition["entry"][0],
                       label=definition["entry"][1])
        constants = [constant(
            (item[2] if len(item) > 2 else definition["file"]), item[0], item[1])
            for item in definition["constants"]]
        constants = [c for c in constants if c.get("found")]
        sources = _sources(definition["sources"])
        data = _artifact(kind, definition["title"], entry, definition["summary"],
                         _artifact_steps(kind), constants, sources)
        data["pipeline_text"] = " → ".join(step["label"] for step in data["steps"])
        return data
    if kind == "plate":
        data = _plate_recipe(name)
    elif kind in ("episode", "episodes"):
        data = _episode_recipe(name)
    else:
        raise ValueError("unknown recipe kind: " + kind)
    data["pipeline_text"] = " → ".join(step["label"] for step in data["steps"])
    return data


def output_recipe_kinds():
    return list(ARTIFACT_DEFS) + ["plate", "episode"]


# --------------------------------------------------------------------- public API
TEMPLATE_BUILDERS = {
    "text_flow": _text_flow_recipe,
    "atom_visual": _atom_recipe,
    "ad_scene": _ad_recipe,
    "cinematic_s01": _cinematic_s01_recipe,
}


def build_scene_recipe(project: Mapping[str, Any], scene_index: int, t: float = 0.0,
                       width: int = 540, height: int = 960) -> dict[str, Any]:
    scenes = project.get("scenes") if isinstance(project, Mapping) else None
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("project has no scenes")
    index = int(scene_index)
    if index < 0 or index >= len(scenes):
        raise ValueError(f"scene index out of range: {index}")
    scene = scenes[index]
    template = scene.get("template")
    builder = TEMPLATE_BUILDERS.get(template)
    if builder is None:
        raise ValueError(f"no recipe for scene template: {template}")
    duration = float(scene.get("duration", 1.0) or 1.0)
    if duration <= 0:
        raise ValueError("scene duration must be positive")
    t = max(0.0, min(duration, float(t)))
    data = builder(project, scene, index, t, duration, width, height)
    data["pipeline_text"] = " → ".join(
        step["label"] for step in data["steps"] if step.get("state") != "skip"
    )
    return data


def clear_source_cache():
    _SOURCE_CACHE.clear()


if __name__ == "__main__":
    import json
    import sys
    proj = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    si = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    tt = float(sys.argv[3]) if len(sys.argv) > 3 else 0.0
    out = build_scene_recipe(proj, si, tt)
    print(json.dumps(out, ensure_ascii=False, indent=2))
