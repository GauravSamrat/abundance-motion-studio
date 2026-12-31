# Audio direction

## Voices (Supertonic 3, lang `hi`)
| Speaker | Voice | Speed | Status |
|---|---|---|---|
| narrator_vo | F5 | 1.1 | established Ep01/02 |
| time_traveller | M5 | 1.1 | established Ep01 |
| filby | M3 | 1.1 | established Ep01 |
| medical_man | M4 | 1.1 | established Ep01 |
| editor | M1 | 1.1 | NEW proposal, audition |
| psychologist | M2 | 1.05 | NEW proposal, audition |

Never exceed speed 1.20 (existing Episode 02 limit). Per-line delivery notes are in the screenplay. They are direction for auditioning and retakes: check whether the TTS can follow them; if it cannot, shape delivery with punctuation, line splits and pauses without changing words.

On-screen text stays as written. Pronunciation fixes go in a TTS-only map (for example the year in S09).

## Tracks
Separate WAV stems, 48 kHz stereo: `dialogue`, `narration`, `music`, `ambience`, `sfx`. Voices centred; music and ambience wide.

## Music
One motif of three rising notes belongs to the series: brand sting, S10 resolution, end card. Each scene's mood is in the director's plan. Original synthesis or licence-verified free assets only; log each licence.

## Ambience
Drawing room: fire crackle, faint clock. Laboratory: room tone, distant birds. Time stream: layered wind. Sphinx lawn: hail, then wind; no birds (the silence is deliberate).

## Silence
- Before "आठ दिन": at least 0.6 s.
- After "गया था।" (S04): 1.5 s with no music.
- Before impact (S08): 0.8 s total silence.
- After Filby's plea (S10): at least 1.2 s.

## No clipped sentence endings (mandatory)
1. Time every shot from the measured WAV, never from text length.
2. Do not reuse Episode 02's trim as is. `ep02lib/narration.py` cuts at 2 % of peak plus 80 ms and then fades 12 ms. This can remove a soft final vowel (a likely cause, not confirmed). Trim the tail only below −50 dBFS, and keep at least 250 ms after the last sample above it.
3. Shot end ≥ line end + max(pause_after, 0.35 s). Transitions start after that.
4. No line starts before the previous line's WAV has ended.
5. Report each line: raw duration, final duration, tail length, pass/fail.
6. A human listens to the last word of every line. A script cannot confirm this alone.

## Mix targets
−14 LUFS integrated (±1), true peak ≤ −1 dBTP, measured on the encoded file with ffmpeg `ebur128`. Duck music under speech by about 8–10 dB.
