# Audio plan
## Narration
- Use the Episode 01 voice and Supertonic 3 Hindi settings (VERIFY voice ID in the repo; do not pick a new one).
- Speed 1.10, hard limit 1.20. Make one WAV per segment ID, so one line can be redone alone.
- Add `pause_after` as silence in the mix, not inside the TTS text.
- About 320 narrated words. Estimated runtime 158.0 s; measure the real audio.
- Listen for: टाइम ट्रैवलर, आयाम, स्पेस, ऊँचाई, अड़ा. Keep pronunciation fixes in a TTS-only map so screen text is unchanged.

## Word highlighting
Reuse the Episode 01 method. If it relies on word timestamps, VERIFY where they come from. If there are none, split each segment's measured audio across its words by character length, and check sync in the draft.

## Stems (separate files): narration, music, ambience, sfx
| Scenes | Music | Ambience |
|---|---|---|
| intro, S1 | soft low strings, one piano motif | fireplace, faint clock |
| S2, S3 | light curious pulse | very low room tone |
| S4 | thinner, uncertain | fireplace, clock |
| S5 | slow build | clock slightly forward |
| END | suspense pad, silence before the hook, then fade | nearly silent |

Music about 18–20 dB under the voice. Final mix about -14 LUFS, peak -1 dBTP. Use Episode 01 music if it fits; otherwise original or clearly licensed tracks, with the licence recorded.

## SFX cues
S1_05 soft clock chime · S2_07 three gentle ticks · S3_02 pencil on paper · S5_04 drawer creak · S5_05 low shimmer · END_04 cloth rustle, one small metal ring · 0.8 s of near silence before END_05.
