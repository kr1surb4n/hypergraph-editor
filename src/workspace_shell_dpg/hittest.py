# Hit-testing and selection helpers for finding cards under the pointer.

from __future__ import annotations

from workspace_shell_dpg.camera import Camera
from workspace_shell_dpg.scene import Scene

# Size in screen pixels of the grab square in each card's bottom-right corner.
RESIZE_HANDLE_PX: int = 16


# Return the topmost card id under a screen point, or None if no card is hit.
# Z-order rule: whatever is drawn later is on top and wins.
def hit_test(scene: Scene, camera: Camera, screen_x: float, screen_y: float):
    wx, wy = camera.screen_to_world(screen_x, screen_y)
    for placed in reversed(scene.layout()):
        if placed.x <= wx <= placed.x + placed.w and placed.y <= wy <= placed.y + placed.h:
            return placed.card.placement_id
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
    for placed in reversed(scene.layout()):
        # Convert the card's effective world bounds into its on-screen rectangle.
        left, top = camera.world_to_screen(placed.x, placed.y)
        right, bottom = camera.world_to_screen(placed.x + placed.w, placed.y + placed.h)
        # Stop at the topmost card under the pointer so a hidden card can never win.
        if not (left <= screen_x <= right and top <= screen_y <= bottom):
            continue
        # An open group gets its size from its members, so there is nothing to pull.
        if placed.card.members is not None and not placed.card.collapsed:
            return None
        # The handle is the square of screen pixels inside the bottom-right corner.
        inside_handle = right - handle_px <= screen_x and bottom - handle_px <= screen_y
        return placed.card.placement_id if inside_handle else None
    return None


# Select only the given card and clear selection on all other cards.
def select_only(scene: Scene, placement_id: str | None) -> None:
    for card in scene.everything():
        card.selected = (placement_id is not None and card.placement_id == placement_id)
    scene.picked = [placement_id] if placement_id is not None else []


# Add a card to the selection, or take it out when it was already chosen.
def toggle_selection(scene: Scene, placement_id: str) -> None:
    card = scene.find_card(placement_id)
    if card is not None:
        card.selected = not card.selected
        # Remember when it was chosen; choosing it again later puts it last.
        scene.picked = [name for name in scene.picked if name != placement_id]
        if card.selected:
            scene.picked.append(placement_id)
