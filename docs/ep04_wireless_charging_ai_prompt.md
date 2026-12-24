# AI prompt — Wireless Charging viral Short (AMS build-ready)

Copy everything inside the block below into Gemini / ChatGPT / Claude. It is
written for Abundance Motion Studio's real, deterministic 2D pipeline — not
for a generic faceless AI video generator.

```text
You are a YouTube Shorts creative director + motion-graphics art director + Hinglish science communicator who understands Indian everyday-tech viewers. I run Abundance Motion Studio (AMS), a local, deterministic 2D motion-graphics studio (Python + Pillow + FFmpeg + offline TTS). I need a complete, build-ready creative plan for a viral 60-second Short.

TOPIC (suggested by Gemini, now make it production-ready):
"How Wireless Charging Sends Power Through Air Without Any Wires Touching"

Series context: this expands my electricity + everyday-tech Shorts. Previous episodes used bright editorial 2D motion graphics, kinetic typography, Hinglish narration, and only 2-3 short 3D/2.5D "wow" moments. The goal here is retention first: a scroll-stopping hook, one clear idea per scene, a strong visual pattern interrupt every 2-3 seconds, and a comment-bait ending that still explains the real physics correctly.

Reply in simple Hinglish where I ask for audience-facing copy. Keep the plan itself in clear English/Hinglish. Be concrete and visual. Never write vague advice like "show the magnetic field beautifully" - give exact on-screen words, actions, timings, and camera moves.

## 1. Locked production constraints (must follow)
- Format: 1080x1920 vertical, 30 fps, exactly 60.0 seconds, 9 scenes.
- Locked scene cut map: 0 / 3 / 9 / 16 / 23 / 30 / 37 / 44 / 51 / 60 seconds.
  Scene 1 = 0-3s (hook), Scenes 2-8 = 6-7s each, Scene 9 = 51-60s (payoff + CTA + next teaser).
- Visual mix: about 80% clean 2D motion graphics / kinetic typography, 15% 2.5D layered parallax, and at most 2-3 short "wow" moments (each 1-2s) that feel 3D-ish. These must be achievable with layered PNGs, keyframed zoom/pan/rotation/scale, glow, particles, flow lines, and short pre-rendered clips - NOT full Blender animation on every frame.
- Look: bright, light, editorial / daylight lab-desk / paper-and-vector style. NO dark backgrounds, NO neon cyberpunk, NO generic AI-tech blue vortex. High contrast, big readable type, generous negative space.
- Safe area: keep all critical text inside x 90-990 and y 120-1650 on the 1080x1920 canvas (Shorts UI covers the rest).
- On-screen text: English, mostly CAPS, very short. Headline 2-4 words, kicker 1 line, supporting labels 1-2 words. Technical terms stay in English: WIRELESS CHARGING, COIL, MAGNETIC FIELD, CURRENT, VOLTAGE, BATTERY, EFFICIENCY.
- Spoken narration: Hindi in Devanagari script with common English technical words kept in Latin script (for example: "Wireless charging mein phone aur charger ke beech koi taar nahi hota - phir current kaise jaata hai?"). Natural, punchy Hinglish - not formal textbook Hindi, not pure English. No emojis in narration.
- Word budget: total spoken narration 115-145 words across all 9 scenes. Hook 7-10 words. Each 6-7s scene 15-20 words maximum, so offline TTS fits with breathing room. Give exact word count per scene in brackets.
- Voices: use only TWO hosts max. Default: Meera (F1, warm curious female) asks the hook / reacts, Arjun (M1, energetic male explainer) explains. You may swap the explainer to Kabir (M5, 10th Supertonic voice) if it sounds punchier, but do not use more than two voices in 60 seconds. They appear as avatar chips / nameplates / small host cards, not full-body animated characters.
- Every scene must feel visually different from the one before: change background world, framing, and motion - desk top-down, phone macro, blueprint field view, coil cross-section, exploded 2.5D stack, battery finish, etc. No two consecutive scenes should use the same layout.

## 2. Non-negotiable science spine (teach this accurately)
Use this exact causal chain; do not add or skip steps:
1. The charging pad is wired to power. It is NOT free energy.
2. Inside the pad, a transmitter coil is driven by alternating current (AC) at high frequency - typically around 100-205 kHz for Qi wireless charging.
3. That oscillating current creates a constantly changing magnetic field around the pad coil.
4. The phone has a matching receiver coil. When it sits close to the pad, the changing magnetic field passes through the air / case and induces an alternating current in the phone coil (electromagnetic induction, Faraday's law).
5. The phone's circuit converts that induced AC into DC and feeds it to the battery. The battery always charges on DC.
6. The pad coil + phone coil work like two halves of a transformer separated by an air gap (near-field / resonant inductive coupling).
7. Alignment matters: if the coils are misaligned or too far apart, less energy couples and charging slows or stops. Thick cases and metal objects make it worse.
8. Some energy is always lost as heat, so wireless charging is usually a little less efficient than a wired charger and the phone can get warm.
9. This is NOT Wi-Fi, NOT Bluetooth, NOT radio waves carrying data, and NOT electricity literally flowing through air. It is a magnetic field transferring energy over a short distance.

Numbers you may use: ~100-205 kHz, 5-15W typical Qi charging, "short distance" (a few millimetres to a couple of centimetres). Do not invent "90% efficient" or "charges in X minutes" style claims. If you use any other number, make sure it is textbook-accurate.

## 3. Retention & virality rules
- First 1.0 second must show an impossible-looking visual + 3-5 word text, understandable with zero context.
- Hook options should create a curiosity gap or challenge a common belief ("Bina taar ke charge? Par kaise?" / "Ye magic nahi hai...").
- Use a visual pattern interrupt at every cut: scale pop, match-cut, wipe, object morph, top-down to macro, blueprint reveal.
- Include one "myth vs fact" beat in the middle: most viewers think Wi-Fi/Bluetooth or "bijli hawa mein udti hai" - show why it is actually a magnetic field.
- End with a comment prompt that is easy to answer in one word or one option (A/B/C or 1/2), tied to the video's content.
- Tease the next everyday-tech topic in the final 2-3 seconds WITHOUT distracting from the CTA.
- The final frame should visually loop back to the opening image/idea so a rewatch feels natural.

## 4. What AMS can actually build (do not suggest anything outside this)
- Core: JSON scenes rendered frame-by-frame with Python + Pillow, encoded with FFmpeg. Deterministic and offline.
- Template `ad_scene`: layered 2D compositor with full-bleed PNG plates, sprites, text, and keyframes on x, y, scale, rotation, opacity, zoom, focal_x, focal_y. Supports crop/circle masks, glow, shadows, grain, vignette, colour grade. Perfect for 2.5D parallax and "camera" moves on still illustrations.
- Template `text_flow`: procedural kinetic typography, pill chips, rules, icons, flow dots along paths, avatar cards, timed dialogue subtitles.
- Native helper templates: kinetic_text, cinematic_title, animated_stat, comparison, bar_chart, product_showcase.
- Visual building blocks: procedural vector-style PNG plates/sprite sheets, glowing flow paths (current, field lines, electrons), particles, pulse rings, device mockups drawn as flat illustration, exploded layers, magnifier/macro insets, blueprint grids, sticky notes, hand-drawn arrows, badges, progress bars.
- Audio: offline TTS with Supertonic voices (Meera F1, Arjun M1, Nisha F5, Kabir M5), a 60s music bed with auto-ducking under narration, and SFX (whoosh, impact, riser, digital pulse, UI tick). You specify the mood, gain feel, and SFX cue times.
- No stock footage, no photoreal renders, no licensed photos, no external AI-video clips, no 3D camera fly-throughs with real perspective every frame, no animated full-body humans. All visuals are original illustrated 2D/2.5D assets built in the studio.
- Optional small upgrades allowed: at most 3 generic reusable additions (for example a reusable "magnetic field line" flow element, a glow-bloom keyframe preset, or a split-screen "myth vs fact" layout). Label anything optional as "needs small upgrade".

## 5. What I need back (use these exact sections)

### 1) Creative directions
Give 3 distinct creative directions for this topic. For each: name, visual world, hook angle, why it stops the scroll, why it fits Hinglish everyday-tech viewers, feasibility in AMS. Then pick ONE recommended direction in 3-4 lines.

### 2) Final storyboard table (9 scenes, locked cuts)
Markdown table with these columns:
Scene # | Time (s) | Beat / idea | Background world + 2 hex colours | Shot & camera move (exact 2D-achievable keyframes, e.g. zoom 1.04 -> 1.18, focal_x 0.50 -> 0.62) | Visual action / props on screen (what moves and when) | On-screen text (kicker / headline / support / chips) | Spoken narration - speaker + Devanagari line [word count] | SFX + transition to next scene | Retention role.
Every scene must fill its exact slot from the locked cut map. Keep one main idea per scene.

### 3) Hook and ending detail
- Frame-by-frame description of the first 3 seconds: visual, text, sound, narration, why it works muted.
- 5 alternative hook lines (Devanagari + English on-screen version) and 5 title/cover options.
- Exact last 9 seconds: payoff line, comment prompt, next-topic teaser, loop-back visual. Give 3 comment-prompt phrasings (A/B/C quiz style and 1/2 style).
- The single "myth vs fact" caption card text.

### 4) Fact-check sheet
A table: Claim we make | Why it is correct | What we must NOT say. Include at least 6 rows covering AC in pad, changing magnetic field, induction in phone coil, AC-to-DC conversion, alignment/heat loss, and the Wi-Fi/Bluetooth myth.

### 5) Asset manifest for the studio
List every PNG plate and sprite the build needs: file name, approx pixel size (1080x1920 for full plates), what it shows, which scenes use it, and whether it is a full background, foreground cutout, icon, or texture. Group into "reusable" and "one-scene only". Do not list anything that needs stock footage or photo-realism. Aim for 12-18 assets total so the build stays light.

### 6) Build map
For each scene: template (`ad_scene` or `text_flow`), list of elements in order, keyframe timings relative to scene start, and transition (`cut`, `dissolve 0.25s`, `wipe 0.3s`, `slide_left`, etc.). Then give the audio map: music mood + BPM range, music gain feel, SFX cue times in seconds from 0, and TTS voice assignment per line. Flag the 2-3 "wow" moments and say exactly how each is faked in 2.5D.

### 7) Palette and typography system
2-3 bright background worlds with hex values, ink colour, accent colours, chip colours, and a simple font-weight hierarchy for 1080x1920 legibility. Make sure text remains readable on every background.

### 8) Packaging
One-line video title (under 60 characters), 3 alternative titles, a 2-line description with 5-8 hashtags, a pinned comment, and a one-line cover/thumbnail concept with exact Hinglish headline text.

### 9) Studio upgrades and avoid list
Top 3 optional small studio additions, each labelled "needs small upgrade" with why it helps. Then list 6 things we must avoid in this video (visual, factual, or retention mistakes).

Before you answer, silently check: Does every scene fit its exact second range? Is total narration within 115-145 words? Are there at most two voices? Are there at most three 3D-ish moments? Is every visual buildable from PNGs + keyframes + procedural vector motion? If not, fix it before replying.
```
