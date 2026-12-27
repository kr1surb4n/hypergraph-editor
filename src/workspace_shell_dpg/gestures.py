# Gesture helpers that turn pointer drags into preview updates and committed commands.

from __future__ import annotations

from workspace_core.commands import Command, CommandScope
from workspace_shell_dpg.camera import Camera
from workspace_shell_dpg.scene import Scene


class DragGesture:
    # Track a drag of one card, or of several chosen cards together, and turn it into a move command.
    def __init__(self, scene: Scene, camera: Camera, placement_id: str, start_sx: float, start_sy: float, placement_ids=None):
        self.scene = scene
        self.camera = camera
        self.placement_id = placement_id
        self.placement_ids = list(placement_ids or [placement_id])
        self.start_sx = start_sx
        self.start_sy = start_sy
        # Whatever is inside a dragged group moves along in the preview.
        # In the graph a group is only a name, so its members stay.
        self._moving = self.placement_ids if scene.perspective == "graph" else scene.with_members(self.placement_ids)
        self._dx = 0.0
        self._dy = 0.0

    # Update the transient drag preview from the current screen position.
    def move(self, sx: float, sy: float) -> None:
        self._dx = (sx - self.start_sx) / self.camera.zoom
        self._dy = (sy - self.start_sy) / self.camera.zoom
        for name in self._moving:
            self.scene.set_drag_preview(name, self._dx, self._dy)

    # Forget the drag without moving anything.
    def cancel(self) -> None:
        for name in self._moving:
            self.scene.clear_drag_preview(name)

    # Finish the drag, clear preview, and return a move command when there was movement.
    def end(self, sx: float, sy: float):
        self.move(sx, sy)
        dx, dy = self._dx, self._dy
        self.cancel()
        if dx == 0.0 and dy == 0.0:
            return None
        return Command(
            name="move_placement",
            scope=CommandScope.VIEW_LOCAL,
            reversible=True,
            payload={"placement_id": self.placement_id, "placement_ids": self.placement_ids, "dx": dx, "dy": dy},
        )


class ResizeGesture:
    # Track a corner resize interaction for one placement and convert it into a resize command.
    def __init__(
        self,
        scene: Scene,
        camera: Camera,
        placement_id: str,
        start_sx: float,
        start_sy: float,
        min_w: float = 120.0,
        min_h: float = 80.0,
    ):
        self.scene = scene
        self.camera = camera
        self.placement_id = placement_id
        self.start_sx = start_sx
        self.start_sy = start_sy
        self.min_w = min_w
        self.min_h = min_h
        # Remember the committed size before the drag started so deltas stay anchored.
        card = scene.card_by_id(placement_id)
        self._start_w = card.w
        self._start_h = card.h
        self._dw = 0.0
        self._dh = 0.0

    # Update the transient resize preview from the current screen position, clamped to the minimum size.
    def move(self, sx: float, sy: float) -> None:
        raw_dw = (sx - self.start_sx) / self.camera.zoom
        raw_dh = (sy - self.start_sy) / self.camera.zoom
        # Clamp the resulting size to the minimum and turn it back into a delta.
        dw = max(self._start_w + raw_dw, self.min_w) - self._start_w
        dh = max(self._start_h + raw_dh, self.min_h) - self._start_h
        self._dw = dw
        self._dh = dh
        self.scene.set_resize_preview(self.placement_id, self._dw, self._dh)

    # Forget the resize without changing anything.
    def cancel(self) -> None:
        self.scene.clear_resize_preview(self.placement_id)

    # Finish the resize, clear preview, and return a resize command when the size changed.
    def end(self, sx: float, sy: float):
        self.move(sx, sy)
        dw, dh = self._dw, self._dh
        self.scene.clear_resize_preview(self.placement_id)
        if dw == 0.0 and dh == 0.0:
            return None
        return Command(
            name="resize_placement",
            scope=CommandScope.VIEW_LOCAL,
            reversible=True,
            payload={"placement_id": self.placement_id, "w": self._start_w + dw, "h": self._start_h + dh},
        )
