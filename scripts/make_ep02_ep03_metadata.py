"""Write Ep02 v2 + Ep03 SEO metadata (docs/youtube/ep02_metadata.json,
ep03_metadata.json) with Hinglish primary + English/Bengali localized blocks.

Mirrors docs/youtube/ep01_metadata.json fields; tags are kept <= 500 chars.
Run: python scripts/make_ep02_ep03_metadata.py
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "youtube"
WA = "https://chat.whatsapp.com/Ix2qGNeVL2s1V7wBy2vQGJ"
PLAYLIST = "Electronics & AI - Science in Hinglish"


def tags(*parts: list[str] | str) -> str:
    items: list[str] = []
    for p in parts:
        for t in (p if isinstance(p, list) else [p]):
            t = t.strip()
            if t and t not in items:
                items.append(t)
    return ", ".join(items)


def describe(blocks: list[str]) -> str:
    return "\n\n".join(b.strip() for b in blocks if b)


# ------------------------------------------------------------------ Ep02
ep02_caps = {
    "hi": {"video": "output/electronics_ep02_v2/electronics_ep02_v2.mp4",
           "caption_file": "assets/youtube/ep02_shorts_hi.srt",
           "caption_language": "Hindi", "thumbnail": "assets/youtube/ep02_thumb_hinglish.png"},
    "en": {"video": "output/electronics_ep02_en/electronics_ep02_en.mp4",
           "caption_file": "assets/youtube/ep02_shorts_en.srt",
           "caption_language": "English", "thumbnail": "assets/youtube/ep02_thumb_english.png"},
    "bn": {"video": "output/electronics_ep02_bn/electronics_ep02_bn.mp4",
           "caption_file": "assets/youtube/ep02_shorts_bn.srt",
           "caption_language": "Bengali", "thumbnail": "assets/youtube/ep02_thumb_english.png"},
}

ep02_hi_desc = describe([
    "Ek electron snail se bhi slow ho sakta hai?! Phir bulb turant kaise jalta hai? Chalo samjhte hain — bijli ka safar!",
    "Episode 2 me samjho: copper wire me electrons kitna dheere drift karte hain par signal light-speed se travel karta hai; current ka direction (minus se plus vs conventional current); voltage = battery ka electrical push; closed circuit; resistance aur Ohm's law (V = I × R); bulb ke filament se lekar chip ke transistors tak — sab simple Hinglish animation me.",
    "⏱ Timeline (chapters)\n0:00 Electron snail se bhi slow?!\n0:12 Current direction ka twist\n0:24 Closed circuit, voltage aur resistance\n0:36 Ohm's law aur bulb se chip tak",
    "📚 Is episode mein:\n• Electron drift speed vs signal speed\n• Electron flow aur conventional current ka farq\n• Voltage = potential difference, 1.5V / 9V / 12V examples\n• Current ke liye closed loop, switch open = current zero\n• Resistance aur Ohm's law: V = I × R\n• Bulb filament se lekar chip ke transistors tak",
    "🌐 3 languages me available: Hindi/Hinglish (ye video), English, Bengali (+ English technical terms).",
    "🔔 Agla episode EP03 — SAND se AI: semiconductor, diode, transistor. Subscribe karo aur bell dabao!",
    "💬 Comment karo: CURRENT ya VOLTAGE — kaunsa part sabse interesting laga?",
    "🎬 Electronics & AI — poori series: [PLAYLIST LINK]\n👥 Community (WhatsApp): " + WA,
    "Note: Animations simplified hain — real scale nahi, concepts samjhane ke liye.",
    "#Electronics #ScienceInHindi #AI #ElectricCurrent #Voltage #OhmsLaw #Hinglish #Shorts",
])

ep02_en_desc = describe([
    "Can an electron be slower than a snail?! Then how does a bulb light up instantly? Let's explore how electricity travels!",
    "In Episode 2: why electrons drift only millimetres per second in a copper wire while the signal races at light speed; electron flow vs conventional current; voltage as the battery's push (potential difference); closed circuits; resistance and Ohm's Law (V = I × R); from a bulb filament to the transistors inside a chip — simple animated explainer in English.",
    "⏱ Timeline (chapters)\n0:00 Can an electron be slower than a snail?!\n0:12 Current direction: the twist\n0:24 Closed circuit, voltage and resistance\n0:36 Ohm's Law, bulb to chip",
    "📚 In this episode:\n• Electron drift speed vs signal speed\n• Electron flow vs conventional current\n• Voltage = potential difference (1.5V / 9V / 12V examples)\n• Closed loop needed for current; switch open = current zero\n• Resistance and Ohm's Law: V = I × R\n• From bulb filament to chip transistors",
    "🌐 Available in 3 languages: Hindi/Hinglish, English (this video), Bengali (+ English technical terms).",
    "🔔 Next: EP03 — SAND to AI: semiconductor, diode, transistor. Subscribe and hit the bell!",
    "💬 Comment: CURRENT or VOLTAGE — which part was most interesting?",
    "🎬 Electronics & AI — full series: [PLAYLIST LINK]\n👥 Community (WhatsApp): " + WA,
    "Note: Animations are simplified for clarity — not to real scale.",
    "#Electronics #ScienceExplained #AI #ElectricCurrent #Voltage #OhmsLaw #STEM #Shorts",
])

ep02_bn_desc = describe([
    "একটা ইলেকট্রন শামুকের চেয়েও ধীর?! তাহলে বাল্ব এত তাড়াতাড়ি জ্বলে কীভাবে? চলুন দেখি বিদ্যুৎ আসলে কীভাবে চলে!",
    "Episode 2-এ বুঝুন: কপার তারে electrons মাত্র কয়েক millimetre per second drift করে, অথচ signal যায় light speed-এ; electron flow বনাম conventional current; voltage = battery-র electrical push (potential difference); closed circuit; resistance ও Ohm's Law (V = I × R); bulb-এর filament থেকে chip-এর transistor পর্যন্ত — সহজ Bengali animation-এ, English technical terms সহ।",
    "⏱ Timeline (chapters)\n0:00 ইলেকট্রন শামুকের চেয়েও ধীর?!\n0:12 Current direction-এর twist\n0:24 Closed circuit, voltage ও resistance\n0:36 Ohm's Law, bulb থেকে chip",
    "📚 এই episode-এ:\n• Electron drift speed বনাম signal speed\n• Electron flow ও conventional current\n• Voltage = potential difference (1.5V / 9V / 12V)\n• Current-এর জন্য closed loop; switch open = current zero\n• Resistance ও Ohm's Law: V = I × R\n• Bulb filament থেকে chip transistor",
    "🌐 3টি ভাষায় উপলব্ধ: Hindi/Hinglish, English, Bengali (+ English technical terms)।",
    "🔔 পরের episode EP03 — SAND থেকে AI: semiconductor, diode, transistor। Subscribe করুন আর bell চাপুন!",
    "💬 Comment করুন: CURRENT নাকি VOLTAGE — কোনটা সবচেয়ে interesting লাগল?",
    "🎬 Electronics & AI — পুরো series: [PLAYLIST LINK]\n👥 Community (WhatsApp): " + WA,
    "Note: Animation গুলো সহজ করার জন্য simplified — বাস্তব scale নয়।",
    "#Electronics #ScienceBengali #AI #ElectricCurrent #Voltage #OhmsLaw #STEM #Shorts",
])

ep02_tags_hi = tags(
    ["electron snail se bhi slow", "electron drift speed", "current kya hai",
     "voltage kya hai", "resistance kya hai", "ohms law hinglish",
     "V = I × R", "conventional current", "electron flow",
     "current aur voltage", "electric current explained", "voltage explained",
     "ohms law explained", "resistance explained", "electronics in hindi",
     "electronics and ai", "science in hindi", "science explained hindi",
     "hinglish science", "how electricity works", "bulb to chip",
     "transistor", "circuit",
     "विद्युत धारा", "वोल्टेज", "प्रतिरोध", "ओम का नियम", "इलेक्ट्रॉन"],
)
ep02_tags_en = tags(
    ["electron slower than snail", "electron drift speed", "what is electric current",
     "voltage explained", "resistance explained", "ohms law explained",
     "V = I × R", "conventional current", "electron flow", "current vs voltage",
     "electric current", "voltage", "resistance", "ohms law", "electronics basics",
     "how electricity works", "electronics and ai", "science explained",
     "stem shorts", "transistor", "circuit", "class 10 physics", "electricity"],
)
ep02_tags_bn = tags(
    ["electron", "current ki", "voltage ki", "resistance", "ohms law",
     "current vs voltage", "electron drift", "conventional current",
     "electric current explained", "voltage explained", "resistance explained",
     "electronics in bengali", "science in bengali", "science explained bengali",
     "electronics and ai", "how electricity works", "class 10 physics",
     "বিদ্যুৎ", "কারেন্ট", "ভোল্টেজ", "রেজিস্ট্যান্স", "ওহমের সূত্র", "ইলেকট্রন"],
)
ep02_chapters = [
    {"at": "0:00", "title": "Electron snail se bhi slow?!"},
    {"at": "0:12", "title": "Current direction ka twist"},
    {"at": "0:24", "title": "Closed circuit, voltage aur resistance"},
    {"at": "0:36", "title": "Ohm's law aur bulb se chip tak"},
]
ep02_meta = {
    "episode": "electronics_ep02",
    "title": "Electron Snail Se Bhi Slow?! Current, Voltage & Resistance ⚡ Ep 2",
    "alt_titles": [
        "Electron Snail Se Bhi Slow?! Current, Voltage & Resistance | Electronics & AI Ep 2",
        "Current, Voltage Aur Resistance — Asli Khel Kya Hai? ⚡ Ep 2",
        "Why Is an Electron Slower Than a Snail? Current & Voltage ⚡ Ep 2 (Hinglish)",
        "ইলেকট্রন শামুকের চেয়েও ধীর?! Current, Voltage ও Resistance | Ep 2",
    ],
    "description": ep02_hi_desc,
    "tags": ep02_tags_hi,
    "chapters": ep02_chapters,
    "hashtags": ["#Electronics", "#ScienceInHindi", "#AI", "#ElectricCurrent",
                 "#Voltage", "#OhmsLaw", "#Hinglish", "#Shorts"],
    "playlist": PLAYLIST,
    "caption_file": ep02_caps["hi"]["caption_file"],
    "caption_language": "Hindi",
    "whatsapp_community": WA,
    "video": ep02_caps["hi"]["video"],
    "localized": {
        "hi": {**ep02_caps["hi"], "label": "Hinglish (Hindi narration)"},
        "en": {**ep02_caps["en"], "label": "English (full English)",
               "title": "Can an Electron Be Slower Than a Snail?! Current, Voltage & Resistance ⚡ Ep 2",
               "description": ep02_en_desc, "tags": ep02_tags_en,
               "chapters": ep02_chapters},
        "bn": {**ep02_caps["bn"], "label": "Bengali (+ English technical terms)",
               "title": "ইলেকট্রন শামুকের চেয়েও ধীর?! Current, Voltage ও Resistance ⚡ Ep 2",
               "description": ep02_bn_desc, "tags": ep02_tags_bn,
               "chapters": ep02_chapters},
    },
}

# ------------------------------------------------------------------ Ep03
ep03_caps = {
    "hi": {"video": "output/electronics_ep03_hi/electronics_ep03_hi.mp4",
           "caption_file": "assets/youtube/ep03_shorts_hi.srt",
           "caption_language": "Hindi", "thumbnail": "assets/youtube/ep03_thumb.png"},
    "en": {"video": "output/electronics_ep03_en/electronics_ep03_en.mp4",
           "caption_file": "assets/youtube/ep03_shorts_en.srt",
           "caption_language": "English", "thumbnail": "assets/youtube/ep03_thumb.png"},
    "bn": {"video": "output/electronics_ep03_bn/electronics_ep03_bn.mp4",
           "caption_file": "assets/youtube/ep03_shorts_bn.srt",
           "caption_language": "Bengali", "thumbnail": "assets/youtube/ep03_thumb.png"},
}

ep03_hi_desc = describe([
    "Sand se AI kaise chalta hai?! Sirf kuch layers, thodi doping aur billions of switches — yahi kahani hai AI ki!",
    "Episode 3 me samjho: bahut pure quartz sand se silicon kaise banta hai; conductor, insulator aur semiconductor ka farq; N-type aur P-type doping (dono neutral rehte hain); P + N = diode jo sirf ek direction me current aane deta hai (forward ≈ 0.7V, reverse me sirf tiny leakage); LED bhi ek diode hai — series resistor zaroori; transistor ek switch hai jise gate voltage se ON/OFF karte hain; aur ON = 1, OFF = 0 se bits, phir logic gates aur AI!",
    "⏱ Timeline (chapters)\n0:00 Sand se AI?!\n0:12 Conductor, insulator aur semiconductor\n0:25 P-N junction aur diode\n0:37 LED, transistor aur bits",
    "📚 Is episode mein:\n• Very pure quartz sand se silicon\n• Conductor (copper), insulator (rubber), semiconductor (silicon)\n• Doping: N-type (extra electrons), P-type (holes)\n• P + N = DIODE: one-way current, forward ≈ 0.7V, reverse ≈ tiny leakage\n• LED = diode + series resistor\n• Transistor = switch; gate voltage se current control\n• ON = 1, OFF = 0 → bits → logic gates → AI",
    "🌐 3 languages me available: Hindi/Hinglish (ye video), English, Bengali (+ English technical terms). On-screen text sab versions me easy English me hai.",
    "🔔 Agla episode: LOGIC GATES. Subscribe karo aur bell dabao!",
    "💬 Comment karo: LED ulta lagao to kya hoga — glow karegi ya nahi?",
    "🎬 Electronics & AI — poori series: [PLAYLIST LINK]\n👥 Community (WhatsApp): " + WA,
    "Note: Diagrams simplified hain — real device geometry nahi. Forward voltage value typical hai (material ke hisaab se thoda badalta hai).",
    "#Electronics #Semiconductor #AI #Diode #Transistor #ScienceInHindi #Hinglish #Shorts",
])

ep03_en_desc = describe([
    "How does sand run AI?! Just a few layers, a little doping and billions of switches — that's the story of AI!",
    "In Episode 3: silicon from very pure quartz sand; conductors, insulators and semiconductors; N-type and P-type doping (both stay neutral); P + N = diode that lets current flow one way only (forward ≈ 0.7V, only tiny leakage in reverse); an LED is also a diode and needs a series resistor; a transistor is a switch controlled by gate voltage (MOSFET example); and ON = 1, OFF = 0 gives bits, logic gates and AI!",
    "⏱ Timeline (chapters)\n0:00 SAND to AI?!\n0:12 Conductor, insulator, semiconductor\n0:25 P-N junction and diode\n0:37 LED, transistor and bits",
    "📚 In this episode:\n• Silicon from very pure quartz sand\n• Conductor (copper), insulator (rubber), semiconductor (silicon)\n• Doping: N-type (extra electrons), P-type (holes)\n• P + N = DIODE: one-way current, forward ≈ 0.7V, reverse ≈ tiny leakage\n• LED = diode + series resistor\n• Transistor = switch; gate voltage controls current\n• ON = 1, OFF = 0 → bits → logic gates → AI",
    "🌐 Available in 3 languages: Hindi/Hinglish, English (this video), Bengali (+ English technical terms). On-screen text stays in easy English in all versions.",
    "🔔 Next episode: LOGIC GATES. Subscribe and hit the bell!",
    "💬 Comment: if you flip the LED, will it glow or not?",
    "🎬 Electronics & AI — full series: [PLAYLIST LINK]\n👥 Community (WhatsApp): " + WA,
    "Note: Diagrams are simplified, not real device geometry. Forward voltage is typical (varies slightly by material).",
    "#Electronics #Semiconductor #AI #Diode #Transistor #STEM #ScienceExplained #Shorts",
])

ep03_bn_desc = describe([
    "বালি থেকে AI কীভাবে চলে?! শুধু কয়েকটা layer, অল্প doping আর billions of switches — এটাই AI-এর গল্প!",
    "Episode 3-এ বুঝুন: খুব pure quartz sand থেকে silicon; conductor, insulator ও semiconductor-এর পার্থক্য; N-type ও P-type doping (দুটোই neutral থাকে); P + N = diode, যা শুধু এক দিকেই current যেতে দেয় (forward ≈ 0.7V, reverse-এ মাত্র tiny leakage); LED-ও একটি diode, তার সাথে series resistor লাগে; transistor হলো একটি switch, gate voltage দিয়ে নিয়ন্ত্রণ (MOSFET উদাহরণ); আর ON = 1, OFF = 0 থেকে bits, logic gates ও AI!",
    "⏱ Timeline (chapters)\n0:00 SAND থেকে AI?!\n0:12 Conductor, insulator, semiconductor\n0:25 P-N junction ও diode\n0:37 LED, transistor ও bits",
    "📚 এই episode-এ:\n• খুব pure quartz sand থেকে silicon\n• Conductor (copper), insulator (rubber), semiconductor (silicon)\n• Doping: N-type (extra electrons), P-type (holes)\n• P + N = DIODE: one-way current, forward ≈ 0.7V, reverse ≈ tiny leakage\n• LED = diode + series resistor\n• Transistor = switch; gate voltage current নিয়ন্ত্রণ করে\n• ON = 1, OFF = 0 → bits → logic gates → AI",
    "🌐 3টি ভাষায় উপলব্ধ: Hindi/Hinglish, English, Bengali (+ English technical terms)। On-screen text সব version-এ easy English-এ থাকে।",
    "🔔 পরের episode: LOGIC GATES। Subscribe করুন আর bell চাপুন!",
    "💬 Comment করুন: LED উল্টো লাগালে জ্বলবে না জ্বলবে না?",
    "🎬 Electronics & AI — পুরো series: [PLAYLIST LINK]\n👥 Community (WhatsApp): " + WA,
    "Note: Diagram গুলো simplified — বাস্তব device geometry নয়। Forward voltage typical value (material অনুযায়ী সামান্য বদলায়)।",
    "#Electronics #Semiconductor #AI #Diode #Transistor #ScienceBengali #STEM #Shorts",
])

ep03_tags_hi = tags(
    ["sand se ai", "sand se chip", "semiconductor kya hai", "diode kya hai",
     "transistor kya hai", "LED kya hai", "N type P type", "doping explained",
     "PN junction", "silicon from sand", "chip kaise banta hai",
     "transistor as switch", "logic gates", "how AI works", "bits 0 1",
     "electronics in hindi", "electronics and ai", "science in hindi",
     "science explained hindi", "hinglish science", "class 12 physics",
     "semiconductor class 12", " diode", "transistor", "semiconductor",
     "अर्धचालक", "डायोड", "ट्रांजिस्टर", "बालू से चिप"],
)
ep03_tags_en = tags(
    ["sand to AI", "sand to chip", "semiconductor explained", "diode explained",
     "transistor explained", "LED explained", "N-type P-type", "doping explained",
     "PN junction", "silicon from sand", "how chips are made",
     "transistor as switch", "MOSFET switch", "logic gates", "how AI works",
     "bits 0 and 1", "electronics basics", "electronics and ai",
     "science explained", "class 12 physics", "semiconductor class 12",
     "semiconductor", "diode", "transistor", "physics shorts"],
)
ep03_tags_bn = tags(
    ["sand se AI", "sand to chip", "semiconductor explained", "diode explained",
     "transistor explained", "LED explained", "N-type P-type", "doping",
     "PN junction", "silicon from sand", "transistor as switch", "logic gates",
     "how AI works", "bits 0 1", "electronics in bengali",
     "science in bengali", "science explained bengali", "electronics and ai",
     "class 12 physics", "semiconductor", "diode", "transistor",
     "বালি থেকে চিপ", "সেমিকন্ডাক্টর", "ডায়োড", "ট্রানজিস্টর"],
)
ep03_chapters = [
    {"at": "0:00", "title": "SAND se AI?!"},
    {"at": "0:12", "title": "Conductor, insulator aur semiconductor"},
    {"at": "0:25", "title": "P-N junction aur diode"},
    {"at": "0:37", "title": "LED, transistor aur bits"},
]
ep03_meta = {
    "episode": "electronics_ep03",
    "title": "SAND se AI?! Semiconductor, Diode & Transistor ⚡ Ep 3",
    "alt_titles": [
        "SAND se AI?! Semiconductor, Diode & Transistor | Electronics & AI Ep 3",
        "Sand Se Chip Kaise Banta Hai? Semiconductor, Diode, Transistor ⚡ Ep 3",
        "How Does Sand Run AI? Semiconductor, Diode & Transistor ⚡ Ep 3 (Hinglish)",
        "বালি থেকে AI?! Semiconductor, Diode ও Transistor | Ep 3",
    ],
    "description": ep03_hi_desc,
    "tags": ep03_tags_hi,
    "chapters": ep03_chapters,
    "hashtags": ["#Electronics", "#Semiconductor", "#AI", "#Diode",
                 "#Transistor", "#ScienceInHindi", "#Hinglish", "#Shorts"],
    "playlist": PLAYLIST,
    "caption_file": ep03_caps["hi"]["caption_file"],
    "caption_language": "Hindi",
    "whatsapp_community": WA,
    "video": ep03_caps["hi"]["video"],
    "localized": {
        "hi": {**ep03_caps["hi"], "label": "Hinglish (Hindi narration)"},
        "en": {**ep03_caps["en"], "label": "English (full English)",
               "title": "How Does Sand Run AI?! Semiconductor, Diode & Transistor ⚡ Ep 3",
               "description": ep03_en_desc, "tags": ep03_tags_en,
               "chapters": ep03_chapters},
        "bn": {**ep03_caps["bn"], "label": "Bengali (+ English technical terms)",
               "title": "বালি থেকে AI?! Semiconductor, Diode ও Transistor ⚡ Ep 3",
               "description": ep03_bn_desc, "tags": ep03_tags_bn,
               "chapters": ep03_chapters},
    },
}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, meta in (("ep02_metadata.json", ep02_meta),
                       ("ep03_metadata.json", ep03_meta)):
        path = OUT / name
        path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n",
                        encoding="utf-8")
        loc = meta["localized"]
        print(f"{name}: title={len(meta['title'])} chars | "
              f"tags hi={len(meta['tags'])} en={len(loc['en']['tags'])} "
              f"bn={len(loc['bn']['tags'])} | desc hi={len(meta['description'])} "
              f"en={len(loc['en']['description'])} bn={len(loc['bn']['description'])}")
        for k in ("tags",):
            for lang in ("hi", "en", "bn"):
                val = meta[k] if lang == "hi" else loc[lang][k]
                if len(val) > 500:
                    print(f"  WARN {name} {lang} {k} {len(val)} > 500")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
