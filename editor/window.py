"""The DearPyGUI adapter: draws the canvas and turns gestures into action calls."""

from pathlib import Path

import dearpygui.dearpygui as dpg

from hypergraph_easy.canvas import Canvas
from hypergraph_easy.store import load

from editor import actions

# The canvas this window shows, the node editor tag, and the two tag maps.
_STATE = {"canvas": None, "editor": None, "nodes": {}, "drawn": {}, "sizes": {}}

# The right-click menu lives at a fixed tag, so the click handler can find it.
CANVAS_MENU = "canvas-menu"


# Draw one element as a node at its own place, and remember what we drew.
def _draw_node(element, parent) -> None:
    # A note shows its own text; every other element shows the path it stands for.
    text = element.data.get("text", "") if element.kind == "note" else element.uri
    tag = f"node-{element.id}"
    is_open_box = element.kind == "box" and element.box and element.box.get("representation") == "open"
    # Open boxes show as containers with a "▼" indicator and size hint.
    if is_open_box:
        w = element.presentation.w
        h = element.presentation.h
        label = f"▼ {element.kind}: {text} ({int(w)}×{int(h)})"
    else:
        label = f"{element.kind}: {text}"
    # Use a node with a single static attribute (no connection dots).
    # The attribute is styled invisible to remove the "dot" on the node.
    with dpg.node(label=label, parent=parent, tag=tag, draggable=True):
        with dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Static):
            # Notes are editable: an input field whose callback writes back
            # to the element via actions.edit_note, then saves.
            if element.kind == "note":
                dpg.add_input_text(
                    default_value=text,
                    tag=f"note-{element.id}",
                    width=180,
                    callback=lambda sender: _on_note_edit(sender, element.id),
                )
            else:
                dpg.add_text(text)
    # Compute absolute draw position: relative coords + container box offset.
    x, y = _absolute_draw_pos(element)
    # Put the node where the canvas says it sits.
    dpg.set_item_pos(tag, [x, y])
    # Record initial size from presentation (or default after layout).
    _STATE["sizes"][tag] = (element.presentation.w, element.presentation.h)
    _STATE["nodes"][tag] = element.id
    _STATE["drawn"][tag] = (x, y)
    # Theme open boxes as distinct containers; hide attribute dot on all nodes.
    if is_open_box:
        _apply_open_box_theme(tag)
    else:
        _apply_default_node_theme(tag)
    # Bind resize handler to save size changes back to the model.
    _bind_resize_handler(tag, element.id)
    # No per-node double-click handler; use a global one.
    # _bind_double_click(tag, element.id)  # removed


def _absolute_draw_pos(element) -> tuple[float, float]:
    """Return absolute screen position for an element.
    
    Children of open boxes have relative coords in visible(); add the box's absolute position.
    """
    canvas = _STATE["canvas"]
    # Check if this element is a member of any open container.
    for box_id, member_ids in canvas.containers.items():
        if element.id in member_ids:
            # Found the container box; add its absolute position.
            box = canvas.owner_of(box_id)
            if box is not None and box_id in box.elements:
                box_elem = box.elements[box_id]
                return (
                    element.presentation.x + box_elem.presentation.x,
                    element.presentation.y + box_elem.presentation.y,
                )
    # Not in any container, or container not found: use element's own coords.
    return (element.presentation.x, element.presentation.y)


def _apply_open_box_theme(tag: str) -> None:
    # Give open boxes a container-like appearance: darker background, visible border.
    with dpg.theme() as theme:
        with dpg.theme_component(dpg.mvNode):
            dpg.add_theme_color(dpg.mvNodeCol_NodeBackground, [60, 80, 60, 255], category=dpg.mvThemeCat_Nodes)
            dpg.add_theme_color(dpg.mvNodeCol_NodeBackgroundHovered, [70, 90, 70, 255], category=dpg.mvThemeCat_Nodes)
            dpg.add_theme_color(dpg.mvNodeCol_NodeBackgroundSelected, [80, 100, 80, 255], category=dpg.mvThemeCat_Nodes)
            dpg.add_theme_color(dpg.mvNodeCol_NodeOutline, [100, 150, 100, 255], category=dpg.mvThemeCat_Nodes)
            dpg.add_theme_style(dpg.mvNodeStyleVar_NodePadding, 8, 8, category=dpg.mvThemeCat_Nodes)
            dpg.add_theme_style(dpg.mvNodeStyleVar_NodeCornerRounding, 4, category=dpg.mvThemeCat_Nodes)
        # Hide the static attribute (the "dot"/connection point).
        with dpg.theme_component(dpg.mvNodeAttribute):
            dpg.add_theme_color(dpg.mvNodeCol_NodeBackground, [0, 0, 0, 0], category=dpg.mvThemeCat_Nodes)
            dpg.add_theme_color(dpg.mvNodeCol_NodeOutline, [0, 0, 0, 0], category=dpg.mvThemeCat_Nodes)
            dpg.add_theme_style(dpg.mvNodeStyleVar_PinCircleRadius, 0, category=dpg.mvThemeCat_Nodes)
    dpg.bind_item_theme(tag, theme)


def _apply_default_node_theme(tag: str) -> None:
    """Apply default theme to regular nodes (hide the attribute dot)."""
    with dpg.theme() as theme:
        with dpg.theme_component(dpg.mvNode):
            dpg.add_theme_style(dpg.mvNodeStyleVar_NodePadding, 8, 8, category=dpg.mvThemeCat_Nodes)
            dpg.add_theme_style(dpg.mvNodeStyleVar_NodeCornerRounding, 4, category=dpg.mvThemeCat_Nodes)
        # Hide the static attribute (the "dot"/connection point).
        with dpg.theme_component(dpg.mvNodeAttribute):
            dpg.add_theme_color(dpg.mvNodeCol_NodeBackground, [0, 0, 0, 0], category=dpg.mvThemeCat_Nodes)
            dpg.add_theme_color(dpg.mvNodeCol_NodeOutline, [0, 0, 0, 0], category=dpg.mvThemeCat_Nodes)
            dpg.add_theme_style(dpg.mvNodeStyleVar_PinCircleRadius, 0, category=dpg.mvThemeCat_Nodes)
    dpg.bind_item_theme(tag, theme)


def _bind_resize_handler(tag: str, element_id: str) -> None:
    """Attach a resize handler so dragging the node's corner updates the model."""
    def on_resize(sender, app_data):
        # app_data is (width, height) in some versions, or we query the rect.
        rw, rh = dpg.get_item_rect_size(sender)
        # Ignore zero-size (not laid out yet).
        if rw <= 0 or rh <= 0:
            return
        prev_w, prev_h = _STATE["sizes"].get(tag, (0.0, 0.0))
        if abs(rw - prev_w) > 1.0 or abs(rh - prev_h) > 1.0:
            canvas = _STATE["canvas"]
            owner = canvas.owner_of(element_id)
            if owner is not None:
                element = owner.elements[element_id]
                old_w, old_h = element.presentation.w, element.presentation.h
                element.presentation.w = float(rw)
                element.presentation.h = float(rh)
                _STATE["sizes"][tag] = (rw, rh)
                # Update label for open boxes to show new size.
                if element.kind == "box" and element.box and element.box.get("representation") == "open":
                    text = element.data.get("text", "") if element.kind == "note" else element.uri
                    dpg.set_item_label(tag, f"▼ {element.kind}: {text} ({int(rw)}×{int(rh)})")
                    # Clamp children to new box bounds.
                    _clamp_children_to_box(canvas, element_id, old_w, old_h)
                actions.save_canvas(canvas)
    with dpg.item_handler_registry() as registry:
        dpg.add_item_resize_handler(callback=on_resize)
    dpg.bind_item_handler_registry(tag, registry)


def _clamp_children_to_box(canvas: Canvas, box_id: str, old_w: float, old_h: float) -> None:
    """When an open box is resized, clamp all its children to the new bounds."""
    # Find the box element.
    box_owner = canvas.owner_of(box_id)
    if box_owner is None or box_id not in box_owner.elements:
        return
    box = box_owner.elements[box_id]
    # New box bounds.
    box_w, box_h = box.presentation.w, box.presentation.h
    # Find container children across all loaded canvases.
    for loaded_canvas in canvas.loaded.values():
        if box_id in loaded_canvas.containers:
            child_ids = loaded_canvas.containers[box_id]
            for child_id in child_ids:
                if child_id in loaded_canvas.elements:
                    child = loaded_canvas.elements[child_id]
                    _clamp_child_to_box(child, box_w, box_h)
            return
    # Also check root canvas.
    if box_id in canvas.containers:
        child_ids = canvas.containers[box_id]
        for child_id in child_ids:
            if child_id in canvas.elements:
                child = canvas.elements[child_id]
                _clamp_child_to_box(child, box_w, box_h)


def _clamp_child_to_box(child, box_w: float, box_h: float) -> None:
    """Clamp one child element to stay within the box bounds.
    
    Child position is relative to box origin (0,0).
    """
    child_x, child_y = child.presentation.x, child.presentation.y
    child_w, child_h = child.presentation.w, child.presentation.h
    # Clamp: child must stay inside [0, box_w] x [0, box_h] relative to box.
    min_x = 0.0
    max_x = box_w - child_w
    min_y = 0.0
    max_y = box_h - child_h
    # If child larger than box, center it.
    if max_x < min_x:
        max_x = min_x = (box_w - child_w) / 2
    if max_y < min_y:
        max_y = min_y = (box_h - child_h) / 2
    child.presentation.x = max(min_x, min(child_x, max_x))
    child.presentation.y = max(min_y, min(child_y, max_y))


# Called when the user finishes editing a note's input field.
# Writes the new text back to the element, updates the node label, and saves.
def _on_note_edit(sender, element_id: str) -> None:
    canvas = _STATE["canvas"]
    new_text = dpg.get_value(sender)
    actions.edit_note(canvas, element_id, new_text)
    dpg.set_item_label(f"node-{element_id}", f"note: {new_text}")
    actions.save_canvas(canvas)


# Global double-click handler: hit-test node rects to find which was clicked.
# Before: per-node item handlers (never fire on mvNode).
# After: one global handler (confirmed firing with xdotool).


# Clear the editor and draw the visible canvas again.
def _redraw() -> None:
    dpg.delete_item(_STATE["editor"], children_only=True)
    _STATE["nodes"].clear()
    _STATE["drawn"].clear()
    _STATE["sizes"].clear()
    for element in _STATE["canvas"].visible().values():
        _draw_node(element, _STATE["editor"])


# Turn a node that moved on screen into a drag on its element.
def _on_mouse_release() -> None:
    canvas = _STATE["canvas"]
    # A release can happen anywhere, so check every node we drew.
    for tag, element_id in list(_STATE["nodes"].items()):
        x, y = dpg.get_item_pos(tag)
        drawn_x, drawn_y = _STATE["drawn"][tag]
        dx, dy = x - drawn_x, y - drawn_y
        # A click that did not move the node is not a drag.
        if dx == 0.0 and dy == 0.0:
            continue
        # If this is an open box, move the box itself.
        # Children have RELATIVE coords (relative to box origin), so they
        # automatically move with the box - no need to update their coords.
        owner = canvas.owner_of(element_id)
        if owner is not None:
            element = owner.elements[element_id]
            if element.kind == "box" and element.box and element.box.get("representation") == "open":
                # Drag the box itself.
                actions.drag(canvas, element_id, dx, dy)
                _STATE["drawn"][tag] = (x, y)
                # Children are positioned relative to box; they move automatically
                # because _absolute_draw_pos() adds box position at draw time.
                _redraw()
                actions.save_canvas(canvas)
                continue
            # If this element is a child of an open box, clamp its drag to box bounds.
            container_box_id = _find_container_box(canvas, element_id)
            if container_box_id is not None:
                _drag_with_clamp(canvas, element_id, dx, dy, container_box_id)
                _STATE["drawn"][tag] = dpg.get_item_pos(tag)
                _redraw()
                actions.save_canvas(canvas)
                continue
        # Regular element drag.
        actions.drag(canvas, element_id, dx, dy)
        _STATE["drawn"][tag] = (x, y)
        actions.save_canvas(canvas)


def _find_container_box(canvas: Canvas, element_id: str) -> str | None:
    """Return the box_id of the open container holding element_id, or None."""
    # Check all loaded canvases (child canvases) for container tracking.
    for loaded_canvas in canvas.loaded.values():
        for box_id, member_ids in loaded_canvas.containers.items():
            if element_id in member_ids:
                return box_id
    # Check root canvas.
    for box_id, member_ids in canvas.containers.items():
        if element_id in member_ids:
            return box_id
    return None


def _drag_with_clamp(canvas: Canvas, element_id: str, dx: float, dy: float, box_id: str) -> None:
    """Drag an element, clamping its final position to the container box bounds."""
    # Find the box element to get its bounds.
    box_owner = canvas.owner_of(box_id)
    if box_owner is None or box_id not in box_owner.elements:
        return
    box = box_owner.elements[box_id]
    # Find the element's owner and element.
    elem_owner = canvas.owner_of(element_id)
    if elem_owner is None or element_id not in elem_owner.elements:
        return
    element = elem_owner.elements[element_id]
    # Box absolute position (from the owner canvas that holds the box).
    box_x, box_y = box.presentation.x, box.presentation.y
    box_w, box_h = box.presentation.w, box.presentation.h
    # Element's current absolute position (relative + box offset).
    elem_abs_x = element.presentation.x + box_x
    elem_abs_y = element.presentation.y + box_y
    # Element size.
    elem_w, elem_h = element.presentation.w, element.presentation.h
    # Proposed new absolute position.
    new_abs_x = elem_abs_x + dx
    new_abs_y = elem_abs_y + dy
    # Clamp to box bounds: child must stay inside box.
    # Box interior: [box_x, box_x + box_w] x [box_y, box_y + box_h]
    min_x = box_x
    max_x = box_x + box_w - elem_w
    min_y = box_y
    max_y = box_y + box_h - elem_h
    # If element is larger than box, center it.
    if max_x < min_x:
        max_x = min_x = box_x + (box_w - elem_w) / 2
    if max_y < min_y:
        max_y = min_y = box_y + (box_h - elem_h) / 2
    clamped_x = max(min_x, min(new_abs_x, max_x))
    clamped_y = max(min_y, min(new_abs_y, max_y))
    # Convert back to relative coords and apply.
    element.presentation.x = clamped_x - box_x
    element.presentation.y = clamped_y - box_y


# Global double-click: find node under mouse, then open/close its box.
def _handle_global_double_click(sender, app_data) -> None:
    # Hit-test all drawn nodes against current mouse position.
    # Use local=False (default) for viewport-relative coords to match
    # get_item_rect_min/max which are also viewport-relative.
    mx, my = dpg.get_mouse_pos(local=False)
    for tag, element_id in _STATE["nodes"].items():
        try:
            rx, ry = dpg.get_item_rect_min(tag)
            rw, rh = dpg.get_item_rect_size(tag)
            if rx <= mx < rx + rw and ry <= my < ry + rh:
                # Found the node; now open/close if it's a box.
                canvas = _STATE["canvas"]
                owner = canvas.owner_of(element_id)
                if owner is not None:
                    element = owner.elements[element_id]
                    if element.kind == "box" and element.box:
                        if element.box.get("representation") == "open":
                            actions.close_box(canvas, element_id)
                        else:
                            actions.open_box(canvas, element_id)
                        _redraw()
                        actions.save_canvas(canvas)
                return  # only handle first match
        except Exception:
            continue  # skip nodes not yet laid out


# Add a note where the cursor is inside the node editor.
def _on_add_note() -> None:
    canvas = _STATE["canvas"]
    mouse_x, mouse_y = dpg.get_mouse_pos(local=False)
    # The editor's corner is the origin of the canvas, not of the screen.
    origin_x, origin_y = dpg.get_item_rect_min(_STATE["editor"])
    actions.add_note(canvas, "", mouse_x - origin_x, mouse_y - origin_y)
    _redraw()
    actions.save_canvas(canvas)


# Group the selected nodes into one box at their centre.
# Fix I0: dpg.get_selected_nodes() returns internal int ids, not string tags.
# Resolve each through dpg.get_item_alias() before looking up in _STATE["nodes"].
def _on_add_box() -> None:
    canvas = _STATE["canvas"]
    node_to_element = _STATE["nodes"]
    # Resolve selected internal ids to the string tags we drew.
    selected_items = dpg.get_selected_nodes(_STATE["editor"])
    ids = []
    for item_id in selected_items:
        tag = dpg.get_item_alias(item_id) if hasattr(dpg, "get_item_alias") else str(item_id)
        if tag in node_to_element:
            ids.append(node_to_element[tag])
    # A box around nothing or one node is not a group.
    if len(ids) < 2:
        return
    # Find the canvas that owns these elements (could be root or a child canvas).
    # All selected elements must belong to the same canvas.
    owners = {canvas.owner_of(eid) for eid in ids}
    owners.discard(None)
    if len(owners) != 1:
        # Elements from different canvases - can't group them together.
        return
    owner_canvas = owners.pop()
    # Compute center position in the owner canvas's coordinate space.
    places = [_STATE["drawn"][f"node-{element_id}"] for element_id in ids]
    x = sum(place[0] for place in places) / len(places)
    y = sum(place[1] for place in places) / len(places)
    # If owner is a child canvas, convert absolute position to relative (subtract box origin).
    if owner_canvas is not canvas:
        # Find the box that owns this child canvas.
        for box_id, child_canvas in canvas.loaded.items():
            if child_canvas is owner_canvas:
                box = canvas.elements.get(box_id)
                if box:
                    x -= box.presentation.x
                    y -= box.presentation.y
                break
    actions.make_box(owner_canvas, ids, "group", x, y)
    _redraw()
    actions.save_canvas(canvas)


# Show the canvas menu where the cursor is.
def _on_right_click(sender, app_data) -> None:
    dpg.set_item_pos(CANVAS_MENU, dpg.get_mouse_pos(local=False))
    dpg.configure_item(CANVAS_MENU, show=True)


# Open a folder as the one canvas this window shows.
def open_canvas(folder: Path) -> str:
    canvas = load(folder)
    _STATE["canvas"] = canvas
    _STATE["nodes"].clear()
    _STATE["drawn"].clear()
    with dpg.window(label=str(folder.name or folder)) as window_tag:
        # Toolbar row — a horizontal group of action buttons.
        with dpg.group(horizontal=True, tag="toolbar_group"):
            dpg.add_button(label="Add Note", callback=_on_add_note)
            dpg.add_button(label="Add Box", callback=_on_add_box)
        # Node editor occupies the remaining space below the toolbar.
        # A child_window reserves the area beneath the toolbar so the
        # editor does not cover the buttons.
        with dpg.child_window(tag="editor_child", autosize_x=True, autosize_y=True):
            editor_tag = dpg.add_node_editor()
    _STATE["editor"] = editor_tag
    dpg.set_primary_window(window_tag, True)
    # Right-clicking the canvas offers the same action as the toolbar button.
    # A popup cannot bind its click handler to a container, so we open it ourselves.
    with dpg.window(popup=True, show=False, tag=CANVAS_MENU):
        dpg.add_menu_item(label="Add Note", callback=_on_add_note)
    # Global handlers live in one registry: right-click opens the menu, a release ends a drag.
    with dpg.handler_registry():
        dpg.add_mouse_click_handler(button=dpg.mvMouseButton_Right, callback=_on_right_click)
        dpg.add_mouse_release_handler(callback=_on_mouse_release)
        dpg.add_mouse_double_click_handler(callback=_handle_global_double_click)
    _redraw()
    return window_tag


# Create the DearPyGUI context and viewport; kept for callers that build their own window.
def _build_viewport(title: str = "Hypergraph Editor"):
    dpg.create_context()
    return dpg.create_viewport(title=title)
