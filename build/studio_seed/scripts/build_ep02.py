"""Build Episode 2: two-voice Hindi dialogue, scene timing, narration and project JSON.

Run:
    python scripts/build_ep02.py
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from validator import validate_project
from voice_audio import decode_voice

OUT_DIR = Path(os.environ.get("AMS_EP02_OUT_DIR", str(ROOT / "projects")))
CACHE_DIR = Path(os.environ.get("AMS_EP02_CACHE", str(ROOT / "cache" / "ep02_tts")))
FPS = 30
SR = 48000
LEAD = 0.55
GAP = 0.36
TAIL = 0.82

SPEAKERS = {
    "meera": {
        "name": "DR. MEERA",
        "role": "PHYSICIST",
        "voice": "F1",
        "color": "gold",
        "avatar": "assets/images/ep02_meera_avatar.png",
        "say_name": "Dr. Meera",
    },
    "arjun": {
        "name": "DR. ARJUN",
        "role": "ELECTRONICS EXPERT",
        "voice": "M1",
        "color": "blue",
        "avatar": "assets/images/ep02_arjun_avatar.png",
        "say_name": "Dr. Arjun",
    },
}

SCRIPT = [
    {
        "id": "ep02-hook",
        "kicker": "EPISODE 2  ·  VOLTAGE & CURRENT",
        "fx": "drift",
        "fx_seed": 101,
        "hero": {"path": "assets/images/ep02_duo_hero.png", "width": 650, "y": 470,
                 "glow_color": "blue", "glow_scale": 0.50},
        "lines": [
            {"speaker": "meera",
             "say": "अर्जुन, तार में बिजली आखिर कैसे बहती है?",
             "text": "Arjun, taar mein bijli aakhir kaise bahti hai?"},
            {"speaker": "arjun",
             "say": "चलो, करंट, वोल्टेज और रेज़िस्टेंस — आसान भाषा में!",
             "text": "Chalo, current, voltage aur resistance — aasaan bhaasha mein!"},
        ],
    },
    {
        "id": "ep02-current",
        "kicker": "CURRENT  ·  ELECTRONS KA BAHAAV",
        "fx": "scan",
        "fx_seed": 112,
        "hero": {"path": "assets/images/ep02_electron_flow.png", "width": 590, "y": 478,
                 "glow_color": "blue", "glow_scale": 0.50},
        "lines": [
            {"speaker": "meera",
             "say": "करंट का मतलब है — कंडक्टर में इलेक्ट्रॉन्स का बहना।",
             "text": "Current ka matlab — conductor mein electrons ka behna."},
            {"speaker": "arjun",
             "say": "स्विच ऑन करते ही तार के अंदर इलेक्ट्रॉन्स दौड़ने लगते हैं!",
             "text": "Switch on karte hi taar ke andar electrons daudne lagte hain!"},
        ],
    },
    {
        "id": "ep02-direction",
        "kicker": "DIRECTION  ·  KAUN KIS TARAF?",
        "fx": "warp",
        "fx_seed": 123,
        "hero": {"path": "assets/images/ep02_direction_twist.png", "width": 670, "y": 480,
                 "glow_color": "blue", "glow_scale": 0.46},
        "lines": [
            {"speaker": "arjun",
             "say": "इलेक्ट्रॉन्स नेगेटिव से पॉजिटिव की ओर जाते हैं।",
             "text": "Electrons negative se positive ki taraf jaate hain."},
            {"speaker": "meera",
             "say": "और कन्वेंशनल करंट पॉजिटिव से नेगेटिव की ओर माना जाता है!",
             "text": "Aur conventional current? Positive se negative ki taraf maana jaata hai!"},
        ],
    },
    {
        "id": "ep02-voltage",
        "kicker": "VOLTAGE  ·  ELECTRIC PUSH",
        "fx": "pulse",
        "fx_seed": 134,
        "hero": {"path": "assets/images/ep02_battery_push.png", "width": 550, "y": 470,
                 "glow_color": "gold", "glow_scale": 0.50},
        "lines": [
            {"speaker": "meera",
             "say": "तो इलेक्ट्रॉन्स चलते क्यों हैं? जवाब है — वोल्टेज!",
             "text": "To electrons chalte kyun hain? Jawaab hai — voltage!"},
            {"speaker": "arjun",
             "say": "बैटरी के टर्मिनल्स के बीच जो पुश है, वही वोल्टेज है।",
             "text": "Battery ke terminals ke beech jo push hai, wahi voltage hai."},
        ],
    },
    {
        "id": "ep02-circuit",
        "kicker": "CIRCUIT  ·  BAND YA TOOTA?",
        "fx": "tunnel",
        "fx_seed": 145,
        "hero": {"path": "assets/images/ep02_circuit_loop.png", "width": 430, "y": 480,
                 "glow_color": "gold", "glow_scale": 0.50},
        "lines": [
            {"speaker": "meera",
             "say": "करंट तभी बहता है जब सर्किट पूरा बंद हो।",
             "text": "Current tabhi bahta hai jab circuit poora band ho."},
            {"speaker": "arjun",
             "say": "स्विच खुला है? सर्किट टूटा — और करंट तुरंत बंद!",
             "text": "Switch khula hai? Circuit toota — aur current turant band!"},
        ],
    },
    {
        "id": "ep02-resistance",
        "kicker": "RESISTANCE  ·  CURRENT KA VIRODH",
        "fx": "pulse",
        "fx_seed": 156,
        "hero": {"path": "assets/images/ep02_resistor.png", "width": 600, "y": 472,
                 "glow_color": "gold", "glow_scale": 0.48},
        "lines": [
            {"speaker": "arjun",
             "say": "रास्ता संकरा हो तो भीड़ रुकती है — तार में भी विरोध होता है।",
             "text": "Raasta sankra ho to bheed rukti hai — taar mein bhi virodh hota hai."},
            {"speaker": "meera",
             "say": "इसी विरोध को रेज़िस्टेंस कहते हैं।",
             "text": "Isi virodh ko resistance kehte hain."},
        ],
    },
    {
        "id": "ep02-ohms-law",
        "kicker": "OHM'S LAW  ·  V = I × R",
        "fx": "warp",
        "fx_seed": 167,
        "hero": {"path": "assets/images/ep02_ohms_law.png", "width": 470, "y": 472,
                 "glow_color": "gold", "glow_scale": 0.50},
        "lines": [
            {"speaker": "meera",
             "say": "और वोल्टेज, करंट और रेज़िस्टेंस — तीनों जुड़े हैं।",
             "text": "Aur voltage, current aur resistance — teeno jude hain."},
            {"speaker": "arjun",
             "say": "वोल्टेज बराबर करंट गुणा रेज़िस्टेंस — यही ओम का नियम है!",
             "text": "Voltage = Current × Resistance — yahi Ohm's Law hai!"},
        ],
    },
    {
        "id": "ep02-bulb-chip",
        "kicker": "POWER  ·  BULB SE CHIP TAK",
        "fx": "scan",
        "fx_seed": 178,
        "hero": {"path": "assets/images/ep02_bulb_chip.png", "width": 570, "y": 476,
                 "glow_color": "gold", "glow_scale": 0.50},
        "lines": [
            {"speaker": "arjun",
             "say": "बल्ब के फिलामेंट में रेज़िस्टेंस करंट को गर्मी और रोशनी बनाता है।",
             "text": "Bulb ke filament mein resistance current ko garmi aur roshni banata hai."},
            {"speaker": "meera",
             "say": "और चिप के अंदर ट्रांजिस्टर हर पल करंट को कंट्रोल करते हैं!",
             "text": "Aur chip ke andar transistor har pal current ko control karte hain!"},
        ],
    },
    {
        "id": "ep02-next",
        "kicker": "NEXT TIME  ·  EPISODE 3",
        "fx": "tunnel",
        "fx_seed": 189,
        "tail": 1.25,
        "hero": {"path": "assets/images/ep02_next_semicon.png", "width": 630, "y": 474,
                 "glow_color": "blue", "glow_scale": 0.48},
        "lines": [
            {"speaker": "meera",
             "say": "करंट बहाव है, वोल्टेज पुश है, और रेज़िस्टेंस कंट्रोल — याद रखना!",
             "text": "Current bahaav hai, voltage push hai, resistance control — yaad rakhna!"},
            {"speaker": "arjun",
             "say": "अगले एपिसोड में — सेमीकंडक्टर, डायोड और ट्रांजिस्टर! मिलते हैं!",
             "text": "Agle episode mein — semiconductor, diode aur transistor! Milte hain!"},
        ],
    },
]


def T(text, size=64, y=540, anim="fade", start=0.1, color=None, fade_in=None, **kw):
    el = {"kind": "text", "text": text, "size": size, "y": y,
          "anim": anim, "start": start}
    if color:
        el["color"] = color
    if fade_in is not None:
        el["in"] = fade_in
    el.update(kw)
    return el


def R(y=540, width=220, start=0.8, fade_in=0.5, color=None, **kw):
    el = {"kind": "rule", "y": y, "width": width, "start": start, "in": fade_in}
    if color:
        el["color"] = color
    el.update(kw)
    return el


def C(items, size=40, y=1450, start=2.0, stagger=0.45, fade_in=0.3, **kw):
    el = {"kind": "chips", "items": items, "size": size, "y": y,
          "start": start, "stagger": stagger, "in": fade_in}
    el.update(kw)
    return el


def I(path, width=200, x=540, y=1680, start=3.0, fade_in=0.55, **kw):
    el = {"kind": "image", "path": path, "width": width, "x": x, "y": y,
          "start": start, "in": fade_in, "bob": 4, "bob_speed": 0.95,
          "glow": True, "glow_color": "blue", "glow_scale": 0.45}
    el.update(kw)
    return el


# ---------------------------------------------------------------- posters

def poster_hook(t):
    l2 = t["l2"]
    return [
        T("BIJLI KAISE", size=82, y=1038, anim="words", start=0.18, stagger=0.10),
        T("BAHTI HAI?", size=124, y=1128, color="gold", anim="typewriter",
          start=0.80, duration=0.9),
        R(y=1300, width=210, start=0.95),
        T("Do scientists. Ek sawaal. Aasaan science!", size=42, y=1350,
          anim="fade", start=round(l2 + 0.05, 2), fade_in=0.5),
        C(["CURRENT", "VOLTAGE", "RESISTANCE"], size=38, y=1510,
          start=round(l2 + 0.55, 2), stagger=0.45, gap=16),
        I("assets/images/ep01_battery.png", width=190, x=360, y=1680,
          start=round(l2 + 1.15, 2), glow_color="gold"),
        I("assets/images/ep01_resistor.png", width=190, x=720, y=1680,
          start=round(l2 + 1.30, 2), glow_color="blue", bob_speed=1.05),
    ]


def poster_current(t):
    l2 = t["l2"]
    return [
        T("ELECTRONS KA", size=88, y=1040, anim="words", start=0.18, stagger=0.11),
        T("BAHAAV", size=140, y=1145, color="blue", tracking=6,
          anim="typewriter", start=0.85, duration=0.8),
        R(y=1330, width=210, start=1.05),
        C(["CONDUCTOR", "COPPER WIRE", "SWITCH ON"], size=38, y=1490,
          start=round(l2 + 0.35, 2), stagger=0.5, gap=16),
        T("Charge ka flow hi current hai.", size=42, y=1610, anim="fade",
          start=round(t["e2"] - 0.35, 2), fade_in=0.45),
    ]


def poster_direction(t):
    l2 = t["l2"]
    return [
        T("ELECTRONS", size=70, y=1030, color="blue", tracking=4,
          anim="words", start=0.15, stagger=0.10),
        T("-  TO  +", size=108, y=1112, color="blue", tracking=4,
          anim="typewriter", start=0.65, duration=0.6),
        T("electrons ka raasta", size=38, y=1245, anim="fade",
          start=1.25, fade_in=0.4),
        T("CONVENTIONAL CURRENT", size=58, y=1335, color="gold", tracking=2,
          anim="words", start=round(l2 + 0.05, 2), stagger=0.10),
        T("+  TO  -", size=108, y=1410, color="gold", tracking=4,
          anim="typewriter", start=round(l2 + 0.55, 2), duration=0.6),
        T("positive se negative ka rule", size=38, y=1545, anim="fade",
          start=round(l2 + 1.15, 2), fade_in=0.4),
    ]


def poster_voltage(t):
    l2 = t["l2"]
    return [
        T("BATTERY KA", size=86, y=1045, anim="words", start=0.20, stagger=0.11),
        T("PUSH", size=156, y=1148, color="gold", tracking=10,
          anim="typewriter", start=0.90, duration=0.75),
        R(y=1345, width=210, start=1.10),
        T("Voltage = Potential Difference", size=46, y=1395, color="blue",
          anim="fade", start=round(l2 + 0.15, 2), fade_in=0.5),
        C([{"text": "1.5V CELL", "color": "gold"},
           {"text": "9V BATTERY", "color": "blue"},
           {"text": "12V CAR", "color": "gold"}],
          size=36, y=1525, start=round(l2 + 0.75, 2), stagger=0.45, gap=14),
        I("assets/images/ep01_battery.png", width=210, x=540, y=1700,
          start=round(l2 + 1.35, 2), glow_color="gold"),
    ]


def poster_circuit(t):
    l2 = t["l2"]
    return [
        T("LOOP POORA", size=102, y=1045, anim="words", start=0.20, stagger=0.12),
        T("TABHI CURRENT!", size=92, y=1170, color="gold", anim="typewriter",
          start=0.95, duration=0.85),
        R(y=1335, width=210, start=1.15),
        T("ON = circuit band  |  OFF = circuit toota", size=38, y=1385,
          anim="fade", start=round(l2 + 0.15, 2), fade_in=0.5),
        C([{"text": "ON: CURRENT", "color": "gold"},
           {"text": "OFF: NO CURRENT", "color": "blue"}],
          size=40, y=1520, start=round(l2 + 0.75, 2), stagger=0.5, gap=20),
    ]


def poster_resistance(t):
    l2 = t["l2"]
    return [
        T("RASTA SANKRA,", size=84, y=1045, anim="words", start=0.20, stagger=0.11),
        T("BHEED RUKTI HAI", size=82, y=1150, color="gold", anim="typewriter",
          start=0.95, duration=0.85),
        R(y=1310, width=210, start=1.10),
        T("Isi virodh ka naam: RESISTANCE", size=46, y=1360, anim="fade",
          start=round(l2 + 0.05, 2), fade_in=0.45),
        C([{"text": "RESISTOR", "color": "blue"},
           {"text": "OHM (Ω)", "color": "gold"},
           {"text": "CURRENT CONTROL", "color": "blue"}],
          size=38, y=1500, start=round(l2 + 0.5, 2), stagger=0.5, gap=16),
    ]


def poster_ohm(t):
    l2 = t["l2"]
    return [
        T("OHM'S LAW", size=118, y=1040, color="gold", tracking=4,
          anim="typewriter", start=round(l2 + 0.05, 2), duration=0.8),
        T("Voltage = Current × Resistance", size=54, y=1205, anim="words",
          start=round(l2 + 0.45, 2), stagger=0.12),
        R(y=1345, width=210, start=round(l2 + 0.75, 2), fade_in=0.45),
        C([{"text": "V IN VOLTS", "color": "gold"},
           {"text": "I IN AMPERES", "color": "blue"},
           {"text": "R IN OHMS", "color": "blue"}],
          size=38, y=1480, start=round(l2 + 1.05, 2), stagger=0.5, gap=16),
        T("Teeno ka seedha rishta!", size=44, y=1610, color="blue",
          anim="fade", start=round(l2 + 1.9, 2), fade_in=0.5),
    ]


def poster_bulb(t):
    l2 = t["l2"]
    return [
        T("GARMI + ROSHNI", size=84, y=1045, anim="words", start=0.20, stagger=0.11),
        T("BULB SE CHIP TAK", size=82, y=1150, color="gold", anim="typewriter",
          start=0.95, duration=0.85),
        R(y=1310, width=210, start=1.10),
        T("Filament = resistance.  Transistor = control.", size=40, y=1360,
          anim="fade", start=round(l2 + 0.1, 2), fade_in=0.45),
        C([{"text": "BULB", "color": "gold"},
           {"text": "HEATER", "color": "blue"},
           {"text": "CHIP", "color": "blue"},
           {"text": "TRANSISTOR", "color": "gold"}],
          size=36, y=1510, start=round(l2 + 0.6, 2), stagger=0.45, gap=14,
          max_width=900),
    ]


def poster_next(t):
    l2 = t["l2"]
    return [
        T("NEXT TIME  ·  EPISODE 3", size=28, y=1026, color="gold",
          anim="fade", start=0.12, fade_in=0.45, tracking=3.2),
        T("SEMICONDUCTOR", size=88, y=1070, anim="words", start=0.30, stagger=0.11),
        T("DIODE & TRANSISTOR", size=82, y=1180, color="gold", anim="typewriter",
          start=1.05, duration=0.8),
        R(y=1338, width=210, start=1.25),
        T("Chip ke andar ka asli jaadu!", size=48, y=1390, color="blue",
          anim="fade", start=round(l2 + 0.1, 2), fade_in=0.5),
        C([{"text": "SEMICONDUCTOR", "color": "blue"},
           {"text": "DIODE", "color": "gold"},
           {"text": "TRANSISTOR", "color": "gold"},
           {"text": "CHIP", "color": "blue"}],
          size=34, y=1530, start=round(l2 + 0.7, 2), stagger=0.4, gap=12,
          max_width=920),
    ]


POSTERS = {
    "ep02-hook": poster_hook,
    "ep02-current": poster_current,
    "ep02-direction": poster_direction,
    "ep02-voltage": poster_voltage,
    "ep02-circuit": poster_circuit,
    "ep02-resistance": poster_resistance,
    "ep02-ohms-law": poster_ohm,
    "ep02-bulb-chip": poster_bulb,
    "ep02-next": poster_next,
}


# ---------------------------------------------------------------- audio

def trim_silence(arr, threshold=0.010, pad=0.06):
    idx = np.where(np.abs(arr) > threshold)[0]
    if len(idx) == 0:
        return arr
    a = max(0, int(idx[0]) - int(pad * SR))
    b = min(len(arr), int(idx[-1]) + int(pad * SR))
    return arr[a:b]


def synthesize_line(line, speaker, tts_holder):
    voice = speaker["voice"]
    params = f"supertonic3|{voice}|hi|steps=12|speed=1.05|{line['say']}"
    key = hashlib.sha1(params.encode("utf-8")).hexdigest()[:16]
    raw = CACHE_DIR / f"{key}_{voice}.wav"
    if not raw.is_file():
        if tts_holder.get("tts") is None:
            from supertonic import TTS
            tts_holder["tts"] = TTS(auto_download=False)
        tts = tts_holder["tts"]
        style = tts.get_voice_style(voice)
        wav, _dur = tts.synthesize(line["say"], voice_style=style, lang="hi",
                                   total_steps=12, speed=1.05)
        tts.save_audio(wav, str(raw))
        print("TTS new :", voice, "|", line["text"][:46], "...")
    else:
        print("TTS cache:", voice, "|", line["text"][:46], "...")
    pcm = decode_voice(raw, {"eq": True, "compression": True,
                             "normalize": True, "limit": True})
    arr = np.asarray(pcm, dtype=np.float32) / 32768.0
    arr = trim_silence(arr)
    n = min(len(arr) // 2, int(0.012 * SR))
    if n > 0:
        ramp = np.linspace(0.0, 1.0, n, dtype=np.float32)
        arr[:n] *= ramp
        arr[-n:] *= ramp[::-1]
    return arr



LAYOUT = {
    "ep02-hook": {
        "hero": (900, 510),
        "poster": [
            {"y": 896, "size": 68},
            {"y": 972, "size": 100},
            {"y": 1110},
            {"y": 1134, "size": 36},
            {"y": 1244, "size": 30},
            {"y": 1352, "width": 150, "x": 360},
            {"y": 1352, "width": 150, "x": 720},
        ],
    },
    "ep02-current": {
        "hero": (900, 510),
        "poster": [
            {"y": 896, "size": 72},
            {"y": 980, "size": 112},
            {"y": 1124},
            {"y": 1218, "size": 32},
            {"y": 1302, "size": 38},
        ],
    },
    "ep02-direction": {
        "hero": (920, 510),
        "poster": [
            {"y": 896, "size": 50},
            {"y": 948, "size": 80},
            {"y": 1034, "size": 30},
            {"y": 1112, "size": 44},
            {"y": 1166, "size": 78},
            {"y": 1252, "size": 30},
        ],
    },
    "ep02-voltage": {
        "hero": (880, 510),
        "poster": [
            {"y": 896, "size": 68},
            {"y": 972, "size": 118},
            {"y": 1120},
            {"y": 1144, "size": 38},
            {"y": 1246, "size": 30},
            {"y": 1348, "width": 150, "x": 540},
        ],
    },
    "ep02-circuit": {
        "hero": (760, 500),
        "poster": [
            {"y": 920, "size": 86},
            {"y": 1012, "size": 78},
            {"y": 1122},
            {"y": 1146, "size": 33},
            {"y": 1248, "size": 32},
        ],
    },
    "ep02-resistance": {
        "hero": (920, 510),
        "poster": [
            {"y": 920, "size": 70},
            {"y": 1004, "size": 68},
            {"y": 1092},
            {"y": 1118, "size": 40},
            {"y": 1244, "size": 32},
        ],
    },
    "ep02-ohms-law": {
        "hero": (840, 505),
        "poster": [
            {"y": 910, "size": 94},
            {"y": 1018, "size": 46},
            {"y": 1098},
            {"y": 1190, "size": 32},
            {"y": 1284, "size": 40},
        ],
    },
    "ep02-bulb-chip": {
        "hero": (880, 510),
        "poster": [
            {"y": 908, "size": 68},
            {"y": 988, "size": 66},
            {"y": 1086},
            {"y": 1110, "size": 33},
            {"y": 1228, "size": 32},
        ],
    },
    "ep02-next": {
        "hero": (900, 510),
        "poster": [
            {"y": 900, "size": 26},
            {"y": 938, "size": 70},
            {"y": 1012, "size": 68},
            {"y": 1110},
            {"y": 1134, "size": 40},
            {"y": 1278, "size": 29},
        ],
    },
}


def apply_layout(scene_id, elements):
    plan = LAYOUT[scene_id]
    elements[0]["y"] = 1820
    elements[2]["width"], elements[2]["y"] = plan["hero"]
    elements[3]["y"] = 1566
    poster = elements[4:]
    if len(poster) != len(plan["poster"]):
        raise ValueError("poster mismatch: " + scene_id)
    for element, item in zip(poster, plan["poster"]):
        for key in ("y", "size", "width", "x"):
            if key in item:
                element[key] = item[key]
    return elements



FLOW_BUILDERS = {}


def _flow_mapper(elements, native):
    hero = elements[2]
    width = float(hero["width"])
    k = width / float(native[0])
    left = float(hero["x"]) - width / 2.0
    top = float(hero["y"]) - float(native[1]) * k / 2.0

    def pt(x, y, weight=1.0):
        return [round(left + x * k, 2), round(top + y * k, 2), weight]

    def rect(x0, y0, x1, y1):
        return [round(left + x0 * k, 2), round(top + y0 * k, 2),
                round(left + x1 * k, 2), round(top + y1 * k, 2)]

    return pt, rect, k


def _rounded_loop(x0, y0, x1, y1, r, steps=5):
    pts = []

    def arc(cx, cy, a0, a1):
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))

    arc(x0 + r, y1 - r, 180, 90)
    arc(x1 - r, y1 - r, 90, 0)
    arc(x1 - r, y0 + r, 0, -90)
    arc(x0 + r, y0 + r, -90, -180)
    return pts


def flow_current(elements):
    pt, rect, k = _flow_mapper(elements, (820, 460))
    return {
        "kind": "flow", "start": 0.24, "in": 0.55,
        "paths": [{
            "points": [pt(128, 230), pt(250, 228), pt(410, 232),
                       pt(560, 228), pt(705, 230)],
            "color": "blue", "count": 11, "speed": 105, "size": 9.0,
            "trail": 0.20, "wobble": 15, "wobble_speed": 1.9, "phase": 0.0,
        }],
    }


def flow_direction(elements):
    pt, rect, k = _flow_mapper(elements, (880, 470))
    return {
        "kind": "flow", "start": 0.24, "in": 0.55,
        "paths": [
            {"points": [pt(112, 165), pt(766, 165)], "color": "blue",
             "count": 11, "speed": 112, "size": 8.0, "trail": 0.19,
             "wobble": 10, "wobble_speed": 1.7, "phase": 0.0},
            {"points": [pt(768, 359), pt(112, 359)], "color": "gold",
             "count": 11, "speed": 112, "size": 8.0, "trail": 0.19,
             "wobble": 10, "wobble_speed": 1.7, "phase": 0.45},
        ],
    }


def flow_voltage(elements):
    pt, rect, k = _flow_mapper(elements, (820, 520))
    return {
        "kind": "flow", "start": 0.24, "in": 0.55,
        "paths": [{
            "points": [pt(170, 220), pt(110, 220), pt(110, 430),
                       pt(700, 430), pt(700, 220), pt(642, 220)],
            "color": "blue", "count": 16, "speed": 160, "size": 8.0,
            "trail": 0.16, "wobble": 3.0, "wobble_speed": 2.0, "phase": 0.0,
        }],
    }


def flow_circuit(elements):
    pt, rect, k = _flow_mapper(elements, (700, 620))
    loop = _rounded_loop(130, 160, 570, 480, 80, steps=5)
    return {
        "kind": "flow", "start": 0.24, "in": 0.55,
        "paths": [{
            "points": [pt(x, y) for x, y in loop],
            "closed": True, "color": "blue", "count": 18, "speed": 165,
            "size": 8.0, "trail": 0.17, "wobble": 2.0, "wobble_speed": 1.8,
            "phase": 0.0,
        }],
        "occluders": [rect(80, 254, 180, 386), rect(284, 84, 416, 216),
                      rect(280, 448, 444, 500)],
    }


def flow_resistance(elements):
    pt, rect, k = _flow_mapper(elements, (820, 440))
    return {
        "kind": "flow", "start": 0.24, "in": 0.55,
        "paths": [{
            "points": [pt(92, 230, 1.0), pt(282, 230, 1.0),
                       pt(298, 230, 0.42), pt(522, 230, 0.42),
                       pt(538, 230, 1.0), pt(728, 230, 1.0)],
            "color": "blue", "count": 16, "speed": 168, "size": 8.0,
            "trail": 0.16, "wobble": 3.0, "wobble_speed": 2.1, "phase": 0.0,
        }],
    }


def flow_bulb(elements):
    pt, rect, k = _flow_mapper(elements, (760, 500))
    return {
        "kind": "flow", "start": 0.30, "in": 0.5,
        "paths": [
            {"points": [pt(352, 260), pt(430, 260), pt(476, 291)],
             "color": "blue", "count": 5, "speed": 88, "size": 6.5,
             "trail": 0.16, "wobble": 2.5, "wobble_speed": 2.0, "phase": 0.0},
            {"points": [pt(548, 320), pt(566, 300), pt(566, 280),
                        pt(584, 262), pt(602, 262)],
             "color": "blue", "count": 4, "speed": 55, "size": 4.5,
             "trail": 0.12, "wobble": 0.5, "wobble_speed": 2.2, "phase": 0.3},
        ],
    }


FLOW_BUILDERS.update({
    "ep02-current": flow_current,
    "ep02-direction": flow_direction,
    "ep02-voltage": flow_voltage,
    "ep02-circuit": flow_circuit,
    "ep02-resistance": flow_resistance,
    "ep02-bulb-chip": flow_bulb,
})


def insert_flow(scene_id, elements):
    elements[:] = [e for e in elements
                   if not (isinstance(e, dict) and e.get("kind") == "flow")]
    builder = FLOW_BUILDERS.get(scene_id)
    if builder is None:
        return elements
    flow = builder(elements)
    if flow is not None:
        elements.insert(3, flow)
    return elements


def build():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    tts_holder = {"tts": None}

    scenes = []
    audio_lines = []
    scene_starts = []
    total_frames = 0
    txt_rows = ["Electronics Ep 02 - Voltage aur Current ka Khel",
                "Hindi narration script (Hinglish on-screen text)", ""]

    for spec in SCRIPT:
        lines = []
        for raw_line in spec["lines"]:
            speaker = SPEAKERS[raw_line["speaker"]]
            pcm = synthesize_line(raw_line, speaker, tts_holder)
            lines.append({"speaker": raw_line["speaker"], "text": raw_line["text"],
                          "say": raw_line["say"], "pcm": pcm,
                          "dur": len(pcm) / SR})
        lead = spec.get("lead", LEAD)
        gap = spec.get("gap", GAP)
        tail = spec.get("tail", TAIL)
        placed = []
        cursor = lead
        for index, line in enumerate(lines):
            placed.append({
                "speaker": line["speaker"],
                "say": line["say"],
                "text": line["text"],
                "pcm": line["pcm"],
                "start": round(cursor, 3),
                "end": round(cursor + line["dur"], 3),
            })
            if index < len(lines) - 1:
                cursor += line["dur"] + gap
        raw_duration = placed[-1]["end"] + tail
        frames = int(math.ceil(raw_duration * FPS - 1e-6))
        duration = frames / FPS
        scene_start = total_frames / FPS
        times = {"l1": placed[0]["start"], "e1": placed[0]["end"],
                 "l2": placed[1]["start"], "e2": placed[1]["end"],
                 "dur": duration}
        spec_t = dict(times)
        elements = base_elements(spec, placed)
        elements.extend(POSTERS[spec["id"]](spec_t))
        elements = apply_layout(spec["id"], elements)
        insert_flow(spec["id"], elements)
        scenes.append({
            "id": spec["id"],
            "template": "text_flow",
            "duration": round(duration, 4),
            "elements": elements,
            "fx": spec["fx"],
            "fx_seed": spec["fx_seed"],
        })
        audio_lines.append((scene_start, placed))
        scene_starts.append(scene_start)
        total_frames += frames

        txt_rows.append(f"SCENE {len(scenes)} [{scene_start:.2f}s - {scene_start + duration:.2f}s] {spec['id']}")
        for line in placed:
            sp = SPEAKERS[line["speaker"]]
            txt_rows.append(f"  [{scene_start + line['start']:.2f}s] {sp['say_name']} "
                            f"({sp['voice']}): {line['say']}")
        txt_rows.append("")
        print(f"scene {len(scenes)} {spec['id']}: {duration:.2f}s "
              f"(L1 {placed[0]['start']:.2f}-{placed[0]['end']:.2f}, "
              f"L2 {placed[1]['start']:.2f}-{placed[1]['end']:.2f})")

    # narration track
    total_samples = int(round(total_frames / FPS * SR))
    narration = np.zeros(total_samples, dtype=np.float32)
    for scene_start, placed in audio_lines:
        for line in placed:
            idx = int(round((scene_start + line["start"]) * SR))
            pcm = line["pcm"]
            end = min(total_samples, idx + len(pcm))
            if idx < total_samples:
                narration[idx:end] += pcm[:end - idx]
    peak = float(np.max(np.abs(narration))) if total_samples else 0.0
    if peak > 0.95:
        narration *= 0.95 / peak
    sf.write(str(OUT_DIR / "electronics_ep02_narration.wav"), narration, SR,
             subtype="PCM_16")
    total_duration = total_frames / FPS

    # audio tracks
    tracks = [
        {"role": "music", "wav": "audio/ep01_nature.wav", "gain": 0.05},
        {"role": "narration", "wav": "electronics_ep02_narration.wav"},
    ]
    whoosh_gains = [0.10, 0.22, 0.12, 0.20, 0.10, 0.22, 0.12, 0.24]
    for index in range(len(scenes) - 1):
        tracks.append({"role": "sfx", "wav": "audio/whoosh.wav",
                       "start": round(scene_starts[index + 1] - 0.32, 2),
                       "gain": whoosh_gains[index]})
    tracks.append({"role": "sfx", "wav": "audio/impact.wav", "start": 0.04, "gain": 0.18})
    tracks.append({"role": "sfx", "wav": "audio/impact.wav",
                   "start": round(scene_starts[6] + 0.18, 2), "gain": 0.16})
    tracks.append({"role": "sfx", "wav": "audio/impact.wav",
                   "start": round(scene_starts[8] + 0.02, 2), "gain": 0.26})

    project = {
        "uss_version": "0.1",
        "project": {
            "name": "Electronics Ep 02 | Voltage aur Current ka Khel",
            "width": 1080, "height": 1920, "fps": FPS,
            "output": "electronics_ep02.mp4",
        },
        "brand": {"background": "#0B1220", "foreground": "#F5EEDD", "accent": "#FFC857"},
        "scenes": scenes,
        "audio": {
            "ducking": {"duck_gain": 0.35, "attack": 0.06, "release": 0.5},
            "tracks": tracks,
        },
    }
    validate_project(project, OUT_DIR)
    draft = json.loads(json.dumps(project))
    draft["project"].update(name="Electronics Ep 02 Draft", width=540, height=960,
                            output="electronics_ep02_draft.mp4")

    (OUT_DIR / "electronics_ep02.json").write_text(
        json.dumps(project, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT_DIR / "electronics_ep02_draft.json").write_text(
        json.dumps(draft, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT_DIR / "electronics_ep02.txt").write_text("\n".join(txt_rows).strip() + "\n",
                                                  encoding="utf-8")
    print(f"TOTAL: {total_frames} frames | {total_duration:.2f}s | "
          f"narration peak {peak:.3f}")
    print("wrote:", OUT_DIR / "electronics_ep02.json")
    print("wrote:", OUT_DIR / "electronics_ep02_draft.json")
    print("wrote:", OUT_DIR / "electronics_ep02_narration.wav")
    print("wrote:", OUT_DIR / "electronics_ep02.txt")


def base_elements(spec, placed):
    elements = [
        {
            "kind": "cast", "x": 540, "y": 176, "card_width": 448,
            "height": 148, "gap": 32, "start": 0.06, "in": 0.5,
            "members": [
                {"id": "meera", "name": "DR. MEERA", "role": "PHYSICIST",
                 "avatar": SPEAKERS["meera"]["avatar"], "color": "gold"},
                {"id": "arjun", "name": "DR. ARJUN", "role": "ELECTRONICS EXPERT",
                 "avatar": SPEAKERS["arjun"]["avatar"], "color": "blue"},
            ],
        },
        T(spec["kicker"], size=26, y=46, color="gold", anim="fade",
          start=0.04, fade_in=0.5, tracking=3.2),
    ]
    hero = spec["hero"]
    elements.append({
        "kind": "image", "path": hero["path"], "width": hero["width"],
        "x": 540, "y": hero["y"], "start": 0.16, "in": 0.72, "bob": 5,
        "bob_speed": 0.85, "zoom_in": 0.06, "glow": True,
        "glow_color": hero.get("glow_color", "blue"),
        "glow_scale": hero.get("glow_scale", 0.50),
    })
    dlg_lines = []
    for line in placed:
        sp = SPEAKERS[line["speaker"]]
        dlg_lines.append({
            "speaker": line["speaker"], "name": sp["name"], "color": sp["color"],
            "text": line["text"], "start": line["start"], "end": line["end"],
        })
    elements.append({
        "kind": "dialogue", "x": 540, "y": 868, "width": 948, "height": 216,
        "size": 42, "start": max(0.0, dlg_lines[0]["start"] - 0.16),
        "end": dlg_lines[-1]["end"] + 0.22, "lines": dlg_lines,
    })
    return elements


if __name__ == "__main__":
    build()
