"""The DearPyGUI adapter: draws the canvas and turns gestures into action calls."""

from pathlib import Path

import dearpygui.dearpygui as dpg

from hypergraph_easy.canvas import Canvas
from hypergraph_easy.store import load

from editor import actions

# Per-tab state: tab_tag -> {canvas, editor, nodes, drawn, sizes}; active_tab points to current.
_STATE = {"tabs": {}, "active_tab": None}

# The right-click menu lives at a fixed tag, so the click handler can find it.
CANVAS_MENU = "canvas-menu"

# Shared DPG items: repeated redraws reuse these instead of leaking new ones.
THEME_OPEN_BOX = "theme-open-box"
THEME_DEFAULT_NODE = "theme-default-node"
RESIZE_REGISTRY = "node-resize-registry"


def _get_active_tab_state():
    _reconcile_tabs()
    return _STATE["tabs"].get(_STATE["active_tab"])


# Drop state for tabs the user closed, and close those boxes again.
# DearPyGUI closes tabs natively; this reconciles our state with the tab bar.
def _reconcile_tabs() -> None:
    # The tab bar may not exist yet (early build) or at all (unit tests).
    if not dpg.does_item_exist("tab_bar"):
        return
    existing = {
        dpg.get_item_alias(item)
        for item in dpg.get_item_children("tab_bar", 1)
    }
    # Anything we still track but the tab bar no longer shows was closed.
    for tab_tag in list(_STATE["tabs"]):
        if tab_tag in existing:
            continue
        stale = _STATE["tabs"].pop(tab_tag)
        # A box tab stands for an open box; closing it closes the box again.
        if tab_tag.startswith("tab-"):
            box_id = tab_tag[len("tab-"):]
            canvas = stale.get("canvas")
            owner = canvas.owner_of(box_id) if canvas is not None else None
            if owner is not None and box_id in owner.elements:
                element = owner.elements[box_id]
                if element.kind == "box" and element.box:
                    actions.close_box(canvas, box_id)
                    actions.save_canvas(canvas)
    # The active tab may have been one of the removed ones.
    if _STATE["active_tab"] not in _STATE["tabs"]:
        _STATE["active_tab"] = next(iter(_STATE["tabs"]), None)


def _get_tab_state(tag: str):
    return _STATE["tabs"].get(tag)


# Build a node tag unique to one tab, so the same element can be drawn in several tabs.
def _node_tag(tab_state: dict, element_id: str) -> str:
    return f"node-{tab_state['editor']}-{element_id}"


# Build an input field tag unique to one tab for an editable note.
def _note_input_tag(tab_state: dict, element_id: str) -> str:
    return f"note-{tab_state['editor']}-{element_id}"


# Switch to a tab: set active tab and redraw the canvas.
# Called from the tab bar's selection callback.
def _switch_to_tab(sender, app_data):
    # Forget any tab that was closed since the last interaction.
    _reconcile_tabs()
    # The callback reports the selected tab; accept its alias, tag, or user_data.
    tab_tag = app_data
    if tab_tag not in _STATE["tabs"]:
        try:
            tab_tag = dpg.get_item_alias(app_data)
        except Exception:
            return
    tab_state = _get_tab_state(tab_tag)
    if tab_state is None:
        return
    _STATE["active_tab"] = tab_tag
    # Clear and redraw nodes for the active tab.
    tab_state["nodes"].clear()
    tab_state["drawn"].clear()
    tab_state["sizes"].clear()
    _redraw()


# Close a tab: remove from state and switch to another tab.
# Note: This function is NOT automatically called by dearpygui since set_tab_close_callback
# API was removed in dearpygui 2.x. Tabs close natively via the closable=True flag.
# This function is kept for potential manual invocation or future API restoration.
# Returns True if successful, False if only tab remains (root).
def _close_box_tab(sender, app_data):
    # app_data is the tab_tag to close.
    tab_tag = app_data
    if tab_tag == "root":
        # Root tab is non-closable.
        return False
    # Remove tab from state.
    if tab_tag in _STATE["tabs"]:
        del _STATE["tabs"][tab_tag]
    # Switch to another tab if available.
    if _STATE["tabs"]:
        # Pick first available tab (root always exists).
        _STATE["active_tab"] = next(iter(_STATE["tabs"]))
        _switch_to_tab(None, _STATE["active_tab"])
    else:
        # No tabs left - close the window.
        dpg.delete_item(sender.parent, children_only=False)
        _STATE["tabs"].clear()
        _STATE["active_tab"] = None
    return True


# Dispatch tab events: central event handler for tab lifecycle.
# event_type: "open", "close", "switch"
def _dispatch_tab_event(event_type: str, tab_tag: str = None) -> None:
    if event_type == "open":
        _STATE["active_tab"] = tab_tag
    elif event_type == "switch":
        _STATE["active_tab"] = tab_tag
        tab_state = _get_tab_state(tab_tag)
        tab_state["nodes"].clear()
        tab_state["drawn"].clear()
        tab_state["sizes"].clear()
        _redraw()
    elif event_type == "close":
        if tab_tag in _STATE["tabs"]:
            del _STATE["tabs"][tab_tag]
        if _STATE["tabs"]:
            _STATE["active_tab"] = next(iter(_STATE["tabs"]))
            _switch_to_tab(None, _STATE["active_tab"])



# Open a box in a new tab: create a new tab with its own editor and state.
# Called after actions.make_box() creates a new open box.
# box_id is the element_id of the newly created open box.
def _open_box_tab(box_id: str) -> None:
    # The box lives on the active tab's canvas; that canvas also knows the box.
    tab_state = _get_active_tab_state()
    if tab_state is None:
        return
    canvas = tab_state["canvas"]
    owner = canvas.owner_of(box_id)
    if owner is None or box_id not in owner.elements:
        return
    box = owner.elements[box_id]
    # Create unique tab tag from box_id.
    tab_tag = f"tab-{box_id}"
    # Attach the new tab to the existing tab bar; parent= is required because
    # this runs from a callback, outside the tab bar's build-time context.
    with dpg.tab(parent="tab_bar", tag=tab_tag, user_data=tab_tag, label=f"▼ {box.kind}: {box.uri}", closable=True):
        # Create node editor for this tab.
        with dpg.node_editor(tag=f"editor-{tab_tag}") as editor_tag:
            # Initialize the new tab state.
            _STATE["tabs"][tab_tag] = {
                "canvas": canvas,
                "editor": editor_tag,
                "nodes": {},
                "drawn": {},
                "sizes": {},
            }
            _STATE["active_tab"] = tab_tag
    # Draw the box and its children into the new tab.
    _redraw()
    actions.save_canvas(canvas)


# Draw one element as a node at its own place, and remember what we drew.
# tab_state: {canvas, editor, nodes, drawn, sizes} for the tab this node lives in.
def _draw_node(element, parent, tab_state: dict) -> None:
    # A note shows its own text; every other element shows the path it stands for.
    text = element.data.get("text", "") if element.kind == "note" else element.uri
    tag = _node_tag(tab_state, element.id)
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
                    tag=_note_input_tag(tab_state, element.id),
                    width=180,
                    callback=lambda sender: _on_note_edit(sender, element.id),
                )
            else:
                dpg.add_text(text)
    # Compute absolute draw position: relative coords + container box offset.
    x, y = _absolute_draw_pos(element, tab_state["canvas"])
    # Put the node where the canvas says it sits.
    dpg.set_item_pos(tag, [x, y])
    # Record initial size from presentation (or default after layout).
    tab_state["sizes"][tag] = (element.presentation.w, element.presentation.h)
    tab_state["nodes"][tag] = element.id
    tab_state["drawn"][tag] = (x, y)
    # Theme open boxes as distinct containers; hide attribute dot on all nodes.
    if is_open_box:
        _apply_open_box_theme(tag)
    else:
        _apply_default_node_theme(tag)
    # Bind resize handler to save size changes back to the model.
    _bind_resize_handler(tag, element.id)
    # No per-node double-click handler; use a global one.
    # _bind_double_click(tag, element.id)  # removed


def _absolute_draw_pos(element, canvas: Canvas | None = None) -> tuple[float, float]:
    """Return absolute screen position for an element.

    Children of open boxes have coords relative to their box; add the position
    of every open container up the nesting chain, not just the immediate one.
    """
    if canvas is None:
        tab_state = _get_active_tab_state()
        canvas = tab_state["canvas"] if tab_state else None
    if canvas is None:
        return (element.presentation.x, element.presentation.y)
    x, y = element.presentation.x, element.presentation.y
    current_id = element.id
    seen: set[str] = set()
    # Walk outward: add each open container's position, then look one level up.
    while current_id not in seen:
        seen.add(current_id)
        box_id = _find_container_box(canvas, current_id)
        if box_id is None:
            break
        owner = canvas.owner_of(box_id)
        if owner is None or box_id not in owner.elements:
            break
        box_elem = owner.elements[box_id]
        x += box_elem.presentation.x
        y += box_elem.presentation.y
        current_id = box_id
    return (x, y)


def _apply_open_box_theme(tag: str) -> None:
    # Build the open-box theme once, then reuse it for every open box.
    if not dpg.does_item_exist(THEME_OPEN_BOX):
        with dpg.theme(tag=THEME_OPEN_BOX):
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
    dpg.bind_item_theme(tag, THEME_OPEN_BOX)


def _apply_default_node_theme(tag: str) -> None:
    """Apply default theme to regular nodes (hide the attribute dot)."""
    # Build the default-node theme once, then reuse it for every regular node.
    if not dpg.does_item_exist(THEME_DEFAULT_NODE):
        with dpg.theme(tag=THEME_DEFAULT_NODE):
            with dpg.theme_component(dpg.mvNode):
                dpg.add_theme_style(dpg.mvNodeStyleVar_NodePadding, 8, 8, category=dpg.mvThemeCat_Nodes)
                dpg.add_theme_style(dpg.mvNodeStyleVar_NodeCornerRounding, 4, category=dpg.mvThemeCat_Nodes)
            # Hide the static attribute (the "dot"/connection point).
            with dpg.theme_component(dpg.mvNodeAttribute):
                dpg.add_theme_color(dpg.mvNodeCol_NodeBackground, [0, 0, 0, 0], category=dpg.mvThemeCat_Nodes)
                dpg.add_theme_color(dpg.mvNodeCol_NodeOutline, [0, 0, 0, 0], category=dpg.mvThemeCat_Nodes)
                dpg.add_theme_style(dpg.mvNodeStyleVar_PinCircleRadius, 0, category=dpg.mvThemeCat_Nodes)
    dpg.bind_item_theme(tag, THEME_DEFAULT_NODE)


# Resize one node and write its new size back to the model.
# One shared handler serves every node; sender is the node that changed.
def _on_node_resize(sender, app_data) -> None:
    # Find which tab drew this node and which element it stands for.
    tab_state = None
    element_id = None
    for candidate in _STATE["tabs"].values():
        element_id = candidate["nodes"].get(sender)
        if element_id is not None:
            tab_state = candidate
            break
    if tab_state is None:
        return
    # Ignore zero-size (not laid out yet).
    rw, rh = dpg.get_item_rect_size(sender)
    if rw <= 0 or rh <= 0:
        return
    prev_w, prev_h = tab_state["sizes"].get(sender, (0.0, 0.0))
    if abs(rw - prev_w) <= 1.0 and abs(rh - prev_h) <= 1.0:
        return
    canvas = tab_state["canvas"]
    owner = canvas.owner_of(element_id)
    if owner is None:
        return
    element = owner.elements[element_id]
    old_w, old_h = element.presentation.w, element.presentation.h
    element.presentation.w = float(rw)
    element.presentation.h = float(rh)
    tab_state["sizes"][sender] = (rw, rh)
    # Update the label for open boxes to show the new size.
    if element.kind == "box" and element.box and element.box.get("representation") == "open":
        text = element.data.get("text", "") if element.kind == "note" else element.uri
        dpg.set_item_label(sender, f"▼ {element.kind}: {text} ({int(rw)}×{int(rh)})")
        # Clamp children to the new box bounds.
        _clamp_children_to_box(canvas, element_id, old_w, old_h)
    actions.save_canvas(canvas)


# Bind the shared resize registry to one node, creating it on first use.
def _bind_resize_handler(tag: str, element_id: str) -> None:
    """Attach a resize handler so dragging the node's corner updates the model."""
    if not dpg.does_item_exist(RESIZE_REGISTRY):
        with dpg.item_handler_registry(tag=RESIZE_REGISTRY):
            dpg.add_item_resize_handler(callback=_on_node_resize)
    dpg.bind_item_handler_registry(tag, RESIZE_REGISTRY)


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
# Uses active tab's canvas.
def _on_note_edit(sender, element_id: str) -> None:
    tab_state = _get_active_tab_state()
    if tab_state is None:
        return
    canvas = tab_state["canvas"]
    new_text = dpg.get_value(sender)
    actions.edit_note(canvas, element_id, new_text)
    dpg.set_item_label(_node_tag(tab_state, element_id), f"note: {new_text}")
    actions.save_canvas(canvas)


# Global double-click handler: hit-test node rects to find which was clicked.
# Before: per-node item handlers (never fire on mvNode).
# After: one global handler (confirmed firing with xdotool).


# Clear the editor and draw the visible canvas again.
# Uses the active tab's canvas and editor.
def _redraw() -> None:
    tab_state = _get_active_tab_state()
    if tab_state is None:
        return
    dpg.delete_item(tab_state["editor"], children_only=True)
    tab_state["nodes"].clear()
    tab_state["drawn"].clear()
    tab_state["sizes"].clear()
    canvas = tab_state["canvas"]
    for element in canvas.visible().values():
        _draw_node(element, tab_state["editor"], tab_state)


# Turn a node that moved on screen into a drag on its element.
# Uses active tab's canvas and node state.
def _on_mouse_release() -> None:
    tab_state = _get_active_tab_state()
    if tab_state is None:
        return
    canvas = tab_state["canvas"]
    # A release can happen anywhere, so check every node we drew.
    for tag, element_id in list(tab_state["nodes"].items()):
        x, y = dpg.get_item_pos(tag)
        drawn_x, drawn_y = tab_state["drawn"][tag]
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
                tab_state["drawn"][tag] = (x, y)
                # Children are positioned relative to box; they move automatically
                # because _absolute_draw_pos() adds box position at draw time.
                _redraw()
                actions.save_canvas(canvas)
                continue
            # If this element is a child of an open box, clamp its drag to box bounds.
            container_box_id = _find_container_box(canvas, element_id)
            if container_box_id is not None:
                _drag_with_clamp(canvas, element_id, dx, dy, container_box_id)
                tab_state["drawn"][tag] = dpg.get_item_pos(tag)
                _redraw()
                actions.save_canvas(canvas)
                continue
        # Regular element drag.
        actions.drag(canvas, element_id, dx, dy)
        tab_state["drawn"][tag] = (x, y)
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
# Uses active tab's canvas and node state.
# When opening a box, it opens in a new tab.
def _handle_global_double_click(sender, app_data) -> None:
    # Hit-test all drawn nodes against current mouse position.
    # Use local=False (default) for viewport-relative coords to match
    # get_item_rect_min/max which are also viewport-relative.
    mx, my = dpg.get_mouse_pos(local=False)
    tab_state = _get_active_tab_state()
    if tab_state is None:
        return
    canvas = tab_state["canvas"]
    # Find the first drawn node under the mouse.
    hit_id = None
    for tag, element_id in tab_state["nodes"].items():
        try:
            rx, ry = dpg.get_item_rect_min(tag)
            rw, rh = dpg.get_item_rect_size(tag)
        except Exception:
            continue  # skip nodes not yet laid out
        if rx <= mx < rx + rw and ry <= my < ry + rh:
            hit_id = element_id
            break
    if hit_id is None:
        return
    # Only boxes react to a double-click.
    owner = canvas.owner_of(hit_id)
    if owner is None:
        return
    element = owner.elements[hit_id]
    if not (element.kind == "box" and element.box):
        return
    if element.box.get("representation") == "open":
        # Close the box in the current tab.
        actions.close_box(canvas, hit_id)
        _redraw()
        actions.save_canvas(canvas)
    else:
        # Open the box in its own new tab (this also draws and saves).
        actions.open_box(canvas, hit_id)
        _open_box_tab(hit_id)


# Add a note where the cursor is inside the node editor.
# Uses active tab's canvas and editor.
def _on_add_note() -> None:
    tab_state = _get_active_tab_state()
    if tab_state is None:
        return
    canvas = tab_state["canvas"]
    editor = tab_state["editor"]
    mouse_x, mouse_y = dpg.get_mouse_pos(local=False)
    # The editor's corner is the origin of the canvas, not of the screen.
    origin_x, origin_y = dpg.get_item_rect_min(editor)
    actions.add_note(canvas, "", mouse_x - origin_x, mouse_y - origin_y)
    _redraw()
    actions.save_canvas(canvas)


# Group the selected nodes into one box at their centre.
# Fix I0: dpg.get_selected_nodes() returns internal int ids, not string tags.
# Resolve each through dpg.get_item_alias() before looking up in tab_state["nodes"].
# Uses active tab's canvas and node state.
def _on_add_box() -> None:
    tab_state = _get_active_tab_state()
    if tab_state is None:
        return
    canvas = tab_state["canvas"]
    editor = tab_state["editor"]
    node_to_element = tab_state["nodes"]
    # Resolve selected internal ids to the string tags we drew.
    selected_items = dpg.get_selected_nodes(editor)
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
    places = [tab_state["drawn"][_node_tag(tab_state, element_id)] for element_id in ids]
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
    box_id = actions.make_box(owner_canvas, ids, "group", x, y)
    # Mark the new box open, then show it in its own tab.
    actions.open_box(owner_canvas, box_id)
    _open_box_tab(box_id)
    _redraw()
    actions.save_canvas(canvas)


# Show the canvas menu where the cursor is.
def _on_right_click(sender, app_data) -> None:
    dpg.set_item_pos(CANVAS_MENU, dpg.get_mouse_pos(local=False))
    dpg.configure_item(CANVAS_MENU, show=True)


# Open a folder as the one canvas this window shows.
# Creates tab bar with Root tab (non-closable), initializes tab state.
def open_canvas(folder: Path) -> str:
    canvas = load(folder)
    window_tag = None
    # Create Root tab: always present, non-closable, contains the initial canvas.
    with dpg.window(label=str(folder.name or folder)) as window_tag:
        # Toolbar row — a horizontal group of action buttons.
        with dpg.group(horizontal=True, tag="toolbar_group"):
            dpg.add_button(label="Add Note", callback=_on_add_note)
            dpg.add_button(label="Add Box", callback=_on_add_box)
        # Tab bar below toolbar — single row of tabs.
        # Root tab is non-closable; other tabs can be closed via "X".
        with dpg.child_window(tag="editor_child", autosize_x=True, autosize_y=True):
            # The tab bar reports every selection, so _switch_to_tab can track it.
            with dpg.tab_bar(tag="tab_bar", callback=_switch_to_tab):
                # Root tab: always present, can't be closed, contains main canvas.
                with dpg.tab(label="Root", tag="root", user_data="root", closable=False):
                    with dpg.node_editor(tag="editor_root") as editor_tag:
                        _STATE["editor"] = editor_tag
                        # Initialize Root tab state with canvas data.
                        _STATE["tabs"]["root"] = {
                            "canvas": canvas,
                            "editor": editor_tag,
                            "nodes": {},
                            "drawn": {},
                            "sizes": {},
                        }
                        _STATE["active_tab"] = "root"
                        # Draw initial nodes.
                        _redraw()
                # Tab close handler — called when closing a tab.
                # Root tab is non-closable (closable=False); other tabs can be closed via "X".
                # Note: set_tab_close_callback API was removed in dearpygui 2.x.
                # Tab closing is handled automatically by dearpygui's native close behavior.
                # Custom state cleanup in _close_box_tab is not called on native close.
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
    # Tab bar is already drawn above; no extra redraw needed.
    return window_tag


# Create the DearPyGUI context and viewport; kept for callers that build their own window.
def _build_viewport(title: str = "Hypergraph Editor"):
    dpg.create_context()
    return dpg.create_viewport(title=title)
