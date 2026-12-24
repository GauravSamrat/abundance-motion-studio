# Publish Order - Ep01 + Ep02 (YouTube Shorts -> Facebook)

**Page:** Abundance India Studio (Facebook) | **Series:** Electronics & AI - Science in Hinglish
**Playlist (banao pehle):** `Electronics & AI - Science in Hinglish` (Public)
**Language lock:** Hinglish/Hindi. YouTube Studio me **Auto-dub = Off**, **Automatic translated captions = Off**. English sirf user chahe tab.

## Order (same day / 1-2 din gap)

1. **Playlist banao** aur link copy karo.
2. **YouTube: Ep01 publish** - `docs/youtube/ep01_upload_kit.md` (title, description me playlist link, tags, `ep01_shorts_cover.jpg`, `ep01_shorts_hi.srt`, language Hindi, auto-dub Off, 7:30 PM IST schedule).
3. **YouTube: Ep02 publish** - `docs/youtube/ep02_upload_kit.md` (title, description me playlist link, tags, `ep02_thumb_hinglish.png`, `ep02_shorts_hi.srt`, language Hindi, auto-dub Off, next day 7:30 PM IST).
   - Ep01 ke "Related video" me Ep02, aur Ep02 me Ep01 link karo.
4. **Facebook: Ep01 native reel** - `output/electronics_ep01_final/electronics_ep01.mp4` + `docs/youtube/ep02_upload_kit.md` Section 8 ka Ep01 caption. Pinned comment: `Chip, Atom ya Electron - kaunsa part best laga?`
5. **Facebook: Ep02 native reel** - `output/electronics_ep02_v2/electronics_ep02_v2.mp4` + Section 8 ka Ep02 caption. Pinned comment: `CURRENT ya VOLTAGE - kaunsa part sabse interesting laga?`
6. **FB page About** me YouTube channel link verify karo; Reels tab / Videos tab enabled rakho.

## Pre-publish check (ek command)

```
& "custom_clips\02_copper_current\.venv\Scripts\python.exe" scripts\check_upload_ready.py
```

Expected: `RESULT: PASS`. Agar koi `FAIL` aaye to publish mat karo.

## Language auto-switch kaise rokein (Shorts)

- Studio -> video -> **Language**: Video language = Hindi, Title/description language = Hindi.
- **Auto-dub / auto-generated audio track = Off**, **Automatic translated captions = Off**.
- Player me agar English audio/caption dikh raha hai: **Audio track -> Original**, **CC -> Hindi / Off**.
- `docs/youtube/ep01_metadata.json` aur `ep02_metadata.json` me `language_policy.auto_language_change = false` lock hai.

### Channel-level auto-dubbing band karo (ye asli reason hai — YouTube by default auto-dub ON rakhta hai)

YouTube "Automatic dubbing" feature eligible channels par **default ON** hota hai. English dub generate ho jaata hai aur mobile/app language ke hisaab se viewer ko automatically English audio mil jaata hai. Isliye channel + video dono par off karo:

1. **Computer se YouTube Studio** -> **Settings** -> **Channel** -> **Advanced settings** (kuch accounts me **Dubbing and languages**) -> **Allow automatic dubbing** uncheck karo -> **Save**.
2. **Mobile Studio app:** profile picture -> **Settings** -> **Content** -> **Automatic dubbing** -> **Off**.
3. **Already uploaded videos (Ep01/Ep02) ka English auto-dub delete karo:** Studio -> **Content** -> video select -> **Languages** -> Audio row me English (auto-dubbed) par hover -> menu -> **Delete** (ya pehle **Unpublish** phir Delete). Saath hi **Details -> Language** me Video language = **Hindi** aur Title & description language = **Hindi** set karo.
4. Ab kisi bhi mobile/app par English audio auto-select nahi hoga; language wahi rahegi jo upload ki hai (Hindi/Hinglish). English tabhi sunai dega jab user khud English version upload kare ya player me track select kare.
5. Viewer-side fix (agar kisi ko phir bhi dikhe): player gear -> **Audio track** -> **Original**; ya YouTube Settings -> **Playback and performance** -> preferred audio language me Hindi add karo.

Note: Auto-dubbing generate hone ke baad delete karna hi padta hai — YouTube auto-dub ko edit nahi kar sakte; channel-level Off karne se future videos par dobara nahi banega.

## After publish (48 ghante)

- Pehle 1 ghante ke comments reply karo (Hinglish).
- Title/thumbnail 48 ghante mat badlo.
- 7 din baad Analytics: Shorts feed vs Search views, avg view duration, subs per 1K views.
- Ep03 (`SAND se AI`) ready hai; Ep02 description/pinned comment me teaser already hai.
