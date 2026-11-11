# DearPyGUI drawlist adapter that renders the scene and routes input through commands.

from __future__ import annotations

import math
import os
from pathlib import Path

import dearpygui.dearpygui as dpg

from editor.entry import resolve_folder
from workspace_core.dispatcher import Dispatcher
from workspace_core.history import History
from workspace_core.representations import ActionDescriptor
from workspace_shell_dpg.camera import Camera
from workspace_shell_dpg.gestures import DragGesture
from workspace_shell_dpg.hittest import hit_test, select_only
from workspace_shell_dpg.folder_scene import build_folder_scene
from workspace_shell_dpg.menu import build_context_menu
from workspace_shell_dpg.persistence import load_shell_canvas, save_shell_canvas
from workspace_shell_dpg.representation_defaults import default_registry
from workspace_shell_dpg.scene import Scene, SceneCard

# Smallest world-space size a card may be resized to, enforced again when the command is applied.
MIN_CARD_W = 120.0
MIN_CARD_H = 80.0


# Read a numeric payload field as a finite float, or None when it is missing or malformed.
def _payload_number(payload: dict, key: str) -> float | None:
    raw = payload.get(key)
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    # Reject NaN and infinity so a malformed size can never reach the scene.
    if not math.isfinite(value):
        return None
    return value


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
        if command.name == "add_note":
            payload = command.payload or {}
            placement_id = payload.get("placement_id")
            # A new note needs a unique stable id so later edits and resizes can find it.
            if not placement_id or self.scene.find_card(placement_id) is not None:
                return False
            x = _payload_number(payload, "x")
            y = _payload_number(payload, "y")
            w = _payload_number(payload, "w")
            h = _payload_number(payload, "h")
            # Validate the whole geometry before appending so a bad payload never half-creates a card.
            if x is None or y is None or w is None or h is None:
                return False
            source_path = payload.get("source_path")
            note_text = payload.get("note_text")
            card = SceneCard(
                placement_id=str(placement_id),
                x=x,
                y=y,
                w=max(w, MIN_CARD_W),
                h=max(h, MIN_CARD_H),
                label=str(payload.get("label") or ""),
                kind=str(payload.get("kind") or "note"),
                representation_id=str(payload.get("representation_id") or "virtual_note"),
                # Virtual notes are durable by default; only an explicit helper flag makes one ephemeral.
                ephemeral=bool(payload.get("ephemeral", False)),
                note_text="" if note_text is None else str(note_text),
                source_path=None if source_path is None else str(source_path),
            )
            self.scene.cards.append(card)
            return True
        if command.name == "set_note_text":
            payload = command.payload or {}
            placement_id = payload.get("placement_id")
            # Require both a target card and a note body before touching the scene.
            if placement_id is None or "note_text" not in payload:
                return False
            card = self.scene.find_card(placement_id)
            # Leave the scene untouched when the target placement is not on the canvas.
            if card is None:
                return False
            note_text = payload.get("note_text")
            card.note_text = "" if note_text is None else str(note_text)
            return True
        if command.name == "resize_placement":
            payload = command.payload or {}
            placement_id = payload.get("placement_id")
            w = _payload_number(payload, "w")
            h = _payload_number(payload, "h")
            # Require a target and valid dimensions before looking the card up.
            if placement_id is None or w is None or h is None:
                return False
            card = self.scene.find_card(placement_id)
            # Leave the scene untouched when the target placement is not on the canvas.
            if card is None:
                return False
            card.w = max(w, MIN_CARD_W)
            card.h = max(h, MIN_CARD_H)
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


# Build the startup scene from the opened folder, merging its read-only listing with saved view state.
def initial_scene(folder: Path) -> Scene:
    # The folder listing supplies real file/folder cards; the saved sidecar restores view state and virtual notes.
    return build_folder_scene(folder, load_shell_canvas(folder))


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
def main(cli_arg: str | None = None) -> int:
    # Resolve the canvas folder the shell reads and writes its sidecar into.
    folder = resolve_folder(cli_arg, os.environ, Path.cwd())

    # Build the startup scene from the opened folder, merging its listing with saved view state.
    scene = initial_scene(folder)

    camera = Camera()
    history = History()
    # Build the representation registry once for the session so menus and defaults stay stable.
    registry = default_registry()
    dispatcher = Dispatcher(SceneState(scene), history=history)

    state = {
        "drag": None,
        "panning": False,
        "pan_start_mouse": (0.0, 0.0),
        "pan_start_cam": (0.0, 0.0),
        "menu_tag": "canvas_context_menu",
        "inspect_tag": "inspect_window",
        "folder": folder,
        "registry": registry,
    }

    dpg.create_context()

    # Redraw the canvas contents after state or view changes.
    def redraw():
        render(scene, camera, "canvas_drawlist")

    # Persist the durable scene into the canvas sidecar after a committed change.
    def persist_now() -> None:
        save_shell_canvas(state["folder"], scene)

    # Show a read-only info window for one card, built from that card's fields.
    def show_inspect(card: SceneCard) -> None:
        tag = state["inspect_tag"]
        if dpg.does_item_exist(tag):
            dpg.delete_item(tag)
        with dpg.window(tag=tag, label="Inspect", popup=True, no_title_bar=True, autosize=True, modal=False):
            dpg.add_text(f"Placement: {card.placement_id}")
            dpg.add_text(f"Kind: {card.kind or 'n/a'}")
            # File-backed cards show their source path and name so the inspected object is unambiguous.
            if card.source_path:
                dpg.add_text(f"Source path: {card.source_path}")
                dpg.add_text(f"Name: {card.label or card.source_path}")
            dpg.add_text(f"Representation: {card.representation_id}")
            dpg.add_text(f"Position: {card.x}, {card.y}")
            dpg.add_text(f"Size: {card.w} x {card.h}")
            dpg.add_text(f"Label: {card.label or 'n/a'}")
            if card.note_text:
                dpg.add_text(f"Note: {card.note_text}")

            # Close the info window again with its own button.
            def close_window(_sender, _app_data) -> None:
                dpg.delete_item(tag)

            dpg.add_button(label="Close", callback=close_window)

    # Run one menu action through the dispatcher, then persist and redraw when it commits.
    def run_action(action: ActionDescriptor, card: SceneCard) -> None:
        command = action.build_command()
        # Inspect is read-only, so the adapter shows the info popup from the card data instead of dispatching.
        if command.name == "inspect":
            show_inspect(card)
            return
        result = dispatcher.dispatch(command)
        # Redraw and persist the scene only when the command actually committed.
        if result.ok:
            persist_now()
            redraw()

    # Build a click handler that runs one menu action for one card through the dispatcher.
    def action_callback(action: ActionDescriptor, card: SceneCard):
        def callback(_sender, _app_data) -> None:
            run_action(action, card)
        return callback

    # Show the context menu for one card, rendered from the pure menu model.
    def show_menu(card: SceneCard) -> None:
        menu = build_context_menu(target=card, registry=state["registry"])
        tag = state["menu_tag"]
        if dpg.does_item_exist(tag):
            dpg.delete_item(tag)
        with dpg.window(tag=tag, label="Card actions", popup=True, no_title_bar=True, autosize=True, modal=False):
            for section in menu.sections:
                dpg.add_text(section.label)
                for item in section.items:
                    if item.items:
                        # A submenu entry renders as its header plus one button per offered representation.
                        dpg.add_text(item.label)
                        for sub_item in item.items:
                            dpg.add_button(label=sub_item.label, enabled=sub_item.enabled, callback=action_callback(sub_item.action, card))
                    else:
                        dpg.add_button(label=item.label, enabled=item.enabled, callback=action_callback(item.action, card))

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
        if button == 2:
            # Middle-click pans the camera, like dragging on the empty canvas.
            state["panning"] = True
            state["pan_start_mouse"] = (mx, my)
            state["pan_start_cam"] = (camera.pan_x, camera.pan_y)
            return
        if button == 1:
            # Right-click opens the context menu of the card under the pointer, if any.
            hit = hit_test(scene, camera, mx, my)
            select_only(scene, hit)
            if hit is not None:
                show_menu(scene.card_by_id(hit))
            return
        if button != 0:
            # Only the left button selects, drags, or pans; other buttons are ignored.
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
                result = dispatcher.dispatch(cmd)
                # Persist the moved card once the drag actually committed.
                if result.ok:
                    persist_now()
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
