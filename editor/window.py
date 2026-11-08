"""The DearPyGUI adapter: draws the canvas and turns gestures into action calls."""

from pathlib import Path

import dearpygui.dearpygui as dpg

from hypergraph_easy.canvas import Canvas
from hypergraph_easy.store import load

from editor import actions
from editor import themes

# Per-tab state: tab_tag -> {canvas, editor, nodes, drawn, sizes, box_id, owner_canvas, parent_tab}.
# canvas is what the tab shows; owner_canvas holds box_id (box tabs only).
_STATE = {"tabs": {}, "active_tab": None, "window_tag": None}

# Inline containers are the next step; tabs keep open boxes as single nodes for now.
INLINE_CONTAINERS = False

# The right-click menus live at fixed tags, so the click handler can find them.
CANVAS_MENU = "canvas-menu"
ELEMENT_MENU = "element_menu"
ELEMENT_MENU_BAR = "element_menu_bar"
MENU_ELEMENT_KEY = "menu_element_id"

# Shared DPG items: repeated redraws reuse these instead of leaking new ones.
THEME_OPEN_BOX_WINDOW = "theme-open-box-window"
RESIZE_REGISTRY = "node-resize-registry"
# The registry that holds the canvas scroll handler; the host window binds to it.
SCROLL_REGISTRY = "canvas-scroll-registry"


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
    # Remember where to go if the active tab was one of the closed ones.
    fallback = None
    # Anything we still track but the tab bar no longer shows was closed.
    for tab_tag in list(_STATE["tabs"]):
        if tab_tag in existing:
            continue
        stale = _STATE["tabs"].pop(tab_tag)
        if _STATE["active_tab"] == tab_tag:
            fallback = stale.get("parent_tab") or "root"
        # A box tab stands for an open box on the canvas that owns the box.
        # The tab's own canvas is the box's child, not the box's owner.
        box_id = stale.get("box_id")
        owner_canvas = stale.get("owner_canvas")
        if box_id is not None and owner_canvas is not None:
            owner = owner_canvas.owner_of(box_id)
            if owner is not None and box_id in owner.elements:
                element = owner.elements[box_id]
                if element.kind == "box" and element.box:
                    actions.close_box(owner_canvas, box_id)
                    actions.save_canvas(owner_canvas)
    # The active tab may have been one of the removed ones.
    if _STATE["active_tab"] not in _STATE["tabs"]:
        if fallback in _STATE["tabs"]:
            _STATE["active_tab"] = fallback
        elif "root" in _STATE["tabs"]:
            _STATE["active_tab"] = "root"
        else:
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


# Close one box tab the way the tab bar does, then let reconcile close its box.
def _close_tab(tab_tag: str) -> None:
    # The root tab always stays open.
    if tab_tag == "root" or tab_tag not in _STATE["tabs"]:
        return
    stale = _STATE["tabs"][tab_tag]
    was_active = _STATE["active_tab"] == tab_tag
    target = None
    # If this was the visible tab, move to its parent before deleting it.
    if was_active:
        target = stale.get("parent_tab") or "root"
        if target not in _STATE["tabs"]:
            target = "root" if "root" in _STATE["tabs"] else next(iter(_STATE["tabs"]), None)
        if target is not None and dpg.does_item_exist("tab_bar"):
            dpg.set_value("tab_bar", target)
            _STATE["active_tab"] = target
    # Delete the tab; reconcile sees it gone, closes the box, and saves its owner.
    if dpg.does_item_exist(tab_tag):
        dpg.delete_item(tab_tag)
    _reconcile_tabs()
    # Redraw whichever tab is active now, so a closed box stops showing as open.
    if _STATE["active_tab"] is not None:
        _redraw()

# Build a short label for a box, using its name when it has one.
def _box_text(box) -> str:
    return box.data.get("name") or box.uri


# Container views: box_id -> {window_tag, editor, canvas}.
# A container view floats next to the main window hosting a box's child canvas;
# it is not a tab.
_CONTAINER_VIEWS: dict[str, dict] = {}


# The label a box shows when drawn open: groups count members, folder boxes
# show their path, hand-made boxes show their name. Shared by node and window.
def _open_box_label(element, canvas=None) -> str:
    if element.box and element.box.get("group_mode") == "group" and canvas is not None:
        text = f"{_box_text(element)} ({len(canvas.group_members(element.id))} members)"
    elif element.uri.startswith("free:"):
        text = _box_text(element)
    else:
        text = element.uri
    w = element.presentation.w
    h = element.presentation.h
    return f"▼ {element.kind}: {text} ({int(w)}×{int(h)})"


# Open a container view: a child window + node editor hosting the box's child canvas.
def _open_container(canvas: Canvas, box_id: str) -> str | None:
    # A container is a real folder box; groups and unknown ids have no child canvas.
    child_canvas = canvas.container_canvas(box_id)
    if child_canvas is None:
        # Not a container: there is nothing to host a view for.
        return None
    tab_state = _get_active_tab_state()
    if tab_state is None:
        return None
    window_tag = f"container-{box_id}"
    box = canvas.elements[box_id]
    if dpg.does_item_exist(window_tag):
        # The view already exists; refresh it through the stored state and follow the box.
        view = _CONTAINER_VIEWS.get(box_id)
        if view is not None:
            _render_container(view)
            scroll_x, scroll_y = _get_canvas_scroll()
            dpg.set_item_pos(window_tag, [box.presentation.x + scroll_x, box.presentation.y + scroll_y])
            return window_tag
    parent_tag = _STATE.get("window_tag")
    # The container window IS the box's open representation: it starts at the
    # box's stored position plus the canvas scroll, and shows the open-box label.
    scroll_x, scroll_y = _get_canvas_scroll()
    with dpg.window(
        label=_open_box_label(box, canvas),
        tag=window_tag,
        pos=[box.presentation.x + scroll_x, box.presentation.y + scroll_y],
    ) as container_parent:
        with dpg.node_editor(tag=f"editor-container-{box_id}") as container_editor:
            container_state = {
                "canvas": child_canvas,
                "editor": container_editor,
                "nodes": {},
                "drawn": {},
                "sizes": {},
            }
            _render_container(container_state)
    # The window carries the box's open-box look: a green title and border.
    _apply_open_box_window_theme(window_tag)
    _CONTAINER_VIEWS[box_id] = {
        "window_tag": window_tag,
        "editor": container_editor,
        "canvas": child_canvas,
        "owner": canvas,
        "nodes": container_state["nodes"],
        "drawn": container_state["drawn"],
        "sizes": container_state["sizes"],
    }
    # Mark the box open on the canvas that owns it, then persist the change.
    actions.open_container(canvas, box_id)
    actions.save_canvas(canvas)
    # The container window replaces the box on the canvas, so redraw to drop it.
    _redraw()
    return window_tag


# Render one container's child canvas into the container's node editor.
def _render_container(container_state: dict) -> None:
    # Redraw the hosted child canvas into the container editor.
    editor = container_state["editor"]
    canvas = container_state["canvas"]
    # A refreshed editor must be cleared first, or re-adding the same node tags fails.
    dpg.delete_item(editor, children_only=True)
    container_state["nodes"].clear()
    container_state["drawn"].clear()
    container_state["sizes"].clear()
    _render_canvas(canvas, editor, container_state)


# The container window carries the box's open-box green on title and border.
def _apply_open_box_window_theme(tag: str) -> None:
    # Build the open-window theme once, then reuse it for every container window.
    if not dpg.does_item_exist(THEME_OPEN_BOX_WINDOW):
        with dpg.theme(tag=THEME_OPEN_BOX_WINDOW):
            with dpg.theme_component(dpg.mvWindowAppItem):
                dpg.add_theme_color(dpg.mvThemeCol_TitleBg, [50, 65, 50, 255])
                dpg.add_theme_color(dpg.mvThemeCol_TitleBgActive, [60, 80, 60, 255])
                dpg.add_theme_color(dpg.mvThemeCol_TitleBgCollapsed, [40, 50, 40, 255])
                dpg.add_theme_color(dpg.mvThemeCol_Border, [100, 150, 100, 255])
    dpg.bind_item_theme(tag, THEME_OPEN_BOX_WINDOW)


# Write the container window's current position back into its box and persist.
# Only open views are synced; an unchanged position skips the save round-trip.
def _sync_container_position(box_id: str) -> None:
    view = _CONTAINER_VIEWS.get(box_id)
    if view is None:
        return
    # A view can outlive its window (it was closed between frames); skip it.
    if not dpg.does_item_exist(view["window_tag"]):
        return
    box = view["owner"].elements.get(box_id)
    if box is None:
        return
    x, y = dpg.get_item_pos(view["window_tag"])
    scroll_x, scroll_y = _get_canvas_scroll()
    # The window sits at screen coords; the model keeps canvas coords.
    canvas_x, canvas_y = x - scroll_x, y - scroll_y
    # An unchanged position is not a move; skip the save round-trip.
    if (canvas_x, canvas_y) == (box.presentation.x, box.presentation.y):
        return
    box.presentation.x, box.presentation.y = canvas_x, canvas_y
    actions.save_canvas(view["owner"])


# A canvas pan driven by the mouse wheel re-anchors the open container windows.
def _on_mouse_wheel(sender, app_data) -> None:
    # The wheel is a canvas scroll, so it follows the same code as any other pan.
    _on_canvas_scroll(sender, app_data)


# Re-anchor every open container window after the canvas scrolled.
def _on_canvas_scroll(sender, app_data) -> None:
    # Each open container window follows its box along with the scroll.
    for box_id, view in _CONTAINER_VIEWS.items():
        # A view whose window is gone was closed; it must not be moved.
        if not dpg.does_item_exist(view["window_tag"]):
            continue
        box = view["owner"].elements.get(box_id)
        if box is None:
            continue
        scroll_x, scroll_y = _get_canvas_scroll()
        dpg.set_item_pos(view["window_tag"], [box.presentation.x + scroll_x, box.presentation.y + scroll_y])


# A window closed with the X leaves us no callback: the reconcile finds every
# tracked view whose window is gone and returns the box to its canvas closed.
def _reconcile_container_views() -> None:
    if not _CONTAINER_VIEWS:
        return
    for box_id, view in list(_CONTAINER_VIEWS.items()):
        if dpg.does_item_exist(view["window_tag"]):
            continue
        _CONTAINER_VIEWS.pop(box_id)
        owner = view.get("owner")
        if owner is not None and box_id in owner.elements:
            actions.close_container(owner, box_id)
            actions.save_canvas(owner)
        # The container window is gone, so the box must come back onto the canvas.
        _redraw()
def _close_container(canvas: Canvas, box_id: str) -> None:
    # Destroy the hosted view when one is open, then mark the box closed.
    view = _CONTAINER_VIEWS.pop(box_id, None)
    if view is not None and dpg.does_item_exist(view["window_tag"]):
        dpg.delete_item(view["window_tag"])
    actions.close_container(canvas, box_id)
    actions.save_canvas(canvas)
    # The container window is gone, so the box must come back onto the canvas.
    _redraw()


# Create a virtual node: a DPG node whose user_data points at a real element.
def _create_virtual_node(editor_tag: str, element_id: str, label: str | None = None) -> str:
    # Build the DPG node that visually bridges to the real element.
    tag = f"virtual-{element_id}"
    with dpg.node(parent=editor_tag, tag=tag, user_data=element_id, label=label or f"virtual: {element_id}") as node:
        pass
    return tag


# Destroy a virtual node: remove the DPG node that bridged a real element.
def _destroy_virtual_node(tag: str) -> None:
    # Remove the virtual node and forget its visual.
    dpg.delete_item(tag)


# Take out: create the virtual node that shows a real element outside its container.
def _take_out(canvas: Canvas, element_id: str, container_box_id: str) -> str | None:
    # Create the bridge's virtual node on the main canvas, then record the bridge.
    tab_state = _get_active_tab_state()
    virtual_tag = None
    if tab_state is not None:
        virtual_tag = _create_virtual_node(tab_state["editor"], element_id)
    actions.take_out(canvas, element_id, container_box_id)
    return virtual_tag


# Put: create the virtual node inside a container view for a real element.
def _put(canvas: Canvas, element_id: str, container_box_id: str) -> str | None:
    # Create the bridge's virtual node inside the container view, then record it.
    view = _CONTAINER_VIEWS.get(container_box_id)
    virtual_tag = None
    if view is not None:
        virtual_tag = _create_virtual_node(view["editor"], element_id, label=f"virtual: {element_id}")
    actions.put(canvas, element_id, container_box_id)
    return virtual_tag


# Open a box in a tab that shows the box's own child canvas.
# Reopening an existing tab switches to it instead of creating a duplicate.
def _open_box_tab(box_id: str) -> str | None:
    tab_tag = f"tab-{box_id}"
    # An existing tab wins; switch to it and never build a second alias.
    if dpg.does_item_exist(tab_tag):
        if tab_tag in _STATE["tabs"]:
            stale = _STATE["tabs"][tab_tag]
            owner_canvas = stale.get("owner_canvas")
            if owner_canvas is not None:
                actions.open_box(owner_canvas, box_id)
                actions.save_canvas(owner_canvas)
            if dpg.does_item_exist("tab_bar"):
                dpg.set_value("tab_bar", tab_tag)
            _STATE["active_tab"] = tab_tag
            _redraw()
            return tab_tag
        # A stray tab without state is useless; remove it and rebuild.
        dpg.delete_item(tab_tag)
    # Find the box on the canvas the active tab is showing.
    tab_state = _get_active_tab_state()
    if tab_state is None:
        return None
    owner_canvas = tab_state["canvas"]
    owner = owner_canvas.owner_of(box_id)
    if owner is None or box_id not in owner.elements:
        return None
    box = owner.elements[box_id]
    # Only a folder box has a child canvas to show in a tab.
    child_canvas = owner_canvas.child_canvas(box_id)
    if child_canvas is None:
        return None
    # Mark the box open on the canvas that holds it.
    actions.open_box(owner_canvas, box_id)
    parent_tab = _STATE["active_tab"]
    # Attach the new tab to the existing tab bar; parent= is required because
    # this runs from a callback, outside the tab bar's build-time context.
    with dpg.tab(parent="tab_bar", tag=tab_tag, user_data=tab_tag, label=f"▼ box: {_box_text(box)}", closable=True):
        # The tab shows the box's child canvas, not the parent canvas.
        with dpg.node_editor(tag=f"editor-{tab_tag}") as editor_tag:
            _STATE["tabs"][tab_tag] = {
                "canvas": child_canvas,
                "editor": editor_tag,
                "nodes": {},
                "drawn": {},
                "sizes": {},
                "box_id": box_id,
                "owner_canvas": owner_canvas,
                "parent_tab": parent_tab,
            }
            _STATE["active_tab"] = tab_tag
    # Select the new tab so the user sees it immediately.
    if dpg.does_item_exist("tab_bar"):
        dpg.set_value("tab_bar", tab_tag)
    _redraw()
    actions.save_canvas(owner_canvas)
    return tab_tag


# Draw one element as a node at its own place, and remember what we drew.
# tab_state: {canvas, editor, nodes, drawn, sizes} for the tab this node lives in.
# offset: extra draw offset for an inline container; tabs use (0, 0).
def _draw_node(element, parent, tab_state: dict, offset: tuple[float, float] = (0.0, 0.0)) -> None:
    # A note shows its own text; a hand-made box shows its name; others show their path.
    if element.kind == "note":
        text = element.data.get("text", "")
    elif element.kind == "box" and element.box and element.box.get("group_mode") == "group":
        # Group-boxes must match before the plain `free:` check: their uri also
        # starts with `free:`, and their label names the member count instead.
        members = tab_state["canvas"].group_members(element.id)
        text = f"{_box_text(element)} ({len(members)} members)"
    elif element.kind == "box" and element.uri.startswith("free:"):
        text = _box_text(element)
    else:
        text = element.uri
    tag = _node_tag(tab_state, element.id)
    is_open_box = element.kind == "box" and element.box and element.box.get("representation") == "open"
    # Open boxes show as containers with a "▼" indicator and size hint.
    if is_open_box:
        label = _open_box_label(element, tab_state["canvas"])
    elif element.kind == "box" and element.box and element.box.get("group_mode") == "group":
        label = f"group: {text}"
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
    # Add any extra offset passed by an inline container.
    x += offset[0]
    y += offset[1]
    # Put the node where the canvas says it sits.
    dpg.set_item_pos(tag, [x, y])
    # Record initial size from presentation (or default after layout).
    tab_state["sizes"][tag] = (element.presentation.w, element.presentation.h)
    tab_state["nodes"][tag] = element.id
    tab_state["drawn"][tag] = (x, y)
    # Theme the node from its kind: open boxes get the open-box look, group-boxes
    # get the group colour, and every other element wears its own kind's colour.
    if is_open_box:
        # Open boxes get the container green theme.
        _apply_open_box_theme(tag)
    elif element.kind == "box" and element.box and element.box.get("group_mode") == "group":
        # Group-boxes are one coloured frame for their members.
        _apply_default_node_theme(tag, "group")
    else:
        _apply_default_node_theme(tag, element.kind)
    # Bind resize handler to save size changes back to the model.
    _bind_resize_handler(tag, element.id)
    # No per-node double-click handler; use a global one.
    # _bind_double_click(tag, element.id)  # removed


# Read the scroll offset of the canvas the active tab draws into.
def _get_canvas_scroll() -> tuple[float, float]:
    # No active tab means no canvas, so there is nothing to scroll.
    tab_state = _get_active_tab_state()
    if tab_state is None:
        return (0.0, 0.0)
    host = _host_window(tab_state["editor"])
    if host is None:
        return (0.0, 0.0)
    # The hosting window owns the scroll for the canvas it draws.
    return (dpg.get_x_scroll(host), dpg.get_y_scroll(host))


# Climb from a canvas item up to the window that hosts it.
def _host_window(item):
    # Windows own the scroll; an item without a parent hosts itself.
    current = item
    while True:
        parent = dpg.get_item_parent(current)
        if not parent:
            return current
        current = parent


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
    # Open boxes get their container look from the kind theme builder.
    themes.apply_node_theme("open-box", tag)


def _apply_default_node_theme(tag: str, kind: str) -> None:
    """Apply the kind-specific theme to a regular node, from the kind."""
    # Regular nodes wear their own kind's colour theme.
    themes.apply_node_theme(kind, tag)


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
        text = _box_text(element) if element.uri.startswith("free:") else element.uri
        dpg.set_item_label(sender, f"▼ {element.kind}: {text} ({int(rw)}×{int(rh)})")
        # Clamp children only when they are drawn inside the box (inline mode).
        if INLINE_CONTAINERS:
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


# Draw one canvas into a DPG parent.
# Tabs pass offset (0, 0); the inline container version can pass the box position.
# Open boxes stay single nodes here, so each tab shows exactly one canvas level.
def _render_canvas(canvas: Canvas, parent, tab_state: dict, offset: tuple[float, float] = (0.0, 0.0)) -> None:
    for element in canvas.visible(include_children=False).values():
        # A box with an open container window IS the window right now, so the
        # canvas shows nothing where the box was.
        if element.kind == "box" and element.id in _CONTAINER_VIEWS:
            continue
        _draw_node(element, parent, tab_state, offset)


# Clear the editor and draw the active tab's canvas again.
def _redraw() -> None:
    tab_state = _get_active_tab_state()
    if tab_state is None:
        return
    dpg.delete_item(tab_state["editor"], children_only=True)
    tab_state["nodes"].clear()
    tab_state["drawn"].clear()
    tab_state["sizes"].clear()
    # A tab shows one canvas; nested boxes open in their own tabs.
    _render_canvas(tab_state["canvas"], tab_state["editor"], tab_state)


# Turn a node that moved on screen into a drag on its element.
# Uses active tab's canvas and node state.
def _on_mouse_release() -> None:
    # A release ends any drag: container windows write their position back.
    for box_id in list(_CONTAINER_VIEWS):
        _sync_container_position(box_id)
    # A window the user killed with the X needs the same close our code does.
    _reconcile_container_views()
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
        # In tab mode its children live in another canvas; the inline mode will
        # add the box offset at draw time instead of moving stored coords.
        owner = canvas.owner_of(element_id)
        if owner is not None:
            element = owner.elements[element_id]
            if element.kind == "box" and element.box and element.box.get("group_mode") == "group":
                # A group-box is one unit: the frame carries its members.
                actions.drag_group(canvas, element_id, dx, dy)
                _redraw()
                actions.save_canvas(canvas)
                continue
            # Membership beats box-ness: any member of a group-box — folder,
            # hand-made box or note — stays inside the group rect on release.
            group_id = element.data.get("group_id") if element.data else None
            group = owner.elements.get(group_id) if group_id else None
            if group is not None and canvas.is_group_box(group.id):
                # A snapped-back release must repaint the node inside the rect.
                escaped = _drag_group_member_with_clamp(canvas, element, group, dx, dy)
                tab_state["drawn"][tag] = (
                    element.presentation.x,
                    element.presentation.y,
                )
                if escaped:
                    _redraw()
                actions.save_canvas(canvas)
                continue
            if element.kind == "box" and element.box and element.box.get("representation") == "open":
                # Drag the open box itself.
                actions.drag(canvas, element_id, dx, dy)
                _redraw()
                actions.save_canvas(canvas)
                continue
            # In inline mode, keep a child inside the box that draws it.
            if INLINE_CONTAINERS:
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


# Drag a member of a group-box, clamping its final position to the group's
# rect. Group members keep absolute canvas coordinates, so the clamp works
# in the same coordinate space. Returns True when the clamp changed the
# dragged position (a snapped-back release needs a redraw).
def _drag_group_member_with_clamp(canvas, element, group, dx, dy) -> bool:
    # Proposed new position from the raw drag delta.
    new_x = element.presentation.x + dx
    new_y = element.presentation.y + dy
    # Group interior, leaving room for the member's own size.
    gw, gh = group.presentation.w, group.presentation.h
    ew, eh = element.presentation.w, element.presentation.h
    min_x, max_x = group.presentation.x, group.presentation.x + gw - ew
    min_y, max_y = group.presentation.y, group.presentation.y + gh - eh
    # A member bigger than the group centers itself on the group.
    if max_x < min_x:
        max_x = min_x = group.presentation.x + (gw - ew) / 2
    if max_y < min_y:
        max_y = min_y = group.presentation.y + (gh - eh) / 2
    # Clamp the proposal into the interior and apply the clamped delta.
    clamped_x = max(min_x, min(new_x, max_x))
    clamped_y = max(min_y, min(new_y, max_y))
    actions.drag(canvas, element.id, clamped_x - element.presentation.x, clamped_y - element.presentation.y)
    # Only a release the clamp snapped back needs the view redrawn.
    return (clamped_x, clamped_y) != (new_x, new_y)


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
# Folder boxes open in their own tab; hand-made boxes toggle inline state.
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
        # A double-click on an empty container frame closes it: the window
        # folds back into its box. Hosted nodes keep answering themselves.
        inside = _container_hit(mx, my)
        if inside is not None and not inside[2]:
            owner_canvas = inside[1]["owner"]
            _close_container(owner_canvas, inside[0])
        return
    # Only boxes react to a double-click.
    owner = canvas.owner_of(hit_id)
    if owner is None:
        return
    element = owner.elements[hit_id]
    if not (element.kind == "box" and element.box):
        return
    # A folder box has its own canvas, so it opens as a tab.
    if owner.child_canvas(hit_id) is not None:
        tab_tag = f"tab-{hit_id}"
        if tab_tag in _STATE["tabs"]:
            # Double-clicking an already-open box closes its tab (and the box).
            _close_tab(tab_tag)
        else:
            _open_box_tab(hit_id)
        return
    # Hand-made boxes have no child canvas yet; toggle their inline state.
    if element.box.get("representation") == "open":
        actions.close_box(canvas, hit_id)
    else:
        actions.open_box(canvas, hit_id)
    _redraw()
    actions.save_canvas(canvas)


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


# Resolve the selected drawn node tags into the element ids they stand for.
def _selected_member_ids(tab_state: dict) -> list[str]:
    # Translate DearPyGUI's selected internal ids into element ids we drew.
    editor = tab_state["editor"]
    node_to_element = tab_state["nodes"]
    selected_items = dpg.get_selected_nodes(editor)
    ids = []
    for item_id in selected_items:
        tag = dpg.get_item_alias(item_id) if hasattr(dpg, "get_item_alias") else str(item_id)
        if tag in node_to_element:
            ids.append(node_to_element[tag])
    return ids


# Group the selected nodes into one box at their centre.
def _on_add_box() -> None:
    # The active tab shows exactly one canvas, so every selected node lives there.
    tab_state = _get_active_tab_state()
    if tab_state is None:
        return
    canvas = tab_state["canvas"]
    ids = _selected_member_ids(tab_state)
    # A box around nothing or one node is not a group.
    if len(ids) < 2:
        return
    # Compute the centre in the active canvas's own coordinates.
    places = [tab_state["drawn"][_node_tag(tab_state, element_id)] for element_id in ids]
    x = sum(place[0] for place in places) / len(places)
    y = sum(place[1] for place in places) / len(places)
    # A toolbar box is a group-box: it names the members and stamps them.
    actions.make_group_box(canvas, ids, "group", x, y)
    _redraw()
    actions.save_canvas(canvas)


# Add a hand-made box that names the selected members, without group behaviour.
def _on_add_box_members() -> None:
    # A hand-made box only names its members; it does not group or hide them.
    tab_state = _get_active_tab_state()
    if tab_state is None:
        return
    canvas = tab_state["canvas"]
    ids = _selected_member_ids(tab_state)
    # A box around nothing or one node is not a box.
    if len(ids) < 2:
        return
    # Compute the centre in the active canvas's own coordinates.
    places = [tab_state["drawn"][_node_tag(tab_state, element_id)] for element_id in ids]
    x = sum(place[0] for place in places) / len(places)
    y = sum(place[1] for place in places) / len(places)
    actions.make_box(canvas, ids, "box", x, y)
    _redraw()
    actions.save_canvas(canvas)


# Build the context menu popups if they are not on the canvas yet.
def _build_context_menus() -> None:
    # A popup cannot bind its click handler to a container, so we open it ourselves.
    if not dpg.does_item_exist(CANVAS_MENU):
        with dpg.window(popup=True, show=False, tag=CANVAS_MENU):
            dpg.add_menu_item(label="Add Note", callback=_on_add_note)


# Close a group-box through the context menu: closing hides its members.
def _close_group(canvas: Canvas, group_box_id: str) -> None:
    # Close the group-box; its members step out of the view until it reopens.
    actions.close_box(canvas, group_box_id)
    _redraw()
    actions.save_canvas(canvas)


# Open a closed group-box through the context menu: members come back.
def _open_group(canvas: Canvas, group_box_id: str) -> None:
    # Open the group-box; its members return to the view.
    actions.open_box(canvas, group_box_id)
    _redraw()
    actions.save_canvas(canvas)


# Leave a group through the context menu: one member exits, the group survives.
def _leave_group(canvas: Canvas, element_id: str) -> None:
    # Leaving is an explicit action; drag-out stays clamped-only.
    actions.leave_group(canvas, element_id)
    actions.save_canvas(canvas)


# Dissolve a group-box through the context menu: the group and its members go.
def _ungroup_group(canvas: Canvas, group_box_id: str) -> None:
    # Dissolve the group-box; every member leaves the group.
    actions.ungroup_group(canvas, group_box_id)
    _redraw()
    actions.save_canvas(canvas)


# Context menu entries for one element, in display order, as (label, callback).
def _element_menu_items(state, element) -> list[tuple[str, object]]:
    # Build the right-click menu for one element from its current shape.
    menu_items = []
    canvas = state["canvas"]
    # A box currently standing as its container window answers Close Container.
    if element.kind == "box" and element.id in _CONTAINER_VIEWS:
        owner = _CONTAINER_VIEWS[element.id]["owner"]
        menu_items.append(("Close Container", lambda: _close_container(owner, element.id)))
        return menu_items
    if element.kind == "box" and element.box and element.box.get("group_mode") == "group":
        # A group-box owns its members; the menu opens or closes the group.
        if element.box.get("representation") == "open":
            menu_items.append(("Close Group", lambda: _close_group(canvas, element.id)))
            menu_items.append(("Ungroup", lambda: _ungroup_group(canvas, element.id)))
        else:
            menu_items.append(("Open Group", lambda: _open_group(canvas, element.id)))
            menu_items.append(("Ungroup", lambda: _ungroup_group(canvas, element.id)))
        return menu_items
    # A member of a group-box leaves only through the explicit leave action.
    if element.data and element.data.get("group_id") is not None:
        menu_items.append(("Leave Group", lambda: _leave_group(canvas, element.id)))
        return menu_items
    # A folder box opens its child canvas as a container view, or in a tab.
    if element.kind == "box" and element.box and canvas.child_canvas(element.id) is not None:
        menu_items.append(("Open in Tab", lambda: _open_box_tab(element.id)))
        menu_items.append(("Open Container", lambda: _open_container(canvas, element.id)))
        return menu_items
    # Elements without group or container behaviour have no element menu.
    return menu_items


# Find the container window under the mouse: (box_id, view, over_hosted_node)
# or None. The window's own rect is hit first, then its hosted nodes.
def _container_hit(mx, my):
    for box_id, view in _CONTAINER_VIEWS.items():
        window_tag = view["window_tag"]
        if not dpg.does_item_exist(window_tag):
            continue
        try:
            wx, wy = dpg.get_item_rect_min(window_tag)
            ww, wh = dpg.get_item_rect_size(window_tag)
        except Exception:
            continue  # skip windows not yet laid out
        if not (wx <= mx < wx + ww and wy <= my < wy + wh):
            continue
        # Over one of the window's hosted nodes, the node is the answer.
        over_node = False
        for node_tag in view["nodes"]:
            try:
                nx, ny = dpg.get_item_rect_min(node_tag)
                nw, nh = dpg.get_item_rect_size(node_tag)
            except Exception:
                continue  # skip nodes not yet laid out
            if nx <= mx < nx + nw and ny <= my < ny + nh:
                over_node = True
                break
        return box_id, view, over_node
    return None


# Collect the context menu entries for one element id on the active canvas.
def _element_menu_entries(element_id: str) -> list[tuple[str, object]]:
    # Resolve the element and hand its shape to the menu builder.
    tab_state = _get_active_tab_state()
    canvas = tab_state["canvas"] if tab_state is not None else None
    element = None
    if canvas is not None and element_id in canvas.elements:
        element = canvas.elements[element_id]
    if element is None:
        # An unknown element has no menu of its own.
        return []
    return _element_menu_items({"canvas": canvas}, element)


# Show the element context menu at the cursor for the element just hit.
def _show_element_menu(element_id: str, mouse_pos: tuple[float, float]) -> None:
    # Remember the hit element so the menu and its callbacks stay in step.
    _STATE[MENU_ELEMENT_KEY] = element_id
    entries = _element_menu_entries(element_id)
    # The menu popup cannot bind its click handler to a container, so we open it ourselves.
    if dpg.does_item_exist(ELEMENT_MENU):
        # Drop the previous entries before adding the hit element's fresh ones.
        dpg.delete_item(ELEMENT_MENU)
    with dpg.window(popup=True, show=False, tag=ELEMENT_MENU):
        with dpg.menu(tag=ELEMENT_MENU_BAR):
            for label, callback in entries:
                dpg.add_menu_item(label=label, callback=callback)
    dpg.set_item_pos(ELEMENT_MENU, mouse_pos)
    dpg.configure_item(ELEMENT_MENU, show=True)


# Show the context menu for the element under the cursor, or the canvas menu.
def _on_right_click(sender, app_data) -> None:
    # Hit-test all drawn nodes against the current mouse position.
    mx, my = dpg.get_mouse_pos(local=False)
    tab_state = _get_active_tab_state()
    # A container window floats over the canvas, so it is hit-tested first:
    # its frame answers with the box's element menu.
    inside = _container_hit(mx, my)
    if inside is not None and not inside[2]:
        _show_element_menu(inside[0], (mx, my))
        return
    hit_element_id = None
    if tab_state is not None:
        canvas = tab_state["canvas"]
        for tag, element_id in tab_state["nodes"].items():
            try:
                rx, ry = dpg.get_item_rect_min(tag)
                rw, rh = dpg.get_item_rect_size(tag)
            except Exception:
                continue  # skip nodes not yet laid out
            if rx <= mx < rx + rw and ry <= my < ry + rh:
                hit_element_id = element_id
                break
    if hit_element_id is not None:
        _show_element_menu(hit_element_id, (mx, my))
        return
    # No element was hit: the canvas menu answers the right-click.
    dpg.set_item_pos(CANVAS_MENU, (mx, my))
    dpg.configure_item(CANVAS_MENU, show=True)


# Open a folder as the one canvas this window shows.
# Creates tab bar with Root tab (non-closable), initializes tab state.
def open_canvas(folder: Path) -> str:
    canvas = load(folder)
    # A fresh window starts with no tabs; root is created below.
    _STATE["tabs"].clear()
    _STATE["active_tab"] = None
    window_tag = None
    # Create Root tab: always present, non-closable, contains the initial canvas.
    with dpg.window(label=str(folder.name or folder)) as window_tag:
        # Toolbar row — a horizontal group of action buttons.
        with dpg.group(horizontal=True, tag="toolbar_group"):
            dpg.add_button(label="Add Note", callback=_on_add_note)
            dpg.add_button(label="Add Box", callback=_on_add_box)
            dpg.add_button(label="Add Box (named)", callback=_on_add_box_members)
        # Tab bar below toolbar — single row of tabs.
        # Root tab is non-closable; other tabs can be closed via "X".
        with dpg.child_window(tag="editor_child", autosize_x=True, autosize_y=True):
            # The tab bar reports every selection, so _switch_to_tab can track it.
            with dpg.tab_bar(tag="tab_bar", callback=_switch_to_tab):
                # Root tab: always present, can't be closed, contains main canvas.
                with dpg.tab(label="Root", tag="root", user_data="root", closable=False):
                    with dpg.node_editor(tag="editor_root") as editor_tag:
                        # Initialize Root tab state with canvas data.
                        _STATE["tabs"]["root"] = {
                            "canvas": canvas,
                            "editor": editor_tag,
                            "nodes": {},
                            "drawn": {},
                            "sizes": {},
                            "box_id": None,
                            "owner_canvas": None,
                            "parent_tab": None,
                        }
                        _STATE["active_tab"] = "root"
                        # Draw initial nodes.
                        _redraw()
                # Tabs close natively; _reconcile_tabs() cleans state on the
                # next interaction (DearPyGUI 2.x has no close callback).
    dpg.set_primary_window(window_tag, True)
    # Remember the primary window tag so container views can host inside it.
    _STATE["window_tag"] = window_tag
    # Right-clicking the canvas offers the same action as the toolbar button.
    _build_context_menus()
    # Global handlers live in one registry: right-click opens the menu, a release ends a drag,
    # and a wheel pan scrolls the canvas (open container windows follow it).
    with dpg.handler_registry():
        dpg.add_mouse_click_handler(button=dpg.mvMouseButton_Right, callback=_on_right_click)
        dpg.add_mouse_release_handler(callback=_on_mouse_release)
        dpg.add_mouse_double_click_handler(callback=_handle_global_double_click)
        dpg.add_mouse_wheel_handler(callback=_on_mouse_wheel)
    # The main canvas scrolls; open container windows follow the pan.
    with dpg.item_handler_registry(tag=SCROLL_REGISTRY) as scroll_registry:
        dpg.add_item_scroll_handler(parent=scroll_registry, callback=_on_canvas_scroll)
    # A handler only fires for items bound to its registry, so bind the host window.
    dpg.bind_item_handler_registry(window_tag, SCROLL_REGISTRY)
    # Tab bar is already drawn above; no extra redraw needed.
    return window_tag


# Create the DearPyGUI context and viewport; kept for callers that build their own window.
def _build_viewport(title: str = "Hypergraph Editor"):
    dpg.create_context()
    return dpg.create_viewport(title=title)
