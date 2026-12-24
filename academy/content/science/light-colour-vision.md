---
id: "science-light-colour-vision"
slug: "light-colour-vision"
title: "Light, Colour & Vision: Pixels se Screen tak"
type: "science"
level: "beginner"
track: "cross-track"
status: "ready"
minutes: 15
lessons: ["1.1"]
projects: ["character-walk"]
reviewed_on: "2026-12-23"
evidence: "mixed"
sources_count: 6
seo_title: "Light, Colour & Vision — AMS Academy Science Bridge"
seo_description: "Light, trichromatic vision, sRGB vs linear light, luminance aur contrast — formulas, worked example, AMS connection aur cited sources."
updated: "2026-12-23"
---

# Light, Colour & Vision: Pixels se Screen tak

> **Status:** ✅ ready · **Level:** Beginner · **Type:** Science bridge · **Reviewed:** 2026-12-23
> **Time:** ~15 min · **Evidence:** mixed (`established` + `standard` + implementation notes)
> **Linked lesson:** [1.1 Coordinates & Motion](../lessons/01-digital-foundations/01-coordinates-and-motion.md) ·
> **Project:** [Character Walk](../projects/character-walk.md)

## Overview

Screen par jo "colour" dikhta hai wo teen alag-alag cheezon ka result hai: (1) light ki
physical wavelength/energy, (2) aankh aur brain ka colour perception, aur (3) display ka
RGB electronics. AMS mein hum `#D6A84E` jaisi hex values, `grade`, `scrims` aur text contrast
use karte hain — inka science samajhne se decisions aise nahi hote ki "number badha diya",
balki reason ke saath hote hain.

## Science

### 1. Light aur visible spectrum

- **Light** electromagnetic radiation hai — oscillating electric aur magnetic fields jo
  space mein travel karte hain. Visible light is spectrum ka chhota hissa hai: commonly
  **~380–750 nm** wavelength (exact boundaries intensity aur individual par depend karte hain).
- Different wavelengths different cone responses excite karte hain; lekin **colour light ka
  akela property nahi hai** — wo light, object reflectance, aankh aur brain ke interaction se
  banta hai. Isliye "colour = sirf wavelength" ek simplification hai.

### 2. Human colour vision (trichromatic + opponent)

- **Retina** mein do main photoreceptor types hain: **rods** (low light, brightness, colour
  nahi) aur **cones** (bright light, colour).
- Humans **trichromatic** hain — teen cone types: **S** (short, peak ~420–440 nm), **M**
  (medium, ~530–540 nm), **L** (long, ~560–570 nm). Inhe loosely "blue, green, red" cones
  kehte hain, par peaks ko exact primary colours mat samjho.
- Cone signals brain mein **opponent channels** (red–green, blue–yellow, light–dark) mein
  compare hote hain. Isliye colour vision ka modern description **two-stage**: trichromatic
  receptors + opponent processing.
- **Magenta** ka koi single wavelength nahi hota — ye red aur blue ka combination hai jo
  brain "purple" jaisa interpret karta hai. Ye dikhata hai ki colour perception constructive hai.
- **Caveat:** colour perception individual (colour vision deficiency, age), lighting aur
  display par vary karta hai. RGB values "universal human colour" nahi hain.

### 3. Additive RGB (screens)

- Displays ke pixels mein **R, G, B subpixels** hote hain jo light add karte hain — isliye
  **additive** mixing:

```text
R + G = yellow      G + B = cyan      R + B = magenta      R + G + B = white (display ke primaries par)
```

- Paint/pigment mixing **subtractive** hoti hai (cyan/magenta/yellow) — RGB ko paint mixing
  se compare mat karo.
- AMS `#RRGGBB` mein har channel 8-bit hai (`0..255`): `256³ = 16,777,216` combinations.
  sRGB gamut human colour vision ka subset hai; kuch saturated colours screen par reproduce
  nahi ho sakte.

### 4. sRGB: encoded values ≠ linear light

8-bit sRGB values **nonlinear** hain (approx gamma 2.2). Exact sRGB decode (IEC 61966-2-1):

```text
c = v / 255
c_lin = c / 12.92                         if c ≤ 0.04045
      = ((c + 0.055) / 1.055) ^ 2.4       otherwise
```

- **Kyun?** Dark tones mein human eye zyada sensitive hai; nonlinear encoding 8-bit codes ko
  perceptual lightness ke hisaab se baantti hai, isliye banding kam hoti hai.
- Iska matlab: `v = 128` (mid-grey) linear light mein **21.59%** hai, 50% nahi. Do sRGB
  colours ko physically add/multiply karna ho to pehle linearize karna padta hai.

### 5. Luminance, luma aur contrast

- **Relative luminance** (linear light, WCAG 2.2 / BT.709 coefficients):

```text
Y = 0.2126·R_lin + 0.7152·G_lin + 0.0722·B_lin          # 0..1
```

- **Contrast ratio** (WCAG):

```text
ratio = (Y_lighter + 0.05) / (Y_darker + 0.05)          # 1:1 se 21:1
```

- WCAG 2.2 **AA**: normal text ≥ **4.5:1**, large text (≥ 18 pt regular / 14 pt bold,
  approx 24 px / 18.66 px CSS) ≥ **3:1**. **AAA**: 7:1 / 4.5:1.
- **Luma ≠ luminance:** video luma (`Y'`) gamma-encoded R'G'B' par defined hota hai. Pillow
  ka 8-bit `L` mode ITU-R 601-2 luma use karta hai: `L = 0.299·R + 0.587·G + 0.114·B`
  (yahan R,G,B 0..255 encoded values hain). Isliye luma aur linear-light luminance ke numbers
  alag aate hain.
- WCAG contrast ek **specified accessibility metric** hai — ye readability ka useful proxy
  hai, par poori human perception (font, size, glare, colour deficiency) ko cover nahi karta.

```demo
id: contrast-check
```

## Worked example

**Example 1 — Antique gold `#D6A84E` = (214, 168, 78):**

```text
R: c = 214/255 = 0.8392 → c_lin = ((0.8392+0.055)/1.055)^2.4 = 0.6724
G: c = 168/255 = 0.6588 → c_lin = 0.3916
B: c =  78/255 = 0.3059 → c_lin = 0.0762
Y = 0.2126×0.6724 + 0.7152×0.3916 + 0.0722×0.0762 = 0.4285
```

**Example 2 — contrast vs espresso `#141110` = (20, 17, 16), Y = 0.0059:**

```text
Ivory  #F5EEDD : Y = 0.8578 → (0.8578 + 0.05)/(0.0059 + 0.05) = 16.25:1   ✓ AAA
Gold   #D6A84E : Y = 0.4285 → (0.4285 + 0.05)/(0.0059 + 0.05) =  8.56:1   ✓ AAA
Subcopy #EAD9C2: Y = 0.7101 → 13.61:1                                      ✓ AAA
Muted  #B9A58E : Y = 0.3918 →  7.91:1                                      ✓ AAA
Grey   (128,128,128): Y = 0.2159 → 4.76:1                                  ✓ AA (normal text)
```

**Example 3 — mid-grey 128:** `c = 128/255 = 0.5020` → `c_lin = ((0.5020+0.055)/1.055)^2.4
= 0.2159` → linear light mein **21.6%**, 50% nahi. Isliye "128 = half brightness" galat intuition hai.

**Pilot project ka background:** gradient top `#1B1411` se bottom `#0D0B0A` hai (brand
espresso se thoda alag). Ivory ka contrast top par **15.72:1**, bottom par **16.98:1**; gold
ka top par **8.29:1**, bottom par **8.95:1** — dono WCAG AA/AAA se upar. Photo par text
rakhte waqt actual pixels par check karo, kyunki photo bright ho sakti hai.

## AMS connection

| AMS jagah | Kya karta hai | Science connection |
|---|---|---|
| `brand.background/foreground/accent` | Hex palette (`#141110`, `#F5EEDD`, `#D6A84E`) | 8-bit sRGB values; contrast calculation ka base |
| `ad_scene._rgb` | `ImageColor.getrgb` se hex → `(R, G, B)` | sRGB code values, linear light nahi |
| `ad_scene._grade` | Per-channel LUT: `exposure × gain`, contrast around `0.5`, temperature gains `(1+0.12T, 1+0.02T, 1−0.14T)`, phir Pillow `Color.enhance(saturation)` | Aesthetic grading **sRGB values par direct**; physically linear-light exposure nahi |
| `ad_scene._background` | Top→bottom gradient | Har row ka sRGB linear ramp |
| `ad_scene._draw_photo` | Grade + grain + vignette + scrims + mask | Text readability ke liye contrast badhana |
| `photo.grade.temperature` | `+` warm (R↑, B↓), `−` cool (R↓, B↑) | Colour-temperature *look*; calibrated Kelvin white balance nahi |
| `photo.grade.saturation` | `0` = grey (luma), `1` = original, `>1` = vibrant | Pillow luma blend; BT.601 luma weights |
| `encoder.py` (`yuv420p`) | RGB → YUV 4:2:0, H.264 | Chroma subsampling se colour thoda shift ho sakta hai; preview PNG vs MP4 mein subtle farq |

**Aesthetic vs physical:** AMS ka grade fast aur predictable hai, par physically exact light
simulation ke liye pehle sRGB → linear convert karna padega (aur phir linear operations,
phir encode). Aaj AMS aisa nahi karta — ye note samajhne ke liye hai, current behaviour ka
description nahi.

## Evidence

| Claim | Level | Note |
|---|---|---|
| Light electromagnetic radiation hai; visible range approx 380–750 nm | `established` | Boundaries intensity/individual par depend karte hain |
| Retina mein rods (low light) aur cones (colour) hote hain; three cone types S/M/L | `established` | Peaks approximate; CVRL fundamentals |
| Colour vision mein trichromatic receptors + opponent processing dono contribute karte hain | `established` / `model` | Modern two-stage account; individual variation |
| Displays additive RGB subpixels se colour banate hain | `established` / `standard` | Primaries display par depend karte hain |
| sRGB transfer function piecewise hai (approx gamma 2.2) | `standard` | IEC 61966-2-1 |
| Relative luminance coefficients 0.2126 / 0.7152 / 0.0722 | `standard` | ITU-R BT.709 / WCAG 2.2 |
| Pillow 8-bit `L` luma weights 0.299 / 0.587 / 0.114 | `standard` (BT.601) + implementation | Pillow `ImageEnhance.Color` isi luma se blend karta hai |
| WCAG AA contrast 4.5:1 normal, 3:1 large | `standard` | WCAG 2.2 |
| AMS `temperature` warm/cool gains | implementation / aesthetic | Physical Kelvin colour temperature nahi |
| Magenta ka single wavelength nahi hota | `established` | Line of purples / non-spectral colour |

## Experiment

**PowerShell** (Python stdlib only; kuch modify nahi hota):

```powershell
Set-Location "C:\abundance india\abundance-motion-studio"
$py = "custom_clips\02_copper_current\.venv\Scripts\python.exe"
@'
def srgb_to_linear(v):
    c = v / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

def luminance(rgb):
    r, g, b = (srgb_to_linear(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b

def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)

palette = {
    "espresso": (20, 17, 16), "ivory": (245, 238, 221),
    "gold": (214, 168, 78), "subcopy": (234, 217, 194),
    "muted": (185, 165, 142), "grey128": (128, 128, 128),
}
for name, rgb in palette.items():
    lin = tuple(round(srgb_to_linear(v), 4) for v in rgb)
    print(f"{name:8} linear={lin} Y={luminance(rgb):.4f}")
for name in ("ivory", "gold", "subcopy", "muted", "grey128"):
    print(f"{name:8} contrast vs espresso = {contrast(palette[name], palette['espresso']):.2f}:1")
print("sRGB 128 -> linear", round(srgb_to_linear(128), 4))
print("Pillow luma of gold:", round(0.299*214 + 0.587*168 + 0.114*78, 2))
'@ | & $py -
```

**Expected output (verified 23 Dec 2026):**

```text
espresso linear=(0.007, 0.0056, 0.0052) Y=0.0059
ivory    linear=(0.9131, 0.855, 0.7231) Y=0.8578
gold     linear=(0.6724, 0.3916, 0.0762) Y=0.4285
subcopy  linear=(0.8228, 0.6939, 0.5395) Y=0.7101
muted    linear=(0.4851, 0.3763, 0.2705) Y=0.3918
grey128  linear=(0.2159, 0.2159, 0.2159) Y=0.2159
ivory    contrast vs espresso = 16.25:1
gold     contrast vs espresso = 8.56:1
subcopy  contrast vs espresso = 13.61:1
muted    contrast vs espresso = 7.91:1
grey128  contrast vs espresso = 4.76:1
sRGB 128 -> linear 0.2159
Pillow luma of gold: 171.49
```

**Kyun aisa aaya:**

- Har channel pehle sRGB decode se linear light mein gaya; `Y` BT.709 weights se nikla.
- Contrast ratio mein `+0.05` flare/offset term hai (WCAG definition), isliye max 21:1 hota hai.
- `grey128` ka linear 0.2159 dikhata hai ki 8-bit midpoint linear midpoint nahi hai.
- Gold ka Pillow luma `171.49` BT.601 weights se aaya — linear-light luminance `Y = 0.4285`
  se alag number hai (dono ka matlab alag hai).
- **Try:** apna favourite hex daalo aur contrast check karo; 4.5:1 se neeche ho to text
  colour/background ya scrim badlo.

## Creation project

[Character Walk Across Frame](../projects/character-walk.md) mein ivory title, gold kicker,
subcopy aur muted footer dark gradient par hain — upar ke ratios (15.72–16.98:1 ivory,
8.29–8.95:1 gold) batate hain kyun ye readable hain. Aap text colour badal kar khud contrast
check kar sakte ho; photo par text rakhte waqt `scrims` se background dark karke ratio badhao.

Related path: [First Pixels](../paths/foundations-01.md).

## Sources

1. IEC — *IEC 61966-2-1:1999 Multimedia systems and equipment — Colour measurement and
   management — Part 2-1: Colour management — Default RGB colour space — sRGB* (1999, amended
   2003). <https://webstore.iec.ch/en/publication/6168> (accessed 2026-12-23).
2. ITU — *Recommendation ITU-R BT.709-6: Parameter values for the HDTV standard for the
   production and international exchange of programmes* (2015).
   <https://www.itu.int/rec/R-REC-BT.709/en> (accessed 2026-12-23).
3. W3C — *Web Content Accessibility Guidelines (WCAG) 2.2* (2023), "Relative luminance" and
   "Contrast ratio" definitions. <https://www.w3.org/TR/WCAG22/#dfn-relative-luminance>
   (accessed 2026-12-23).
4. Colour & Vision Research Laboratory (CVRL), University College London — *Cone fundamentals
   and colour vision data*. <https://www.cvrl.org/> (accessed 2026-12-23).
5. OpenStax — *Anatomy and Physiology 2e*, "14.1 Sensory Perception" (2022).
   <https://openstax.org/books/anatomy-and-physiology-2e/pages/14-1-sensory-perception>
   (accessed 2026-12-23).
6. Pillow documentation — *ImageEnhance* and `Image.convert` (`L` mode luma).
   <https://pillow.readthedocs.io/en/stable/reference/ImageEnhance.html> (accessed 2026-12-23).

## Troubleshooting

| Galti | Kya hota hai | Fix |
|---|---|---|
| sRGB 128 ko 50% linear light samajhna | Exposure math galat | Pehle sRGB decode karo: 128 → 0.2159 linear |
| `temperature` ko Kelvin white balance samajhna | Look tool ko physical calibration samajhna | AMS temperature aesthetic gains hai; exact white balance ke liye linear pipeline chahiye |
| Contrast sirf brand background par check karna | Photo/gradient par text kam readable ho sakta hai | Actual rendered background pixels par contrast check karo; scrim use karo |
| RGB aur CMYK/paint mixing mix karna | Colours galat predict hote hain | Screen additive RGB; print subtractive CMYK |
| Hex mein `#` bhool jaana | AMS fallback colour use kar sakta hai | `"#D6A84E"` likho |
| WCAG ratio ko "kitna sundar dikhega" ka score samajhna | Readability aur aesthetics confuse | Ratio accessibility threshold hai; font/size/mood alag decisions hain |
