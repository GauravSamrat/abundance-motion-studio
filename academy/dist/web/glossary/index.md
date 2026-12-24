<!-- DO NOT EDIT — generated from academy/content/ -->

# Glossary — Academy terms

> 31 terms · source `academy/glossary.json` · updated 2026-12-23

**Jump to:** [A](#a) · [B](#b) · [C](#c) · [D](#d) · [E](#e) · [F](#f) · [H](#h) · [K](#k) · [L](#l) · [P](#p) · [R](#r) · [S](#s) · [Z](#z)

## A

### Affine transform

2D transform jo rotation, scale, translation aur shear ko ek 2x3 matrix (a, b, tx, c, d, ty) mein combine karta hai: x' = a*x + b*y + tx, y' = c*x + d*y + ty. Parallel lines parallel rehti hain.

- **AMS:** `src/rig2d.py`
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion) · [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### Alpha (α)

Pixel ya layer ki opacity: 0 = poori transparent, 255 (ya 1.0) = poori opaque. PNG RGBA ka 4th channel; AMS element alpha = window(t) x opacity(t).

- **AMS:** `src/scenes/ad_scene.py`, `src/rig2d.py`
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion) · [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)
- **Tutorials:** [Move a Character in Studio: X = 100 se 500 tak](/academy/tutorials/move-a-character-in-studio) · [Pose a Cutout Character: Present, Wave & Expressions](/academy/tutorials/pose-a-cutout-character)

### Aspect ratio

Width / height. 1080x1920 = 0.5625 (9:16 vertical). Photo crop aur design canvas scaling isi se decide hote hain.

- **AMS:** `src/scenes/ad_scene.py`
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

## B

### Bounding box (bbox)

Kisi layer ke saare non-transparent pixels ko cover karne wala sabse chhota rectangle (x0, y0, x1, y1). rig2d layer ko uske alpha bbox par crop karke transform karta hai.

- **AMS:** `src/rig2d.py`
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)
- **Tutorials:** [Pose a Cutout Character: Present, Wave & Expressions](/academy/tutorials/pose-a-cutout-character)

## C

### Colour grade

Photo ke look ko tune karna: exposure (brightness), contrast, saturation aur temperature (warm/cool). AMS mein per-channel LUT + Pillow saturation blend.

- **AMS:** `src/scenes/ad_scene.py`
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### Compositing

Layers ko neeche se upar is tarah milana ki upar wali layer apni alpha ke hisaab se neeche wali ko dhake. rig2d do pass mein: pehle rig space, phir canvas.

- **AMS:** `src/rig2d.py`, `src/scenes/ad_scene.py`
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)
- **Tutorials:** [Pose a Cutout Character: Present, Wave & Expressions](/academy/tutorials/pose-a-cutout-character)

### Contrast ratio

WCAG formula: (Y_lighter + 0.05) / (Y_darker + 0.05), jahan Y relative luminance hai. AA normal text >= 4.5:1, large text >= 3:1.

- **AMS:** `src/scenes/ad_scene.py`
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### Coordinate system

Points ko numbers dene ka rule. AMS canvas mein origin top-left (0,0), x right, y neeche; design canvas 1080x1920.

- **AMS:** `src/scenes/ad_scene.py`, `src/rig2d.py`
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)
- **Tutorials:** [Move a Character in Studio: X = 100 se 500 tak](/academy/tutorials/move-a-character-in-studio)

### Cutout

Alag-alag transparent PNG parts (head, arm, hair, eyes...) jo rig se jodkar ek character bante hain.

- **AMS:** `assets/library/chr_sample_01/layers`
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)
- **Tutorials:** [Pose a Cutout Character: Present, Wave & Expressions](/academy/tutorials/pose-a-cutout-character)

## D

### Design canvas

1080x1920 ka fixed layout space jisme ad_scene ke saare coordinates likhe jaate hain. Output par scale = min(W/1080, H/1920) se map hota hai.

- **AMS:** `src/scenes/ad_scene.py`
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)
- **Tutorials:** [Move a Character in Studio: X = 100 se 500 tak](/academy/tutorials/move-a-character-in-studio)

## E

### Easing

Keyframes ke beech speed ko smooth karna. AMS default smoothstep u^2(3-2u); ease: 'linear' se constant speed.

- **AMS:** `src/scenes/ad_scene.py`, `src/ad_scene_editor.py`
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)
- **Tutorials:** [Move a Character in Studio: X = 100 se 500 tak](/academy/tutorials/move-a-character-in-studio)

### Expression

Face ka slot combination: brows, eyes, mouth ke variants. chr_sample_01 mein neutral, smile, delight. Pose ka default expression hota hai, explicit expression override karta hai.

- **AMS:** `assets/library/chr_sample_01/rig.json`, `src/rig2d.py`
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)
- **Tutorials:** [Pose a Cutout Character: Present, Wave & Expressions](/academy/tutorials/pose-a-cutout-character)

## F

### Focal point

Photo ka wo fraction (focal_x, focal_y; 0..1) jo crop ke beech mein rakhna hai. 0.5, 0.5 = exact centre.

- **AMS:** `src/scenes/ad_scene.py`
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### Forward kinematics

Root se children tak rotations/offsets ko forward direction mein compose karna: world(part) = world(parent) * local(part). Parent ghume to child saath aata hai.

- **AMS:** `src/rig2d.py`
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)
- **Tutorials:** [Pose a Cutout Character: Present, Wave & Expressions](/academy/tutorials/pose-a-cutout-character)

### Frame

Video ki ek still image. 30 fps par 4.0 s scene = 120 frames; t = frame_index / fps.

- **AMS:** `src/timeline.py`, `src/encoder.py`
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)
- **Tutorials:** [Move a Character in Studio: X = 100 se 500 tak](/academy/tutorials/move-a-character-in-studio)

## H

### Hex colour

#RRGGBB — teen bytes (red, green, blue) hexadecimal mein, jaise #D6A84E = (214, 168, 78).

- **AMS:** `src/scenes/ad_scene.py`
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

## K

### Keyframe

[time, value] point jo batata hai ki kisi numeric property ki value kis time par kya hogi. Beech ke values interpolate hote hain; bahar ki values clamp hoti hain.

- **AMS:** `src/scenes/ad_scene.py`, `src/ad_scene_editor.py`, `src/validator.py`
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)
- **Tutorials:** [Move a Character in Studio: X = 100 se 500 tak](/academy/tutorials/move-a-character-in-studio)

## L

### Layer

Ek RGBA image jo scene ya rig ka hissa hai. z-order se decide hota hai kaun upar draw hoga.

- **AMS:** `src/rig2d.py`, `src/scenes/ad_scene.py`
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)
- **Tutorials:** [Pose a Cutout Character: Present, Wave & Expressions](/academy/tutorials/pose-a-cutout-character)

### Linear interpolation

Do keyframe values ke beech seedhi line: v = v0 + (v1 - v0) * (t - t0)/(t1 - t0). Constant speed deta hai.

- **AMS:** `src/scenes/ad_scene.py`
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)
- **Tutorials:** [Move a Character in Studio: X = 100 se 500 tak](/academy/tutorials/move-a-character-in-studio)

### Luminance (relative)

Linear-light brightness Y = 0.2126*R_lin + 0.7152*G_lin + 0.0722*B_lin (WCAG/BT.709). sRGB values ko pehle linearize karna padta hai. Video luma (gamma-encoded) se alag hai.

- **AMS:** `src/scenes/ad_scene.py`
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

## P

### Pivot

Wo joint point (layer pixel coords mein) jiske around part rotate hota hai — jaise shoulder ya neck. Pivot hamesha offset par land karta hai.

- **AMS:** `src/rig2d.py`, `assets/library/chr_sample_01/rig.json`
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)
- **Tutorials:** [Pose a Cutout Character: Present, Wave & Expressions](/academy/tutorials/pose-a-cutout-character)

### Pixel

Picture element — grid ka ek chhota square jiski ek colour value hoti hai. 1080x1920 = 2,073,600 pixels.

- **AMS:** `src/scenes/ad_scene.py`, `src/encoder.py`
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### Pose

Parts ke local rotations + root rotation ka set, jaise neutral, present, wave. Pose static hoti hai; ad_scene mein pose keyframe nahi hota.

- **AMS:** `assets/library/chr_sample_01/poses.json`, `src/rig2d.py`
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)
- **Tutorials:** [Pose a Cutout Character: Present, Wave & Expressions](/academy/tutorials/pose-a-cutout-character)

## R

### RGB

Red, Green, Blue additive light channels; 8-bit mein har channel 0..255. Display subpixels R+G+B add karke colour banate hain.

- **AMS:** `src/scenes/ad_scene.py`
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### Rig

Parts + slots + expressions ka structure jo cutout character ko pose karta hai. chr_sample_01: 8 parts, 3 slots, 3 expressions, 3 poses.

- **AMS:** `src/rig2d.py`, `assets/library/chr_sample_01/rig.json`, `src/library.py`
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)
- **Tutorials:** [Pose a Cutout Character: Present, Wave & Expressions](/academy/tutorials/pose-a-cutout-character)

### Root

Rig ka base point — chr_sample_01 mein torso bottom centre. ad_scene ke rig element ke x, y root ko canvas par rakhte hain, top-left ko nahi.

- **AMS:** `src/rig2d.py`, `src/scenes/ad_scene.py`
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)
- **Tutorials:** [Move a Character in Studio: X = 100 se 500 tak](/academy/tutorials/move-a-character-in-studio) · [Pose a Cutout Character: Present, Wave & Expressions](/academy/tutorials/pose-a-cutout-character)

## S

### Smoothstep

u^2(3-2u) — 0 se 1 tak smooth S-curve; shuru aur ant mein speed 0, beech mein tez. AMS ka default easing.

- **AMS:** `src/scenes/ad_scene.py`
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)
- **Tutorials:** [Move a Character in Studio: X = 100 se 500 tak](/academy/tutorials/move-a-character-in-studio)

### Source-over

Standard alpha compositing: opaque destination par out = (1 - alpha)*dst + alpha*src. Example: espresso + ivory at alpha 128/255 -> (133, 128, 119).

- **AMS:** `src/rig2d.py`, `src/scenes/ad_scene.py`
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)

### sRGB

Standard RGB colour space (IEC 61966-2-1) with nonlinear transfer function (approx gamma 2.2). AMS 8-bit hex values sRGB encoded hain, linear light nahi.

- **AMS:** `src/scenes/ad_scene.py`, `src/encoder.py`
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion)

### Studio

AMS ka local browser editor: scripts/studio_ui.py server (http://127.0.0.1:8770), ui/index.html frontend, src/ad_scene_editor.py pure edit operations. Scenes, Viewer, Inspector, Render Draft/Final.

- **AMS:** `scripts/studio_ui.py`, `ui/index.html`, `src/ad_scene_editor.py`
- **Lessons:** [1.1 — Coordinates & Motion: X, Y aur Pehla Move](/academy/lessons/coordinates-and-motion) · [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)
- **Tutorials:** [Move a Character in Studio: X = 100 se 500 tak](/academy/tutorials/move-a-character-in-studio) · [Pose a Cutout Character: Present, Wave & Expressions](/academy/tutorials/pose-a-cutout-character)

## Z

### z-order

Layers ka draw order: chhota z pehle (neeche), bada z baad mein (upar). Barabar z par list order decide karta hai. ad_scene elements list order mein draw hote hain.

- **AMS:** `src/rig2d.py`, `src/scenes/ad_scene.py`
- **Lessons:** [2.2 — Rigging: Pivots, Poses & Expressions](/academy/lessons/rigging-poses)
- **Tutorials:** [Pose a Cutout Character: Present, Wave & Expressions](/academy/tutorials/pose-a-cutout-character)
