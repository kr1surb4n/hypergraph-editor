# Gesture helpers that turn pointer drags into preview updates and committed commands.

from __future__ import annotations

from workspace_core.commands import Command, CommandScope
from workspace_shell_dpg.camera import Camera
from workspace_shell_dpg.scene import Scene


class DragGesture:
    # Track a drag interaction for one placement and convert it into a move command.
    def __init__(self, scene: Scene, camera: Camera, placement_id: str, start_sx: float, start_sy: float):
        self.scene = scene
        self.camera = camera
        self.placement_id = placement_id
        self.start_sx = start_sx
        self.start_sy = start_sy
        self._dx = 0.0
        self._dy = 0.0

    # Update the transient drag preview from the current screen position.
    def move(self, sx: float, sy: float) -> None:
        self._dx = (sx - self.start_sx) / self.camera.zoom
        self._dy = (sy - self.start_sy) / self.camera.zoom
        self.scene.set_drag_preview(self.placement_id, self._dx, self._dy)

    # Finish the drag, clear preview, and return a move command when there was movement.
    def end(self, sx: float, sy: float):
        self.move(sx, sy)
        dx, dy = self._dx, self._dy
        self.scene.clear_drag_preview(self.placement_id)
        if dx == 0.0 and dy == 0.0:
            return None
        return Command(
            name="move_placement",
            scope=CommandScope.VIEW_LOCAL,
            reversible=True,
            payload={"placement_id": self.placement_id, "dx": dx, "dy": dy},
        )
