# Time Machine Chapter 1 — Victorian After-Dinner Room

**Render-ready Blender scene generation package.**  
This package produces a Blender project and a Python script that builds the scene
procedurally. Rendering is performed in Google Colab using a Blender 4.2 binary;
no local Blender install is required.

## Folder layout

```
projects/time_machine_ch1/assets/background/
├── build_scene.py      <- Complete scene-generation script (Blender 4.x headless)
├── README.md           <- This file
├── scene_config.json   <- Editable settings (resolution, palette, etc.)
└── requirements.txt    <- (optional — see below)
```

## Quick Colab workflow

1. **Upload the folder**  
   In Colab's **Files** pane, upload `build_scene.py` and `scene_config.json`
   (or the whole `projects/time_machine_ch1/assets/background/` folder) to
   `/content/`.

2. **Start Blender**  
   Run **Cell 1** below to verify the Blender binary and make it available.

   ```python
   # Cell 1 — Verify Blender binary
   import os
   BLENDER = "/content/blender-4.2.18-linux-x64/blender"
   print("Blender exists:", os.path.exists(BLENDER))
   # If missing, upload `blender-4.2.18-linux-x64.tar.xz` from the official
   # Blender downloads page and extract it so the path is correct.
   ```

3. **Run the scene builder**  
   Run **Cell 2** to build and render the Victorian room.

   ```python
   # Cell 2 — Build and render the scene
   import bpy
   import importlib
   # Make sure the script directory is on the Python path
   import sys
   script_path = "/content/background/build_scene.py"
   if script_path not in sys.path:
       sys.path.insert(0, os.path.dirname(script_path))

   # The build() function is the entry point; it renders a single 2160×3840 PNG.
   from build_scene import build
   build()          # renders to output/tm_scene.png (overwrites if present)
   print("Render complete → output/tm_scene.png")
   ```

   The script creates a full `output/tm_scene.png` at 2160 × 3840 pixels
   (vertical 9:16). It also writes a `.blend` project file in the same directory
   if you wish to inspect or tweak it locally.

4. **(Optional) Re-render with different settings**  
   Edit `scene_config.json` to change resolution, samples, or colour palette
   before running Cell 2 again. The script reads this JSON if present; otherwise
   it uses the hard‑coded defaults (see the "Config overrides" section below).

## scene_config.json (optional)

```json
{
  "resolution": [2160, 3840],
  "samples": 64,
  "engine": "CYCLES",
  "freestyle": true,
  "palette": {
    "walls": [0.78, 0.72, 0.65],
    "floor": [0.35, 0.3, 0.25],
    "rug": [0.65, 0.45, 0.25],
    "fireplace": [0.15, 0.1, 0.08],
    "curtains": [0.4, 0.35, 0.3],
    "chairs": [0.85, 0.45, 0.35],
    "lamp_silver": [0.88, 0.86, 0.84],
    "lamp_glow": [1.0, 0.6, 0.2],
    "shadow_blue_violet": [0.2, 0.25, 0.35],
    "shadow_brown": [0.15, 0.08, 0.02]
  }
}
```

The script currently reads this file if it exists in the same directory; you
can override any hard‑coded colour or sample count by adding keys that match the
internal variable names (see `build_scene.py` comments).

## requirements.txt

No external Python packages are needed beyond `bpy` (Blender's bundled Python).
If you install Blender 4.2 in Colab, the runtime already includes everything
required. No `pip` install is necessary for the script itself.

## Output

- `/content/output/tm_scene.png` — final render, 2160 × 3840, vertical 9:16,
  cinematic hand-drawn 2D cartoon appearance with firm dark ink outlines,
  flat colours and one hard-edged shadow tone per surface.
  (The script writes to this Colab-specific path; the `output/` directory is
   created automatically under the Colab session root.)
- `tm_scene.blend` — the Blender project file, written to the script's
  directory (`/content/background/tm_scene.blend`) for inspection or local
  tweaking.

## Stylistic notes

- **Toon / cel shading**: Materials use Principled BSDF with low roughness and a
  single shadow tint mixed in; no specular highlight simulation.
- **Freestyle outlines**: Enabled globally; line width 2.0, dark ink style.
- **Shadow palette**: Warm amber / burnt orange surfaces cast shadows tinted
  muted blue‑violet or deep brown, never black — this is the defining “flat‑
  colour + one hard-edged shadow” look.
- **No photorealism**: Colours are deliberately desaturated and flat; lighting
  is stylised to reinforce the cartoon aesthetic.
- **No characters**: The scene contains furniture, fireplace, curtains, and
  decorative objects only.

## Troubleshooting

- **Render takes too long / fails**: Reduce `--samples` to 16 or 32 in
  `scene_config.json` or the Colab cell.
- **Outlines too faint**: Increase `ls.line_width` in the script (around line
  `enable_freestyle()`).
- **Colours look washed out**: Ensure `scene.cycles.use_denoising = False` (the
  script sets this automatically).
- **Missing Blender binary**: The Colab cells assume Blender 4.2.18 Linux x64;
  upload and extract the official archive if the binary is not at the expected
  path.