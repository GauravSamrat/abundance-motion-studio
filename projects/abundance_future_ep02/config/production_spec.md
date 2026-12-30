# Production spec
| Item | Draft | Final |
|---|---|---|
| Size | 540x960 | 1080x1920 |
| FPS | 30 | 30 |
| Video | H.264, yuv420p | H.264, yuv420p |
| Audio | AAC 48 kHz | AAC 48 kHz |

- Design at 1080x1920 and scale everything (text, positions, strokes) from one setting, so the draft matches the final.
- Text: Devanagari, Episode 01 font and highlight style, side margins at least 80 px at 1080 width, at most two lines at a time; page longer lines.
- Intro: 16 words cannot be read comfortably in 1–2 s. Reuse the Episode 01 intro as it is; if it is shorter than 3 s, ask the owner before lengthening it.
- Estimated total: 158.0 s. Check the target platform's length limit against the measured video.

## Quality checks
1. All 33 segments appear, in order, each with its mapped visual.
2. Characters match Episode 01 (compare frames side by side).
3. Hindi matras and half letters render correctly (check ऊँचाई, चौड़ाई, ट्रैवलर, स्पेस).
4. Highlight matches the spoken word; A/V drift under 0.1 s at the end.
5. No clipping; voice always clear.
6. The machine is never fully shown and never disappears on screen.
7. Episode 01 files and render are unchanged.
