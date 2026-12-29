# Hit-testing and selection helpers for finding cards under the pointer.

from __future__ import annotations

from workspace_shell_dpg.camera import Camera
from workspace_shell_dpg.relations import seen_box
from workspace_shell_dpg.scene import Placed, Scene
from workspace_shell_dpg.sketches import sketch_of, touches

# Size in screen pixels of the grab area in each card's bottom-right corner, and of the square that is seen there.
RESIZE_HANDLE_PX: int = 18
RESIZE_SQUARE_PX: int = 10


# Make something in the corner smaller on a card that is tiny on screen, so that the rest can still be dragged.
def fit_corner(size: float, card_w: float, card_h: float) -> float:
    return min(size, card_w / 3, card_h / 3)


# Give the box in which a card can be hit. The word of a relation is hit where it is seen.
def _hit_box(placed: Placed, camera: Camera) -> tuple[float, float, float, float]:
    box = (placed.x, placed.y, placed.w, placed.h)
    return box if placed.card.ends is None else seen_box(box, camera.zoom)


# Say whether a point of the canvas is on a card. A drawing is hit where something of it is seen.
def _is_on(placed: Placed, camera: Camera, wx: float, wy: float, drawn: bool) -> bool:
    x, y, w, h = _hit_box(placed, camera)
    sketch = sketch_of(placed.card) if drawn else None
    if sketch is not None:
        # A chosen one can be taken anywhere in its corner, where the square is seen.
        corner = min(RESIZE_HANDLE_PX / camera.zoom, w / 3, h / 3)
        if placed.card.selected and x + w - corner <= wx <= x + w and y + h - corner <= wy <= y + h:
            return True
        return touches(sketch, (x, y, w, h), wx, wy, camera.zoom, bool(placed.card.note_text))
    return x <= wx <= x + w and y <= wy <= y + h


# Return the topmost card id under a screen point, or None if no card is hit.
# Z-order rule: whatever is drawn later is on top and wins.
def hit_test(scene: Scene, camera: Camera, screen_x: float, screen_y: float):
    wx, wy = camera.screen_to_world(screen_x, screen_y)
    for placed in reversed(scene.layout()):
        if _is_on(placed, camera, wx, wy, scene.perspective == "canvas"):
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
    # Sizes belong to the canvas.
    if scene.perspective != "canvas":
        return None
    for placed in reversed(scene.layout()):
        # Convert the card's effective world bounds into its on-screen rectangle.
        x, y, w, h = _hit_box(placed, camera)
        left, top = camera.world_to_screen(x, y)
        right, bottom = camera.world_to_screen(x + w, y + h)
        # Stop at the topmost card under the pointer so a hidden card can never win.
        if not _is_on(placed, camera, *camera.screen_to_world(screen_x, screen_y), True):
            continue
        # The word of a relation has its own size.
        if placed.card.ends is not None:
            return None
        # An open group gets its size from its members, so there is nothing to pull.
        if placed.card.members is not None and not placed.card.collapsed:
            return None
        # The handle is the square of screen pixels inside the bottom-right corner.
        size = fit_corner(handle_px, right - left, bottom - top)
        inside_handle = right - size <= screen_x and bottom - size <= screen_y
        return placed.card.placement_id if inside_handle else None
    return None


# Select only the given card and clear selection on all other cards.
def select_only(scene: Scene, placement_id: str | None) -> None:
    for card in scene.everything():
        card.selected = (placement_id is not None and card.placement_id == placement_id)
    scene.picked = [placement_id] if placement_id is not None else []


# Select exactly these cards, in this order.
def select_many(scene: Scene, placement_ids: list[str]) -> None:
    wanted = set(placement_ids)
    for card in scene.everything():
        card.selected = card.placement_id in wanted
    scene.picked = list(placement_ids)


# Add a card to the selection, or take it out when it was already chosen.
def toggle_selection(scene: Scene, placement_id: str) -> None:
    card = scene.find_card(placement_id)
    if card is not None:
        card.selected = not card.selected
        # Remember when it was chosen; choosing it again later puts it last.
        scene.picked = [name for name in scene.picked if name != placement_id]
        if card.selected:
            scene.picked.append(placement_id)
