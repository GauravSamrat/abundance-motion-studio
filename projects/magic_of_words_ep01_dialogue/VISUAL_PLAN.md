# The Magic of Words · Ep 01 · Visual Storytelling Plan (v3 — as built)

Rule: the viewer sees what is being heard. Every line has its own
relevant picture (never a crop of the room plate), and the same cast appears
throughout, so faces, clothes, the room and the little time machine stay
consistent from shot to shot.

- How the plates were made: image generation was unavailable (quota / credential),
  so each picture is a new 1080×1920 vertical render of the project's own 3D
  previz scene (`projects/time_machine_ch1/production/demo/demo_previz.blend`:
  panelled drawing room, six rigged characters — Traveller, Filby, the
  green-coated host, the narrator, the medical man, the editor — and the
  brass/ivory miniature time machine), taken with a per-plate camera, frame and
  lens (`tools/plates_spec.py`, `tools/render_plates.py`), then graded and
  finished with story-light effects in `tools/post_plates.py`.
- Style: warm amber firelight against umber / deep teal shadows, soft bloom on
  lamps, crystal and flames, gentle vignette, fine film grain; a calm dark oval
  behind the text so ivory type and the gold spoken-word highlight stay readable.
- Effects (2D light painted into the graded plates): golden threads above the
  Traveller (ideas), glint on his eyes, embers, blue-amber paradox spiral,
  drawn gears + clock arrows (plan and workshop), low red sun and speed streaks
  (the leap into the future), swirl of golden sparks (the model vanishing),
  dust ring where the model stood, lamp shafts and dust in the "big machine"
  shot, time-rings and gold particles on the closing machine plates.
- Grid: 1080×1920, 30 fps. Slow push-in per plate; three long lines carry a
  second plate that cross-fades in mid-shot (`bg2` + `bg2_at`, 0.55 s
  dissolve) while the text stays on top. Shots are joined by the existing
  dissolve / fade_black transitions; narration starts compensate for overlap.
- Language: every on-screen word is Devanagari (loanwords in Devanagari:
  एच. जी. वेल्स, टाइम मशीन, पैराडॉक्स, मॉडल, मशीन, प्लान, लीवर). The only Latin
  text is the brand name "Abundance Future" on the opening brand card.
- Narration: Supertonic 3, `lang="hi"`, Devanagari `say`; speed **1.10x** on
  every main line, **1.15x** on the two ending hook sentences (nothing above
  1.15x). Audio is judged only by listening.

## Shots (29 plates)

### Intro

| Shot | On screen | Visual | Plate |
|---|---|---|---|
| b00 | Abundance Future / प्रस्तुत करता है (silent, ≈0.7 s) | Minimal dark brand card: charcoal-to-umber glow, thin gold rules, soft swell | `art/bg_brand.png` (generated) + `brand` |
| t00 | एच. जी. वेल्स की पुस्तक / — टाइम मशीन — / एक सरल हिंदी रूपांतरण | Existing paper title plate, rust ink | `art/bg_title.png` (existing) |

### Narration — the room and the Traveller

| Shot | Line (on screen) | Visual | Plate |
|---|---|---|---|
| n01 | टाइम ट्रैवलर हमें एक गूढ़ विषय समझा रहा था। | The Traveller standing among the others, explaining | `n01_talk` |
| n02 | उसकी धूसर आँखें चमक रही थीं। | Close-up: his eyes and face, firelight glint | `n02_eyes` |
| n03 | चेहरा — सुर्ख़ और जोश से भरा। | Tighter on his flushed, intent face | `n03_face` |
| n04 | आग तेज़ जल रही थी। | The fireplace, tall flames | `n04_fire` |
| n05 | गिलासों में बुलबुले कौंधकर गुज़र रहे थे। | The glasses on the table beside the model | `n05_glass` |
| n06 | कुर्सियाँ हमें बाँहों में भरकर सहलाती थीं। | Filby settled in the red armchair by the fire | `n06_chairs` |
| n07 | भोजन के बाद का आरामदेह माहौल था। | Wide room: everyone relaxed after dinner, fire and lamps | `n07_afterdinner` |
| n08 | जब विचार बारीकी के बंधनों से मुक्त होकर दौड़ते हैं। | Traveller with his glass, threads of golden light sweeping overhead | `n08_ideas` |
| n09 | उसने पतली तर्जनी से हर बात पर ज़ोर दिया। | His raised hand, forefinger punctuating the point | `n09_finger` |
| n10 | इस नए पैराडॉक्स पर — | The little model on the table, the others leaning in | `n10_paradox` |
| n11 | (जैसा कि हमने / उसे समझा था) — silent | The model alone, embers settling in the dark room | `n11_embers` |
| n12 | पैराडॉक्स / ऐसी बात जो उल्टी लगे, / फिर भी सोचने पर मजबूर करे। — silent | Model in dim blue-amber light, a luminous spiral curling above | `n12_paradox` |

### Dialogue

| Shot | Line | Visual | Plate(s) |
|---|---|---|---|
| d01 | “यह छोटी-सी चीज़ सिर्फ़ एक मॉडल है।” | The Traveller presenting the model to the room | `d01_model` |
| d02 | “यह एक ऐसी मशीन का प्लान है, जो समय में सफ़र करेगी।” | The model on the table, drawn gears / clock / arrows of the plan glowing around it | `d02_plan` |
| d03 | “इसे बनाने में दो साल लगे।” | Close on the machine, sepia workshop with drawn gears | `d03_workshop` |
| d04 | “यह लीवर दबाओ — मशीन भविष्य में खिसक जाएगी। दूसरा लीवर उल्टा कर देगा।” | Hand on the lever → cross-fade (1.85 s) to the machine in a low red sun, speed-streaks, golden sparks | `d04_lever` → `d04_future` |
| d05 | “अब मैं लीवर दबाने वाला हूँ। यह गायब हो जाएगी — भविष्य में चली जाएगी।” | The Traveller leaning in, hand on the model → cross-fade (2.0 s) to the model's place by the fire, a swirl of sparks rising | `d05_press` → `d05_vanish` |
| d06 | “अपना हाथ दो।” | The Traveller's outstretched hand | `d06_hand` |
| d07 | “हद हो गई!” | Filby, indignant, front view | `d07_filby` |
| d08 | “सुनिए, क्या आप सच में गंभीर हैं? आपको सचमुच यक़ीन है कि वह मशीन समय में सफ़र कर गई?” | The medical man leaning in, sceptical → cross-fade (2.55 s) to the empty table, a dust ring where the model stood | `d08_doctor` → `d08_empty` |
| d09 | “बिल्कुल। और भीतर एक बड़ी मशीन लगभग तैयार है — और जब वह पूरी होगी, तो मैं ख़ुद सफ़र पर निकलूँगा।” | The Traveller's calm reply → cross-fade (1.6 s) to a low, heroic view of the machine in lamp shafts and dust | `d09_reply` → `d09_lab` |
| d10 | “क्या तुम टाइम मशीन को ख़ुद देखना चाहोगे?” | The Traveller turning back with the invitation; fades to black | `d10_invite` |

### Ending (curiosity hook — no answer, no new plot)

| Shot | On screen | Visual | Plate |
|---|---|---|---|
| e01 | लेकिन... क्या इंसान सचमुच / समय में आगे जा सकता है? | Low, dark view of the machine with slow time-rings and drifting particles | `e01_machine` |
| e02 | और अगर वह भविष्य में पहुँच जाए... / तो वहाँ उसका इंतज़ार क्या कर रहा होगा? | The Traveller looking out, a far glowing horizon behind him | `e02_traveller` |
| e03 | आगे जारी रहेगा... | The machine alone in the dark, faint rings, slow fade to black (1.0 s) | `e03_machine` |
| e04 | (black) | Black tail of the fade-out | `art/gen/black.png` |

The next part is simply the Traveller's own journey onward in time, as the book
tells it.

## Screen-time rules

- One picture per line; the line stays for its full narration + hold.
- Two-plate lines: plate A covers the first sentence, plate B fades in (0.55 s)
  on the sentence that asks for the new picture and stays until the shot ends.
- Camera: slow push-in 1.00 → 1.03–1.07 on every plate.
- No Latin letters on screen except "Abundance Future" in the brand line.

## Speed / sound

- 1.10x on every main line; 1.15x on the two ending hook sentences; nothing above 1.15x.
- Fire bed: off on the brand, title, black cards; low on the dark closing plates;
  normal elsewhere. New soft "swell" under the brand card and the sign-off.
- Ending length ≈ 8.5 s (6.6 s of speech + brief pause, then sign-off and fade);
  it could only be shortened further by speeding the hooks beyond 1.15x.
