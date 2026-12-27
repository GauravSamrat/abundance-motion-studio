# The Time Machine, Chapter 1: Victorian after-dinner room

One empty background plate, 2160 × 3840 (9:16), for an animated adaptation of
H. G. Wells' novel. `build_scene.py` builds the room procedurally in Blender and
renders it. No external assets or Python packages.

## Scene and visual direction

- Carved fireplace with stone surround, layered flames, fender and hearth.
- Silver lily-shaped electric lamps (two wall pairs, two on the mantel). No gas
  lamps or candles.
- Wallpaper, wood panelling, cornice, ceiling beams, tied-back curtains, plank
  floor, patterned rug, one plain landscape.
- Four adjustable armchairs, two side tables, glasses with bubbles.
- Central floor left open for characters; lower fifth is plain floor.
- Flat colour, two tones per material (lit and blue-violet-tinted shadow), dark
  Freestyle ink lines. No characters or text.

The novel does not name this room or describe its layout. The wallpaper, chairs,
picture and curtains are art-direction choices.

Lighting is stylised: materials are emission shaders that choose lit or shadow
in the shader. Walls, floor and ceiling use distance from the fire and lamps;
furniture uses surface direction. There are no Blender lamps and no cast shadows.

## Version

Target: Blender 4.2.18 LTS, Linux x64, headless, CPU.

## Folder structure

    projects/time_machine_ch1/assets/background/
    ├── build_scene.py
    ├── scene_config.json
    └── README.md

## Google Colab setup

Upload `build_scene.py` and `scene_config.json` to `/content/background/`.
Run each block in its own cell. Do not `import bpy` in the Colab notebook.

    !wget -nc -q https://download.blender.org/release/Blender4.2/blender-4.2.18-linux-x64.tar.xz -P /content
    !tar -xf /content/blender-4.2.18-linux-x64.tar.xz -C /content
    !/content/blender-4.2.18-linux-x64/blender --version

If Blender reports a missing shared library:

    !apt-get -qq install -y libxi6 libxrender1 libxfixes3 libxkbcommon0 libsm6 libxxf86vm1

## Preview render (540 × 960, up to 8 samples)

    !/content/blender-4.2.18-linux-x64/blender -b --factory-startup --python-exit-code 1 \
        -P /content/background/build_scene.py -- \
        --config /content/background/scene_config.json --mode preview

## Final render (2160 × 3840, up to 64 samples)

    !/content/blender-4.2.18-linux-x64/blender -b --factory-startup --python-exit-code 1 \
        -P /content/background/build_scene.py -- \
        --config /content/background/scene_config.json --mode final

`--python-exit-code 1` makes a script error fail the cell.
`--out /path/file.png` overrides the output path.

## Output

With the default config, in `/content/background/output/`:

| Mode | Image | Blender project |
|---|---|---|
| preview | `tm_room_preview.png` | `tm_room_preview.blend` |
| final | `tm_room_final.png` | `tm_room_final.blend` |

To view: `from IPython.display import Image; Image("/content/background/output/tm_room_preview.png", width=400)`

Colab storage is temporary. Download the files you want to keep.

## Configuration (`scene_config.json`)

All keys are required; unknown or missing section keys stop the script.

| Key | Effect |
|---|---|
| `engine` | `CYCLES` (tested) or `EEVEE` (untested; needs a GPU in Colab) |
| `modes.*.resolution` | `[width, height]`. The framing is designed for 9:16 |
| `modes.*.samples` | Sample ceiling. Cycles stops early on flat areas |
| `output.directory` | Relative to the config file, or absolute |
| `output.preview_name`, `final_name` | Must differ, so preview cannot replace final |
| `output.save_blend` | Also save the `.blend` |
| `visibility.*` | Show or hide fireplace, chairs, side tables (with glasses), curtains, lamps, rug |
| `outlines.enabled`, `color` | Ink lines |
| `outlines.width_px_at_2160` | Line width, scaled with resolution (minimum 0.8 px) |
| `lighting.fire_pool_radius` | Size of the warm area around the fire, in metres. Applies even if the fireplace is hidden |
| `lighting.lamp_pool_radius` | Lit area around each lamp |
| `lighting.shadow_strength` | 0 = no shadow tone, 1 = full |
| `palette.*` | sRGB hex colours; `shadow_tint` colours every shadow |

## Validation status

Executed with the Blender **4.2.0** Python module (`bpy`) on Linux, CPU,
Cycles. This is not the 4.2.18 program.

Passed:

- `build_scene.py` byte-compiles; `scene_config.json` parses.
- Preview render, 540 × 960.
- Final render, 2160 × 3840 (117 s on one CPU core). Preview file unchanged by it.
- Each `visibility` switch off, outlines off and shadow strength 0 each rendered
  and changed the image (run before a last re-check of both modes).
- Unknown config key, identical output names, and a preview `--out` using the
  final file name were each rejected.
- Visual inspection of both images.

Not executed: the 4.2.18 binary, the `blender -b` command lines, the Colab
cells (including the download URL), EEVEE, GPU rendering, and Windows or macOS.

## Limitations

- Characters placed over this flat plate will sit in front of everything,
  including chairs. For seating, render chairs as separate transparent layers.
- The front chairs sit close to the frame edges; a camera push-in will crop them.
