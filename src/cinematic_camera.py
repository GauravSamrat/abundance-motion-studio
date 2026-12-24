from __future__ import annotations
from dataclasses import dataclass
import math

@dataclass(frozen=True)
class CameraPose:
    pan_x: float
    pan_y: float
    zoom: float

def ease_in_out_cubic(t: float) -> float:
    t = min(max(t, 0.0), 1.0)
    return 4 * t * t * t if t < 0.5 else 1 - ((-2 * t + 2) ** 3) / 2

class CinematicCamera:
    def __init__(self, w: int, h: int):
        self.w, self.h = w, h

    def get_pose(self, t: float, start_zoom=1.0, end_zoom=1.09, start_pan=(0.0,0.0), end_pan=(0.0,0.0)) -> CameraPose:
        e = ease_in_out_cubic(t)
        return CameraPose(
            pan_x = start_pan[0] + (end_pan[0] - start_pan[0]) * e,
            pan_y = start_pan[1] + (end_pan[1] - start_pan[1]) * e,
            zoom = start_zoom + (end_zoom - start_zoom) * e
        )

    def apply(self, img, pose: CameraPose):
        cw, ch = int(self.w / pose.zoom), int(self.h / pose.zoom)
        px, py = int(pose.pan_x * self.w), int(pose.pan_y * self.h)
        x0 = (self.w - cw) // 2 + px
        y0 = (self.h - ch) // 2 + py
        return img.crop((x0, y0, x0 + cw, y0 + ch)).resize((self.w, self.h), 3)
