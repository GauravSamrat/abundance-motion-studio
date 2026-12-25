# Studio v2 - New UI (synthesized from 3 AI plans)

- Date: 2026-12-26
- Status: BUILT in `studio2/`; Python + HTTP + JS syntax checks passed locally, Blender render check pending in Codespace
- Sources: Gemini, Claude and the senior-review plans (curated good parts)
- Note: standalone motivation notes; not part of academy/content schema yet

## 1. What we built (new UI)

`studio2/` is now a complete small 3D studio, still zero-build and isolated from
the old Studio (`ui/index.html`, `scripts/studio_ui.py` untouched):

- `studio2/web/index.html` - 3-column layout: Create | Viewer | Inspector
- `studio2/web/styles.css` - theme tokens, compact buttons, small controls
- `studio2/web/app.js` - state, inspector, timeline math, theme, API calls
- `studio2/scene.py` - pure validation + keyframe evaluation
- `studio2/server.py` - static server + JSON API + Blender runner
- `studio2/blender_job.py` - Blender JSON scene -> PNG

Run (from repo root):

```bash
python3 studio2/server.py --check   # sample 4-shape render -> studio2/out/preview.png
python3 studio2/server.py           # open http://127.0.0.1:8771
```

## 2. Good ideas adopted from the plans

### Zero-build, no framework

Vanilla HTML + CSS + JS, no bundler, no React/Three.js/Godot yet. Motivation:
fast to learn, no new dependency, browser is already the Studio frontend.

### Pure data model with timeline-shaped schema

`scene.py` validates everything before Blender sees it: shape types, param
defaults, finite numbers, ranges, vector length 3, unique sorted keyframes.
Each object stores `params`, static transform (`location`, `rotation_deg`,
`scale`) and `keys` - so animation needs no schema migration later.

`evaluate_object(obj, frame)` interpolates linearly between keyframes and
clamps to the first/last key outside the range. `evaluated_scene()` returns a
validated copy at one frame; the server sends that to Blender, so the Blender
job stays simple.

### Thin, safe server

- `GET /`, `/styles.css`, `/app.js`, `/preview.png`
- `GET /api/project` loads `studio2/projects/lab3d_default.json` (or empty)
- `POST /api/project` validates and saves atomically (temp file + replace)
- `POST /api/render` validates the current payload, evaluates the frame, runs
  Blender headless, returns seconds + frame
- JSON-only POST, 200 KB body limit, one render at a time (HTTP 409 when busy),
  `Cache-Control: no-store`, 180 s subprocess timeout, error tail returned
- Project JSON is saved only by explicit Save; Render Preview does not
  silently write the project file

### Blender job keeps the good parts

Auto camera framing from scene reach (no fixed camera angles that miss the
object), X red / Y green / Z blue axis guides, per-shape colors, Cycles 16
samples, Standard view transform, degrees converted to radians only inside
Blender. Added a safe Emission input fallback for Blender 3.x/4.x and an
`AMS_STUDIO2_OK` line for easy verification.

### Friendly UI

- Small buttons (28 px) with Hinglish tooltips; Create / Viewer / Inspector.
- Object list with select + delete; new shapes placed in a zigzag around the
  center so they do not hide each other.
- Inspector sections: Geometry (per-shape params), Transform (Location,
  Rotation in degrees, Scale for X/Y/Z), Timeline (Add key at frame, Clear
  keys, key list), Render (width, height, fps).
- Timeline strip in the Viewer: frame number, range slider, fps and render
  size labels. `[` and `]` step frames.
- Keyframe behaviour: no keys -> static transform. With keys -> fields show
  the evaluated transform at the current frame; editing writes/updates the
  key at that frame.
- Render Preview button + `R` shortcut; `Ctrl+S` saves; `Delete` removes the
  selected object; status line shows errors without crashing.
- Theme popover: any accent color (color picker + 7 presets), Dark / Light /
  Auto mode, `--on-accent` text picked by WCAG relative luminance, contrast
  ratio badge (AA >= 4.5:1), persisted in `localStorage`.

## 3. Ideas deliberately postponed (keep it small)

- Splitting the old 2200-line `ui/index.html` into modules (old Studio stays
  untouched for now; `studio2` is the new modular UI).
- Background render jobs / job queue (sync render is fine for 640x360).
- Preview hash cache + cleanup policy (single preview.png + `?t=` cache-buster
  is enough now).
- Imported assets (glTF/OBJ), materials, lighting presets, audio/neural
  voices, compositing (later phases).
- Academy hooks inside the UI (docs/academy already exists).

## 4. Verification done (local Windows, no Blender available)

- `py_compile` on `scene.py`, `server.py`, `blender_job.py`: OK.
- `scene.validate()` on 4 shapes + name/fps/frame/render: OK.
- Keyframes: linear interpolation at frame 5 between frames 0 and 10 gives
  location 5.0, rotation 45 deg, scale 1.5; frame 99 clamps to last key: OK.
- Invalid inputs (bad type, wrong vector, radius 0, duplicate keyframe,
  string in scale, fps 0) raise clear ValueError messages: OK.
- Server render flow with a fake Blender subprocess: evaluated frame 5
  (location 5.0) written to `out/scene.json`, PNG path created: OK.
- HTTP smoke test: `/`, `/styles.css`, `/app.js` -> 200; `GET/POST
  /api/project` save + reload -> 200; bad project -> 400; text/plain -> 415:
  OK.
- `node --check studio2/web/app.js`: OK.

Pending (needs Codespace with Blender):

1. `python3 studio2/server.py --check` -> `OK: rendered in ... s -> ...preview.png`
2. `python3 studio2/server.py` -> open `http://127.0.0.1:8771`, add shapes,
   edit params/transform, Render Preview, Save, reload page, check theme.
