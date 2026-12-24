from PIL import Image, ImageFilter
import numpy as np

def apply_motion_blur(img: Image.Image, intensity: float = 2.0) -> Image.Image:
    """Simulate motion blur for fast-moving cyan particles to prevent jitter."""
    return img.filter(ImageFilter.GaussianBlur(radius=intensity))

def apply_bloom(img: Image.Image, threshold: int = 200, radius: int = 15) -> Image.Image:
    """Extract bright pixels and blur them to create a glow effect."""
    gray = img.convert("L")
    mask = gray.point(lambda x: 255 if x > threshold else 0)
    bloom = img.filter(ImageFilter.GaussianBlur(radius=radius))
    return Image.composite(bloom, img, mask)
