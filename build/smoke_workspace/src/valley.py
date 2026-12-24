"""Renderer-independent layout in metres, Z up and road travel along +Y."""

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Valley:
    seed: int = 42
    amplitude: float = 2.5
    frequency: float = 0.14
    road_offset: float = 4.5
    walk_start: float = -5.0
    walk_end: float = -2.6

    def river_center(self, y):
        return self.amplitude * math.sin(y * self.frequency)

    def fox_heading(self, y):
        """Rotate the imported fox's -Y forward axis onto the +Y road tangent."""
        slope = self.amplitude * self.frequency * math.cos(y * self.frequency)
        return math.pi - math.atan(slope)

    def road_x(self, y, side=1):
        if side not in (-1, 1):
            raise ValueError("Road side must be -1 or 1")
        return self.river_center(y) + side * self.road_offset


VALLEY = Valley()
