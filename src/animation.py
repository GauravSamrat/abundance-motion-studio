
import math

def clamp(t):
    return max(0.0, min(1.0, t))

def linear(t):
    return clamp(t)

def ease_in(t):
    t = clamp(t)
    return t ** 3

def ease_out(t):
    t = clamp(t)
    return 1 - (1-t) ** 3

def ease_in_out(t):
    t = clamp(t)
    return t*t*(3-2*t)

def ease_sine(t):
    t = clamp(t)
    return (1-math.cos(math.pi*t))/2

def lerp(start, end, t):
    return start + (end-start)*t

def fade(t, start, end):
    if end <= start:
        raise ValueError("Invalid animation interval")
    return ease_out((t-start)/(end-start))

def pulse(t, frequency=1):
    return (1-math.cos(
        2*math.pi*frequency*t
    ))/2

def bounce(t):
    t = clamp(t)
    n = 7.5625
    d = 2.75

    if t < 1/d:
        return n*t*t
    elif t < 2/d:
        t -= 1.5/d
        return n*t*t + 0.75
    elif t < 2.5/d:
        t -= 2.25/d
        return n*t*t + 0.9375
    else:
        t -= 2.625/d
        return n*t*t + 0.984375
