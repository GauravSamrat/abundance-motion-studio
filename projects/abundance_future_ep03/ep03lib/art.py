"""New Episode 03 art, drawn with Pillow (2x supersampled). Characters are NOT redrawn:
all named characters come from the Episode 01 plates."""
import math
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from common import ART, EP01, EP02, FONT, H, W

S = 2
GOLD, BRASS, DARK, IVORY = (255, 211, 107), (184, 134, 62), (25, 22, 20), (244, 238, 223)


def canvas(w=W, h=H, fill=(0, 0, 0, 0)):
    return Image.new("RGBA", (w * S, h * S), fill)


def pts(*p):
    return [(x * S, y * S) for x, y in p]


def down(im):
    return im.resize((im.width // S, im.height // S), Image.LANCZOS)


def gradient(top, bottom):
    ramp = Image.linear_gradient("L").resize((W * S, H * S))
    return Image.composite(canvas(fill=bottom + (255,)), canvas(fill=top + (255,)), ramp)


def glow(im, x, y, r, colour, strength=150):
    layer = Image.new("RGBA", im.size)
    ImageDraw.Draw(layer).ellipse(pts((x - r, y - r), (x + r, y + r)), fill=colour + (strength,))
    im.alpha_composite(layer.filter(ImageFilter.GaussianBlur(r * S * 0.45)))


def rod(d, a, b, width, colour):
    """A shaded rod: dark edge, body, highlight."""
    for w, c, off in ((width + 6, (40, 26, 14), 0), (width, colour, 0), (max(2, width // 3), tuple(min(255, v + 70) for v in colour), -width // 5)):
        d.line(pts((a[0] + off, a[1] + off), (b[0] + off, b[1] + off)), fill=c + (255,), width=w * S)
        for p in (a, b):
            r = w / 2
            d.ellipse(pts((p[0] + off - r, p[1] + off - r), (p[0] + off + r, p[1] + off + r)), fill=c + (255,))


def label(im, text, y, size, colour=IVORY, x=W // 2):
    d = ImageDraw.Draw(im)
    d.text((x * S, y * S), text, font=ImageFont.truetype(str(FONT), size * S), fill=colour + (255,),
           anchor="mm", stroke_width=3 * S, stroke_fill=(15, 10, 8, 255))


def floor(im, y):
    d = ImageDraw.Draw(im)
    d.rectangle(pts((0, y), (W, H)), fill=(38, 24, 18, 255))
    for i in range(-8, 9):
        d.line(pts((540 + i * 40, y), (540 + i * 230, H)), fill=(66, 43, 28, 255), width=4 * S)


def machine(im, cx=540, base=1280, k=1.0):
    """Full-size machine: brass frame, ivory rails, crystal rods, saddle, two levers, dial."""
    d = ImageDraw.Draw(im)
    P = lambda x, y: (cx + x * k, base + y * k)
    glow(im, cx, base - 330 * k, 330 * k, (255, 170, 70), 80)
    d = ImageDraw.Draw(im)
    shadow = Image.new("RGBA", im.size)
    ImageDraw.Draw(shadow).ellipse(pts(P(-470, -30), P(470, 90)), fill=(0, 0, 0, 190))
    im.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(24 * S)))
    d = ImageDraw.Draw(im)
    for a, b, w, c in (((-420, 0), (420, 0), 30, BRASS), ((-330, -110), (330, -110), 16, (150, 106, 48)),
                       ((-420, 0), (-330, -110), 18, BRASS), ((420, 0), (330, -110), 18, BRASS),
                       ((-330, -110), (-300, -640), 26, BRASS), ((330, -110), (300, -640), 26, BRASS),
                       ((-300, -640), (300, -640), 22, BRASS), ((-300, -640), (0, -780), 14, BRASS),
                       ((300, -640), (0, -780), 14, BRASS), ((-390, -40), (390, -40), 14, IVORY),
                       ((-305, -380), (305, -380), 12, IVORY), ((-280, -600), (-150, -150), 16, (120, 225, 235)),
                       ((280, -600), (150, -150), 16, (120, 225, 235)), ((0, -110), (0, -250), 26, BRASS),
                       ((-120, -250), (-175, -430), 14, BRASS), ((120, -250), (175, -430), 14, BRASS)):
        rod(d, P(*a), P(*b), int(w * k), c)
    d.rounded_rectangle(pts(P(-110, -300), P(110, -240)), radius=28 * k * S, fill=(128, 34, 30, 255), outline=(60, 20, 18, 255), width=6 * S)
    d.rounded_rectangle(pts(P(-85, -420), P(85, -300)), radius=30 * k * S, fill=(105, 28, 28, 255), outline=BRASS + (255,), width=5 * S)
    for x in (-175, 175):
        d.ellipse(pts(P(x - 26, -456), P(x + 26, -404)), fill=IVORY + (255,), outline=(90, 60, 30, 255), width=5 * S)
    d.ellipse(pts(P(-92, -610), P(92, -426)), fill=(233, 219, 186, 255), outline=BRASS + (255,), width=16 * S)
    for i in range(12):
        a = i * math.pi / 6
        d.line(pts(P(62 * math.cos(a), -518 + 62 * math.sin(a)), P(74 * math.cos(a), -518 + 74 * math.sin(a))), fill=DARK + (255,), width=5 * S)
    d.line(pts(P(0, -518), P(0, -572)), fill=DARK + (255,), width=8 * S)
    d.line(pts(P(0, -518), P(38, -500)), fill=DARK + (255,), width=8 * S)
    for x in (-300, 300, 0):
        y = -780 if x == 0 else -640
        glow(im, *P(x, y), 46 * k, (120, 225, 235), 200)
        ImageDraw.Draw(im).ellipse(pts(P(x - 20, y - 20), P(x + 20, y + 20)), fill=(210, 252, 255, 255))


def room_wall(top=(34, 22, 26), bottom=(66, 34, 28)):
    im = gradient(top, bottom)
    d = ImageDraw.Draw(im)
    for x in range(40, W, 100):
        d.line(pts((x, 0), (x, 1280)), fill=(96, 56, 40, 120), width=3 * S)
    return im


def corridor():
    im = gradient((14, 12, 20), (40, 26, 22))
    d = ImageDraw.Draw(im)
    far = ((390, 620), (690, 620), (690, 1180), (390, 1180))
    d.polygon(pts((0, 0), far[0], far[3], (0, H)), fill=(58, 30, 30, 255))
    d.polygon(pts((W, 0), far[1], far[2], (W, H)), fill=(46, 24, 26, 255))
    d.polygon(pts((0, H), far[3], far[2], (W, H)), fill=(44, 29, 20, 255))
    d.polygon(pts(*far), fill=(22, 14, 14, 255))
    for i in range(-5, 6):
        d.line(pts((540 + i * 30, 1180), (540 + i * 230, H)), fill=(78, 50, 30, 255), width=4 * S)
    for t in (0.2, 0.45, 0.68, 0.86):
        for side in (0, 1):
            x = 390 * t if side == 0 else W - 390 * t
            top, bot = 620 * t, H - (H - 1180) * t
            d.line(pts((x, top), (x, bot)), fill=(120, 80, 44, 255), width=int(14 - 10 * t) * S)
    glow(im, 540, 900, 260, (255, 170, 80), 90)
    return im


def door(opened):
    im = room_wall()
    floor(im, 1360)
    d = ImageDraw.Draw(im)
    d.rectangle(pts((240, 420), (840, 1360)), fill=(120, 78, 40, 255))
    if opened:
        d.rectangle(pts((275, 455), (805, 1360)), fill=(20, 22, 34, 255))
        glow(im, 540, 960, 320, (90, 190, 215), 120)
        d = ImageDraw.Draw(im)
        d.polygon(pts((275, 455), (400, 530), (400, 1320), (275, 1360)), fill=(74, 40, 24, 255))
        d.polygon(pts((400, 1360), (805, 1360), (960, H), (200, H)), fill=(96, 120, 118, 70))
    else:
        d.rectangle(pts((275, 455), (805, 1360)), fill=(84, 45, 27, 255))
        for box in ((325, 520, 515, 850), (565, 520, 755, 850), (325, 910, 515, 1290), (565, 910, 755, 1290)):
            d.rectangle(pts(box[:2], box[2:]), outline=(130, 82, 46, 255), width=9 * S)
        d.ellipse(pts((735, 862), (775, 902)), fill=GOLD + (255,))
        glow(im, 540, 1368, 240, (110, 200, 220), 90)
    return im


def lab(covered):
    im = room_wall((16, 20, 34), (44, 34, 36))
    floor(im, 1250)
    d = ImageDraw.Draw(im)
    for y in (420, 590):
        d.rectangle(pts((40, y), (330, y + 16)), fill=(110, 74, 44, 255))
        for i in range(5):
            x = 60 + i * 54
            d.rounded_rectangle(pts((x, y - 70 - (i % 2) * 25), (x + 30, y)), radius=9 * S, fill=(90, 150, 160, 190))
    for cx, cy, r in ((880, 430, 115), (1000, 610, 62), (790, 600, 48)):
        for i in range(12):
            a = i * math.pi / 6
            d.line(pts((cx, cy), (cx + (r + 22) * math.cos(a), cy + (r + 22) * math.sin(a))), fill=(140, 100, 50, 255), width=18 * S)
        d.ellipse(pts((cx - r, cy - r), (cx + r, cy + r)), fill=(140, 100, 50, 255))
        d.ellipse(pts((cx - r // 2, cy - r // 2), (cx + r // 2, cy + r // 2)), fill=(30, 28, 38, 255))
    glow(im, 540, 260, 260, (255, 190, 100), 100)
    if covered:
        d = ImageDraw.Draw(im)
        cloth = [(120, 1300), (185, 880), (250, 660), (420, 600), (540, 505), (665, 600), (830, 645), (900, 890), (965, 1300)]
        d.polygon(pts(*cloth), fill=(112, 108, 122, 255))
        for x0, x1 in ((270, 215), (420, 380), (540, 545), (680, 715), (815, 870)):
            d.line(pts((x0, 660 if x0 != 540 else 525), (x1, 1300)), fill=(76, 72, 90, 255), width=16 * S)
    else:
        machine(im, 540, 1300, 1.05)
    return im


def chair_plate():
    im = room_wall((30, 18, 22), (80, 42, 30))
    floor(im, 1300)
    glow(im, 540, 520, 380, (255, 180, 90), 80)
    chair = Image.open(EP02 / "art" / "ep02" / "prop_chair.png").convert("RGBA")
    chair = chair.resize((620 * S, 740 * S), Image.LANCZOS)
    im.alpha_composite(chair, (230 * S, 560 * S))
    d = ImageDraw.Draw(im)
    d.ellipse(pts((-120, 1160), (1200, 1560)), fill=(96, 58, 34, 255))
    d.ellipse(pts((-90, 1175), (1170, 1520)), fill=(231, 224, 208, 255))
    d.ellipse(pts((380, 1225), (700, 1345)), fill=(250, 247, 238, 255), outline=(190, 170, 130, 255), width=6 * S)
    d.polygon(pts((455, 1240), (640, 1222), (655, 1312), (470, 1332)), fill=(245, 232, 190, 255))
    for i in range(3):
        d.line(pts((485, 1262 + i * 20), (625, 1248 + i * 20)), fill=(110, 84, 60, 255), width=5 * S)
    for x in (190, 890):
        rod(d, (x, 1220), (x, 1060), 26, (220, 205, 170))
        glow(im, x, 1025, 60, (255, 175, 60), 220)
        d = ImageDraw.Draw(im)
        d.ellipse(pts((x - 12, 1000), (x + 12, 1052)), fill=(255, 236, 160, 255))
    return im


def diagram(future):
    im = gradient((24, 26, 48), (46, 28, 34))
    d = ImageDraw.Draw(im)
    y = 790
    d.line(pts((90, y), (990, y)), fill=IVORY + (255,), width=10 * S)
    d.polygon(pts((990, y - 26), (1040, y), (990, y + 26)), fill=IVORY + (255,))
    for x, t in ((230, "बीता कल"), (540, "यह पल"), (850, "आने वाला कल")):
        d.ellipse(pts((x - 22, y - 22), (x + 22, y + 22)), fill=GOLD + (255,))
        label(im, t, y + 85, 44, x=x)
        d = ImageDraw.Draw(im)
    end = 850 if future else 230
    d.arc(pts((min(540, end), 560), (max(540, end), 1010)), 180, 360, fill=(110, 225, 235, 255), width=10 * S)
    d.polygon(pts((end - 30, 750), (end + 30, 750), (end, 790)), fill=(110, 225, 235, 255))
    machine(im, 540, 620, 0.34)
    if future:
        glow(im, 690, y, 90, (110, 225, 235), 160)
        label(im, "हर पल से होकर", 1040, 52, GOLD)
    else:
        label(im, "हमने देखी क्यों नहीं?", 1040, 52, GOLD)
    return im


def wheel(spinning):
    im = gradient((28, 22, 34), (60, 36, 28))
    glow(im, 540, 800, 420, (255, 180, 90), 70)
    layer = canvas()
    d = ImageDraw.Draw(layer)
    cx, cy, r = 540, 800, 350
    for i in range(12):
        a = i * math.pi / 6
        rod(d, (cx, cy), (cx + r * math.cos(a), cy + r * math.sin(a)), 18, BRASS)
    if spinning:  # rotational blur: average many rotated copies
        blur = canvas()
        for step in range(24):
            copy = layer.rotate(step * 1.25, center=(cx * S, cy * S), resample=Image.BILINEAR)
            copy.putalpha(copy.getchannel("A").point(lambda v: v // 9))
            blur.alpha_composite(copy)
        layer = blur
    im.alpha_composite(layer)
    d = ImageDraw.Draw(im)
    d.ellipse(pts((cx - r - 20, cy - r - 20), (cx + r + 20, cy + r + 20)), outline=(120, 78, 40, 255), width=44 * S)
    d.ellipse(pts((cx - 55, cy - 55), (cx + 55, cy + 55)), fill=GOLD + (255,))
    label(im, "तेज़ घूमता पहिया" if spinning else "रुका हुआ पहिया", 350, 62, GOLD)
    return im


def card(title, sub):
    im = gradient((20, 16, 20), (44, 28, 22))
    glow(im, 540, 700, 380, (217, 178, 105), 70)
    machine(im, 540, 800, 0.42)
    d = ImageDraw.Draw(im)
    d.line(pts((300, 870), (780, 870)), fill=(217, 178, 105, 255), width=4 * S)
    label(im, title, 990, 104, GOLD)
    label(im, sub, 1110, 52)
    return im


def overlays():
    rnd = random.Random(3)
    for name, count in (("fx_dust", 150), ("fx_marks", 0)):
        im = canvas()
        d = ImageDraw.Draw(im)
        for _ in range(count):
            x, y, r = rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(1.5, 5)
            d.ellipse(pts((x - r, y - r), (x + r, y + r)), fill=(255, 226, 170, rnd.randint(35, 130)))
        if not count:
            for x, y in ((430, 1115), (650, 1115), (400, 1205), (680, 1205)):
                d.ellipse(pts((x - 22, y - 10), (x + 22, y + 10)), outline=(255, 220, 150, 230), width=5 * S)
        down(im).save(ART / f"{name}.png")
    for name, colour, strength in (("fx_glow", (255, 190, 110), 90), ("fx_flash", (255, 246, 222), 235)):
        im = canvas()
        glow(im, 540, 1000, 430, colour, strength)
        down(im).save(ART / f"{name}.png")
    im = canvas()
    d = ImageDraw.Draw(im)
    for i in range(14):
        y, x = 300 + i * 90 + rnd.randint(-30, 30), rnd.randint(-100, 500)
        d.arc(pts((x, y), (x + rnd.randint(400, 800), y + 130)), 190, 320, fill=(225, 235, 255, 130), width=5 * S)
    down(im.filter(ImageFilter.GaussianBlur(2))).save(ART / "fx_wind.png")
    im = canvas()
    d = ImageDraw.Draw(im)
    for i, r in enumerate((120, 200, 290, 380)):
        d.arc(pts((540 - r, 1080 - r * .34), (540 + r, 1080 + r * .34)), i * 55, i * 55 + 290, fill=GOLD + (220 - i * 40,), width=7 * S)
    down(Image.alpha_composite(im.filter(ImageFilter.GaussianBlur(9)), im)).save(ART / "fx_rings.png")
    ramp = Image.radial_gradient("L").resize((W, H)).point(lambda v: max(0, min(225, int((v - 90) * 1.6))))
    vig = Image.new("RGBA", (W, H), (6, 4, 6, 0))
    vig.putalpha(ramp)
    vig.save(ART / "fx_vignette.png")
    im = canvas(420, 900)  # lamp carrier seen from behind, as a silhouette
    d = ImageDraw.Draw(im)
    d.ellipse(pts((145, 90), (275, 240)), fill=(14, 10, 12, 255))
    d.polygon(pts((120, 250), (300, 250), (340, 620), (80, 620)), fill=(14, 10, 12, 255))
    d.polygon(pts((125, 610), (195, 610), (185, 880), (120, 880)), fill=(14, 10, 12, 255))
    d.polygon(pts((225, 610), (295, 610), (305, 880), (240, 880)), fill=(14, 10, 12, 255))
    d.line(pts((290, 290), (375, 400)), fill=(14, 10, 12, 255), width=40 * S)
    glow(im, 378, 450, 40, (255, 186, 80), 255)
    ImageDraw.Draw(im).rounded_rectangle(pts((358, 410), (398, 480)), radius=12 * S, fill=(255, 224, 140, 255))
    down(im).save(ART / "fx_walker.png")


def filby_room():
    """Episode 01's Filby close-up has a black surround: put the room behind it (face untouched)."""
    fg = Image.open(EP01 / "art" / "gen" / "d07_filby.png").convert("RGB")
    dark = fg.convert("L").point(lambda v: 255 if v < 12 else 0)
    dark = dark.copy()
    for seed in ((0, 0), (W - 1, 0), (0, H - 1), (W - 1, H - 1), (W // 2, 0)):
        if dark.getpixel(seed) == 255:
            ImageDraw.floodfill(dark, seed, 128)
    keep = dark.point(lambda v: 0 if v == 128 else 255).filter(ImageFilter.GaussianBlur(1.5))
    room = Image.open(EP01 / "art" / "gen" / "n07_afterdinner.png").convert("RGB")
    room = room.resize((W, H)).filter(ImageFilter.GaussianBlur(9)).point(lambda v: int(v * .75))
    return Image.composite(fg, room, keep)


def build():
    ART.mkdir(parents=True, exist_ok=True)
    filby_room().save(ART / "filby_room.png", optimize=True)
    plates = {"bg_corridor": corridor, "bg_door": lambda: door(False), "bg_door_open": lambda: door(True),
              "bg_lab_covered": lambda: lab(True), "bg_lab_machine": lambda: lab(False), "bg_chair": chair_plate,
              "diag_past": lambda: diagram(False), "diag_future": lambda: diagram(True),
              "diag_wheel_still": lambda: wheel(False), "diag_wheel_spin": lambda: wheel(True),
              "ui_title": lambda: card("टाइम मशीन", "कड़ी तीन — वह गई कहाँ?"), "ui_end": lambda: card("जारी रहेगा...", "अगली कड़ी: खाली कुर्सी")}
    for name, fn in plates.items():
        down(fn()).convert("RGB").save(ART / f"{name}.png", optimize=True)
    overlays()
