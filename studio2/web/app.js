const $ = (id) => document.getElementById(id);

const SHAPES = {
  line: {
    label: "Line", icon: "\u2500",
    fields: [["length", "Length", 0.05, 100, 0.1], ["width", "Width", 0.01, 20, 0.01]],
    defaults: { length: 3.0, width: 0.15 },
  },
  circle: {
    label: "Circle", icon: "\u25CB",
    fields: [["radius", "Radius", 0.05, 100, 0.1], ["width", "Width", 0.01, 20, 0.01]],
    defaults: { radius: 1.2, width: 0.15 },
  },
  sphere: {
    label: "Sphere", icon: "\u25CF",
    fields: [["radius", "Radius", 0.05, 100, 0.1]],
    defaults: { radius: 1.0 },
  },
  cube: {
    label: "Cube", icon: "\u25A0",
    fields: [["size", "Size", 0.05, 100, 0.1]],
    defaults: { size: 1.5 },
  },
};
const TRANSFORM_ROWS = [
  ["location", "Location", 0.1],
  ["rotation_deg", "Rotation (deg)", 5],
  ["scale", "Scale", 0.1],
];
const AXES = ["X", "Y", "Z"];
const TRANSFORM_KEYS = ["location", "rotation_deg", "scale"];
const THEME_KEY = "ams.studio2.theme";
const PRESETS = ["#4f8cff", "#8b5cf6", "#10b981", "#f59e0b", "#ef4444", "#ec4899", "#14b8a6"];

let project = emptyProject();
let selectedId = null;
let dirty = false;
let rendering = false;
let counter = 0;

function emptyProject() {
  return {
    version: 2, name: "My First 3D Scene", fps: 24, frame: 0,
    render: { width: 640, height: 360 }, objects: [],
  };
}

function setStatus(text) { $("status").textContent = text; }
function round3(v) { return Math.round(Number(v) * 1000) / 1000; }
function clone(v) { return JSON.parse(JSON.stringify(v)); }
function selected() { return project.objects.find((o) => o.id === selectedId) || null; }

function touch() {
  dirty = true;
  $("dirtyDot").hidden = false;
}

async function api(path, options) {
  const res = await fetch(path, options);
  let out = null;
  try { out = await res.json(); } catch (_) { out = null; }
  if (!res.ok) throw new Error((out && out.error) || ("HTTP " + res.status));
  return out;
}

function postJson(path, body) {
  return api(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

/* ---------------- Timeline math (same logic as studio2/scene.py) --------- */

function pickTransform(k) {
  return { location: [...k.location], rotation_deg: [...k.rotation_deg], scale: [...k.scale] };
}

function evaluatedTransform(obj, frame) {
  const keys = obj.keys || [];
  if (!keys.length) return pickTransform(obj);
  let before = null;
  let after = null;
  for (const k of keys) {
    if (k.frame <= frame) before = k;
    if (k.frame >= frame && after === null) after = k;
  }
  if (before === null) before = after;
  if (after === null) after = before;
  if (before.frame === after.frame) return pickTransform(after);
  const t = (frame - before.frame) / (after.frame - before.frame);
  const out = {};
  for (const key of TRANSFORM_KEYS) {
    out[key] = [0, 1, 2].map((i) => before[key][i] + (after[key][i] - before[key][i]) * t);
  }
  return out;
}

function setTransformValue(obj, key, idx, value) {
  const cur = evaluatedTransform(obj, project.frame);
  if (!obj.keys || obj.keys.length === 0) {
    obj[key][idx] = value;
  } else {
    let k = obj.keys.find((item) => item.frame === project.frame);
    if (!k) {
      k = { frame: project.frame, ...cur };
      obj.keys.push(k);
    }
    k[key][idx] = value;
    obj.keys.sort((a, b) => a.frame - b.frame);
    updateTimeline();
  }
  touch();
}

function addKeyframe() {
  const obj = selected();
  if (!obj) return;
  const cur = evaluatedTransform(obj, project.frame);
  const existing = obj.keys.find((k) => k.frame === project.frame);
  if (existing) Object.assign(existing, cur);
  else obj.keys.push({ frame: project.frame, ...cur });
  obj.keys.sort((a, b) => a.frame - b.frame);
  touch();
  updateTimeline();
  renderInspector();
  setStatus("Keyframe saved at frame " + project.frame + ".");
}

function clearKeys() {
  const obj = selected();
  if (!obj) return;
  const cur = evaluatedTransform(obj, project.frame);
  obj.location = [...cur.location];
  obj.rotation_deg = [...cur.rotation_deg];
  obj.scale = [...cur.scale];
  obj.keys = [];
  touch();
  updateTimeline();
  renderInspector();
  setStatus("Keyframes cleared; current transform kept as static.");
}

/* ---------------- Objects ---------------- */

function nextX(n) {
  if (n === 0) return 0;
  const step = 3.2;
  const k = Math.ceil(n / 2);
  return (n % 2 === 1 ? 1 : -1) * k * step;
}

function updateCounter() {
  let max = 0;
  for (const o of project.objects) {
    const m = /(\d+)$/.exec(o.id || "");
    if (m) max = Math.max(max, parseInt(m[1], 10));
  }
  counter = Math.max(counter, max);
}

function addObject(type) {
  if (!SHAPES[type]) return;
  counter += 1;
  const id = type + counter;
  const n = project.objects.length;
  const obj = {
    id,
    name: SHAPES[type].label + " " + counter,
    type,
    params: { ...SHAPES[type].defaults },
    location: [nextX(n), 0, 0],
    rotation_deg: [0, 0, 0],
    scale: [1, 1, 1],
    keys: [],
  };
  project.objects.push(obj);
  selectedId = id;
  touch();
  renderList();
  renderInspector();
  updateTimeline();
  setStatus("Added " + obj.name + ".");
}

function deleteObject(id) {
  const i = project.objects.findIndex((o) => o.id === id);
  if (i < 0) return;
  const name = project.objects[i].name;
  project.objects.splice(i, 1);
  if (selectedId === id) {
    selectedId = project.objects.length ? project.objects[Math.max(0, i - 1)].id : null;
  }
  touch();
  renderList();
  renderInspector();
  updateTimeline();
  setStatus("Deleted " + name + ".");
}

/* ---------------- Rendering of UI ---------------- */

function renderList() {
  const ul = $("objectList");
  $("objCount").textContent = project.objects.length;
  if (!project.objects.length) {
    ul.innerHTML = '<li class="empty muted">No objects yet.</li>';
    return;
  }
  ul.replaceChildren(...project.objects.map((obj) => {
    const li = document.createElement("li");
    li.className = "obj" + (obj.id === selectedId ? " selected" : "");
    const icon = document.createElement("span");
    icon.className = "obj-icon";
    icon.textContent = SHAPES[obj.type].icon;
    const name = document.createElement("span");
    name.className = "obj-name";
    name.textContent = obj.name;
    const del = document.createElement("button");
    del.className = "mini";
    del.textContent = "\u00D7";
    del.title = "Delete " + obj.name;
    del.onclick = (e) => { e.stopPropagation(); deleteObject(obj.id); };
    li.onclick = () => { selectedId = obj.id; renderList(); renderInspector(); };
    li.append(icon, name, del);
    return li;
  }));
}

function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

function numInput(value, min, max, step, onInput, title) {
  const inp = document.createElement("input");
  inp.type = "number";
  inp.min = min;
  inp.max = max;
  inp.step = step;
  inp.value = round3(value);
  inp.title = title || "";
  inp.oninput = () => {
    const v = Number(inp.value);
    if (inp.value !== "" && Number.isFinite(v)) onInput(v);
  };
  return inp;
}

function inspSection(title) {
  const sec = el("div", "insp-section");
  sec.append(el("h3", "insp-title", title));
  return sec;
}

function renderInspector() {
  const box = $("inspector");
  const obj = selected();
  box.replaceChildren();
  if (!obj) {
    $("selName").textContent = "No selection";
    box.append(el("p", "muted pad", "Select an object, or add a shape from Create."));
    return;
  }
  $("selName").textContent = obj.name;

  // Geometry
  const geo = inspSection("Geometry");
  for (const [key, label, min, max, step] of SHAPES[obj.type].fields) {
    const row = el("div", "row");
    row.append(el("label", "", label));
    row.append(numInput(obj.params[key], min, max, step, (v) => {
      obj.params[key] = v;
      touch();
    }, label + " (size)"));
    geo.append(row);
  }
  box.append(geo);

  // Transform (evaluated at current frame when keyframes exist)
  const cur = evaluatedTransform(obj, project.frame);
  const tf = inspSection("Transform");
  for (const [key, label, step] of TRANSFORM_ROWS) {
    const row = el("div", "row");
    row.append(el("label", "", label));
    const vec = el("div", "vec");
    AXES.forEach((axis, i) => {
      const cell = el("div", "cell");
      cell.append(el("span", "", axis));
      const low = key === "scale" ? 0.01 : (key === "rotation_deg" ? -3600 : -1000);
      const high = key === "scale" ? 1000 : (key === "rotation_deg" ? 3600 : 1000);
      cell.append(numInput(cur[key][i], low, high, step, (v) => setTransformValue(obj, key, i, v), label + " " + axis));
      vec.append(cell);
    });
    row.append(vec);
    tf.append(row);
  }
  box.append(tf);

  // Timeline / keyframes
  const tl = inspSection("Timeline");
  const keyInfo = el("div", "keys-info", obj.keys.length
    ? "Keys: " + obj.keys.length + " (frame " + obj.keys.map((k) => k.frame).join(", ") + ")"
    : "Keys: 0 (static transform)");
  tl.append(keyInfo);
  const actions = el("div", "insp-actions");
  const addKey = el("button", "btn", "Add key @ " + project.frame);
  addKey.title = "Save the current transform as a keyframe at this frame";
  addKey.onclick = addKeyframe;
  const clearBtn = el("button", "btn", "Clear keys");
  clearBtn.title = "Remove all keyframes and keep current transform as static";
  clearBtn.disabled = !obj.keys.length;
  clearBtn.onclick = clearKeys;
  actions.append(addKey, clearBtn);
  tl.append(actions);
  box.append(tl);

  // Render size
  const rd = inspSection("Render");
  const rowW = el("div", "row");
  rowW.append(el("label", "", "Width"));
  rowW.append(numInput(project.render.width, 160, 1920, 16, (v) => {
    project.render.width = Math.round(v);
    touch();
    updateTimeline();
  }, "Render width in pixels"));
  const rowH = el("div", "row");
  rowH.append(el("label", "", "Height"));
  rowH.append(numInput(project.render.height, 160, 1920, 16, (v) => {
    project.render.height = Math.round(v);
    touch();
    updateTimeline();
  }, "Render height in pixels"));
  const rowF = el("div", "row");
  rowF.append(el("label", "", "FPS"));
  rowF.append(numInput(project.fps, 1, 240, 1, (v) => {
    project.fps = Math.round(v);
    touch();
    updateTimeline();
  }, "Frames per second"));
  rd.append(rowW, rowH, rowF);
  box.append(rd);
}

function updateTimeline() {
  let maxKey = 0;
  for (const o of project.objects) {
    for (const k of (o.keys || [])) maxKey = Math.max(maxKey, k.frame);
  }
  const end = Math.max(24, maxKey, project.frame);
  const range = $("frameRange");
  range.max = end;
  range.value = Math.min(project.frame, end);
  $("frameNum").value = project.frame;
  $("fpsLabel").textContent = project.fps + " fps";
  $("resLabel").textContent = project.render.width + " \u00D7 " + project.render.height;
}

function setFrame(value) {
  if (value === "" || value === null || value === undefined) return;
  const v = Math.round(Number(value));
  if (!Number.isFinite(v)) return;
  project.frame = Math.max(0, Math.min(100000, v));
  updateTimeline();
  renderInspector();
}

/* ---------------- Render / Save / Load ---------------- */

async function renderPreview() {
  if (rendering) return;
  if (!project.objects.length) {
    setStatus("Add at least one shape first.");
    return;
  }
  rendering = true;
  const btn = $("renderBtn");
  btn.disabled = true;
  setStatus("Rendering frame " + project.frame + " ...");
  try {
    const out = await postJson("/api/render", project);
    $("preview").src = "/preview.png?t=" + Date.now();
    $("preview").hidden = false;
    $("placeholder").hidden = true;
    setStatus("Done in " + out.seconds + " s \u00B7 frame " + out.frame);
  } catch (err) {
    setStatus("Error: " + err.message);
  } finally {
    rendering = false;
    btn.disabled = false;
  }
}

async function saveProject() {
  try {
    await postJson("/api/project", project);
    dirty = false;
    $("dirtyDot").hidden = true;
    setStatus("Saved project.");
  } catch (err) {
    setStatus("Save error: " + err.message);
  }
}

async function loadProject() {
  try {
    const data = await api("/api/project");
    project = data;
    if (!project.render) project.render = { width: 640, height: 360 };
    if (!project.fps) project.fps = 24;
    if (!project.frame) project.frame = 0;
    if (!Array.isArray(project.objects)) project.objects = [];
    for (const o of project.objects) if (!Array.isArray(o.keys)) o.keys = [];
    $("projectName").value = project.name || "My First 3D Scene";
    updateCounter();
    selectedId = project.objects.length ? project.objects[0].id : null;
    dirty = false;
    $("dirtyDot").hidden = true;
    renderList();
    renderInspector();
    updateTimeline();
    setStatus("Loaded project.");
  } catch (err) {
    project = emptyProject();
    renderList();
    renderInspector();
    updateTimeline();
    setStatus("New project (" + err.message + ").");
  }
}

/* ---------------- Theme ---------------- */

let theme = loadTheme();

function loadTheme() {
  try {
    const saved = JSON.parse(localStorage.getItem(THEME_KEY) || "null");
    if (saved && typeof saved.accent === "string" && ["dark", "light", "auto"].includes(saved.mode)) {
      return saved;
    }
  } catch (_) { /* ignore */ }
  return { mode: "dark", accent: "#4f8cff" };
}

function hexToRgb(hex) {
  const m = /^#?([0-9a-f]{6})$/i.exec(hex.trim());
  if (!m) return [79, 140, 255];
  const n = parseInt(m[1], 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

function luminance(rgb) {
  const c = rgb.map((v) => {
    const s = v / 255;
    return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
  });
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
}

function contrast(a, b) {
  const hi = Math.max(a, b);
  const lo = Math.min(a, b);
  return (hi + 0.05) / (lo + 0.05);
}

function resolvedMode() {
  if (theme.mode !== "auto") return theme.mode;
  return matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark";
}

function applyTheme() {
  const root = document.documentElement;
  root.dataset.theme = resolvedMode();
  const rgb = hexToRgb(theme.accent);
  const l = luminance(rgb);
  const white = [255, 255, 255];
  const ink = [8, 16, 31];
  const cw = contrast(l, luminance(white));
  const cb = contrast(l, luminance(ink));
  const on = cw >= cb ? white : ink;
  root.style.setProperty("--accent", theme.accent);
  root.style.setProperty("--accent-rgb", rgb.join(", "));
  root.style.setProperty("--on-accent", "rgb(" + on.join(", ") + ")");
  $("accentPick").value = theme.accent;
  $("contrastBadge").textContent = "AA " + Math.max(cw, cb).toFixed(1) + ":1";
  document.querySelectorAll("#modeSeg button").forEach((b) => {
    b.classList.toggle("active", b.dataset.mode === theme.mode);
  });
  document.querySelectorAll(".preset").forEach((b) => {
    b.classList.toggle("active", b.dataset.color.toLowerCase() === theme.accent.toLowerCase());
  });
  try { localStorage.setItem(THEME_KEY, JSON.stringify(theme)); } catch (_) { /* ignore */ }
}

function buildThemeControls() {
  const presets = $("presets");
  for (const color of PRESETS) {
    const b = document.createElement("button");
    b.className = "preset";
    b.dataset.color = color;
    b.style.background = color;
    b.title = "Accent " + color;
    b.onclick = () => { theme.accent = color; applyTheme(); };
    presets.append(b);
  }
  document.querySelectorAll("#modeSeg button").forEach((b) => {
    b.onclick = () => { theme.mode = b.dataset.mode; applyTheme(); };
  });
  $("accentPick").oninput = () => { theme.accent = $("accentPick").value; applyTheme(); };
  $("themeBtn").onclick = (e) => {
    e.stopPropagation();
    const pop = $("themePop");
    pop.hidden = !pop.hidden;
    $("themeBtn").setAttribute("aria-expanded", String(!pop.hidden));
  };
  document.addEventListener("click", (e) => {
    if (!$("themePop").hidden && !e.target.closest(".theme-wrap")) {
      $("themePop").hidden = true;
      $("themeBtn").setAttribute("aria-expanded", "false");
    }
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") $("themePop").hidden = true;
  });
  matchMedia("(prefers-color-scheme: light)").addEventListener("change", () => {
    if (theme.mode === "auto") applyTheme();
  });
}

/* ---------------- Wiring ---------------- */

function init() {
  buildThemeControls();
  applyTheme();

  document.querySelectorAll("[data-add]").forEach((b) => {
    b.onclick = () => addObject(b.dataset.add);
  });
  $("renderBtn").onclick = renderPreview;
  $("saveBtn").onclick = saveProject;
  $("frameNum").oninput = () => setFrame($("frameNum").value);
  $("frameRange").oninput = () => setFrame($("frameRange").value);
  $("projectName").oninput = () => {
    project.name = $("projectName").value.slice(0, 80) || "My First 3D Scene";
    touch();
  };

  addEventListener("keydown", (e) => {
    const tag = (e.target.tagName || "").toLowerCase();
    const typing = tag === "input" || tag === "textarea" || tag === "select";
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
      e.preventDefault();
      saveProject();
      return;
    }
    if (typing || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key.toLowerCase() === "r") {
      renderPreview();
    } else if ((e.key === "Delete" || e.key === "Backspace") && selectedId) {
      e.preventDefault();
      deleteObject(selectedId);
    } else if (e.key === "[") {
      setFrame(project.frame - 1);
    } else if (e.key === "]") {
      setFrame(project.frame + 1);
    }
  });

  loadProject();
}

init();
