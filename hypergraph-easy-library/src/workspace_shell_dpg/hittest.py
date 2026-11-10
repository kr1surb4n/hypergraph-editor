# Hit-testing and selection helpers for finding cards under the pointer.

from __future__ import annotations

from workspace_shell_dpg.camera import Camera
from workspace_shell_dpg.scene import Scene


# Return the topmost card id under a screen point, or None if no card is hit.
# Z-order rule: later cards in scene.cards are drawn on top and win hit tests.
def hit_test(scene: Scene, camera: Camera, screen_x: float, screen_y: float):
    wx, wy = camera.screen_to_world(screen_x, screen_y)
    for card in reversed(scene.cards):
        x, y = scene.effective_position(card.placement_id)
        if x <= wx <= x + card.w and y <= wy <= y + card.h:
            return card.placement_id
    return None


# Select only the given card and clear selection on all other cards.
def select_only(scene: Scene, placement_id: str | None) -> None:
    for card in scene.cards:
        card.selected = (placement_id is not None and card.placement_id == placement_id)
