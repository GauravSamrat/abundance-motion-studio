"""Ep02 v2 TTS timing probe (temporary dev helper).

Synthesizes the draft 59s narration lines with the existing Supertonic helper
from scripts/build_ep02.py, prints each line's duration, and checks whether
every scene fits its locked SFX-cue budget. Does NOT modify projects/ or assets/.

Run:
    custom_clips\\02_copper_current\\.venv\\Scripts\\python.exe -X utf8 scripts\\ep02_tts_probe.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_ep02 as b  # noqa: E402
from build_ep02 import SPEAKERS, synthesize_line  # noqa: E402

# Locked 59.0s timeline (from attached music/SFX cue map: cuts at
# 5, 12, 17.5, 24.5, 29.5, 36, 44, 51, 59).
SCENES = [
    {
        "id": "ep02-hook",
        "target": 5.0,
        "lead": 0.14, "gap": 0.10, "tail": 0.08,
        "lines": [
            ("meera",
             "क्या एक इलेक्ट्रॉन, स्नेल से भी स्लो हो सकता है?!",
             "Ek electron, snail se bhi slow ho sakta hai?!"),
            ("arjun",
             "फिर बल्ब तुरंत कैसे जलता है?",
             "Phir bulb turant kaise jalta hai?"),
        ],
    },
    {
        "id": "ep02-current",
        "target": 7.0,
        "lead": 0.12, "gap": 0.14, "tail": 0.12,
        "lines": [
            ("meera",
             "कॉपर वायर में इलेक्ट्रॉन्स सिर्फ़ मिलीमीटर पर सेकंड ड्रिफ्ट।",
             "Copper wire mein electrons sirf mm/s drift."),
            ("arjun",
             "पर सिग्नल लाइट स्पीड से — बल्ब तुरंत ऑन!",
             "Par signal light-speed se — bulb turant ON!"),
        ],
    },
    {
        "id": "ep02-direction",
        "target": 5.5,
        "lead": 0.12, "gap": 0.14, "tail": 0.12,
        "lines": [
            ("meera",
             "इलेक्ट्रॉन्स माइनस से प्लस जाते हैं।",
             "Electrons minus se plus jaate hain."),
            ("arjun",
             "कन्वेंशनल करंट प्लस से माइनस माना जाता है!",
             "Conventional current plus se minus maana jaata hai!"),
        ],
    },
    {
        "id": "ep02-voltage",
        "target": 7.0,
        "lead": 0.12, "gap": 0.16, "tail": 0.12,
        "lines": [
            ("arjun",
             "वोल्टेज बैटरी का इलेक्ट्रिकल पुश है — पोटेंशियल डिफ़रेंस।",
             "Voltage battery ka electrical push hai — potential difference."),
            ("meera",
             "डेढ़ वोल्ट सेल, नौ वोल्ट बैटरी, बारह वोल्ट कार बैटरी!",
             "1.5V cell, 9V battery, 12V car battery!"),
        ],
    },
    {
        "id": "ep02-circuit",
        "target": 5.0,
        "lead": 0.12, "gap": 0.24, "tail": 0.12,
        "lines": [
            ("meera",
             "करंट के लिए क्लोज़्ड लूप चाहिए।",
             "Current ke liye closed loop chahiye."),
            ("arjun",
             "स्विच ओपन — सर्किट टूटा, करंट ज़ीरो!",
             "Switch open — circuit broken, current zero!"),
        ],
    },
    {
        "id": "ep02-resistance",
        "target": 6.5,
        "lead": 0.12, "gap": 0.16, "tail": 0.12,
        "lines": [
            ("arjun",
             "रोड नैरो हो जाए — ट्रैफ़िक स्लो हो जाता है।",
             "Road narrow ho jaaye — traffic slow ho jaata hai."),
            ("meera",
             "रेज़िस्टेंस करंट को ओपोज़ करता है। यूनिट: ओम।",
             "Resistance current ko oppose karta hai. Unit: OHM."),
        ],
    },
    {
        "id": "ep02-ohms-law",
        "target": 8.0,
        "lead": 0.12, "gap": 0.16, "tail": 0.20,
        "lines": [
            ("meera",
             "ओम्स लॉ कहता है: वी इक्वल्स आई इनटू आर।",
             "Ohm's Law kehta hai: V equals I into R."),
            ("arjun",
             "वी वोल्टेज, आई करंट, आर रेज़िस्टेंस — तीनों लिंक्ड हैं!",
             "V voltage, I current, R resistance — teeno linked hain!"),
        ],
    },
    {
        "id": "ep02-bulb-chip",
        "target": 7.0,
        "lead": 0.12, "gap": 0.18, "tail": 0.10,
        "lines": [
            ("arjun",
             "बल्ब का फ़िलामेंट रेज़िस्टेंस से हीट होता है, फिर ग्लो करता है।",
             "Bulb ka filament resistance se heat hota hai, phir glow karta hai."),
            ("meera",
             "चिप के अंदर ट्रांज़िस्टर्स करंट कंट्रोल करते हैं!",
             "Chip ke andar transistors current control karte hain!"),
        ],
    },
    {
        "id": "ep02-next",
        "target": 8.0,
        "lead": 0.06, "gap": 0.08, "tail": 0.08,
        "lines": [
            ("meera",
             "करंट फ़्लो, वोल्टेज पुश, रेज़िस्टेंस!",
             "Current flow, voltage push, resistance!"),
            ("arjun",
             "नेक्स्ट एपिसोड थ्री: सेमीकंडक्टर, डायोड, ट्रांजिस्टर!",
             "Next Ep03: Semiconductor, Diode, Transistor!"),
            ("meera",
             "करंट या वोल्टेज? कमेंट करो!",
             "CURRENT ya VOLTAGE? Comment karo!"),
        ],
    },
]


def main() -> int:
    tts_holder = {"tts": None}
    grand_total = 0.0
    target_total = sum(s["target"] for s in SCENES)
    print(f"target total: {target_total:.2f}s")
    print()
    for scene in SCENES:
        durs = []
        placed = []
        cursor = scene["lead"]
        for index, (speaker, say, text) in enumerate(scene["lines"]):
            raw = synthesize_line({"say": say, "text": text}, SPEAKERS[speaker], tts_holder)
            dur = len(raw) / b.SR
            durs.append(dur)
            placed.append((cursor, cursor + dur))
            if index < len(scene["lines"]) - 1:
                cursor += dur + scene["gap"]
        used = placed[-1][1] + scene["tail"]
        slack = scene["target"] - used
        verdict = "OK" if slack >= 0 else "OVER"
        print(f"== {scene['id']}: target {scene['target']:.2f}s | "
              f"used {used:.2f}s | slack {slack:+.2f}s [{verdict}]")
        for (speaker, say, text), (start, end), dur in zip(scene["lines"], placed, durs):
            print(f"   {start:5.2f}-{end:5.2f} ({dur:4.2f}s) {speaker:5s} | {text}")
        print()
        grand_total += used
    print(f"sum of used scene time: {grand_total:.2f}s | target {target_total:.2f}s | "
          f"total slack {target_total - grand_total:+.2f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
