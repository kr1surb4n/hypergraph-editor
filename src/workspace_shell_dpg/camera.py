# Camera and coordinate transforms for mapping between world space and screen space.

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Camera:
    # Store the camera pan and zoom used to convert between world and screen coordinates.
    # Convention: screen = world * zoom + pan, so world = (screen - pan) / zoom.
    pan_x: float = 0.0
    pan_y: float = 0.0
    zoom: float = 1.0

    # Convert a point from world coordinates to screen coordinates.
    def world_to_screen(self, x: float, y: float) -> tuple[float, float]:
        return (x * self.zoom + self.pan_x, y * self.zoom + self.pan_y)

    # Convert a point from screen coordinates to world coordinates.
    def screen_to_world(self, sx: float, sy: float) -> tuple[float, float]:
        return ((sx - self.pan_x) / self.zoom, (sy - self.pan_y) / self.zoom)
