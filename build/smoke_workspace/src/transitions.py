
from PIL import Image
from animation import clamp, ease_in_out


def dissolve(a, b, p):
    return Image.blend(a, b, p)


def fade_black(a, b, p):

    black = Image.new("RGB", a.size, "black")

    if p < 0.5:
        return Image.blend(a, black, p * 2)

    return Image.blend(black, b, (p - 0.5) * 2)


def slide_left(a, b, p):

    w, h = a.size
    offset = round(w * p)

    result = Image.new("RGB", (w, h))

    result.paste(a, (-offset, 0))
    result.paste(b, (w-offset, 0))

    return result


def slide_right(a, b, p):

    w, h = a.size
    offset = round(w * p)

    result = Image.new("RGB", (w, h))

    result.paste(a, (offset, 0))
    result.paste(b, (offset-w, 0))

    return result


def wipe(a, b, p):

    w, h = a.size

    result = a.copy()

    edge = round(w * p)

    if edge > 0:
        result.paste(
            b.crop((0, 0, edge, h)),
            (0, 0)
        )

    return result


def zoom(a, b, p):

    w, h = a.size

    scale = 1 + p * 0.25

    nw = round(w * scale)
    nh = round(h * scale)

    expanded = a.resize(
        (nw, nh),
        Image.Resampling.LANCZOS
    )

    x = (nw-w)//2
    y = (nh-h)//2

    cropped = expanded.crop(
        (x, y, x+w, y+h)
    )

    return Image.blend(cropped, b, p)


TRANSITIONS = {
    "dissolve": dissolve,
    "fade_black": fade_black,
    "slide_left": slide_left,
    "slide_right": slide_right,
    "wipe": wipe,
    "zoom": zoom
}


def apply_transition(a, b, kind, progress):

    if a.size != b.size:
        raise ValueError("Frame sizes must match")

    if kind not in TRANSITIONS:
        raise ValueError("Unknown transition")

    a = a.convert("RGB")
    b = b.convert("RGB")

    p = clamp(progress)

    if p == 0:
        return a

    if p == 1:
        return b

    p = ease_in_out(p)

    return TRANSITIONS[kind](a, b, p)
