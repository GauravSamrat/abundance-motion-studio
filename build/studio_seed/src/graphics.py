
from PIL import Image, ImageDraw, ImageFont
from functools import lru_cache
from animation import clamp
from pathlib import Path

FONT_PATHS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "C:/Windows/Fonts/arial.ttf"
]

@lru_cache(maxsize=128)
def get_font(size):

    size = max(1, int(size))

    for path in FONT_PATHS:
        if Path(path).exists():
            return ImageFont.truetype(path, size)

    return ImageFont.load_default(size=size)


def canvas(width, height, color="#1B1D1E"):
    return Image.new(
        "RGBA", (width, height), color
    )


def fit_font(text, size, max_width):

    size = max(1, int(size))
    font = get_font(size)

    while font.getlength(text) > max_width and size > 1:
        size -= 1
        font = get_font(size)

    return font


def composite(image, layer, opacity=1):

    opacity = clamp(opacity)

    if opacity < 1:
        alpha = layer.getchannel("A")
        layer.putalpha(
            alpha.point(
                lambda a: int(a * opacity)
            )
        )

    return Image.alpha_composite(image, layer)


def text(image, value, x, y,
         size=40, color="#E8E3D8",
         opacity=1, max_width=None):

    layer = Image.new(
        "RGBA", image.size, (0,0,0,0)
    )

    draw = ImageDraw.Draw(layer)

    if max_width is None:
        max_width = image.width * 0.85

    font = fit_font(
        value, size, max_width
    )

    draw.text(
        (x, y), value,
        font=font,
        fill=color,
        anchor="mm"
    )

    return composite(
        image, layer, opacity
    )


def circle(image, x, y, radius,
           color="#E8E3D8", opacity=1):

    layer = Image.new(
        "RGBA", image.size, (0,0,0,0)
    )

    draw = ImageDraw.Draw(layer)

    draw.ellipse(
        (
            x-radius, y-radius,
            x+radius, y+radius
        ),
        fill=color
    )

    return composite(
        image, layer, opacity
    )


def rectangle(image, x, y,
              width, height,
              color="#E8E3D8",
              radius=0, opacity=1):

    layer = Image.new(
        "RGBA", image.size, (0,0,0,0)
    )

    draw = ImageDraw.Draw(layer)

    draw.rounded_rectangle(
        (x, y, x+width, y+height),
        radius=radius,
        fill=color
    )

    return composite(
        image, layer, opacity
    )


def line(image, x1, y1, x2, y2,
         color="#E8E3D8", width=2):

    draw = ImageDraw.Draw(image)

    draw.line(
        (x1, y1, x2, y2),
        fill=color,
        width=width
    )

    return image
