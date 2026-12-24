# ad_scene photos + image pipeline

`ad_scene` photo elements point at image files (relative to the repo root or the
project folder). Two sources live here:

- `placeholder_salon.png` — deterministic procedural placeholder from
  `scripts/make_ad_scene_placeholder.py` (no AI, safe offline fallback).
- Campaign photos generated from `salon_edit_brief.json` (5 shots for "The
  Salon Edit": hero portrait, hair ritual, skin ritual, interior, product still).

## Procedural editorial plates (current route, no network)

`scripts/make_salon_art.py` renders the five campaign plates in pure Pillow +
NumPy: supersampled masks -> SDF / height-field normals -> lighting in linear
light (per-material shading for skin, cloth, brass, amber glass, travertine) ->
delivery post chain (depth of field, bloom, filmic tone curve, grade, chromatic
aberration, vignette, grain). Deterministic (fixed seeds), no API key, no
external or AI images.

```powershell
Set-Location "C:\abundance india\abundance-motion-studio"
$py = "custom_clips\02_copper_current\.venv\Scripts\python.exe"
& $py scripts\make_salon_art.py                  # all five plates (~5-6 min, 1 core)
& $py scripts\make_salon_art.py portrait product # subset by name substring
```

| File | Shot |
| --- | --- |
| `salon_hero_portrait.png` | hero portrait |
| `salon_hair_ritual.png` | hair ritual (comb + strand flow) |
| `salon_skin_ritual.png` | skin ritual (brass bowl + dropper) |
| `salon_interior.png` | salon interior (mirrors, chairs, pendants) |
| `salon_product_still.png` | product still (Golden Hair Oil bottle) |

All five are 1080x1920 RGB PNGs. `SS = 2` at the top of the script is the
supersampling knob (lower = faster draft, edges softer). `projects/abundance_makeover_reels.json`
uses these five files. The OpenRouter photo route below was abandoned (no key)
and is kept only as reference tooling.

## Generate real photos (OpenRouter Image API)

Needs an OpenRouter key with credits: `POST https://openrouter.ai/api/v1/images`
(model default `bytedance-seed/seedream-4.5`, 2K, 9:16 / 4:5).

```powershell
Set-Location "C:\abundance india\abundance-motion-studio"
$py = "custom_clips\02_copper_current\.venv\Scripts\python.exe"
& $py scripts\make_salon_images.py --dry-run          # plan only, no network
$env:OPENROUTER_API_KEY = "sk-or-..."                 # never commit this
& $py scripts\make_salon_images.py                    # generate + register
& $py scripts\make_salon_images.py --list-models      # discover image models
```

Each shot produces:

- `assets/ad_scene/<shot id>.png` — the photo (PNG/JPEG/WebP as returned)
- `assets/ad_scene/<shot id>.json` — provenance sidecar (prompt, model, request,
  provider, generation id, usage, sha256, size, created_at)
- `assets/library/<asset_id>/asset.json` + `photo.<ext>` — photo asset in the
  AMS library (`ams.asset/1`, `files.photo`, `provenance.origin = ai_generated`)

Flags: `--only id1,id2`, `--force` (regenerate / replace asset), `--model`,
`--no-register`, `--key-file <path>`, `--brief`, `--out`, `--library`.

## Register photos made by another tool

```powershell
& $py scripts\make_salon_images.py --register-only --source-dir assets\ad_scene --tool "opencode/muse-image-2.0"
```

Looks for `<source-dir>/<shot id>.(png|jpg|jpeg|webp)`, copies it into
`assets/library/<asset_id>/photo.<ext>` and records `--tool` as the model label
in the asset provenance. No network call, no API key needed.

## Use a generated photo in a project

In `projects/*.json` set the photo element `path` to the generated file or the
library asset, e.g. `assets/library/ph_salon_hero_portrait/photo.png`. The
Studio Inspector (`ad_scene` photo element) offers the same list as a datalist
on the PATH field. `src/ad_scene_editor.py` (`catalog()["photos"]`) returns both
`assets/ad_scene/*.png` and library photo assets.
