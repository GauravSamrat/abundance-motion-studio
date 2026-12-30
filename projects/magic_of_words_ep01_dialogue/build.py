"""episode.json -> layers, sound stems, narration, AMS project, PLAN.md.
Copy this folder to <AMS>/projects/magic_of_words_ep01, then from the AMS root:
  python projects/magic_of_words_ep01/build.py
  python src/engine.py render projects/magic_of_words_ep01/ams_project.json
"""
import json, math, sys, wave
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "src"))
EP = json.loads((HERE / "episode.json").read_text(encoding="utf-8"))
IMG, AUD = HERE / "assets", HERE / "audio"
IMG.mkdir(exist_ok=True); (AUD / "narration").mkdir(parents=True, exist_ok=True)
W, H, SR, FPS = 1080, 1920, 48000, EP["fps"]
INK, IVORY, GOLD, DEEPGOLD = (43,42,40), (244,238,223), (217,178,105), (138,94,22)
LIGHT_BG = {"page", "title"}
if not features.check("raqm"):
    sys.exit("Pillow has no RAQM shaping, so Hindi would render wrong.")

def font(size):
    return ImageFont.truetype(str(HERE / "fonts/TiroDevanagariHindi-Regular.ttf"), size)

def wrap(text, f, width):
    lines = []
    for para in text.split("\n"):
        cur = []
        for w in para.split():
            if cur and f.getlength(" ".join(cur + [w])) > width:
                lines.append(cur); cur = []
            cur.append(w)
        lines.append(cur)
    return lines

def text_layers(shot):
    """One transparent PNG per line, so lines can fade in one by one."""
    light = shot["bg"] in LIGHT_BG
    base, accent = (INK, DEEPGOLD) if light else (IVORY, GOLD)
    centred = shot["treatment"] in ("title", "word", "phrase")
    size = shot["size"]
    while True:
        f = font(size); lines = wrap(shot["hi"], f, 860); step = int(size * 1.62)
        if len(lines) * step <= 1180: break
        size -= 2
    if size < 44: sys.exit(f"{shot['id']}: text too long for a phone, split the shot")
    top = (H - len(lines) * step) // 2 - (120 if shot["bg"] not in ("page","quiet","title") else 0)
    top = max(250, top)
    out = []
    for n, words in enumerate(lines):
        line = " ".join(words)
        im = Image.new("RGBA", (W, step + 40), (0,0,0,0))
        x = (W - f.getlength(line)) / 2 if centred else 110
        layer = im.copy()
        d = ImageDraw.Draw(layer)
        for w in words:
            col = accent if any(e in w for e in shot["emphasis"]) else base
            d.text((x, 20), w, font=f, fill=col)
            x += f.getlength(w + " ")
        if not light:
            a = layer.getchannel("A").filter(ImageFilter.GaussianBlur(10)).point(lambda v: min(255, v * 2))
            sh = Image.new("RGBA", im.size, (8,6,5,0)); sh.putalpha(a)
            layer = Image.alpha_composite(sh, layer)
        p = IMG / f"{shot['id']}_line{n:02d}.png"
        layer.save(p); out.append((p, top + n * step, step + 40))
    return out

# ---------- backgrounds: simple painted shapes, original ----------
def glow(img, x, y, r, colour, strength):
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).ellipse((x-r, y-r, x+r, y+r), fill=int(255*strength))
    m = m.filter(ImageFilter.GaussianBlur(r * .55))
    return Image.composite(Image.new("RGB", (W, H), colour), img, m)

def background(name):
    rng = np.random.default_rng(11)
    if name in LIGHT_BG:
        a = np.array(IVORY, float) + rng.normal(0, 2.2, (H, W, 1))
        im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
        d = ImageDraw.Draw(im)
        if name == "title":
            d.rectangle((90, 150, W-90, H-150), outline=DEEPGOLD, width=3)
            d.rectangle((110, 170, W-110, H-170), outline=DEEPGOLD, width=1)
        else:
            d.line((60, 0, 60, H), fill=(216,205,180), width=3)
        return im
    im = Image.new("RGB", (W, H), (25,22,20))
    warm, dark = (190,120,50), (12,10,9)
    if name == "quiet": return glow(im, 540, 960, 560, (70,50,30), .5)
    if name == "line":
        ImageDraw.Draw(im).line((140, 1580, 940, 1580), fill=GOLD, width=2)
        return im
    im = glow(im, 540, 1350, 620, warm, .55)
    d = ImageDraw.Draw(im)
    if name == "lamp":
        im = glow(im, 250, 300, 260, (240,200,130), .6); d = ImageDraw.Draw(im)
        for x in (400, 680): im = glow(im, x, 1500, 26, (250,225,170), .9)
    elif name == "glass":
        for x in (330, 760):
            d.arc((x-130, 1180, x+130, 1560), 0, 180, fill=IVORY, width=4)
            d.line((x-130, 1370, x-120, 1220), fill=IVORY, width=4); d.line((x+130, 1370, x+120, 1220), fill=IVORY, width=4)
            d.line((x, 1560, x, 1750), fill=IVORY, width=4); d.line((x-90, 1755, x+90, 1755), fill=IVORY, width=4)
            for _ in range(26):
                bx, by, r = x + rng.uniform(-80, 80), rng.uniform(1300, 1530), rng.uniform(3, 9)
                d.ellipse((bx-r, by-r, bx+r, by+r), outline=GOLD, width=2)
    else:
        # fireplace
        d.rectangle((370, 1180, 710, 1480), fill=dark)
        for dx, h in ((-70,150), (0,220), (75,130)):
            d.polygon([(540+dx-50,1470), (540+dx,1470-h), (540+dx+50,1470)], fill=(232,150,62))
        d.rectangle((330, 1140, 750, 1180), fill=(58,42,30))
        chair = lambda x, y, s: (d.rounded_rectangle((x-s, y, x+s, H+40), s//2, fill=dark),
                                 d.ellipse((x-s*.42, y-s*.75, x+s*.42, y+s*.1), fill=dark))
        if name in ("room", "chairs"):
            chair(170, 1590, 150); chair(910, 1590, 150); chair(540, 1700, 130)
        if name in ("finger", "traveller"):
            d.ellipse((760, 1150, 900, 1300), fill=dark)
            d.polygon([(720,1920), (750,1330), (910,1330), (970,1920)], fill=dark)
            d.line((760, 1420, 640, 1330, 640, 1220), fill=dark, width=46, joint="curve")
            d.line((640, 1225, 640, 1140), fill=(214,160,110), width=18)
            chair(200, 1690, 140)
    return im.filter(ImageFilter.GaussianBlur(2))

# ---------- sound, synthesised ----------
def write(path, x):
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(SR)
        f.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())

def smooth(x, k):
    return np.convolve(x, np.ones(k)/k, "same")

def stems(timeline, total):
    rng = np.random.default_rng(5); n = int(total*SR)
    fire, music, sfx = np.zeros(n), np.zeros(n), np.zeros(n)
    t = np.arange(n)/SR
    def put(buf, x, at):
        i = int(at*SR); m = min(len(x), n-i)
        if m > 0: buf[i:i+m] += x[:m]
    firebed = smooth(rng.normal(0,1,n), 120) * .12
    pad = sum(np.sin(2*np.pi*f*t) + .2*np.sin(4*np.pi*f*t) for f in (98.0, 146.83, 196.0)) / 3
    pad *= .10 * (.8 + .2*np.sin(2*np.pi*t/9))
    fg, mg = np.zeros(n), np.zeros(n)
    for s in timeline:
        a, b = int(s["start"]*SR), int((s["start"]+s["duration"])*SR)
        fg[a:b] = 0 if s["bg"] in ("title","page") else (.45 if s["bg"] == "quiet" else 1)
        mg[a:b] = s["music"]
        for kind, at in s["sfx"]:
            if kind == "page":
                m = int(.6*SR); x = np.diff(rng.normal(0,1,m+1)) * np.sin(np.linspace(0,math.pi,m))**2 * .05
            else:
                m = int(2*SR); tt = np.arange(m)/SR
                x = (np.sin(2*np.pi*1568*tt) + .5*np.sin(2*np.pi*2349*tt)) * np.exp(-3*tt) * .08 * np.minimum(1, tt*200)
            put(sfx, x, s["start"] + at)
    for at in np.sort(rng.uniform(0, total, int(total*5))):
        m = int(rng.uniform(.004,.02)*SR)
        put(firebed, rng.normal(0,1,m) * np.exp(-np.linspace(0,6,m)) * rng.uniform(.03,.14), at)
    ramp = int(1.2*SR)
    def ramped(g):
        c = np.concatenate(([0.0], np.cumsum(g)))
        i = np.arange(n)
        return (c[np.minimum(n, i+ramp//2)] - c[np.maximum(0, i-ramp//2)]) / ramp
    fire = firebed * ramped(fg); music = pad * ramped(mg)
    for name, x in (("fire", fire), ("music", music), ("sfx", sfx)):
        write(AUD/f"{name}.wav", x)

def narrate(s):
    if not s["say"]: return 0.0
    from tts import PROVIDERS
    x = np.array(PROVIDERS["kokoro"].synthesize(s["say"], "hindi", s["voice"], s["speed"], 50), float)
    if np.abs(x).max() > 2: x = x/32768
    write(AUD/"narration"/f"{s['id']}.wav", x)
    return len(x)/SR

def rel(p): return p.relative_to(ROOT).as_posix()

def stamp(t): return f"{int(t//60)}:{t%60:04.1f}"

def main():
    scenes, timeline, tracks, t0 = [], [], [], 0.0
    for name in sorted({s["bg"] for s in EP["shots"]}):
        background(name).save(IMG/f"bg_{name}.png")
    for s in EP["shots"]:
        speech = narrate(s)
        dur = math.ceil((0.8 + speech + s["hold"]) * FPS) / FPS
        zoom = 1.0 if s["camera"] == "still" else 1.06
        els = [{"kind":"photo","path":rel(IMG/f"bg_{s['bg']}.png"),"x":0,"y":0,"width":W,"height":H,
                "keyframes":{"zoom":[[0,1.0],[dur,zoom]]}}]
        lines = text_layers(s)
        for i, (p, y, h) in enumerate(lines):
            start = 0.2 if s["treatment"] == "paragraph" else 0.3 + i * min(.45, max(speech,2)/len(lines)*.5)
            els.append({"kind":"photo","path":rel(p),"x":0,"y":y,"width":W,"height":h,"start":round(start,2),
                        "in":0.9,"end":dur,"out":0.5})
        scenes.append({"id":s["id"],"template":"ad_scene","duration":dur,"elements":els})
        if speech:
            tracks.append({"role":"narration","wav":f"audio/narration/{s['id']}.wav","start":round(t0+0.8,4),
                           "processing":{"eq":True,"compression":True,"normalize":True,"limit":True}})
        timeline.append({**s,"start":round(t0,3),"duration":round(dur,3),"speech":round(speech,2)})
        t0 += dur
    stems(timeline, t0)
    tracks = [{"role":"music","wav":"audio/music.wav","gain":0.8},
              {"role":"sfx","wav":"audio/fire.wav","gain":0.6},
              {"role":"sfx","wav":"audio/sfx.wav","gain":0.8}] + tracks
    project = {"uss_version":"0.1","project":{"name":"Magic of Words Ep01","width":W,"height":H,"fps":FPS,
               "output":"mow_ep01_draft.mp4"},"brand":{"background":"#191614","foreground":"#F4EEDF","accent":"#D9B269"},
               "scenes":scenes,"audio":{"tracks":tracks,"ducking":{"duck_gain":0.35}}}
    (HERE/"ams_project.json").write_text(json.dumps(project, ensure_ascii=False, indent=1), encoding="utf-8")
    (HERE/"timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=1), encoding="utf-8")
    write_plan(timeline, t0)
    print("shots", len(timeline), "seconds", round(t0,1))

def write_plan(tl, total):
    o = [(HERE/"DIRECTION.md").read_text(encoding="utf-8"), f"\n## Storyboard ({stamp(total)} total)\n"]
    for s in tl:
        o.append(f"### {s['id']} · {stamp(s['start'])}–{stamp(s['start']+s['duration'])} · {s['treatment']}\n"
                 f"- Hindi: {s['hi'].replace(chr(10),' / ')}\n- English: {s['en']}\n"
                 f"- Background: {s['bg']}; book visible: {'yes' if s['bg'] in LIGHT_BG else 'no'}; camera: {s['camera']}\n"
                 f"- Emphasis: {', '.join(s['emphasis']) or 'none'}; type size {s['size']} px\n"
                 f"- Voice: {s['voice'] if s['say'] else 'silent'}; {s['delivery']}; narration {s['speech']} s, then {s['hold']} s to read\n"
                 f"- Why: {s['why']}\n")
    o.append("## Sound timeline\n| Time | Sound | Length | Level | Layer | Purpose |\n|---|---|---|---|---|---|")
    prev = None
    for s in tl:
        for kind, at in s["sfx"]:
            o.append(f"| {stamp(s['start']+at)} | {'page rustle' if kind=='page' else 'glass chime'} | {'0.6 s' if kind=='page' else '2 s'} | soft | foreground | {'turn to reading' if kind=='page' else 'light on glass'} |")
        fire = "off" if s["bg"] in LIGHT_BG else ("low" if s["bg"]=="quiet" else "normal")
        state = (fire, s["music"])
        if state != prev:
            o.append(f"| {stamp(s['start'])} | fire {fire}, music {s['music']} | until next row | quiet | background | {s['why']} |")
            prev = state
    (HERE/"PLAN.md").write_text("\n".join(o)+"\n", encoding="utf-8")

if __name__ == "__main__":
    main()
