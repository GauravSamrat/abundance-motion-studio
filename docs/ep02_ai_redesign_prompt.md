# AI prompt — redesign Electronics Ep02 inside AMS capabilities

Copy everything inside the block below into your AI chat.

```text
You are a YouTube Shorts creative director + motion-graphics art director + science communicator who understands Indian Hinglish learners. I run Abundance Motion Studio (AMS), a local, deterministic 2D motion-graphics studio (Python + Pillow + FFmpeg). I need a fresh visual production plan to rebuild Episode 2 of my Electronics & AI series INSIDE the existing studio's capabilities. This is NOT a new episode — Ep02's topic and teaching stay the same.

Reply in simple Hinglish (Hindi in Roman script + English technical terms). Be concrete, visual and buildable; avoid vague advice like "use nice visuals".

## 1. Hard brief / what I want changed
- Current Ep02: 75.3 s, 9:16 vertical (1080x1920 @30fps), 9 scenes, Hinglish kinetic text on a dark #0B1220 background, two illustrated scientist hosts.
- Redesign it with: NO dark background anywhere. Use bright, light editorial / daylight / paper / classroom / lab-desk worlds.
- Background AND camera framing must visibly change across scenes (wide master, top-down desk, macro close-up, split-diptych, slow push-in, pan across a circuit, punch-ins). No two consecutive scenes should feel like the same template. Note: "camera angles" have to be simulated in 2D with illustrated plates + keyframed zoom/pan/rotation/scale + hard cuts between different framings; there are no real 3D cameras.
- Keep 9:16 vertical, target 60-90 s, 8-10 scenes. Same core topics and roughly the same teaching order.
- YouTube Shorts retention: a 1-3 s standalone hook (must make sense with zero context), one idea per scene, a visual pattern interrupt every 2-4 s, a clear comment prompt in the final 3-4 s, plus the Ep03 teaser (Semiconductor, Diode & Transistor). Ep02 currently has only the teaser, so design where the comment prompt sits without clutter.
- Copy stays Hinglish (Roman Hindi + English technical words in CAPS). Keep on-screen text short (headline about 2-3 words per line) so versions can later be localized into English / Hindi / Bengali; technical labels like CURRENT, VOLTAGE, RESISTANCE, OHM'S LAW, SEMICONDUCTOR, DIODE, TRANSISTOR stay in English.

## 2. Episode 2 content (keep the teaching, punch up delivery)
1. Hook (0-7 s): Meera asks "Bijli/current taar mein kaise bahti hai?" Arjun: "Current, voltage aur resistance — aasaan bhaasha mein!" Terms: CURRENT, VOLTAGE, RESISTANCE.
2. Current (7-15.5 s): current = flow of electrons in a conductor; copper wire; switch ON.
3. Direction (15.5-24 s): electrons go minus to plus; conventional current is taken plus to minus.
4. Voltage (24-32 s): battery's push = voltage = potential difference; 1.5 V cell, 9 V battery, 12 V car.
5. Circuit (32-39 s): closed loop needed; switch open = broken circuit = no current; ON vs OFF.
6. Resistance (39-47 s): narrow road / crowd analogy; resistance opposes current; resistor, ohm.
7. Ohm's law (47-55.5 s): V = I x R; volts, amperes, ohms; the three quantities are linked.
8. Bulb to chip (55.5-64.5 s): filament resistance becomes heat + light; inside a chip, transistors control current every moment.
9. Next + CTA (64.5-75+ s): quick recap; Ep03 teaser: Semiconductor, Diode & Transistor; comment prompt.

Characters: Dr. Meera = female physicist, warm/gold; Dr. Arjun = male electronics expert, blue. They currently appear as avatar cards + a dialogue bubble at the bottom. You may propose lighter, more visual ways to use them (still 2D illustrations/avatar cards, no live action).

## 3. What AMS can actually do (do not suggest anything outside this)
- Core: a project is a JSON scene list with duration, template, elements, audio and brand colors; frames are rendered in Python/Pillow and encoded with FFmpeg. Deterministic, local, no paid services. Vertical 1080x1920 @30fps; drafts at 540x960. Design canvas is 1080x1920; keep critical text inside roughly x 90-990, y 110-1650 to stay clear of Shorts UI.
- Template `text_flow` (current Ep02 template): procedural 2D kinetic typography. Elements:
  - `text`: fade / words / typewriter / slide; size, color, tracking, alignment, width, timing, stagger
  - `chips`: pill labels, per-chip colors, wrapping rows
  - `rule`: animated divider
  - `image`: PNG sprite with fade/slide, float bob, zoom-in, soft glow
  - `flow`: glowing dots moving along arbitrary polyline or closed-loop paths (speed, wobble, trail, occluders) — used for electron flow
  - `cast`: avatar cards for Meera/Arjun with active-speaker highlight
  - `dialogue`: speaker name + timed Hinglish subtitle lines
  - scene-level `fx` presets: drift, scan, pulse, warp, tunnel
  - Its background is currently a dark gradient built into code; a light theme is a small code change, or full-frame illustration plates can sit behind elements.
- Template `ad_scene`: layered 2D compositor, ideal for "camera" moves on illustrated plates. Elements:
  - `photo`: any PNG/JPG plate full-bleed or framed; zoom, focal_x/focal_y; keyframes on every numeric property (slow push-in, pan, pull-out, rotation, scale jump); colour grade (exposure, contrast, saturation, temperature); grain; vignette; rounded/circle masks; directional gradient scrims
  - `text`: font family/weight, size, color, tracking, leading, alignment, wrapping; keyframed x/y/scale/rotation/opacity for kinetic layouts
  - `rig`: library 2D puppet characters (optional, not needed for Ep02)
  - scene background: any solid or gradient hex pair
- Template `cinematic_s01`: an existing hard-coded 16:9 light editorial proof (ink on off-white with cyan/copper/lime accents, phone/chip/atom line art, slow push-in). It proves the bright palette works, but it is not a generic 9:16 Ep02 template.
- Other native 2D templates usable for specific beats: `cinematic_title`, `kinetic_text`, `animated_stat`, `comparison`, `bar_chart`, `product_showcase`, `atom_model`, `atom_visual`.
- Scene transitions: dissolve, fade_black, slide_left, slide_right, wipe (short, around 0.25-0.4 s).
- Illustrations/assets: I can generate flat / editorial / vector-style PNG illustrations procedurally with Pillow, including new backgrounds, props and characters. Existing Ep02 sprites: duo hero, electron flow, direction twist, battery push, circuit loop, resistor, Ohm's law, bulb/chip, next-semiconductor, plus ep01 battery/resistor/chip. Think drawable geometry: paper/notebook/grid, desk items, circuit boards, wires, battery cells, bulbs, gauges, arrows, magnifier macro crops, blueprint panels. No photoreal stock footage, no licensed photos, no 3D renders, no video-generation clips, no external video templates.
- Audio: offline two-voice Hindi TTS (Meera F1, Arjun M1), music bed with auto-ducking under narration, SFX hits/whooshes, full audio timeline. Sound design can support transitions.
- A cover/thumbnail generator exists.
- Optional small upgrades allowed: you may request at most 5 small, generic studio additions (for example a light-theme background mode, a reusable "camera rig" for text_flow, a reusable light paper background generator, or a 2D parallax wrapper). Prefer achieving variety with `ad_scene` keyframes + full-frame procedural plates + `text_flow` illustration backgrounds; propose code changes only where that is not enough.

## 4. What I need back (output format)
1. **3 distinct creative directions** for the Ep02 redesign: name, visual world, why it fits Hinglish learners, feasibility in AMS.
2. **Pick one recommended direction** and explain in 3-4 lines why it beats the others for retention + clarity.
3. **Scene-by-scene storyboard** for the recommended direction (8-10 scenes, 60-90 s total, with timings). Use a markdown table with columns:
   Time | Scene/Topic | Background/world (light palette hex + setting) | Shot & camera move (2D-achievable) | Visual action/props (what moves, what viewer sees) | On-screen Hinglish text (kicker / headline / support / chips) | Dialogue & narration (Hinglish lines for Meera/Arjun, approx timings) | SFX/transition & retention role.
   Every scene must be visually distinct: at least 3 different light backgrounds/worlds and varied framing; no two consecutive scenes should feel like the same template.
4. **Hook + ending detail**: exact first 3 s visuals/words for a standalone hook, and exact last 4 s choreography combining the comment prompt and Ep03 teaser. Include 2-3 alternative hook lines and 2-3 comment prompt phrasings.
5. **Build map**: for each scene, say which template (`ad_scene`, `text_flow`, native template, or a new light scene) and element recipe to use; list new illustrations/plates to generate (name + what it shows + approx size in px); list any reusable background(s). Include concrete camera keyframe values (for example zoom 1.04 to 1.16, focal_x 0.50 to 0.62) so the motion is easy to implement.
6. **Light palette & typography system**: 2-3 background worlds with hex colors, ink color, accent colors, chip colors; font-weight hierarchy for 9:16 readability; how Meera/Arjun avatar cards stay legible on light backgrounds.
7. **Top 5 studio upgrades** (optional, prioritized) if any scene needs capability beyond current AMS.
8. **What to avoid** in this redesign (things that won't render in AMS or hurt clarity/retention).
9. **One-line cover/thumbnail concept** (light theme, Hinglish headline) for Ep02.

Be opinionated and specific. Prefer simple bold visuals over lots of tiny text. Keep dialogue/narration close to the original script (only punch up the hook, transitions and CTA). Check every visual suggestion against the AMS capability list above; label anything optional as "needs upgrade".
```
