"""Ep03 "SAND se AI" TTS duration probe (temporary dev helper).

Synthesizes the 9 scene voice lines in 3 languages:
  hi  -> Supertonic F1/M1 (same voices as Ep02, Devanagari say text)
  en  -> edge-tts en-IN NeerjaExpressive / Prabhat neural voices
  bn  -> edge-tts bn-IN Tanishaa / Bashkar neural voices
Prints per-line durations and per-scene fit against the locked 59s cue slots.
Cache: cache/ep03_tts/*.wav|mp3. Does NOT modify projects/ or assets/.
"""
from __future__ import annotations

import asyncio
import hashlib
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
import edge_tts

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from voice_audio import decode_voice  # noqa: E402
from build_ep02 import SR, trim_silence  # noqa: E402

CACHE = ROOT / "cache" / "ep03_tts"
CACHE.mkdir(parents=True, exist_ok=True)

EDGE = {
    "en": {"F": ("en-IN-NeerjaExpressiveNeural", "+6%"),
           "M": ("en-IN-PrabhatNeural", "+6%")},
    "bn": {"F": ("bn-IN-TanishaaNeural", "+6%"),
           "M": ("bn-IN-BashkarNeural", "+6%")},
}
PROC = {"eq": True, "compression": True, "normalize": True, "limit": True}

# Locked SFX cue slots from ams_ep03_assets.py cues:
# cuts at 5, 12, 18.5, 25, 32, 37, 45, 51, 59 (59.0s total).
SCENES = [
    {"id": "ep03-hook", "target": 5.0, "lead": 0.14, "gap": 0.10, "tail": 0.08,
     "lines": [("meera",
                "रेत से बना चिप AI कैसे चलाता है?",
                "How does a chip made from sand run AI?",
                "বালি থেকে তৈরি chip AI চালায় কীভাবে?")]},
    {"id": "ep03-lanes", "target": 7.0, "lead": 0.12, "gap": 0.14, "tail": 0.12,
     "lines": [("arjun",
                "कॉपर करंट जाने देता है, रबर रोकता है।",
                "Copper conducts, rubber blocks.",
                "Copper current যেতে দেয়, rubber আটকায়।"),
               ("meera",
                "सिलिकॉन बीच का है, कंट्रोल हो सकता है।",
                "Silicon sits in between, and we can control it.",
                "Silicon মাঝামাঝি, control করা যায়।")]},
    {"id": "ep03-doping", "target": 6.5, "lead": 0.12, "gap": 0.14, "tail": 0.12,
     "lines": [("arjun",
                "थोड़ा डोपिंग: एन-टाइप में एक्स्ट्रा इलेक्ट्रॉन्स,",
                "Add a little doping: N-type gets extra electrons,",
                "একটু doping: N-type-এ বাড়তি electron,"),
               ("meera",
                "पी-टाइप में होल्स।",
                "P-type gets holes.",
                "P-type-এ hole।")]},
    {"id": "ep03-diode", "target": 6.5, "lead": 0.12, "gap": 0.14, "tail": 0.12,
     "lines": [("meera",
                "पी और एन को जोड़ो, बन गया डायोड।",
                "Join P and N, and you get a diode.",
                "P আর N জুড়লেই DIODE।")]},
    {"id": "ep03-oneway", "target": 7.0, "lead": 0.12, "gap": 0.14, "tail": 0.12,
     "lines": [("arjun",
                "एक तरफ़ से करंट आराम से।",
                "One way, current flows.",
                "এক দিকে current চলে।"),
               ("meera",
                "उल्टा लगाओ? लगभग बंद!",
                "Reverse it, and it's almost blocked.",
                "উল্টো করলে? প্রায় বন্ধ!")]},
    {"id": "ep03-led", "target": 5.0, "lead": 0.12, "gap": 0.14, "tail": 0.12,
     "lines": [("arjun",
                "एलईडी भी डायोड है, जो रोशनी देता है।",
                "An LED is a diode that gives light.",
                "LED-ও একটা diode, যেটা আলো দেয়।")]},
    {"id": "ep03-transistor", "target": 8.0, "lead": 0.12, "gap": 0.16, "tail": 0.12,
     "lines": [("meera",
                "ट्रांजिस्टर एक स्विच है।",
                "A transistor is a switch.",
                "Transistor একটা switch।"),
               ("arjun",
                "गेट पर वोल्टेज दो, करंट चालू।",
                "Put voltage on the gate, and current flows.",
                "Gate-এ voltage দিলে current চালু।")]},
    {"id": "ep03-bits", "target": 6.0, "lead": 0.12, "gap": 0.14, "tail": 0.12,
     "lines": [("arjun",
                "ऑन मतलब वन, ऑफ़ मतलब ज़ीरो।",
                "On is one, off is zero.",
                "ON মানে one, OFF মানে zero।"),
               ("meera",
                "अरबों स्विचेस मिलकर ए आई चलाते हैं।",
                "Billions of switches together run AI.",
                "কোটি কোটি switch মিলে AI চালায়।")]},
    {"id": "ep03-next", "target": 8.0, "lead": 0.06, "gap": 0.10, "tail": 0.08,
     "lines": [("meera",
                "एलईडी उल्टी लगाई तो जलेगी? कमेंट करो!",
                "Flip the LED: will it glow? Comment!",
                "LED উল্টো লাগালে জ্বলবে? Comment করো!"),
               ("arjun",
                "नेक्स्ट: लॉजिक गेट्स।",
                "Next: logic gates.",
                "Next: logic gates.")]},
]


def synth_hi(say: str, voice: str, tts_holder: dict, speed: float = 1.05,
             cache_lang: str = "hi") -> np.ndarray:
    params = f"supertonic3|{voice}|{cache_lang}|steps=12|speed={speed}|{say}"
    key = hashlib.sha1(params.encode("utf-8")).hexdigest()[:16]
    raw = CACHE / f"{key}_{voice}.wav"
    if not raw.is_file():
        if tts_holder.get("tts") is None:
            from supertonic import TTS
            # Colab / fresh machines: download ONNX model into the cache on first run
            tts_holder["tts"] = TTS(auto_download=True)
        tts = tts_holder["tts"]
        style = tts.get_voice_style(voice)
        wav, _dur = tts.synthesize(say, voice_style=style, lang="hi",
                                   total_steps=12, speed=speed)
        tts.save_audio(wav, str(raw))
        print("  TTS new   hi", voice, "|", say[:40], flush=True)
    pcm = decode_voice(raw, PROC)
    arr = np.asarray(pcm, dtype=np.float32) / 32768.0
    return trim_silence(arr)


async def _edge_once(text: str, voice: str, rate: str, raw: Path):
    communicator = edge_tts.Communicate(text, voice, rate=rate)
    await communicator.save(str(raw))


def synth_edge(lang: str, text: str, voice_key: str, tts_holder: dict) -> np.ndarray:
    voice, rate = EDGE[lang][voice_key]
    key = hashlib.sha1(f"edge|{voice}|{rate}|{text}".encode("utf-8")).hexdigest()[:16]
    raw = CACHE / f"{key}_{lang}_{voice_key}.mp3"
    if not raw.is_file() or raw.stat().st_size < 1000:
        async def _run():
            last = None
            for attempt in range(3):
                try:
                    await _edge_once(text, voice, rate, raw)
                    return
                except Exception as exc:  # network hiccup retry
                    last = exc
                    await asyncio.sleep(1.5)
            raise last
        asyncio.run(_run())
        print(f"  TTS new   {lang} {voice} | {text[:40]}", flush=True)
    pcm = decode_voice(raw, PROC)
    arr = np.asarray(pcm, dtype=np.float32) / 32768.0
    return trim_silence(arr)


_VOICE_PRESETS = {"F1", "F2", "F3", "F4", "F5",
                  "M1", "M2", "M3", "M4", "M5"}


def _preset_voice(voice_key: str) -> str:
    if voice_key in _VOICE_PRESETS:
        return voice_key
    return "F1" if voice_key == "F" else "M1"


def synth(lang: str, say: str, voice_key: str, tts_holder: dict,
          speed: float | None = None) -> np.ndarray:
    if lang == "hi":
        return synth_hi(say, _preset_voice(voice_key), tts_holder,
                        speed=1.05 if speed is None else speed)
    if lang in ("mag", "bho"):
        # Magahi/Bhojpuri: Devanagari text, Hindi Supertonic voice. Speed is
        # passed by the builder (auto-fitted per scene to the locked cue slot).
        return synth_hi(say, _preset_voice(voice_key), tts_holder,
                        speed=1.20 if speed is None else speed, cache_lang=lang)
    return synth_edge(lang, say, voice_key, tts_holder)


def main() -> int:
    langs = sys.argv[1:] or ["hi", "en", "bn"]
    tts_holder = {"tts": None}
    for lang in langs:
        print(f"\n========== {lang.upper()} ==========")
        total_used = 0.0
        for scene in SCENES:
            durs = []
            for speaker, hi, en, bn in scene["lines"]:
                vk = "F" if speaker == "meera" else "M"
                say = {"hi": hi, "en": en, "bn": bn}[lang]
                arr = synth(lang, say, vk, tts_holder)
                durs.append(len(arr) / SR)
            used = scene["lead"] + sum(durs) + scene["gap"] * (len(durs) - 1) + scene["tail"]
            free = scene["target"] - used
            status = "OK  " if free >= 0 else "OVER"
            total_used += used
            detail = " + ".join(f"{d:.2f}" for d in durs)
            print(f"{status} {scene['id']:<18} slot {scene['target']:>4.1f}s | lines [{detail}] "
                  f"| used {used:5.2f}s | slack {free:+.2f}s", flush=True)
        print(f"-- {lang}: total used {total_used:.2f}s / 59.00s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
