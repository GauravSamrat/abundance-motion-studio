
import graphics as g
from animation import fade, clamp, lerp, ease_out
from PIL import Image, ImageDraw
from functools import lru_cache


# =====================================
# SHARED SCENE FUNCTIONS
# =====================================

def background(ctx):
    return g.canvas(
        ctx["width"],
        ctx["height"],
        ctx["brand"]["background"]
    )


def colors(ctx):
    b = ctx["brand"]
    return b["foreground"], b["accent"]


def progress(scene, t):
    return clamp(t / scene["duration"])


# =====================================
# 1. CINEMATIC TITLE
# =====================================

def shot_title(scene, t, ctx):
    w, h = ctx["width"], ctx["height"]
    fraction = progress(scene, t)
    image = ctx["plates"].load(scene, fraction, ctx.get("preview", False))
    image = image.resize((w, h), Image.Resampling.LANCZOS)
    fg, accent = colors(ctx)
    reveal = fade(fraction, 0, .35)
    panel = Image.new("RGBA", image.size)
    draw = ImageDraw.Draw(panel)
    draw.rectangle((0, h*.76, w, h), fill=(10, 21, 29, 218))
    draw.rectangle((0, h*.76, w*fraction, h*.77), fill=accent)
    image = g.composite(image, panel)
    return g.text(image, scene["title"], w/2, h*(.93-.05*reveal),
                  size=h*.075, color=fg, opacity=reveal)


def cinematic_title(scene, t, ctx):
    if "shot" in scene:
        return shot_title(scene, t, ctx)


    w, h = ctx["width"], ctx["height"]
    fg, accent = colors(ctx)

    image = background(ctx)
    draw = ImageDraw.Draw(image)

    for i in range(4):
        r = h * (0.16 + i*0.07 + t*0.008)

        draw.ellipse(
            (w/2-r, h/2-r,
             w/2+r, h/2+r),
            outline="#303234",
            width=1
        )

    p = fade(progress(scene, t), 0, 0.45)

    image = g.text(
        image, scene["title"],
        w/2, h*0.43 + h*0.06*(1-p),
        size=h*0.10,
        color=fg,
        opacity=p
    )

    image = g.text(
        image, scene.get("subtitle", ""),
        w/2, h*0.58,
        size=h*0.042,
        color=accent,
        opacity=fade(progress(scene,t), 0.2, 0.6)
    )

    return image


# =====================================
# 2. ANIMATED STATISTICS
# =====================================

def animated_stat(scene, t, ctx):

    w, h = ctx["width"], ctx["height"]
    fg, accent = colors(ctx)

    image = background(ctx)

    p = ease_out(progress(scene,t) / 0.7)
    value = scene["value"] * p

    image = g.text(
        image, scene.get("label", "PROGRESS"),
        w/2, h*0.24,
        size=h*0.045,
        color=fg
    )

    image = g.text(
        image,
        str(round(value)) + scene.get("suffix",""),
        w/2, h*0.49,
        size=h*0.24,
        color=accent
    )

    image = g.rectangle(
        image, w*0.2, h*0.73,
        w*0.6, h*0.025,
        "#404244", radius=5
    )

    if p > 0:
        image = g.rectangle(
            image, w*0.2, h*0.73,
            w*0.6*p, h*0.025,
            accent, radius=5
        )

    return image


# =====================================
# 3. COMPARISON CARDS
# =====================================

def comparison(scene, t, ctx):

    w, h = ctx["width"], ctx["height"]
    fg, accent = colors(ctx)

    image = background(ctx)

    p = fade(progress(scene,t), 0, 0.45)

    cards = [
        ("BEFORE", scene["before"], "#34292B", "#DE7A80"),
        ("AFTER", scene["after"], "#213B34", "#69C6A3")
    ]

    for i, (label, value, bg, color) in enumerate(cards):

        x = w*(0.06 + i*0.47)
        y = h*0.2 + h*0.1*(1-p)

        image = g.rectangle(
            image, x, y,
            w*0.41, h*0.6,
            bg, radius=18,
            opacity=p
        )

        image = g.text(
            image, label,
            x+w*0.205, y+h*0.15,
            size=h*0.04,
            color=color,
            opacity=p,
            max_width=w*0.35
        )

        image = g.text(
            image, value,
            x+w*0.205, y+h*0.34,
            size=h*0.09,
            color=fg,
            opacity=p,
            max_width=w*0.35
        )

    return image


# =====================================
# 4. KINETIC TYPOGRAPHY
# =====================================

def kinetic_text(scene, t, ctx):

    w, h = ctx["width"], ctx["height"]
    fg, accent = colors(ctx)

    image = background(ctx)
    words = scene["words"]

    count = len(words)
    step = h*0.65 / count
    font_size = min(h*0.14, step*0.70)

    for i, word in enumerate(words):

        start = i*0.65/count
        end = start + 0.30

        p = fade(progress(scene,t), start, end)

        image = g.text(
            image, word,
            w/2,
            h*0.2 + step*(i+0.5) + 20*(1-p),
            size=font_size,
            color=accent if i == count//2 else fg,
            opacity=p
        )

    return image


# =====================================
# 5. ANIMATED DATA CHART
# =====================================

def bar_chart(scene, t, ctx):

    w, h = ctx["width"], ctx["height"]
    fg, accent = colors(ctx)

    image = background(ctx)
    data = scene["data"]

    maximum = max(
        item["value"] for item in data
    ) or 1

    image = g.text(
        image, scene.get("title", "Overview"),
        w/2, h*0.12,
        size=h*0.065, color=fg
    )

    step = h*0.64 / len(data)
    bar_height = min(h*0.065, step*0.5)

    for i, item in enumerate(data):

        y = h*0.27 + i*step

        p = fade(
            progress(scene,t),
            i*0.35/len(data),
            i*0.35/len(data)+0.45
        )

        bar_width = (
            w*0.5 * item["value"]
            / maximum * p
        )

        image = g.text(
            image, item["label"],
            w*0.14, y+bar_height/2,
            size=h*0.036,
            max_width=w*0.22,
            color=fg
        )

        image = g.rectangle(
            image, w*0.28, y,
            w*0.5, bar_height,
            "#353739", radius=5
        )

        if bar_width > 0:
            image = g.rectangle(
                image, w*0.28, y,
                bar_width, bar_height,
                accent, radius=5
            )

        image = g.text(
            image,
            str(round(item["value"]*p)),
            w*0.87, y+bar_height/2,
            size=h*0.04,
            color=fg,
            max_width=w*0.14
        )

    return image


# =====================================
# 6. PRODUCT SHOWCASE
# =====================================

@lru_cache(maxsize=8)
def load_image(path, size):
    with Image.open(path) as source:
        image = source.convert("RGBA")
        image.thumbnail((size, size))
        return image


def product_showcase(scene, t, ctx):

    w, h = ctx["width"], ctx["height"]
    fg, accent = colors(ctx)

    image = background(ctx)
    p = fade(progress(scene,t), 0, 0.5)

    size = int(min(w*0.30, h*0.52))
    x = int(w*0.25-size/2)
    y = int(h*0.50-size/2+30*(1-p))

    path = scene.get("image")

    if path:
        asset = load_image(path, size)

        layer = Image.new(
            "RGBA", image.size, (0,0,0,0)
        )

        layer.alpha_composite(
            asset,
            (x+(size-asset.width)//2,
             y+(size-asset.height)//2)
        )

        image = g.composite(image, layer, p)

    else:
        image = g.rectangle(
            image, x, y, size, size,
            "#303234", radius=24,
            opacity=p
        )

        image = g.text(
            image,
            scene["title"][:1],
            w*0.25, y+size/2,
            size=size*0.45,
            color=accent, opacity=p
        )

    image = g.text(
        image, scene["title"],
        w*0.71, h*0.43,
        size=h*0.09,
        color=fg,
        opacity=p,
        max_width=w*0.46
    )

    image = g.text(
        image, scene.get("subtitle",""),
        w*0.71, h*0.58,
        size=h*0.04,
        color=accent,
        opacity=p,
        max_width=w*0.46
    )

    return image


# =====================================
# TEMPLATE REGISTRY
# =====================================

TEMPLATES = {
    "cinematic_title": cinematic_title,
    "animated_stat": animated_stat,
    "comparison": comparison,
    "kinetic_text": kinetic_text,
    "bar_chart": bar_chart,
    "product_showcase": product_showcase
}
