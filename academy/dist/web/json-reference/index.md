<!-- DO NOT EDIT — generated from academy/content/ -->

# JSON Reference

> 87 properties in 10 groups · source `academy/json-index.json` · updated 2026-12-23

## Legend

| Field | Meaning |
|---|---|
| `type` | JSON value type; design px unless another unit is written |
| `default` | Value used when the key is omitted; null means no default / required |
| `required` | true when the validator or renderer needs the key in this context |
| `range` | Allowed values / validation rule |
| `animatable` | true when ad_scene reads the property through _prop(...) and keyframes can drive it |
| `module` | Primary source file(s) implementing or validating the property |
| `lessons` | Canonical lesson ids that reference this property |

## Groups

- [`uss_version`](#group-uss-version) — 1 property
- [`project`](#group-project) — 5 properties
- [`brand`](#group-brand) — 3 properties
- [`scenes`](#group-scenes) — 1 property
- [`scene`](#group-scene) — 7 properties
- [`element`](#group-element) — 8 properties
- [`rig`](#group-rig) — 21 properties
- [`photo`](#group-photo) — 22 properties
- [`text`](#group-text) — 14 properties
- [`poses`](#group-poses) — 5 properties

<a id="group-uss-version"></a>

## uss_version

### `uss_version`

- **Type:** `string`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** "0.1"
- **Animatable:** no
- **Module:** `src/validator.py`
- **Summary:** Project format version. Must be exactly "0.1".
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

<a id="group-project"></a>

## project

### `project.name`

- **Type:** `string`
- **Default:** `"Untitled"`
- **Required:** no
- **Range / rule:** any string
- **Animatable:** no
- **Module:** `src/compiler.py`
- **Summary:** Display name used in reports and the Studio project list.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `project.width`

- **Type:** `int`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** even integer, 2..1920
- **Animatable:** no
- **Module:** `src/validator.py`
- **Summary:** Output width in pixels. 1080 for vertical 9:16.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `project.height`

- **Type:** `int`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** even integer, 2..1920
- **Animatable:** no
- **Module:** `src/validator.py`
- **Summary:** Output height in pixels. 1920 for vertical 9:16.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `project.fps`

- **Type:** `int`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** integer, 1..60
- **Animatable:** no
- **Module:** `src/validator.py`
- **Summary:** Frames per second. Scene frames = round(duration x fps).
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `project.output`

- **Type:** `string`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** file name ending .mp4, no / or \ characters
- **Animatable:** no
- **Module:** `src/validator.py`
- **Summary:** Final MP4 file name inside the render output folder.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

<a id="group-brand"></a>

## brand

### `brand.background`

- **Type:** `hex colour`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** valid Pillow colour string, e.g. "#141110"
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Brand default background; also the ad_scene fallback when scene.background is omitted.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `brand.foreground`

- **Type:** `hex colour`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** valid Pillow colour string, e.g. "#F5EEDD"
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Brand default text colour when a text element has no colour.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `brand.accent`

- **Type:** `hex colour`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** valid Pillow colour string, e.g. "#D6A84E"
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Brand accent colour available in the scene palette (gold in the pilot).
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

<a id="group-scenes"></a>

## scenes

### `scenes`

- **Type:** `array of scene objects`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** non-empty array
- **Animatable:** no
- **Module:** `src/validator.py`
- **Summary:** Timeline scenes in playback order.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

<a id="group-scene"></a>

## scene

### `scene.id`

- **Type:** `string`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** non-empty, unique across scenes
- **Animatable:** no
- **Module:** `src/validator.py`
- **Summary:** Scene identifier; sample uses "walk".
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `scene.template`

- **Type:** `string`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** registered template; pilot uses "ad_scene"
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Selects the renderer for this scene.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `scene.duration`

- **Type:** `number (s)`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** > 0; round(duration x fps) >= 1
- **Animatable:** no
- **Module:** `src/validator.py, src/timeline.py`
- **Summary:** Scene length in seconds. 4.0 s at 30 fps = 120 frames.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `scene.background`

- **Type:** `hex colour`
- **Default:** `"brand.background"`
- **Required:** no
- **Range / rule:** valid Pillow colour string
- **Animatable:** no
- **Module:** `src/scenes/ad_scene.py`
- **Summary:** Top colour of the vertical background gradient.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `scene.background_bottom`

- **Type:** `hex colour`
- **Default:** `"scenes[].background"`
- **Required:** no
- **Range / rule:** valid Pillow colour string
- **Animatable:** no
- **Module:** `src/scenes/ad_scene.py`
- **Summary:** Bottom colour of the vertical background gradient.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `scene.seed`

- **Type:** `int`
- **Default:** `7`
- **Required:** no
- **Range / rule:** integer
- **Animatable:** no
- **Module:** `src/scenes/ad_scene.py`
- **Summary:** Base seed for deterministic photo grain; photo elements may override it.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `scene.elements`

- **Type:** `array of element objects`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** non-empty array; list order = draw order (later on top)
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** ad_scene elements: rig, photo or text.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion) · [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

<a id="group-element"></a>

## element

### `element.kind`

- **Type:** `string`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** "rig" | "photo" | "text"
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Element type and which draw function runs.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion) · [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `element.start`

- **Type:** `number (s)`
- **Default:** `0.0`
- **Required:** no
- **Range / rule:** >= 0
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Time when the element's visibility window opens.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion) · [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `element.end`

- **Type:** `number (s)`
- **Default:** `"scene duration"`
- **Required:** no
- **Range / rule:** >= 0 and > start when both are given
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Time when the element's visibility window closes.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion) · [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `element.in`

- **Type:** `number (s)`
- **Default:** `0.0`
- **Required:** no
- **Range / rule:** >= 0
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Fade-in duration from start, smoothstep-eased.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion) · [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `element.out`

- **Type:** `number (s)`
- **Default:** `0.0`
- **Required:** no
- **Range / rule:** >= 0
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Fade-out duration before end, smoothstep-eased.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion) · [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `element.opacity`

- **Type:** `number`
- **Default:** `1.0`
- **Required:** no
- **Range / rule:** 0..1
- **Animatable:** yes
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Overall opacity multiplier; final alpha = window(t) x opacity(t).
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion) · [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `element.keyframes`

- **Type:** `object`
- **Default:** `null`
- **Required:** no
- **Range / rule:** {property: [[time, value], ...]}; t >= 0, non-empty list, time order
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Per-property animation curves. Values clamp before the first and after the last key.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion) · [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `element.ease`

- **Type:** `string`
- **Default:** `"smoothstep"`
- **Required:** no
- **Range / rule:** "linear" for linear; any other value uses smoothstep u^2(3-2u)
- **Animatable:** no
- **Module:** `src/scenes/ad_scene.py`
- **Summary:** Easing mode for this element's keyframes.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

<a id="group-rig"></a>

## rig

### `rig.asset`

- **Type:** `string (rig)`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** library asset id or folder with asset.json, e.g. "chr_sample_01"
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Character asset rendered by rig2d.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion) · [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `rig.pose`

- **Type:** `string (rig)`
- **Default:** `"neutral"`
- **Required:** no
- **Range / rule:** name present in the asset's poses.json; chr_sample_01: neutral, present, wave
- **Animatable:** no
- **Module:** `src/scenes/ad_scene.py, src/rig2d.py`
- **Summary:** Static body pose for the whole element; not keyframe-able.
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `rig.expression`

- **Type:** `string (rig)`
- **Default:** `"pose default expression"`
- **Required:** no
- **Range / rule:** name present in the asset's rig.json expressions; chr_sample_01: neutral, smile, delight
- **Animatable:** no
- **Module:** `src/scenes/ad_scene.py, src/rig2d.py`
- **Summary:** Static face override. Omit the key to use the pose's default expression.
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `rig.x`

- **Type:** `number (design px, rig)`
- **Default:** `540.0`
- **Required:** no
- **Range / rule:** any number
- **Animatable:** yes
- **Module:** `src/scenes/ad_scene.py`
- **Summary:** Rig root x on the design canvas (not the top-left corner).
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion) · [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `rig.y`

- **Type:** `number (design px, rig)`
- **Default:** `1700.0`
- **Required:** no
- **Range / rule:** any number
- **Animatable:** yes
- **Module:** `src/scenes/ad_scene.py`
- **Summary:** Rig root y on the design canvas. chr_sample_01 root = torso bottom centre.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion) · [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `rig.scale`

- **Type:** `number (rig)`
- **Default:** `1.55`
- **Required:** no
- **Range / rule:** > 0
- **Animatable:** yes
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Rig-unit to design-px multiplier; canvas scale is applied separately.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion) · [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `rig.rotation`

- **Type:** `number (deg, rig)`
- **Default:** `0.0`
- **Required:** no
- **Range / rule:** any number; positive = clockwise on screen
- **Animatable:** yes
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Root tilt; pose.root.rotation is added on top by rig2d.
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `rig.schema`

- **Type:** `string (rig.json)`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** "ams.rig/1"
- **Animatable:** no
- **Module:** `src/library.py`
- **Summary:** Rig file schema identifier.
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `rig.space`

- **Type:** `object (rig.json)`
- **Default:** `null`
- **Required:** no
- **Range / rule:** metadata object, e.g. {units: "rig_px", origin: "root at torso bottom centre"}
- **Animatable:** no
- **Module:** `assets/library/chr_sample_01/rig.json`
- **Summary:** Documents the rig coordinate space; not required by validate_rig.
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `rig.parts[].id`

- **Type:** `string (rig.json)`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** unique, not "root"
- **Animatable:** no
- **Module:** `src/library.py, src/rig2d.py`
- **Summary:** Part identifier used by parent links, slots and poses.
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `rig.parts[].file`

- **Type:** `string (rig.json)`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** existing PNG path relative to the asset folder
- **Animatable:** no
- **Module:** `src/library.py, src/rig2d.py`
- **Summary:** Layer image for this part.
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `rig.parts[].parent`

- **Type:** `string (rig.json)`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** "root" or another part id; no cycles
- **Animatable:** no
- **Module:** `src/library.py, src/rig2d.py`
- **Summary:** Kinematic parent; child inherits the parent's world transform.
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `rig.parts[].pivot`

- **Type:** `[x, y] (rig.json)`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** two finite numbers, in layer pixels
- **Animatable:** no
- **Module:** `src/library.py, src/rig2d.py`
- **Summary:** Joint point the part rotates around; lands at the part's offset in parent space.
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `rig.parts[].offset`

- **Type:** `[x, y] (rig.json)`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** two finite numbers, in rig pixels
- **Animatable:** no
- **Module:** `src/library.py, src/rig2d.py`
- **Summary:** Translation from the parent pivot to this part's pivot.
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `rig.parts[].z`

- **Type:** `number (rig.json)`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** any number; smaller draws first (behind)
- **Animatable:** no
- **Module:** `src/library.py, src/rig2d.py`
- **Summary:** Draw order key; ties are broken by list order.
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `rig.slots.<name>.parent`

- **Type:** `string (rig.json)`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** existing part id
- **Animatable:** no
- **Module:** `src/library.py, src/rig2d.py`
- **Summary:** Part that a swap-able slot follows (head for brows/eyes/mouth).
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `rig.slots.<name>.pivot`

- **Type:** `[x, y] (rig.json)`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** two finite numbers, in layer pixels
- **Animatable:** no
- **Module:** `src/library.py, src/rig2d.py`
- **Summary:** Rotation pivot for the slot layer.
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `rig.slots.<name>.offset`

- **Type:** `[x, y] (rig.json)`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** two finite numbers, in rig pixels
- **Animatable:** no
- **Module:** `src/library.py, src/rig2d.py`
- **Summary:** Translation from the slot parent's pivot.
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `rig.slots.<name>.z`

- **Type:** `number (rig.json)`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** any number; smaller draws first
- **Animatable:** no
- **Module:** `src/library.py, src/rig2d.py`
- **Summary:** Draw order key for the slot layer.
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `rig.slots.<name>.variants.<variant>.file`

- **Type:** `string (rig.json)`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** existing PNG path relative to the asset folder
- **Animatable:** no
- **Module:** `src/library.py, src/rig2d.py`
- **Summary:** Layer image for one variant (e.g. eyes.happy).
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `rig.expressions.<expr>.<slot>`

- **Type:** `string (rig.json)`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** variant name present in that slot
- **Animatable:** no
- **Module:** `src/library.py, src/rig2d.py`
- **Summary:** Expression to slot-variant pick. chr_sample_01: neutral, smile, delight.
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

<a id="group-photo"></a>

## photo

### `photo.path`

- **Type:** `string (photo)`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** existing image file; resolved from cwd or repo root
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Photo file (PNG/JPG/WebP).
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `photo.x`

- **Type:** `number (design px, photo)`
- **Default:** `0.0`
- **Required:** no
- **Range / rule:** any number
- **Animatable:** yes
- **Module:** `src/scenes/ad_scene.py`
- **Summary:** Photo rectangle's top-left x.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `photo.y`

- **Type:** `number (design px, photo)`
- **Default:** `0.0`
- **Required:** no
- **Range / rule:** any number
- **Animatable:** yes
- **Module:** `src/scenes/ad_scene.py`
- **Summary:** Photo rectangle's top-left y.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `photo.width`

- **Type:** `number (design px, photo)`
- **Default:** `1080.0`
- **Required:** no
- **Range / rule:** > 0
- **Animatable:** yes
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** On-screen photo width; with height defines the crop aspect ratio.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `photo.height`

- **Type:** `number (design px, photo)`
- **Default:** `1920.0`
- **Required:** no
- **Range / rule:** > 0
- **Animatable:** yes
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** On-screen photo height.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `photo.zoom`

- **Type:** `number (photo)`
- **Default:** `1.0`
- **Required:** no
- **Range / rule:** >= 1.0
- **Animatable:** yes
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** 1.0 = crop-fit; larger values zoom into the source (Ken Burns).
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `photo.focal_x`

- **Type:** `number (photo)`
- **Default:** `0.5`
- **Required:** no
- **Range / rule:** 0..1
- **Animatable:** yes
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Horizontal crop centre as a fraction of source width.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `photo.focal_y`

- **Type:** `number (photo)`
- **Default:** `0.5`
- **Required:** no
- **Range / rule:** 0..1
- **Animatable:** yes
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Vertical crop centre as a fraction of source height.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `photo.grade.exposure`

- **Type:** `number (photo)`
- **Default:** `1.0`
- **Required:** no
- **Range / rule:** 0..4
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Brightness multiplier in the sRGB per-channel LUT (not linear-light exposure).
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `photo.grade.contrast`

- **Type:** `number (photo)`
- **Default:** `1.0`
- **Required:** no
- **Range / rule:** 0..3
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Contrast around mid-grey 0.5 in the sRGB LUT.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `photo.grade.saturation`

- **Type:** `number (photo)`
- **Default:** `1.0`
- **Required:** no
- **Range / rule:** 0..3
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** 0 = grey (Pillow luma blend), 1 = original, >1 = more saturated.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `photo.grade.temperature`

- **Type:** `number (photo)`
- **Default:** `0.0`
- **Required:** no
- **Range / rule:** -1..1
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Warm (+) / cool (-) channel gains; an aesthetic look, not calibrated Kelvin white balance.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `photo.grain`

- **Type:** `number (photo)`
- **Default:** `0.0`
- **Required:** no
- **Range / rule:** 0..1
- **Animatable:** yes
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Film grain strength; noise amplitude = grain x 34.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `photo.vignette`

- **Type:** `number (photo)`
- **Default:** `0.0`
- **Required:** no
- **Range / rule:** 0..1
- **Animatable:** yes
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Corner darkening strength.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `photo.radius`

- **Type:** `number (design px, photo)`
- **Default:** `0.0`
- **Required:** no
- **Range / rule:** >= 0; clamped to half the shorter side
- **Animatable:** yes
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Rounded-corner radius for the photo mask.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `photo.shape`

- **Type:** `string (photo)`
- **Default:** `"rect"`
- **Required:** no
- **Range / rule:** "rect" | "circle"
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Photo mask shape; circle draws an ellipse filling the photo rectangle.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `photo.seed`

- **Type:** `int (photo)`
- **Default:** `"scene seed"`
- **Required:** no
- **Range / rule:** integer
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Overrides the scene seed for this photo's grain.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `photo.scrims`

- **Type:** `array of objects (photo)`
- **Default:** `[]`
- **Required:** no
- **Range / rule:** each item is a scrim object
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Gradient overlays drawn over the photo, mainly to keep text readable.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `photo.scrims[].colour`

- **Type:** `hex colour`
- **Default:** `"#141110"`
- **Required:** no
- **Range / rule:** valid Pillow colour string
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Scrim overlay colour.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `photo.scrims[].strength`

- **Type:** `number`
- **Default:** `0.6`
- **Required:** no
- **Range / rule:** 0..1
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Maximum alpha at the scrim's dark edge.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `photo.scrims[].direction`

- **Type:** `string`
- **Default:** `"bottom"`
- **Required:** no
- **Range / rule:** "top" | "bottom" | "left" | "right"
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Which side of the photo the scrim darkens.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `photo.scrims[].fade`

- **Type:** `number`
- **Default:** `0.45`
- **Required:** no
- **Range / rule:** 0..1 (renderer clamps to 0.01..1)
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Fraction of the photo over which the scrim ramps.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

<a id="group-text"></a>

## text

### `text.text`

- **Type:** `string (text)`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** non-empty after strip; \n for manual line breaks
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Display text.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `text.x`

- **Type:** `number (design px, text)`
- **Default:** `540.0`
- **Required:** no
- **Range / rule:** any number
- **Animatable:** yes
- **Module:** `src/scenes/ad_scene.py`
- **Summary:** Text anchor x, interpreted according to align.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `text.y`

- **Type:** `number (design px, text)`
- **Default:** `960.0`
- **Required:** no
- **Range / rule:** any number
- **Animatable:** yes
- **Module:** `src/scenes/ad_scene.py`
- **Summary:** Text anchor y, interpreted according to valign.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `text.size`

- **Type:** `number (design px, text)`
- **Default:** `64.0`
- **Required:** no
- **Range / rule:** > 0
- **Animatable:** yes
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Font size in design pixels.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `text.family`

- **Type:** `string (text)`
- **Default:** `"sans"`
- **Required:** no
- **Range / rule:** "sans" | "serif"
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Font family lookup (Segoe UI / Georgia fallbacks).
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `text.weight`

- **Type:** `string (text)`
- **Default:** `"bold"`
- **Required:** no
- **Range / rule:** "regular" | "bold"
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Font weight; only exact "bold" selects the bold face.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `text.font`

- **Type:** `string (text)`
- **Default:** `""`
- **Required:** no
- **Range / rule:** custom TTF path; falls back to family candidates
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Optional custom font file overriding family/weight.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `text.tracking`

- **Type:** `number (design px, text)`
- **Default:** `0.0`
- **Required:** no
- **Range / rule:** any number
- **Animatable:** yes
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Extra letter spacing.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `text.leading`

- **Type:** `number (text)`
- **Default:** `1.16`
- **Required:** no
- **Range / rule:** > 0
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Line height multiplier; line height = size x leading.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `text.max_width`

- **Type:** `number (design px, text)`
- **Default:** `null`
- **Required:** no
- **Range / rule:** > 0
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Word-wrap width; omitted means no automatic wrapping.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `text.colour`

- **Type:** `hex colour (text)`
- **Default:** `"brand.foreground"`
- **Required:** no
- **Range / rule:** valid Pillow colour string; alias "color" also accepted
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Text colour. "colour" is checked before "color" and the brand foreground.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `text.align`

- **Type:** `string (text)`
- **Default:** `"center"`
- **Required:** no
- **Range / rule:** "left" | "center" | "right"
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Horizontal text anchor relative to x.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `text.valign`

- **Type:** `string (text)`
- **Default:** `"top"`
- **Required:** no
- **Range / rule:** "top" | "middle" | "bottom"
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Vertical text anchor relative to y.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### `text.case`

- **Type:** `string (text)`
- **Default:** `"none"`
- **Required:** no
- **Range / rule:** "none" | "upper" | "lower"
- **Animatable:** no
- **Module:** `src/validator.py, src/scenes/ad_scene.py`
- **Summary:** Text case transform applied before drawing.
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

<a id="group-poses"></a>

## poses

### `poses.schema`

- **Type:** `string (poses.json)`
- **Default:** `null`
- **Required:** yes
- **Range / rule:** "ams.poses/1"
- **Animatable:** no
- **Module:** `src/library.py`
- **Summary:** Poses file schema identifier.
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `poses.poses.<pose>.expression`

- **Type:** `string (poses.json)`
- **Default:** `"neutral (resolved in rig2d)"`
- **Required:** no
- **Range / rule:** existing expression name in rig.json
- **Animatable:** no
- **Module:** `src/library.py, src/rig2d.py`
- **Summary:** Default expression for the pose; used when the rig element omits expression.
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `poses.poses.<pose>.root.rotation`

- **Type:** `number (deg, poses.json)`
- **Default:** `0.0`
- **Required:** no
- **Range / rule:** any number; added to the rig element's rotation
- **Animatable:** no
- **Module:** `src/library.py, src/rig2d.py`
- **Summary:** Extra whole-body tilt for the pose.
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `poses.poses.<pose>.parts.<id>.rotation`

- **Type:** `number (deg, poses.json)`
- **Default:** `0.0`
- **Required:** no
- **Range / rule:** any number; <id> must be an existing part id
- **Animatable:** no
- **Module:** `src/library.py, src/rig2d.py`
- **Summary:** Joint rotation override for one part in this pose.
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### `poses.poses.<pose>.parts.<id>.offset`

- **Type:** `[x, y] (poses.json)`
- **Default:** `[0, 0]`
- **Required:** no
- **Range / rule:** two finite numbers; added to the part's base offset
- **Animatable:** no
- **Module:** `src/library.py, src/rig2d.py`
- **Summary:** Optional extra translation for one part in this pose.
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)
