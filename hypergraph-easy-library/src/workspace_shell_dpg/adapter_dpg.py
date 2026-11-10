# DearPyGUI drawlist adapter that renders the scene and routes input through commands.

from __future__ import annotations

import dearpygui.dearpygui as dpg

from workspace_core.commands import CommandScope
from workspace_core.dispatcher import Dispatcher
from workspace_core.history import History
from workspace_shell_dpg.camera import Camera
from workspace_shell_dpg.gestures import DragGesture
from workspace_shell_dpg.hittest import hit_test, select_only
from workspace_shell_dpg.scene import Scene, SceneCard


class SceneState:
    # Apply committed move commands to scene cards for the shell's session state.
    def __init__(self, scene: Scene):
        self.scene = scene

    # Report that shared data writes are allowed for this simple shell state.
    def can_write_shared_data(self, command):
        return True

    # Apply a supported command to the scene and report whether it was handled.
    def _apply_command(self, command) -> bool:
        if command.name == "move_placement":
            payload = command.payload or {}
            card = self.scene.card_by_id(payload["placement_id"])
            card.x += float(payload.get("dx", 0))
            card.y += float(payload.get("dy", 0))
            return True
        if command.name == "set_representation":
            payload = command.payload or {}
            placement_id = payload.get("placement_id")
            representation_id = payload.get("representation_id")
            # Leave the scene untouched when the payload does not name both a card and a representation.
            if placement_id is None or representation_id is None:
                return False
            card = self.scene.find_card(placement_id)
            # Leave the scene untouched when the target placement is not on the canvas.
            if card is None:
                return False
            card.representation_id = str(representation_id)
            return True
        return False


# Build a demo scene with a few cards to show on the canvas.
def demo_scene() -> Scene:
    return Scene(
        cards=[
            SceneCard("p1", x=40, y=40, w=180, h=80, label="Card A", kind="note"),
            SceneCard("p2", x=280, y=120, w=180, h=80, label="Card B", kind="note"),
            SceneCard("p3", x=120, y=260, w=220, h=90, label="Card C", kind="note"),
        ]
    )


# Redraw all scene cards onto the drawlist using the current camera transform.
def render(scene: Scene, camera: Camera, drawlist: str) -> None:
    dpg.delete_item(drawlist, children_only=True)
    for card in scene.cards:
        x, y = scene.effective_position(card.placement_id)
        x1, y1 = camera.world_to_screen(x, y)
        x2, y2 = camera.world_to_screen(x + card.w, y + card.h)
        fill = (70, 120, 180, 220) if card.selected else (55, 60, 70, 230)
        border = (255, 220, 120, 255) if card.selected else (180, 180, 190, 255)
        dpg.draw_rectangle((x1, y1), (x2, y2), color=border, fill=fill, thickness=2, parent=drawlist)
        dpg.draw_text((x1 + 8, y1 + 8), card.label or card.placement_id, color=(240, 240, 240, 255), size=16, parent=drawlist)


# Create and run the DearPyGUI drawlist canvas shell.
def main() -> int:
    scene = demo_scene()
    camera = Camera()
    history = History()
    dispatcher = Dispatcher(SceneState(scene), history=history)

    state = {
        "drag": None,
        "panning": False,
        "pan_start_mouse": (0.0, 0.0),
        "pan_start_cam": (0.0, 0.0),
        "menu_tag": "canvas_context_menu",
    }

    dpg.create_context()

    # Show a minimal placeholder context menu for right-clicks.
    def show_menu():
        if dpg.does_item_exist(state["menu_tag"]):
            dpg.delete_item(state["menu_tag"])
        with dpg.window(tag=state["menu_tag"], popup=True, no_title_bar=True, autosize=True, modal=False):
            dpg.add_text("Represent as... (placeholder)")
            dpg.add_separator()
            dpg.add_button(label="Inspect (placeholder)", callback=lambda: None)

    # Redraw the canvas contents after state or view changes.
    def redraw():
        render(scene, camera, "canvas_drawlist")

    # Handle mouse wheel input to zoom the camera around the cursor.
    def on_wheel(sender, app_data):
        mx, my = dpg.get_drawing_mouse_pos()
        before = camera.screen_to_world(mx, my)
        factor = 1.1 if app_data > 0 else 0.9
        camera.zoom = max(0.2, min(5.0, camera.zoom * factor))
        after = camera.screen_to_world(mx, my)
        camera.pan_x += (after[0] - before[0]) * camera.zoom
        camera.pan_y += (after[1] - before[1]) * camera.zoom
        redraw()

    # Handle mouse down for selection, drag start, panning, or context menu.
    def on_mouse_down(sender, app_data):
        button = app_data
        mx, my = dpg.get_drawing_mouse_pos()
        if button == 1:
            show_menu()
            return
        if button == 2:
            state["panning"] = True
            state["pan_start_mouse"] = (mx, my)
            state["pan_start_cam"] = (camera.pan_x, camera.pan_y)
            return
        if button != 0:
            return
        hit = hit_test(scene, camera, mx, my)
        select_only(scene, hit)
        if hit is not None:
            state["drag"] = DragGesture(scene, camera, hit, mx, my)
        else:
            state["panning"] = True
            state["pan_start_mouse"] = (mx, my)
            state["pan_start_cam"] = (camera.pan_x, camera.pan_y)
        redraw()

    # Handle mouse movement to update panning or active drag previews.
    def on_mouse_move(sender, app_data):
        mx, my = dpg.get_drawing_mouse_pos()
        if state["drag"] is not None:
            state["drag"].move(mx, my)
            redraw()
            return
        if state["panning"]:
            sx, sy = state["pan_start_mouse"]
            cx, cy = state["pan_start_cam"]
            camera.pan_x = cx + (mx - sx)
            camera.pan_y = cy + (my - sy)
            redraw()

    # Handle mouse release to commit drags or stop panning.
    def on_mouse_release(sender, app_data):
        if app_data == 0 and state["drag"] is not None:
            mx, my = dpg.get_drawing_mouse_pos()
            cmd = state["drag"].end(mx, my)
            state["drag"] = None
            if cmd is not None:
                dispatcher.dispatch(cmd)
            redraw()
            return
        if app_data in (0, 2):
            state["panning"] = False

    with dpg.handler_registry():
        dpg.add_mouse_wheel_handler(callback=on_wheel)
        dpg.add_mouse_click_handler(callback=on_mouse_down)
        dpg.add_mouse_release_handler(callback=on_mouse_release)
        dpg.add_mouse_move_handler(callback=on_mouse_move)

    with dpg.window(tag="main_window", label="Workspace Shell (Drawlist Canvas)", width=1000, height=700):
        dpg.add_drawlist(tag="canvas_drawlist", width=1000, height=700)

    # Keep the drawlist sized to the window content area.
    def on_resize(sender, app_data):
        w = dpg.get_item_width("main_window")
        h = dpg.get_item_height("main_window")
        if w and h:
            dpg.configure_item("canvas_drawlist", width=max(100, w - 16), height=max(100, h - 40))
            redraw()

    with dpg.item_handler_registry(tag="window_resize_handlers"):
        dpg.add_item_resize_handler(callback=on_resize)
    dpg.bind_item_handler_registry("main_window", "window_resize_handlers")

    dpg.create_viewport(title="Workspace Shell DPG", width=1024, height=768)
    dpg.setup_dearpygui()
    redraw()
    dpg.show_viewport()
    dpg.set_primary_window("main_window", True)
    dpg.start_dearpygui()
    dpg.destroy_context()
    return 0
