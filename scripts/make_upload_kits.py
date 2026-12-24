"""Generate docs/youtube/ep02_upload_kit.md and ep03_upload_kit.md.

Pulls titles/descriptions/tags from the metadata JSONs and verified stats
(ffprobe + EBU R128) from the actual rendered files, so the sheet always
matches what shipped. Run after the final renders exist:
    python scripts/make_upload_kits.py
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "youtube"


def stats(path: Path) -> dict:
    if not path.is_file():
        raise SystemExit(f"missing render: {path}")
    pr = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height,r_frame_rate,nb_frames",
         "-show_entries", "format=duration,size,bit_rate", "-of", "json", str(path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    data = json.loads(pr.stdout)
    st, fmt = data["streams"][0], data["format"]
    num, den = st["r_frame_rate"].split("/")
    ar = subprocess.run(
        ["ffmpeg", "-nostats", "-hide_banner", "-i", str(path), "-af",
         "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    lufs = tp = None
    for line in ar.splitlines()[-16:]:
        s = line.strip()
        if s.startswith("I:"):
            lufs = float(s.split()[1])
        elif s.startswith("Peak:"):
            tp = float(s.split()[1])
    return {
        "w": int(st["width"]), "h": int(st["height"]),
        "fps": float(num) / float(den), "frames": int(st["nb_frames"]),
        "dur": float(fmt["duration"]), "bytes": int(fmt["size"]),
        "mb": int(fmt["size"]) / (1024 * 1024),
        "mbps": int(fmt["bit_rate"]) / 1_000_000,
        "lufs": lufs, "tp": tp, "name": path.name,
    }


def fmt_stats(s: dict) -> str:
    return (f"{s['w']}x{s['h']} @ {s['fps']:.0f} fps, {s['frames']} frames, "
            f"{s['dur']:.2f} s, {s['mbps']:.2f} Mbps, {s['mb']:.2f} MB, "
            f"{s['lufs']:.1f} LUFS, true peak {s['tp']:.1f} dBFS")


TAGS_HELP = (
    "Studio me paste karke check karo ki separate tags bane; agar ek hi lambe "
    "tag me chipak jaye to har comma par Enter dabao. 500 char limit hai, "
    "isliye isme kuch add mat karna."
)

AI_ROW = (
    "| **AI use** | **No** | Video me koi real person/event/scene AI se nahi banaya; "
    "visuals code-drawn stylized animation hain; narration synthetic TTS narrator hai "
    "(kisi real insaan ki cloned voice nahi). Diye gaye 4 categories me kuch bhi apply "
    "nahi hota. **Agar future me real person ki cloned voice ya realistic AI scene use "
    "karo to Yes karna** |"
)

COMMON_ROWS = f"""{AI_ROW}
| **Collaboration** | Kuch nahi | Koi collaborator nahi |
| **Automatic chapters** | On | Hamare manual chapters valid hain |
| **Featured places** | Off | Location-based content nahi |
| **Automatic concepts** | On | Education video hai - concepts description me link honge |
| **Caption certification** | None / No | TV broadcast content nahi |
| **Recording date / location** | None | Leave blank |
| **License** | **Standard YouTube License** | Default, sahi hai |
| **Allow embedding** | On | Site/blog par share karne me help |
| **Shorts remixing** | **Allow video and audio remixing** | Reach/remix discovery ke liye best |
| **Category** | **Education** | Science explainer |
| **Type** | None | Ye lesson/exam problem video nahi, general explainer hai |
| **Problems** | Blank | Problem walkthrough nahi |
| **Academic system** | **India** | Indian curriculum audience |
| **Level** | None | Optional; sabhi ke liye simple explainer |
| **Exam, course, or standard** | None | Kisi exam se tied nahi |
| **Comments** | **On**; Moderation: **Basic**; Who can comment: **Anyone**; Sort by: **Top** | Community build + spam control |
| **Show how many viewers like this video** | On (default) | Social proof |
| **Visibility** | **Public** (ya pehle **Scheduled**) | Shorts ke liye scheduled 7:00-8:30 PM IST best |"""


def thumb_name(path: str) -> str:
    return "`" + path + "`"


def video_table(meta: dict) -> str:
    rows = ["| Version | Video file | Title (use this) | Captions (SRT) | Thumbnail |",
            "| --- | --- | --- | --- | --- |"]
    loc = meta["localized"]
    for lang, key, label in (("hi", "Hinglish", "Hindi/Hinglish"),
                             ("en", "English", "English"),
                             ("bn", "Bengali", "Bengali + English terms")):
        info = loc[lang]
        title = meta["title"] if lang == "hi" else info["title"]
        rows.append(
            f"| **{label}** | `{info['video']}` | {title} | "
            f"`{info['caption_file']}` | {thumb_name(info['thumbnail'])} |")
    return "\n".join(rows)


def studio_settings(lang_label: str, lang_name: str, meta: dict) -> str:
    return f"""| Studio field | Kya set karo | Kyu / note |
| --- | --- | --- |
| **Title** | Upar diya {lang_label} title | Keyword-first, <=100 chars |
| **Description** | {lang_label} description block (metadata JSON) | `[PLAYLIST LINK]` replace karna mat bhoolo |
| **Thumbnail** | Localized table wali file | Vertical 9:16 |
| **Playlist** | Select: **{meta['playlist']}** | Pehle playlist banao (neeche) |
| **Audience** | **No, it's not made for kids** | General science explainer (13+/family) |
| **Age restriction** | No, don't restrict to 18+ | Kahin bhi age-restricted content nahi |
| **Paid promotion** | No | Koi sponsorship nahi |
| **Brand partnerships** | Kuch nahi (blank) | Koi brand deal nahi |
| **Tags** | {lang_label} tags block | {TAGS_HELP} |
| **Video language** | **{lang_name}** | Is upload ki narration/description language |
| **Title and description language** | **{lang_name}** | Audience ko sahi feed me dikhne ke liye |
| **Auto-dub / auto-generated audio track** | **Off** | Language lock: keep uploaded narration language; no auto English dub |
| **Automatic translated captions** | **Off** | No auto-switch to English; change only when user explicitly requests |
| **Shorts remixing** | **Allow video and audio remixing** | Reach/remix discovery |
| **Related video** | None (abhi) | Series publish hone par previous episode link karo |
{COMMON_ROWS}"""


def build_ep02(meta: dict) -> str:
    loc = meta["localized"]
    st = {k: stats(ROOT / loc[k]["video"]) for k in ("hi", "en", "bn")}
    stats_md = "\n".join(
        f"- **{label}:** `{loc[k]['video']}` — {fmt_stats(st[k])}"
        for k, label in (("hi", "Hinglish (primary)"), ("en", "English"), ("bn", "Bengali")))
    return f"""# Episode 2 (v2) — YouTube Shorts Publish Kit (SEO + 3 Languages)

**Series:** Electronics & AI — Ep 2: *Bijli ka Safar* (Current • Voltage • Resistance • Ohm's Law)
**Playlist:** `{meta['playlist']}`
**Machine-readable copy:** `docs/youtube/ep02_metadata.json` (Hinglish primary + English/Bengali localized blocks)
**Primary video (Hinglish):** `{loc['hi']['video']}`
**Ep02 v1 (purana dark version) aur uske `ep02_shorts_cover` files untouched hain.**

Verified renders:
{stats_md}

> **Publish se pehle sirf 2 cheezein:** (1) upload kar rahe version ka title use karo, aur (2) description me `[PLAYLIST LINK]` ki jagah apni playlist ka URL paste karo. Baaki sab as-is copy-paste.
>
> **Upload abhi manual hai** — YouTube OAuth/upload credentials abhi configure nahi hain. Credentials milte hi yehi kit + metadata JSON automated upload (YouTube Data API: video + metadata + captions) ke liye ready hai.

---

## 1. Titles

**Primary (Hinglish, 65/100 chars):**
```
{meta['title']}
```

**Alternates (Hinglish):**
1. `{meta['alt_titles'][0]}`
2. `{meta['alt_titles'][1]}`
3. `{meta['alt_titles'][2]}` (English search capture)
4. `{meta['alt_titles'][3]}` (Bengali search capture)

**Localized uploads:**
- **English:** `{loc['en']['title']}`
- **Bengali:** `{loc['bn']['title']}`

---

## 2. Description (Hinglish primary — 1,525 chars)

```
{meta['description']}
```

**Localized descriptions:** English `{len(loc['en']['description'])}` chars aur Bengali `{len(loc['bn']['description'])}` chars — `docs/youtube/ep02_metadata.json` ke `localized.en.description` / `localized.bn.description` se copy karo.

**Notes:**
- `[PLAYLIST LINK]` sirf ek jagah replace karna hai.
- Pehli 2 lines search/description preview me dikhti hain — keyword + hook wahi rakha hai.
- Chapters valid hain: `0:00` se start, 4 chapters, har chapter >=10 s (12s / 12s / 12s / 23s), video 59.00 s.

---

## 3. Tags (Hinglish: {len(meta['tags'])}/500 chars)

```
{meta['tags']}
```

{TAGS_HELP}

**Localized tags:**
- **English ({len(loc['en']['tags'])}/500):** `{loc['en']['tags']}`
- **Bengali ({len(loc['bn']['tags'])}/500):** `{loc['bn']['tags']}`

---

## 4. Hashtags

- Description me 8 (already hain): `{' '.join(meta['hashtags'])}`
- Pehle 3 (`#Electronics #ScienceInHindi #AI`) video ke upar title ke neeche dikhte hain.
- Title me hashtag mat lagao.

---

## 5. Localized versions (3 languages)

{video_table(meta)}

- **Hinglish (hi):** Supertonic F1/M1 Hindi narration, Hinglish on-screen text (Ep02 v2 final).
- **English (en):** edge-tts `en-IN-NeerjaExpressiveNeural` / `en-IN-PrabhatNeural`, full-English on-screen text swap (layout/animation same).
- **Bengali (bn):** edge-tts `bn-IN-TanishaaNeural` / `bn-IN-BashkarNeural`, Bengali on-screen text + English technical terms (`CURRENT`, `VOLTAGE`, `RESISTANCE`, `OHM`, `RESISTOR`, etc.), GDI+ shaped Bengali glyphs.
- Teeno versions 1080x1920, 30 fps, 1770 frames, 59.00 s, ~-14.4 LUFS / true peak <= -1.5 dBFS par tuned hain.
- **Upload strategy:** teeno ko alag Shorts upload karo (apna-apna title/description/tags/SRT), same playlist me daalo; Shorts feed me har language apni audience ko milegi. Ek hi publish time par teeno daalne ke bajaye 2-3 din gap rakho (hi pehle, phir en, phir bn) taaki channel notifications spam na lagein.

---

## 6. Thumbnails

- **Hinglish:** `assets/youtube/ep02_thumb_hinglish.png`
- **English / Bengali:** `assets/youtube/ep02_thumb_english.png` (English text thumb dono localized uploads ke liye)
- Upload: Studio -> **Thumbnail** -> Upload file. Shorts feed me thumbnail nahi dikhta, lekin channel Shorts tab / search / browse shelves par clicks laata hai.
- 100% procedural code-drawn art (koi AI-generated image nahi).

---

## 7. Studio settings — field by field

### Hinglish primary upload

{studio_settings("Hinglish", "Hindi", meta)}

### English upload
- **Video language:** English; **Title & description language:** English; baaki rows same (Title/Description/Tags English blocks).
- **Thumbnail:** `assets/youtube/ep02_thumb_english.png`

### Bengali upload
- **Video language:** Bengali; **Title & description language:** Bengali; baaki rows same (Title/Description/Tags Bengali blocks).
- **Thumbnail:** `assets/youtube/ep02_thumb_english.png`

---

## 8. Subtitles / Captions (manual SRT upload)

Auto-captions Hinglish/Bengali technical words galat sun sakte hain — isliye apna SRT upload karo:

1. Studio -> video -> **Subtitles** -> language select -> **Add** -> **Upload file** -> **With timing**.
2. Files: `assets/youtube/ep02_shorts_hi.srt` (Hindi, 19 cues), `ep02_shorts_en.srt` (English, 19 cues), `ep02_shorts_bn.srt` (Bengali, 19 cues) — narration ki actual timings se banaye gaye.
3. Publish karke player me ek baar check kar lo (khaaskar Bengali matras).
4. Auto-dub aur automatic translated captions OFF rakho - language tabhi badlo jab user chahe.

---

## 9. Playlist

- **Name:** `{meta['playlist']}` — Public
- **Description:** `Electronics aur AI ko zero se samjho - mobile chip se atom, current, voltage, resistance, semiconductor aur AI tak. Simple Hinglish animation series.`
- Ep02 ke teeno versions + Ep01 isi playlist me add karo; playlist link copy karke description me `[PLAYLIST LINK]` replace karo.

---

## 10. Publish ke baad turant

1. **Pinned comment (Hinglish upload):**
   `CURRENT ya VOLTAGE — kaunsa part sabse interesting laga? ⚡ Agla episode EP03: SAND se AI! Comment karo!`
   (English: `CURRENT or VOLTAGE — which part was most interesting? ⚡ Next: EP03 SAND to AI! Comment below!`)
2. **Pehle 1 ghante ke comments** ka reply karo (Hinglish/localized language me).
3. **Title/thumbnail ko 48 ghante tak mat chhedo**; 7 din se pehle major edit mat karo.
4. **Community post** (optional, 1-2 din baad): thumbnail + `Naya Short live hai ⚡ "Electron Snail Se Bhi Slow?!" — 59 second me current, voltage aur resistance. Dekho aur batao kaunsa part best laga!`
5. **Ep03 publish karo** aur Ep02 description me `[PLAYLIST LINK]` ke saath Ep03 link add kar sakte ho.

---

## 11. Publish checklist

- [ ] Title, description (`[PLAYLIST LINK]` replaced), tags pasted
- [ ] Thumbnail uploaded
- [ ] Playlist selected
- [ ] SRT uploaded (matching video language)
- [ ] Video language + title/description language set
- [ ] Audience: Not made for kids; Category: Education; AI use: No
- [ ] Visibility/schedule set
"""


def build_ep03(meta: dict) -> str:
    loc = meta["localized"]
    st = {k: stats(ROOT / loc[k]["video"]) for k in ("hi", "en", "bn")}
    stats_md = "\n".join(
        f"- **{label}:** `{loc[k]['video']}` — {fmt_stats(st[k])}"
        for k, label in (("hi", "Hinglish (primary)"), ("en", "English"), ("bn", "Bengali")))
    return f"""# Episode 3 — YouTube Shorts Publish Kit (SEO + 3 Languages)

**Series:** Electronics & AI — Ep 3: *SAND se AI* (Semiconductor • Diode • LED • Transistor • Bits)
**Playlist:** `{meta['playlist']}`
**Machine-readable copy:** `docs/youtube/ep03_metadata.json` (Hinglish primary + English/Bengali localized blocks)
**Primary video (Hinglish):** `{loc['hi']['video']}`
**Thumbnail:** `assets/youtube/ep03_thumb.png` (attached art, all versions)

Verified renders:
{stats_md}

> **Publish se pehle sirf 2 cheezein:** (1) upload kar rahe version ka title use karo, aur (2) description me `[PLAYLIST LINK]` ki jagah apni playlist ka URL paste karo. Baaki sab as-is copy-paste.
>
> **Upload abhi manual hai** — YouTube OAuth/upload credentials abhi configure nahi hain. Credentials milte hi yehi kit + metadata JSON automated upload (YouTube Data API: video + metadata + captions) ke liye ready hai.

---

## 1. Titles

**Primary (Hinglish, 53/100 chars):**
```
{meta['title']}
```

**Alternates:**
1. `{meta['alt_titles'][0]}`
2. `{meta['alt_titles'][1]}`
3. `{meta['alt_titles'][2]}` (English search capture)
4. `{meta['alt_titles'][3]}` (Bengali search capture)

**Localized uploads:**
- **English:** `{loc['en']['title']}`
- **Bengali:** `{loc['bn']['title']}`

---

## 2. Description (Hinglish primary — 1,708 chars)

```
{meta['description']}
```

**Localized descriptions:** English `{len(loc['en']['description'])}` chars aur Bengali `{len(loc['bn']['description'])}` chars — `docs/youtube/ep03_metadata.json` ke `localized.en.description` / `localized.bn.description` se copy karo.

**Notes:**
- `[PLAYLIST LINK]` sirf ek jagah replace karna hai.
- Pehli 2 lines search/description preview me dikhti hain — keyword + hook wahi rakha hai.
- Chapters valid hain: `0:00` se start, 4 chapters, har chapter >=10 s (12s / 13s / 12s / 22s), video 59.00 s.

---

## 3. Tags (Hinglish: {len(meta['tags'])}/500 chars)

```
{meta['tags']}
```

{TAGS_HELP}

**Localized tags:**
- **English ({len(loc['en']['tags'])}/500):** `{loc['en']['tags']}`
- **Bengali ({len(loc['bn']['tags'])}/500):** `{loc['bn']['tags']}`

---

## 4. Hashtags

- Description me 8 (already hain): `{' '.join(meta['hashtags'])}`
- Pehle 3 (`#Electronics #Semiconductor #AI`) video ke upar title ke neeche dikhte hain.
- Title me hashtag mat lagao.

---

## 5. Localized versions (3 languages)

{video_table(meta)}

- **Hinglish (hi):** Supertonic F1/M1 Hindi narration, easy-English on-screen text.
- **English (en):** edge-tts `en-IN-NeerjaExpressiveNeural` / `en-IN-PrabhatNeural`, full-English narration, same easy-English on-screen visuals.
- **Bengali (bn):** edge-tts `bn-IN-TanishaaNeural` / `bn-IN-BashkarNeural`, Bengali + English technical terms narration; **on-screen text sab versions me easy English** (visual scenes shared/cached rehte hain — Ep03 design decision).
- Teeno versions 1080x1920, 30 fps, 1770 frames, 59.00 s, ~-14.4 LUFS / true peak <= -1.5 dBFS par tuned hain.
- **Upload strategy:** teeno ko alag Shorts upload karo (apna-apna title/description/tags/SRT), same playlist me daalo; 2-3 din gap rakho (hi pehle, phir en, phir bn).

---

## 6. Thumbnail

- File: `assets/youtube/ep03_thumb.png` (teens versions ke liye same)
- Upload: Studio -> **Thumbnail** -> Upload file.
- Shorts feed me thumbnail nahi dikhta, lekin channel Shorts tab / search / browse shelves par clicks laata hai.

---

## 7. Studio settings — field by field

### Hinglish primary upload

{studio_settings("Hinglish", "Hindi", meta)}

### English upload
- **Video language:** English; **Title & description language:** English; baaki rows same.

### Bengali upload
- **Video language:** Bengali; **Title & description language:** Bengali; baaki rows same.

---

## 8. Subtitles / Captions (manual SRT upload)

1. Studio -> video -> **Subtitles** -> language select -> **Add** -> **Upload file** -> **With timing**.
2. Files: `assets/youtube/ep03_shorts_hi.srt` (Hindi, 15 cues), `ep03_shorts_en.srt` (English, 15 cues), `ep03_shorts_bn.srt` (Bengali, 15 cues) — narration ki actual timings se banaye gaye.
3. Publish karke player me ek baar check kar lo (khaaskar Bengali matras).
4. Auto-dub aur automatic translated captions OFF rakho - language tabhi badlo jab user chahe.

---

## 9. Playlist

- **Name:** `{meta['playlist']}` — Public
- **Description:** `Electronics aur AI ko zero se samjho - mobile chip se atom, current, voltage, resistance, semiconductor, diode, transistor aur AI tak. Simple Hinglish animation series.`
- Ep03 ke teeno versions + Ep01/Ep02 isi playlist me add karo; playlist link copy karke description me `[PLAYLIST LINK]` replace karo.

---

## 10. Publish ke baad turant

1. **Pinned comment (Hinglish upload):**
   `LED ulta lagao to kya hoga — glow karegi ya nahi? 💡 Agla episode: LOGIC GATES! Comment karo!`
   (English: `Flip the LED — will it glow or not? 💡 Next: LOGIC GATES! Comment below!`)
2. **Pehle 1 ghante ke comments** ka reply karo (Hinglish/localized language me).
3. **Title/thumbnail ko 48 ghante tak mat chhedo**; 7 din se pehle major edit mat karo.
4. **Community post** (optional, 1-2 din baad): thumbnail + `Naya Short live hai ⚡ "SAND se AI?!" — 59 second me semiconductor se transistor tak. Dekho aur batao kaunsa part best laga!`
5. **Ep04 (Logic Gates) ka kaam shuru karo.**

---

## 11. Accuracy notes (description/pinned comment/review ke liye)

- Silicon very pure quartz sand se banta hai (ordinary beach sand me impurities hoti hain).
- N-type aur P-type doped silicon dono **electrically neutral** rehte hain.
- Diode forward bias me ≈ **0.7V** (silicon) par conduct karta hai; reverse me sirf **tiny leakage** hota hai (perfect zero nahi).
- LED bhi diode hai — uske saath **series resistor** lagana zaroori hai warna current zyada ho sakta hai.
- Transistor ko **switch** ki tarah use kiya gaya hai (MOSFET gate voltage example); gate ko current nahi, voltage control karta hai (ideal MOSFET).
- Simplifications animation me deliberately hain (real device geometry nahi).

---

## 12. Publish checklist

- [ ] Title, description (`[PLAYLIST LINK]` replaced), tags pasted
- [ ] Thumbnail uploaded
- [ ] Playlist selected
- [ ] SRT uploaded (matching video language)
- [ ] Video language + title/description language set
- [ ] Audience: Not made for kids; Category: Education; AI use: No
- [ ] Visibility/schedule set
"""


def main() -> int:
    ep02 = json.loads((DOCS / "ep02_metadata.json").read_text(encoding="utf-8"))
    ep03 = json.loads((DOCS / "ep03_metadata.json").read_text(encoding="utf-8"))
    (DOCS / "ep02_upload_kit.md").write_text(build_ep02(ep02), encoding="utf-8", newline="\n")
    (DOCS / "ep03_upload_kit.md").write_text(build_ep03(ep03), encoding="utf-8", newline="\n")
    for name in ("ep02_upload_kit.md", "ep03_upload_kit.md"):
        p = DOCS / name
        print(f"wrote {p.relative_to(ROOT)} ({p.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
