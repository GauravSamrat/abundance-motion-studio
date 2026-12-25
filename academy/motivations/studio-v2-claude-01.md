# Studio v2 - Motivation Notes 02 (Claude minimal prototype)

- Date: 2026-12-26
- Status: INTEGRATED as `studio2/` prototype; Python + HTTP checks passed locally, Blender render check pending in Codespace
- Source: Claude's 4-file proposal (scene.py, blender_job.py, server.py, web/index.html)
- Note: standalone motivation notes; not part of academy/content schema yet

## 1. What was integrated

New isolated folder `studio2/` (existing Studio at `ui/index.html` + `scripts/studio_ui.py` untouched):

- `studio2/scene.py` - pure Python scene data model + `validate()`
- `studio2/server.py` - local HTTP server + Blender render runner
- `studio2/blender_job.py` - runs inside Blender, JSON scene -> PNG
- `studio2/web/index.html` - minimal single-file UI

Run (from repo root):

```bash
python3 studio2/server.py --check   # one sample render -> studio2/out/preview.png
python3 studio2/server.py           # http://127.0.0.1:8771
```

Environment overrides: `AMS_PORT` (default 8771), `AMS_BLENDER` (default `blender` on PATH).

## 2. Good design choices worth keeping

### Pure data model (`scene.py`)

- No Blender import, so validation is fast and easy to test.
- Per-shape parameter defaults: line `length`/`width`, circle `radius`/`width`,
  sphere `radius`, cube `size`.
- Clear error messages: wrong type, bad vector length, non-finite numbers,
  out-of-range values (0.01..100 for sizes, max 100 objects, id max 40 chars).
- Output is a clean copy with `version`, `fps`, `frame`, `render` size and
  `keys: []` already reserved for the timeline.

### Thin, safe server (`server.py`)

- Only `POST /api/render` changes anything; requires `application/json`
  (blocks accidental cross-page posts), body limited to 200 KB.
- One Blender render at a time via non-blocking lock -> HTTP 409 if busy.
- `Cache-Control: no-store` on all responses; preview fetched with `?t=` to
  bypass browser cache.
- Blender subprocess has a 180 s timeout; failure returns last 1500 chars of
  output for debugging.
- `--check` mode renders a sample 4-shape scene for quick verification.

### Blender job (`blender_job.py`)

- Scene JSON drives everything; no user code runs inside Blender.
- Shapes: cube = cube, sphere = smooth UV sphere, circle = torus (tube width =
  `width`), line = thin cylinder along X with rotation applied.
- Degrees in JSON -> radians only inside the Blender job.
- Thin X (red), Y (green), Z (blue) axis guides help beginners read the scene.
- Camera auto-frames using the farthest object distance + size, so adding
  shapes does not push them out of view.
- Cycles 16 samples, 640x360, Standard view transform, emission glow on axes.

### Minimal UI (`web/index.html`)

- Small icon + label buttons with Hinglish tooltips for Line/Circle/Sphere/Cube.
- New shapes placed side by side so they do not hide each other.
- Delete button per object, `R` shortcut for Render, disabled button + status
  text while rendering.
- Dark theme via CSS variables (`--bg`, `--panel`, `--line`, `--text`,
  `--accent`, `--on-accent`) - ready for a color-picker theme later.

## 3. Verification done (local Windows, no Blender available)

- `py_compile` on `scene.py`, `server.py`, `blender_job.py`: OK.
- `scene.validate()` on 4 shapes: OK, defaults filled, render 640x360.
- Bad shape type -> `ValueError` with clear message: OK.
- Wrong vector length -> `ValueError`: OK.
- HTTP `GET /` -> 200, title `AMS Studio v2`: OK.
- `POST /api/render` with `text/plain` -> 415: OK.
- `POST /api/render` with invalid JSON scene -> 400: OK.

Pending (needs Codespace with Blender): `python3 studio2/server.py --check`
and one browser Render click.

## 4. Next small steps (not built yet)

1. Inspector in UI: edit params (length/width/radius/size), location,
   rotation_deg, scale for the selected shape; send full objects on render.
2. Save/load `lab_3d` in `projects/*.json` via explicit Save action.
3. Theme picker (any accent color + auto contrast) persisted in localStorage.
4. Timeline/keyframes (Phase 2) using the reserved `keys` field.
