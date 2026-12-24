---
id: "2.2"
slug: "rigging-poses"
title: "Rigging: Pivots, Poses & Expressions"
type: "lesson"
level: "intermediate"
track: "02-2d-graphics-rigging"
status: "ready"
minutes: 25
prereqs: ["1.1"]
ams: ["src/rig2d.py", "src/library.py", "src/scenes/ad_scene.py", "assets/library/chr_sample_01/rig.json", "assets/library/chr_sample_01/poses.json"]
json: ["rig.asset", "rig.pose", "rig.expression", "rig.x", "rig.y", "rig.scale", "rig.rotation", "rig.parts[].parent", "rig.parts[].pivot", "rig.parts[].offset", "rig.parts[].z", "rig.slots.<name>.parent", "rig.slots.<name>.variants.<variant>.file", "rig.expressions.<expr>.<slot>", "poses.poses.<pose>.expression", "poses.poses.<pose>.root.rotation", "poses.poses.<pose>.parts.<id>.rotation"]
science: []
tutorials: ["pose-a-cutout-character"]
projects: ["character-walk"]
seo_title: "Rigging: Pivots, Poses & Expressions — AMS Academy"
seo_description: "Cutout character rig, pivots, parent chain, poses aur expressions — real chr_sample_01 data aur experiment ke saath."
updated: "2026-12-23"
---

# 2.2 — Rigging: Pivots, Poses & Expressions

> **Status:** ✅ ready · **Level:** Intermediate · **Track:** 02-2d-graphics-rigging · **Time:** ~25 min
> **Prereqs:** [1.1 Coordinates & Motion](../01-digital-foundations/01-coordinates-and-motion.md) · **Next:** [Pose a cutout character](../../tutorials/pose-a-cutout-character.md)
> **AMS files:** `src/rig2d.py`, `src/library.py`, `src/scenes/ad_scene.py`, `assets/library/chr_sample_01/{rig,poses}.json`
> **JSON:** `rig.asset/pose/expression/x/y/scale/rotation`, `rig.parts[]`, `rig.slots`, `rig.expressions`, `poses.*`

## Overview

**Rig** ek cutout character ka family tree hai: har part ka ek **parent**, ek **pivot** (joint)
aur ek **offset** hota hai. **Pose** batati hai kaunse joints kitne degrees ghumenge; **expression**
batati hai `brows / eyes / mouth` slots mein kaunsa variant lagega. `rig2d` in sab ko jodkar ek
frame banata hai, aur `ad_scene` ka `rig` element bas `asset`, `pose`, `expression` aur
`x / y / scale / rotation` deta hai.

## Science bridge

### Geometry: pivot ke around rotation

2D mein kisi point `(px, py)` ke around angle `θ` (degrees) se rotation:

```text
x' = px + cos θ·(x − px) − sin θ·(y − py)
y' = py + sin θ·(x − px) + cos θ·(y − py)
```

AMS ise **2×3 affine matrix** `(a, b, tx, c, d, ty)` mein store karta hai. Pivot ko offset
`(ox, oy)` par rakhne ke liye:

```text
local = T(ox, oy) · R(θ) · T(−px, −py)
a = cos θ      b = −sin θ      tx = ox − cos θ·px + sin θ·py
c = sin θ      d =  cos θ      ty = oy − sin θ·px − cos θ·py
```

Check: pivot `(px, py)` khud hamesha `(ox, oy)` par land karta hai — wahi joint hai jo nahi
hilta. `y` neeche ki taraf hai, isliye positive `θ` screen par **clockwise** ghumata hai.

**Numerical example — `head` in `present` pose:** pivot `(150, 330)`, `offset (160, 30)`,
`θ = −3°`:

```text
cos(−3°) = 0.99863,  sin(−3°) = −0.05234
tx = 160 − 0.99863×150 + (−0.05234)×330 = −7.065
ty =  30 − (−0.05234)×150 − 0.99863×330 = −291.697
local = (0.999, 0.052, −7.065, −0.052, 0.999, −291.697)
pivot (150, 330) → (160, 30) ✓
```

```demo
id: pivot-rotation
```

### Kinematics: parent chain (forward kinematics)

Har part ki world matrix `world(parent) · local(part)` hoti hai. Isliye **parent ghume to
child apne aap saath aata hai** — jaise shoulder ghume to forearm bhi ghumta hai. Isko
**forward kinematics** kehte hain: root se children tak rotations/offsets ko forward direction
mein compose kiya jaata hai. Inverse kinematics (ultimately haath se target pakadna) AMS ka
current 2D rig nahi karta — wo future/advanced topic hai.

## AMS concept

### `chr_sample_01` rig data

- **8 parts:** `torso` (root ke neeche), `head` (torso ke neeche), `hair_back` aur
  `hair_front` (head ke neeche), `upper_arm_l → forearm_l` aur `upper_arm_r → forearm_r`
  (torso ke neeche).
- **3 slots** (sab `head` ke children): `brows` (neutral / relaxed / raised), `eyes`
  (open / closed / happy), `mouth` (neutral / smile / open).
- **3 expressions:**

| Expression | brows | eyes | mouth |
|---|---|---|---|
| `neutral` | neutral | open | neutral |
| `smile` | relaxed | open | smile |
| `delight` | raised | happy | open |

- **3 poses** (`poses.json`):

| Pose | root rot | head | upper_arm_r | forearm_r | upper_arm_l | forearm_l | default expr |
|---|---|---|---|---|---|---|---|
| `neutral` | 0° | 0° | 0° | 0° | 0° | 0° | neutral |
| `present` | −1.5° | −3° | −58° | −34° | +8° | −10° | smile |
| `wave` | +1.5° | +3° | −138° | −28° | +6° | −8° | delight |

### Pose + expression resolution (`rig2d._entries`)

```text
pose = poses[pose_name]                       # nahi mila → RigError (available list ke saath)
expression = element.expression ya pose.expression (default "neutral")
picks = rig.expressions[expression]           # har slot ka variant
channels = pose.parts                         # {part_id: {rotation, offset?}}
part.rotation = channels[part_id].rotation (default 0)
part.offset   = base offset + channels[part_id].offset (default [0, 0])
root_rotation = pose.root.rotation (default 0)
```

- **Override:** pose `neutral` ke saath `expression: "delight"` bhi chalega — sirf face
  badlega, body neutral rahegi. `expression` blank chhodne par pose ka default expression lagta hai.
- **Slots** ki file `layers/<variant>.png` se aati hai, rotation 0; sab items `(z, order)` se
  sort hote hain.
- **Pose/expression keyframe-able nahi hain:** `_draw_rig` inhe element se ek hi baar padhta
  hai. Ek scene mein do poses dikhane ho to do rig elements (alag `start`/`end`) ya future
  pose-swap feature chahiye.

### Draw order (z)

`present` + `smile` ka order:

```text
hair_back(5) → upper_arm_l(8) → forearm_l(9) → torso(20) → head(30)
→ brows:relaxed(32) → eyes:open(33) → mouth:smile(34) → hair_front(36)
→ upper_arm_r(40) → forearm_r(41)
```

Right arm sabse upar hai, isliye wave karte waqt haath baalon ke saamne dikhta hai; left arm
torso ke peeche hai.

### Wave pose ka chain (verified)

```text
upper_arm_r: rotation −138° about pivot (48, 32)
             offset = torso pivot (160, 440) + (118, −378) = (278, 62)
             pivot world = (118.0, −378.0)          # shoulder rig space mein fix
forearm_r  : rotation −28°  about pivot (42, 26)
             offset = upper_arm_r pivot (48, 32) + (0, 212) = (48, 244)
             pivot world = (259.9, −535.5)          # elbow shoulder se upar-right
total orientation (rig space) ≈ −138° + (−28°) = −166°
canvas par pose root rotation +1.5° add hokar ≈ −164.5°
```

### Character extents aur `x, y` ka matlab

Extents **root ke relative**, `scale 1.0`, pose root rotation included (design px):

| Pose | Left | Top | Right | Bottom | Width × Height | Kya badla |
|---|---|---|---|---|---|---|
| `neutral` | −152 | −731 | 160 | 81 | 312 × 812 | arms neeche |
| `present` | −182 | −731 | 538 | 83 | 720 × 814 | right arm right side faila |
| `wave` | −166 | −768 | 360 | 77 | 526 × 845 | right hand upar, right 360 |

Root **torso bottom centre** par hai, isliye `rig.x, rig.y` root ki jagah hai — top-left
nahi. Pilot project `character-walk.json` mein root `(100…500, 1770)`, scale 1.0, `present`:
top `1770 − 731 = 1039`, bottom `1770 + 83 = 1853`; `x = 500` par right edge
`500 + 538 = 1038` — frame ke andar.

### `ad_scene` rig element (`_draw_rig`)

```text
x_canvas = ox + x × canvas_scale          (default x 540)
y_canvas = oy + y × canvas_scale          (default y 1700)
scale_eff = scale × canvas_scale          (default scale 1.55)
rotation  = element.rotation (default 0) + pose.root.rotation   (rig2d Pass 2)
opacity   = alpha(t) = window(t) × opacity(t)
pose      = element.pose ya "neutral"
expression = element.expression ya None → pose default
```

## JSON reference

Full index: [json-index.json](../../../json-index.json).

### `ad_scene` rig element

| Property | Type | Default | Rule | Matlab |
|---|---|---|---|---|
| `asset` | string | required | library asset id / folder | `chr_sample_01` |
| `pose` | string | `"neutral"` | `poses.json` mein ho | Body pose |
| `expression` | string | pose ka default | `rig.json expressions` mein ho | Face override |
| `x`, `y` | number | `540`, `1700` | design px | Root (torso bottom centre) |
| `scale` | number | `1.55` | > 0 | Size multiplier (canvas scale alag) |
| `rotation` | number (deg) | `0.0` | any | Root tilt; pose root rotation add hota hai |

### `rig.json` / `poses.json`

| Property | Type | Rule | Matlab |
|---|---|---|---|
| `rig.parts[].id`, `parent`, `file` | string | unique id; parent `"root"` ya part; file exist | Part aur uska kinematic parent |
| `rig.parts[].pivot`, `offset` | `[x, y]` | numbers | Joint (layer px) + parent pivot se translation |
| `rig.parts[].z` | number | any | Draw order (chhota pehle) |
| `rig.slots.<name>.variants.<variant>.file` | string | file exist | Swap-able layer PNG |
| `rig.expressions.<expr>` | object | `{slot: variant}` valid | Expression → slot picks |
| `poses.poses.<pose>.expression` | string | optional, valid | Default expression |
| `poses.poses.<pose>.root.rotation` | number | optional, default 0 | Root extra rotation |
| `poses.poses.<pose>.parts.<id>.rotation` | number (deg) | optional, default 0 | Joint rotation |
| `poses.poses.<pose>.parts.<id>.offset` | `[x, y]` | optional | Extra translation |

## Experiment

**PowerShell** (read-only; `rig2d` direct use):

```powershell
Set-Location "C:\abundance india\abundance-motion-studio"
$py = "custom_clips\02_copper_current\.venv\Scripts\python.exe"
@'
import sys
sys.path.insert(0, "src")
import rig2d, library

asset = library.validate_asset("assets/library/chr_sample_01")
items, root_rot, expr = rig2d._entries(asset, "wave", None)
by_id = {it["id"]: it for it in items}

def world_of(pid):
    it = by_id[pid]
    parent = it["parent"]
    pp = (0.0, 0.0) if parent == "root" else tuple(by_id[parent]["pivot"])
    off = (pp[0] + it["offset"][0], pp[1] + it["offset"][1])
    local = rig2d._local_matrix(it["rotation"], it["pivot"], off)
    return local if parent == "root" else rig2d._compose(world_of(parent), local)

for pid in ("upper_arm_r", "forearm_r"):
    m = world_of(pid)
    px, py = by_id[pid]["pivot"]
    print(pid, "rot", by_id[pid]["rotation"],
          "pivot world", (round(m[0]*px + m[1]*py + m[2], 1), round(m[3]*px + m[4]*py + m[5], 1)))

for pose in ("neutral", "present", "wave"):
    img = rig2d.render("assets/library/chr_sample_01", pose=pose,
                       transform={"x": 540, "y": 1800, "scale": 1.0}, canvas_size=(1400, 2400))
    bb = img.getchannel("A").getbbox()
    print(pose, "extent:", (bb[0]-540, bb[1]-1800, bb[2]-540, bb[3]-1800))

try:
    rig2d.render("assets/library/chr_sample_01", pose="dance")
except rig2d.RigError as exc:
    print("unknown pose ->", exc)
'@ | & $py -
```

**Expected output (verified 23 Dec 2026):**

```text
upper_arm_r rot -138.0 pivot world (118.0, -378.0)
forearm_r rot -28.0 pivot world (259.9, -535.5)
neutral extent: (-152, -731, 160, 81)
present extent: (-182, -731, 538, 83)
wave extent: (-166, -768, 360, 77)
unknown pose -> Unknown pose 'dance'; available: ['neutral', 'present', 'wave']
```

**Kyun aisa aaya:**

- `world_of` wahi chain hai jo `rig2d.render` andar use karta hai: parent pivot + offset →
  local matrix → parent world ke saath compose.
- Shoulder pivot rotation ke baad bhi `(118, −378)` par rehta hai (joint fix); elbow
  `(259.9, −535.5)` par chala jaata hai.
- Extents alpha channel ke bounding box se nikle: `wave` ka top `−768` (neutral se 37 px
  upar) aur right `360`; `present` ka right `538`.
- Galat pose par `_entries` saaf `RigError` deta hai jisme available poses ki list hoti hai.

## Creation project

- Tutorial: [Pose a cutout character in Studio](../../tutorials/pose-a-cutout-character.md) —
  `pose` / `expression` dropdowns, blank expression ka matlab, aur video blocks.
- Project: [Character Walk Across Frame](../../projects/character-walk.md) — isi rig ko
  `present` / `smile` se use karta hai; practice challenge mein `wave` / `delight` try karo.
- Rig files: `assets/library/chr_sample_01/rig.json`, `poses.json`, `identity.json`, `layers/`.

## Troubleshooting

| Galti | Kya hota hai | Fix |
|---|---|---|
| Pose/expression spelling galat | `RigError: Unknown pose/expression '…'; available: […]` | Error ki list dekho |
| `x, y` ko character ka centre samajhna | Character frame se bahar/upar lagta hai | `x, y` root hai; extents table se adjust karo |
| `scale` bahut bada | Character crop ho jaata hai | `top = y − 768 × scale` (wave) se check karo |
| Pose ka default expression bhool jaana | `present` par neutral face expect karke `smile` milta hai | Explicit `"expression": "neutral"` do, ya Studio mein blank chhodo |
| `rig.rotation` ko pose ka replacement samajhna | Total tilt `rotation + pose.root.rotation` hota hai | Dono add hote hain |
| Pose ko keyframe karna | JSON keyframe ignore; pose static rahegi | Do rig elements ya future pose-swap |
| Cycle banana (`head → torso → head`) | `Cycle in rig parents at …` | Parent chain root tak aani chahiye |
| Naya part/slot add karke `z`, `pivot`, `offset` na dena | Validation error | Har part/slot ko teeno do |

## Sources

- AMS code (accessed 2026-12-23): `src/rig2d.py` (`_local_matrix` 29–34, `_root_matrix`
  37–41, `_compose` 44–49, `_entries` 81–113, `render` 167–234); `src/scenes/ad_scene.py`
  (`_draw_rig` 313–332); `src/library.py` (`validate_rig` 131–190, `validate_poses` 193–219).
- Rig data: `assets/library/chr_sample_01/rig.json`, `poses.json`, `identity.json`.
- Verified experiment output (23 Dec 2026) — is lesson ke `## Experiment` mein embedded.
