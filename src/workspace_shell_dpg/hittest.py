# Hit-testing and selection helpers for finding cards under the pointer.

from __future__ import annotations

from workspace_shell_dpg.camera import Camera
from workspace_shell_dpg.scene import Scene

# Size in screen pixels of the grab square in each card's bottom-right corner.
RESIZE_HANDLE_PX: int = 16


# Return the topmost card id under a screen point, or None if no card is hit.
# Z-order rule: later cards in scene.cards are drawn on top and win hit tests.
def hit_test(scene: Scene, camera: Camera, screen_x: float, screen_y: float):
    wx, wy = camera.screen_to_world(screen_x, screen_y)
    for card in reversed(scene.cards):
        x, y = scene.effective_position(card.placement_id)
        # Use the effective size so a live resize preview matches the drawn card bounds.
        w, h = scene.effective_size(card.placement_id)
        if x <= wx <= x + w and y <= wy <= y + h:
            return card.placement_id
    return None


# Return the topmost card id whose bottom-right resize handle contains the screen point.
# The handle is measured in screen pixels so it stays grabbable at any zoom level.
def hit_test_resize_handle(
    scene: Scene,
    camera: Camera,
    screen_x: float,
    screen_y: float,
    handle_px: int = RESIZE_HANDLE_PX,
) -> str | None:
    for card in reversed(scene.cards):
        x, y = scene.effective_position(card.placement_id)
        w, h = scene.effective_size(card.placement_id)
        # Convert the card's effective world bounds into its on-screen rectangle.
        left, top = camera.world_to_screen(x, y)
        right, bottom = camera.world_to_screen(x + w, y + h)
        # Stop at the topmost card under the pointer so a hidden card can never win.
        if not (left <= screen_x <= right and top <= screen_y <= bottom):
            continue
        # The handle is the square of screen pixels inside the bottom-right corner.
        inside_handle = right - handle_px <= screen_x and bottom - handle_px <= screen_y
        return card.placement_id if inside_handle else None
    return None


# Select only the given card and clear selection on all other cards.
def select_only(scene: Scene, placement_id: str | None) -> None:
    for card in scene.cards:
        card.selected = (placement_id is not None and card.placement_id == placement_id)
