"""Data-only creative controls shared by the compiler and Blender."""
from render_device import DEVICE_CHOICES

# Focal length, subject frame extent, and angle above the subject.
CAMERAS = {
    "establishing": (25, .43, 16),
    "eye-level": (38, .78, 3),
    "close-up": (55, .84, 4),
    "medium": (30, .74, 9),
    "wide-landscape": (22, .31, 19),
    "character-tracking": (38, .78, 8),
    "slow-push-in": (40, .78, 8),
    "over-the-shoulder": (40, .79, 12),
}

MOTION_CAMERAS = ("character-tracking", "slow-push-in")
LIGHTING = ("daylight", "sunset", "overcast", "trail-sunset")
TARGETS = ("actor", "companion", "pair")
PROFILES = ("draft", "final", "balanced", "cinematic")


def validate_camera(entity):
    if "preset" not in entity:
        if entity.keys() & {"target", "aperture", "azimuth", "elevation"}:
            raise ValueError("Camera controls require a preset")
        return
    if not isinstance(entity["preset"], str) or entity["preset"] not in CAMERAS:
        raise ValueError("Unknown camera preset")
    if entity.get("target", "actor") not in TARGETS:
        raise ValueError("Unknown camera target")
    for field, minimum, maximum in (("aperture", 1.2, 22), ("azimuth", -180, 180), ("elevation", -5, 45)):
        if field in entity:
            value = entity[field]
            if type(value) not in (int, float) or not minimum <= value <= maximum:
                raise ValueError(f"Expected {field} between {minimum} and {maximum}")


def validate_quality(settings):
    limits = {"samples": (1, 4096), "bounces": (2, 32), "seconds": (5, 3600),
              "texture_limit": (128, 8192)}
    if not isinstance(settings, dict) or settings.keys() - limits.keys() - {
            "device", "cpu_fallback", "adaptive", "denoise", "threshold", "size"}:
        raise ValueError("Unknown quality control")
    for key, value in settings.items():
        if key in limits:
            low, high = limits[key]
            valid = type(value) is int and low <= value <= high
        elif key == "size":
            valid = (isinstance(value, list) and len(value) == 2
                     and all(type(n) is int and 2 <= n <= 8192 and n % 2 == 0 for n in value))
        elif key == "device":
            valid = value in DEVICE_CHOICES
        elif key == "threshold":
            valid = type(value) in (int, float) and .001 <= value <= .5
        else:
            valid = type(value) is bool
        if not valid:
            raise ValueError(f"Invalid quality control {key}")
