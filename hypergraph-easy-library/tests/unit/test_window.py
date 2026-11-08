"""Unit: real window behaviours — container windows, tabs and the drag seams."""

import pytest

from editor import window

# Every test starts with no container views: module state around a test is
# restored so one test cannot leak an open view into the next.
@pytest.fixture(autouse=True)
def _restore_container_views():
    saved = dict(window._CONTAINER_VIEWS)
    yield
    window._CONTAINER_VIEWS.clear()
    window._CONTAINER_VIEWS.update(saved)

# The global double-click handler must hit-test the drawn node rects: only a
# double-click inside a node reacts, and only boxes answer it.
# Without a render pass DearPyGUI reports zero-sized node rects (and actually
# rendering segfaults headless — see tests/smoke), so the layout output is
# faked here while the handler's own hit-test logic runs for real.


def test_double_click_on_a_closed_folder_box_opens_its_tab(tmp_path, monkeypatch):
    """A double-click inside the box node's rect opens the box tab."""
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    root = tmp_path / "root"
    root.mkdir()
    (root / "sub").mkdir()
    (root / "sub" / "inner.txt").write_text("y")
    canvas = Canvas.build(root, canvas_id=str(uuid.uuid4()))
    box = canvas.element("sub")

    # Fake the render layout: every drawn node got a real rect at (0,0).
    monkeypatch.setattr(window.dpg, "get_mouse_pos", lambda local=False: (50.0, 30.0))
    monkeypatch.setattr(window.dpg, "get_item_rect_min", lambda item: (0, 0))
    monkeypatch.setattr(window.dpg, "get_item_rect_size", lambda item: (100, 50))

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        tab_tag = f"tab-{box.id}"

        window._handle_global_double_click(None, None)

        assert tab_tag in window._STATE["tabs"], (
            "the hit-tested double-click must open the folder box's tab"
        )
        assert window._STATE["active_tab"] == tab_tag
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


def test_double_click_toggles_a_hand_made_box_open_and_closed(tmp_path, monkeypatch):
    """A double-click on a hand-made box opens it, and again closes it."""
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import actions, window

    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    note_a = canvas.add_note("a", 10.0, 20.0)
    note_b = canvas.add_note("b", 60.0, 80.0)
    box_id = actions.make_box(canvas, [note_a.id, note_b.id], "hand", 200.0, 200.0)
    box = canvas.elements[box_id]

    # Fake the render layout: nodes sit at their real set positions with a
    # fixed size, so the mouse must land on the box, not on the notes.
    monkeypatch.setattr(window.dpg, "get_mouse_pos", lambda local=False: (250.0, 220.0))
    monkeypatch.setattr(window.dpg, "get_item_rect_min", lambda item: dpg.get_item_pos(item))
    monkeypatch.setattr(window.dpg, "get_item_rect_size", lambda item: (100, 50))

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)

        window._handle_global_double_click(None, None)
        assert box.box["representation"] == "open", (
            "a double-click must open the hand-made box"
        )

        window._handle_global_double_click(None, None)
        assert box.box["representation"] == "closed", (
            "a second double-click must close the hand-made box"
        )
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# The real open_canvas must place the toolbar above the editor area: the
# toolbar group exists with its three buttons, and the tab bar lives inside
# the child window that sits below the toolbar row.


def test_open_canvas_builds_toolbar_above_the_editor_area(tmp_path):
    """open_canvas creates the toolbar group and hosts the tab bar in the child window."""
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    root = tmp_path / "root"
    root.mkdir()
    (root / "a.txt").write_text("x")
    Canvas.build(root, canvas_id=str(uuid.uuid4()))

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        window.open_canvas(root)

        # The toolbar group is a real item with the three action buttons.
        assert dpg.does_item_exist("toolbar_group"), "open_canvas must create the toolbar group"
        labels = [
            dpg.get_item_label(item)
            for item in dpg.get_item_children("toolbar_group", 1)
        ]
        assert labels == ["Add Note", "Add Box", "Add Box (named)"], labels

        # The tab bar lives inside the editor child window (below the toolbar).
        assert dpg.get_item_parent("tab_bar") == "editor_child", (
            "the tab bar must be hosted by the child window under the toolbar"
        )
        # The node editor lives inside the Root tab it belongs to.
        assert dpg.get_item_parent("editor_root") == "root"
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# Sub-plan B follow-up: the canvas scroll handler must actually be wired into the
# host window, or DPG never dispatches a pan to the follow handler.


def test_open_canvas_binds_the_host_window_to_the_scroll_handler_registry(tmp_path):
    """open_canvas must bind the primary window to a registry holding the scroll handler.

    DearPyGUI only dispatches a scroll event to a callback when the item is bound
    to a handler registry that has a scroll handler. Without the binding the handler
    can be registered and still never fire.
    """
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    root = tmp_path / "root"
    root.mkdir()
    (root / "a.txt").write_text("x")
    Canvas.build(root, canvas_id=str(uuid.uuid4()))

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        window_tag = window.open_canvas(root)
        handlers = dpg.get_item_info(window_tag).get("handlers")
        assert handlers, (
            "the host window must be bound to a handler registry that holds the scroll handler"
        )
        registry_children = dpg.get_item_children(handlers, 1)
        assert registry_children, "the bound handler registry must contain the scroll handler"
        child_info = dpg.get_item_info(registry_children[0])
        assert "mvAppItemType::mvScrollHandler" in str(child_info.get("type")), (
            "the bound handler registry must hold a scroll handler"
        )
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# The rendered note input must have a bounded width so a note cannot span
# the whole canvas.


def test_rendered_note_input_has_a_bounded_width(tmp_path):
    """The drawn note's input field is created with width=180, not unbounded."""
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    note = canvas.add_note("hello", 0.0, 0.0)

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        state = window._STATE["tabs"]["root"]
        input_tag = window._note_input_tag(state, note.id)

        assert dpg.does_item_exist(input_tag), "the note's input field must be drawn"
        assert dpg.get_item_configuration(input_tag)["width"] == 180, (
            "the note input must be bounded so notes don't span the canvas"
        )
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# I8: opening a box creates a tab inside the existing tab bar and switching works.
# Before fix: _open_box_tab read _STATE["canvas"] (never set) -> KeyError,
# used a non-existent dpg.add_item_to, drew nodes under global tags that
# collided with the root tab, and tab selection was bound to drop_callback.
# After fix: the tab is attached with parent="tab_bar", node tags are namespaced
# per tab, and the tab bar's selection callback updates the active tab.


def test_open_box_tab_attaches_tab_and_switches(tmp_path):
    """Opening a box adds a tab, draws it, and tab switching updates active state."""
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    # A tiny folder with one subfolder (a box) and one file inside it.
    root = tmp_path / "root"
    root.mkdir()
    (root / "sub").mkdir()
    (root / "sub" / "inner.txt").write_text("y")
    (root / "a.txt").write_text("x")
    canvas = Canvas.build(root, canvas_id=str(uuid.uuid4()))
    box = canvas.element("sub")

    # Save module state so this test leaves no residue for the next one.
    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        # Build the same window/tab/editor shape open_canvas builds.
        with dpg.window(tag="w"):
            with dpg.tab_bar(tag="tab_bar", callback=window._switch_to_tab):
                with dpg.tab(label="Root", tag="root", user_data="root"):
                    with dpg.node_editor(tag="editor_root") as editor:
                        pass
        window._STATE["tabs"] = {
            "root": {
                "canvas": canvas,
                "editor": editor,
                "nodes": {},
                "drawn": {},
                "sizes": {},
            }
        }
        window._STATE["active_tab"] = "root"

        # Root is drawn at startup; drawing the box tab must not collide with it.
        window._redraw()
        assert window._STATE["tabs"]["root"]["nodes"]

        # Open the box tab (opening the box happens inside _open_box_tab).
        window._open_box_tab(box.id)
        tab_tag = f"tab-{box.id}"

        # The tab must be attached to the tab bar under its stable alias.
        aliases = [
            dpg.get_item_alias(item)
            for item in dpg.get_item_children("tab_bar", 1)
        ]
        assert tab_tag in aliases, aliases

        # The tab must show the box's own child canvas, not the root canvas.
        tab_state = window._STATE["tabs"][tab_tag]
        assert tab_state["canvas"].folder.resolve() == (root / "sub").resolve()
        assert tab_state["owner_canvas"].folder.resolve() == root.resolve()
        assert tab_state["box_id"] == box.id
        assert tab_state["parent_tab"] == "root"
        assert tab_state["nodes"], "the tab should draw the child canvas"
        inner_id = tab_state["canvas"].element("inner.txt").id
        assert inner_id in set(tab_state["nodes"].values())

        # Switching by alias updates the active tab.
        window._switch_to_tab(None, "root")
        assert window._STATE["active_tab"] == "root"
        # Root keeps the open box as a single node; it does not inline its child.
        root_nodes = set(window._STATE["tabs"]["root"]["nodes"].values())
        assert box.id in root_nodes
        assert inner_id not in root_nodes
        # Switching by internal id resolves through the item alias.
        new_id = next(
            item
            for item in dpg.get_item_children("tab_bar", 1)
            if dpg.get_item_alias(item) == tab_tag
        )
        window._switch_to_tab(None, new_id)
        assert window._STATE["active_tab"] == tab_tag
        # An unknown selection is ignored, not an error.
        window._switch_to_tab(None, None)
        assert window._STATE["active_tab"] == tab_tag
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# I9: repeated redraws must not leak DearPyGUI items.
# Before fix: _draw_node created a new theme and a new item handler registry on
# every draw and never deleted them, so each redraw leaked ~10 items per node.
# After fix: one tagged theme per node kind and one shared resize registry are
# reused, so the item count stays flat.


def test_redraw_does_not_leak_items(tmp_path):
    """Redrawing the same canvas repeatedly must keep the DPG item count flat."""
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    # Two files, so a redraw draws two nodes (and their themes/registries).
    root = tmp_path / "root"
    root.mkdir()
    (root / "a.txt").write_text("x")
    (root / "b.txt").write_text("y")
    canvas = Canvas.build(root, canvas_id=str(uuid.uuid4()))

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        with dpg.window(tag="w"):
            with dpg.tab_bar(tag="tab_bar"):
                with dpg.tab(label="Root", tag="root"):
                    with dpg.node_editor(tag="editor_root") as editor:
                        pass
        window._STATE["tabs"] = {
            "root": {
                "canvas": canvas,
                "editor": editor,
                "nodes": {},
                "drawn": {},
                "sizes": {},
            }
        }
        window._STATE["active_tab"] = "root"

        # The first draw creates the shared themes and registry.
        window._redraw()
        baseline = len(dpg.get_all_items())
        # Further draws must reuse them, not add new ones.
        for _ in range(4):
            window._redraw()
        assert len(dpg.get_all_items()) == baseline
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# I10: nested open boxes must accumulate every container offset.
# Before fix: _absolute_draw_pos added only the immediate box position, so an
# element inside an open box inside another open box was drawn too close to the
# origin (missing the outer box's offset).
# After fix: it walks the whole open-container chain and adds each position.


def test_absolute_draw_pos_nested_boxes(tmp_path):
    """An element nested in two open boxes is offset by both boxes."""
    import uuid

    from hypergraph_easy.canvas import Canvas
    from editor import actions, window

    # root/A/B/c.txt: open A, then open B, then position c inside B.
    root = tmp_path / "root"
    (root / "A" / "B").mkdir(parents=True)
    (root / "A" / "B" / "c.txt").write_text("x")

    canvas = Canvas.build(root, canvas_id=str(uuid.uuid4()))
    a = canvas.element("A")
    a.presentation.x, a.presentation.y = 100.0, 100.0
    actions.open_box(canvas, a.id)

    b = next(
        element
        for child in canvas.loaded.values()
        for element in child.elements.values()
        if element.uri == "B"
    )
    b.presentation.x, b.presentation.y = 10.0, 10.0
    actions.open_box(canvas, b.id)

    c = next(
        element for element in canvas.visible().values() if element.uri == "c.txt"
    )
    expected = (
        a.presentation.x + b.presentation.x + c.presentation.x,
        a.presentation.y + b.presentation.y + c.presentation.y,
    )
    assert window._absolute_draw_pos(c, canvas) == expected


# I11: closing a tab natively must clean up our state and close the box again.
# Before fix: DearPyGUI 2.x has no tab-close callback, so closing a box tab left
# a stale _STATE["tabs"] entry and the box stayed "open", so a double-click
# could not reopen the tab.
# After fix: _reconcile_tabs() drops state for tabs missing from the tab bar,
# closes their boxes, and falls back to a remaining tab.


def test_closing_tab_cleans_state_and_closes_box(tmp_path):
    """Deleting a tab makes the next reconcile drop state and close the box."""
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    root = tmp_path / "root"
    root.mkdir()
    (root / "sub").mkdir()
    (root / "a.txt").write_text("x")
    canvas = Canvas.build(root, canvas_id=str(uuid.uuid4()))
    box = canvas.element("sub")

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        with dpg.window(tag="w"):
            with dpg.tab_bar(tag="tab_bar"):
                with dpg.tab(label="Root", tag="root"):
                    with dpg.node_editor(tag="editor_root") as editor:
                        pass
        window._STATE["tabs"] = {
            "root": {
                "canvas": canvas,
                "editor": editor,
                "nodes": {},
                "drawn": {},
                "sizes": {},
            }
        }
        window._STATE["active_tab"] = "root"
        window._redraw()

        # Create the box tab (this also opens the box).
        window._open_box_tab(box.id)
        tab_tag = f"tab-{box.id}"
        assert tab_tag in window._STATE["tabs"]
        assert box.box["representation"] == "open"
        assert window._STATE["tabs"][tab_tag]["canvas"].folder.resolve() == (root / "sub").resolve()

        # Close the tab the way DearPyGUI does, then let our state reconcile.
        dpg.delete_item(tab_tag)
        window._reconcile_tabs()

        assert tab_tag not in window._STATE["tabs"]
        assert box.box["representation"] == "closed"
        assert window._STATE["active_tab"] == "root"
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# Build the window/tab/editor shape open_canvas builds for tab lifecycle tests.
def _build_root_tab_window(canvas):
    import dearpygui.dearpygui as dpg

    from editor import window

    with dpg.window(tag="w"):
        with dpg.tab_bar(tag="tab_bar", callback=window._switch_to_tab):
            with dpg.tab(label="Root", tag="root", user_data="root"):
                with dpg.node_editor(tag="editor_root") as editor:
                    pass
    window._STATE["tabs"] = {
        "root": {
            "canvas": canvas,
            "editor": editor,
            "nodes": {},
            "drawn": {},
            "sizes": {},
            "box_id": None,
            "owner_canvas": None,
            "parent_tab": None,
        }
    }
    window._STATE["active_tab"] = "root"
    window._STATE["window_tag"] = "w"
    window._redraw()
    return editor


# Reopening a box whose tab exists must switch to it, never create a duplicate.
# Before fix: the second _open_box_tab appended a second "tab-<id>" alias and
# DearPyGUI raised "[1009] No container to pop".
def test_reopening_existing_box_tab_switches_without_duplicate(tmp_path):
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    root = tmp_path / "root"
    root.mkdir()
    (root / "sub").mkdir()
    canvas = Canvas.build(root, canvas_id=str(uuid.uuid4()))
    box = canvas.element("sub")
    tab_tag = f"tab-{box.id}"

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        window._open_box_tab(box.id)
        before = [
            dpg.get_item_alias(item)
            for item in dpg.get_item_children("tab_bar", 1)
        ]

        # Go back to root, then double-click the open box again.
        window._switch_to_tab(None, "root")
        window._open_box_tab(box.id)
        after = [
            dpg.get_item_alias(item)
            for item in dpg.get_item_children("tab_bar", 1)
        ]

        assert before == after
        assert after.count(tab_tag) == 1
        assert window._STATE["active_tab"] == tab_tag
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# Closing a box tab explicitly must delete it, close the box, and return to root.
def test_close_tab_helper_returns_to_root_and_closes_box(tmp_path):
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    root = tmp_path / "root"
    root.mkdir()
    (root / "sub").mkdir()
    canvas = Canvas.build(root, canvas_id=str(uuid.uuid4()))
    box = canvas.element("sub")
    tab_tag = f"tab-{box.id}"

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        window._open_box_tab(box.id)
        assert window._STATE["active_tab"] == tab_tag

        window._close_tab(tab_tag)

        assert tab_tag not in window._STATE["tabs"]
        assert box.box["representation"] == "closed"
        assert window._STATE["active_tab"] == "root"
        assert not dpg.does_item_exist(tab_tag)
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# The reusable renderer must place a canvas at an extra inline offset.
# This is the building block the inline container version will call.
def test_render_canvas_applies_inline_offset(tmp_path):
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    root = tmp_path / "root"
    root.mkdir()
    (root / "a.txt").write_text("x")
    canvas = Canvas.build(root, canvas_id=str(uuid.uuid4()))
    element = canvas.element("a.txt")
    element.presentation.x, element.presentation.y = 10.0, 20.0

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        with dpg.window(tag="w"):
            with dpg.node_editor(tag="editor_inline") as editor:
                pass
        state = {
            "canvas": canvas,
            "editor": editor,
            "nodes": {},
            "drawn": {},
            "sizes": {},
        }

        window._render_canvas(canvas, editor, state, offset=(100.0, 200.0))

        tag = window._node_tag(state, element.id)
        assert tuple(dpg.get_item_pos(tag)) == (110.0, 220.0)
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# Group-box: a box that groups members on the same canvas must render its members.
# Before fix: _draw_node did not know about group_mode, so group-boxes drew as plain
# boxes and their members were drawn at their own coordinates without grouping context.
# After fix: _draw_node detects group_mode="group" and renders the members as children.

def test_group_box_renders_members(tmp_path):
    """A group-box node renders along with its members as child nodes."""
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import actions, window

    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    note_a = canvas.add_note("a", 10.0, 20.0)
    note_b = canvas.add_note("b", 60.0, 80.0)
    group_id = actions.make_group_box(canvas, [note_a.id, note_b.id], "team", 0.0, 0.0)
    group = canvas.elements[group_id]

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        with dpg.window(tag="w"):
            with dpg.node_editor(tag="editor_root") as editor:
                pass
        state = {
            "canvas": canvas,
            "editor": editor,
            "nodes": {},
            "drawn": {},
            "sizes": {},
        }
        window._render_canvas(canvas, editor, state)

        group_tag = window._node_tag(state, group_id)
        assert dpg.does_item_exist(group_tag), "group-box node should be drawn"
        label = dpg.get_item_label(group_tag)
        # The group-box label should name the group and its membership in plain
        # words, not raw uuids. A new group starts open, so its label is the
        # container-style one with the member count.
        assert "(2 members)" in label
        assert "team" in label
        assert group_id not in label
        assert note_a.id not in label
        assert note_b.id not in label
        # Members must also be drawn as child nodes.
        for member_id in (note_a.id, note_b.id):
            member_tag = window._node_tag(state, member_id)
            assert dpg.does_item_exist(member_tag), f"member {member_id} should be drawn"
        # A closed group keeps the plain "group:" prefix in its label.
        group.box["representation"] = "closed"
        dpg.delete_item(editor, children_only=True)
        window._render_canvas(canvas, editor, state)
        closed_label = dpg.get_item_label(window._node_tag(state, group_id))
        assert closed_label == f"group: team (2 members)"
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# A member that is itself an open box still belongs to the group and must
# be clamped — membership beats the open-box drag behaviour.
def test_drag_inside_group_box_clamps_an_open_box_member(tmp_path):
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import actions, window

    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "c.txt").write_text("x")
    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    folder_box = canvas.element("sub")
    actions.open_box(canvas, folder_box.id)
    note_a = canvas.add_note("a", 10.0, 20.0)
    group_id = actions.make_group_box(canvas, [folder_box.id, note_a.id], "team", 0.0, 0.0)
    group = canvas.elements[group_id]
    folder_box.presentation.w, folder_box.presentation.h = 60.0, 40.0

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        tab_state = window._STATE["tabs"]["root"]
        box_tag = window._node_tag(tab_state, folder_box.id)
        assert tab_state["nodes"][box_tag] == folder_box.id

        # Simulate a drag far beyond the group's borders.
        dpg.set_item_pos(box_tag, [500.0, 200.0])

        window._on_mouse_release()

        # The open box member is clamped inside the group's rect.
        assert 0.0 <= folder_box.presentation.x <= group.presentation.w - folder_box.presentation.w
        assert 0.0 <= folder_box.presentation.y <= group.presentation.h - folder_box.presentation.h
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# A stale cross-canvas group_id must not clamp: the member's own canvas has
# no group with that id, so it drags freely.
def test_member_with_cross_canvas_group_id_is_not_clamped(tmp_path):
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import actions, window

    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "c.txt").write_text("x")
    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    # A well-formed group on the first canvas, then a fake stamp on the child.
    fake_group_id = str(uuid.uuid4())
    note_a = canvas.add_note("a", 0, 0)
    note_b = canvas.add_note("b", 0, 0)
    actions.make_group_box(canvas, [note_a.id, note_b.id], "team", 0.0, 0.0)
    child_box = canvas.element("sub")
    actions.open_box(canvas, child_box.id)
    child = canvas.container_canvas(child_box.id)
    child_note = child.element("c.txt")
    child_note.presentation.w, child_note.presentation.h = 60.0, 40.0
    child_note.data["group_id"] = fake_group_id

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        window._open_box_tab(child_box.id)
        tab_state = window._STATE["tabs"][f"tab-{child_box.id}"]
        note_tag = window._node_tag(tab_state, child_note.id)
        assert tab_state["nodes"][note_tag] == child_note.id

        # Drag the child note far beyond any plausible rect.
        dpg.set_item_pos(note_tag, [800.0, 600.0])

        window._on_mouse_release()

        # No group with that id on the child canvas: free drag, no clamp.
        assert child_note.presentation.x == 800.0
        assert child_note.presentation.y == 600.0
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)

# Dragging a group frame on the root tab must carry its members with it.
def test_dragging_the_group_frame_carries_its_members(tmp_path):
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import actions, window

    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    note_a = canvas.add_note("a", 10.0, 20.0)
    note_b = canvas.add_note("b", 60.0, 80.0)
    group_id = actions.make_group_box(canvas, [note_a.id, note_b.id], "team", 0.0, 0.0)

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        tab_state = window._STATE["tabs"]["root"]
        group_tag = window._node_tag(tab_state, group_id)
        assert dpg.does_item_exist(group_tag)

        # Simulate the drag: the node editor moved the frame 30 right, 40 down.
        dpg.set_item_pos(group_tag, [30.0, 40.0])

        window._on_mouse_release()

        assert canvas.elements[group_id].presentation.x == 30.0
        assert canvas.elements[group_id].presentation.y == 40.0
        assert canvas.elements[note_a.id].presentation.x == 40.0
        assert canvas.elements[note_a.id].presentation.y == 60.0
        assert canvas.elements[note_b.id].presentation.x == 90.0
        assert canvas.elements[note_b.id].presentation.y == 120.0
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# A member dragged past the group rect must stay inside the group rect.
def test_drag_inside_group_box_clamps(tmp_path):
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import actions, window
    from hypergraph_easy.model import Presentation

    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    note_a = canvas.add_note("a", 10.0, 20.0)
    note_b = canvas.add_note("b", 60.0, 80.0)
    group_id = actions.make_group_box(canvas, [note_a.id, note_b.id], "team", 0.0, 0.0)
    group = canvas.elements[group_id]
    note_a.presentation = Presentation(x=10.0, y=20.0, w=60.0, h=40.0)

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        tab_state = window._STATE["tabs"]["root"]
        note_tag = window._node_tag(tab_state, note_a.id)
        assert tab_state["nodes"][note_tag] == note_a.id

        # Simulate a drag far beyond the group's right border.
        dpg.set_item_pos(note_tag, [500.0, 200.0])

        window._on_mouse_release()

        # The member is clamped inside the group's rect.
        assert 0.0 <= note_a.presentation.x <= group.presentation.w - note_a.presentation.w
        assert 0.0 <= note_a.presentation.y <= group.presentation.h - note_a.presentation.h
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# The element context menu maps actions by element type: groups get open/close
# and ungroup, members get leave, folder boxes get open-in-tab, plain boxes
# offer nothing (the canvas menu takes over).
def test_element_menu_items_map_by_element_type(tmp_path):
    import uuid

    from hypergraph_easy.canvas import Canvas
    from editor import actions, window

    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "c.txt").write_text("x")
    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    folder_box = canvas.element("sub")
    note_a = canvas.add_note("a", 0, 0)
    note_b = canvas.add_note("b", 0, 0)
    hand_box = actions.make_box(canvas, [note_a.id, note_b.id], "hand", 0.0, 0.0)
    group_id = actions.make_group_box(canvas, [note_a.id, note_b.id], "team", 5.0, 5.0)

    state = {
        "canvas": canvas,
        "editor": None,
        "nodes": {},
        "drawn": {},
        "sizes": {},
    }

    # A new group starts open, so its menu offers Close Group (and ungroup).
    group = canvas.elements[group_id]
    labels = [label for label, _ in window._element_menu_items(state, group)]
    assert labels == ["Close Group", "Ungroup"]

    member = canvas.elements[note_a.id]
    labels = [label for label, _ in window._element_menu_items(state, member)]
    assert labels == ["Leave Group"]

    labels = [label for label, _ in window._element_menu_items(state, folder_box)]
    assert labels == ["Open in Tab", "Open Container"]

    # A plain hand-made box has no menu: the canvas menu answers instead.
    plain = canvas.elements[hand_box]
    assert window._element_menu_items(state, plain) == []


# Invoking the menu's Open in Tab callback opens the box's tab.
def test_element_context_menu_opens_in_tab(tmp_path):
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "c.txt").write_text("x")
    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    folder_box = canvas.element("sub")
    tab_tag = f"tab-{folder_box.id}"

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)

        window._show_element_menu(folder_box.id, (10.0, 10.0))
        assert window._STATE.get("menu_element_id") == folder_box.id
        for label, callback in window._element_menu_items(
            window._STATE["tabs"]["root"], folder_box
        ):
            if label == "Open in Tab":
                callback()

        assert tab_tag in window._STATE["tabs"]
        assert window._STATE["active_tab"] == tab_tag
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# The menu's Open Container callback opens the folder as a container view
# (child window + node editor), not a tab.
def test_element_context_menu_opens_container_view(tmp_path):
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "c.txt").write_text("x")
    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    folder_box = canvas.element("sub")

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)

        window._show_element_menu(folder_box.id, (10.0, 10.0))
        assert window._STATE.get("menu_element_id") == folder_box.id
        for label, callback in window._element_menu_items(
            window._STATE["tabs"]["root"], folder_box
        ):
            if label == "Open Container":
                callback()

        container_window_tag = f"container-{folder_box.id}"
        assert dpg.does_item_exist(container_window_tag), "Open Container must create the child window"
        assert dpg.does_item_exist(f"editor-container-{folder_box.id}"), "Open Container must host a node editor"
        assert f"tab-{folder_box.id}" not in window._STATE["tabs"], "Open Container must not create a tab"
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# An open container is a real floating window: it carries the box's open-box
# label and look, and it is not nested inside the main window. The box changes
# into the window; they never exist side by side as two copies.
def test_open_container_window_takes_the_boxs_label_and_floats(tmp_path):
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "c.txt").write_text("x")
    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    folder_box = canvas.element("sub")

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)

        window_tag = window._open_container(canvas, folder_box.id)

        assert window_tag == f"container-{folder_box.id}"
        box = canvas.elements[folder_box.id]
        expected = f"▼ box: sub ({int(box.presentation.w)}×{int(box.presentation.h)})"
        assert dpg.get_item_configuration(window_tag)["label"] == expected, (
            "the container window must carry the box's open-box label"
        )
        # The window floats next to the main window; it is not nested in it.
        assert window_tag not in dpg.get_item_children(window._STATE["window_tag"], 1), (
            "the container window must be a floating window, not a child panel"
        )
        # The open-box look applies to the window itself.
        assert dpg.get_item_alias(dpg.get_item_theme(window_tag)) == "theme-open-box-window", (
            "the container window must carry the open-box window theme"
        )
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# While a container window is open the box IS the window: the owning canvas
# shows nothing where the box was, and the node comes back on close.
def test_open_container_hides_the_box_node_until_closed(tmp_path):
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "c.txt").write_text("x")
    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    folder_box = canvas.element("sub")

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        node_tag = window._node_tag(window._STATE["tabs"]["root"], folder_box.id)
        assert dpg.does_item_exist(node_tag), "the box starts as a node on its canvas"

        window._open_container(canvas, folder_box.id)
        window._redraw()
        assert not dpg.does_item_exist(node_tag), (
            "while the container window is open the box must leave the canvas"
        )

        window._close_container(canvas, folder_box.id)
        window._redraw()
        assert dpg.does_item_exist(node_tag), (
            "closing the container window returns the box to the canvas"
        )
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# Moving the container window is moving the box: the drag's end position is
# written back into the box's presentation and persisted to the sidecar.
def test_moving_the_container_window_moves_the_box_and_persists(tmp_path):
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from hypergraph_easy.store import load
    from editor import window

    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "c.txt").write_text("x")
    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    folder_box = canvas.element("sub")

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        window_tag = window._open_container(canvas, folder_box.id)

        # The drag ended here: the window now sits elsewhere, and the release
        # moves the real mouse end event through the one global handler.
        dpg.set_item_pos(window_tag, [120.0, 80.0])
        window._on_mouse_release()

        box = canvas.elements[folder_box.id]
        assert box.presentation.x == 120.0 and box.presentation.y == 80.0, (
            "the window's position must be written back into the box"
        )
        # The write-back must survive a reload from the saved sidecar.
        reloaded = load(tmp_path)
        reopened = next(
            e for e in reloaded.elements.values() if e.id == folder_box.id
        )
        assert reopened.presentation.x == 120.0 and reopened.presentation.y == 80.0, (
            "the box's moved position must persist across a save/load"
        )
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# The X button closes the window without our code; a reconcile notices the
# window is gone and returns the box to its canvas as a closed node.
def test_closing_the_container_window_returns_the_box_to_the_canvas(tmp_path):
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from hypergraph_easy.store import load
    from editor import window

    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "c.txt").write_text("x")
    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    folder_box = canvas.element("sub")

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        window_tag = window._open_container(canvas, folder_box.id)

        # The user pressed the X: the window is destroyed for good.
        dpg.delete_item(window_tag)
        window._reconcile_container_views()

        assert folder_box.id not in window._CONTAINER_VIEWS, (
            "the reconcile must drop a view whose window is gone"
        )
        assert canvas.elements[folder_box.id].box["representation"] == "closed", (
            "the reconcile must close the box the window stood for"
        )
        # The close must persist across a reload.
        reloaded = load(tmp_path)
        reopened = next(e for e in reloaded.elements.values() if e.id == folder_box.id)
        assert reopened.box["representation"] == "closed", (
            "the reconcile's close must survive a save/load"
        )
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# A box whose container window is open answers its own menu with
# Close Container: the window IS the box now.
def test_element_menu_of_an_open_container_offers_close_container(tmp_path):
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "c.txt").write_text("x")
    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    folder_box = canvas.element("sub")

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        window._open_container(canvas, folder_box.id)

        state = window._STATE["tabs"]["root"]
        items = window._element_menu_items(state, canvas.elements[folder_box.id])
        labels = [label for label, _ in items]
        assert labels == ["Close Container"], (
            f"an open container's menu must offer Close Container, got {labels}"
        )

        # Invoking the menu item returns the box to the canvas.
        items[0][1]()
        assert folder_box.id not in window._CONTAINER_VIEWS
        assert canvas.elements[folder_box.id].box["representation"] == "closed"
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# Right-clicking the window frame (not over a hosted node) opens the element
# menu of the box the window stands for.
def test_right_click_on_the_container_window_frame_gets_the_element_menu(
    tmp_path, monkeypatch
):
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "c.txt").write_text("x")
    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    folder_box = canvas.element("sub")

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        window._open_container(canvas, folder_box.id)
        window._redraw()
        node_tags = list(window._CONTAINER_VIEWS[folder_box.id]["nodes"])

        # The mouse right-clicks the frame: inside the window, off any node.
        monkeypatch.setattr(window.dpg, "get_mouse_pos", lambda local=False: (20.0, 20.0))
        monkeypatch.setattr(
            window.dpg,
            "get_item_rect_min",
            lambda item: (100, 100) if item in node_tags else (0, 0),
        )
        monkeypatch.setattr(
            window.dpg,
            "get_item_rect_size",
            lambda item: (50, 50) if item in node_tags else (400, 400),
        )
        window._on_right_click(None, None)

        assert window._STATE.get("menu_element_id") == folder_box.id, (
            "the frame's right-click must open the box's element menu"
        )
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# Double-clicking the window frame (not over a hosted node) closes it back
# into the box on the canvas.
def test_double_click_on_the_container_window_frame_closes_it(
    tmp_path, monkeypatch
):
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "c.txt").write_text("x")
    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    folder_box = canvas.element("sub")

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        window._open_container(canvas, folder_box.id)
        window._redraw()
        node_tag = window._node_tag(window._STATE["tabs"]["root"], folder_box.id)
        node_tags = list(window._CONTAINER_VIEWS[folder_box.id]["nodes"])

        # The mouse double-clicks the frame: inside the window, off any node.
        monkeypatch.setattr(window.dpg, "get_mouse_pos", lambda local=False: (20.0, 20.0))
        monkeypatch.setattr(
            window.dpg,
            "get_item_rect_min",
            lambda item: (100, 100) if item in node_tags else (0, 0),
        )
        monkeypatch.setattr(
            window.dpg,
            "get_item_rect_size",
            lambda item: (50, 50) if item in node_tags else (400, 400),
        )
        window._handle_global_double_click(None, None)

        assert folder_box.id not in window._CONTAINER_VIEWS, (
            "the frame's double-click must close the container view"
        )
        assert canvas.elements[folder_box.id].box["representation"] == "closed", (
            "the double-click must close the box as well"
        )
        window._redraw()
        assert dpg.does_item_exist(node_tag), (
            "after the close the box is a node on the canvas again"
        )
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# The Leave Group callback unstamps exactly one member.
def test_element_context_menu_leaves_group(tmp_path):
    import uuid

    from hypergraph_easy.canvas import Canvas
    from editor import actions, window

    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    note_a = canvas.add_note("a", 0, 0)
    note_b = canvas.add_note("b", 0, 0)
    group_id = actions.make_group_box(canvas, [note_a.id, note_b.id], "team", 0.0, 0.0)
    state = {
        "canvas": canvas,
        "editor": None,
        "nodes": {},
        "drawn": {},
        "sizes": {},
    }

    member = canvas.elements[note_a.id]
    (label, callback) = next(
        (l, cb) for l, cb in window._element_menu_items(state, member) if l == "Leave Group"
    )
    callback()

    assert "group_id" not in note_a.data
    assert note_b.data["group_id"] == group_id
    assert group_id in canvas.elements


# Opening a container creates a child window + node editor hosting the child canvas.
def test_open_container_creates_child_window_with_node_editor(tmp_path):
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "c.txt").write_text("x")
    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    folder_box = canvas.element("sub")

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        result = window._open_container(canvas, folder_box.id)
        assert result is not None, "opening a container must create a view"
        container_window_tag = f"container-{folder_box.id}"
        assert dpg.does_item_exist(container_window_tag), "the container view must be a child window"
        container_editor_tag = f"editor-container-{folder_box.id}"
        assert dpg.does_item_exist(container_editor_tag), "the container view must host a node editor"
        assert dpg.get_item_pos(container_window_tag) == [folder_box.presentation.x, folder_box.presentation.y], (
            "the container child window must be positioned at the box"
        )
        # Moving the hosting box while its view is open must move the child window too.
        folder_box.presentation.x += 40.0
        folder_box.presentation.y += 25.0
        assert window._open_container(canvas, folder_box.id) is not None, "re-opening must refresh the view"
        assert dpg.get_item_pos(container_window_tag) == [folder_box.presentation.x, folder_box.presentation.y], (
            "the container child window must follow its box when the view refreshes"
        )
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# Closing the container destroys the child window + node editor view.
def test_close_container_removes_container_view(tmp_path):
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "c.txt").write_text("x")
    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    folder_box = canvas.element("sub")

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        assert window._open_container(canvas, folder_box.id) is not None
        container_window_tag = f"container-{folder_box.id}"
        assert dpg.does_item_exist(container_window_tag)
        window._close_container(canvas, folder_box.id)
        assert not dpg.does_item_exist(container_window_tag), "closing must destroy the view"
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# Taking an element out creates a virtual node that bridges back to the real one.
def test_take_out_creates_a_virtual_node(tmp_path):
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import actions, window

    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "c.txt").write_text("x")
    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    folder_box = canvas.element("sub")
    actions.open_container(canvas, folder_box.id)
    child_canvas = canvas.container_canvas(folder_box.id)
    element = child_canvas.element("c.txt")

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        virtual_tag = window._take_out(canvas, element.id, folder_box.id)
        assert virtual_tag is not None, "taking out must create a virtual node"
        assert dpg.does_item_exist(virtual_tag)
        # The bridge records the container and the direction.
        assert element.data["bridges"] == [{"container": folder_box.id, "direction": "out"}]
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# Putting an element into a container creates the virtual node inside its view.
def test_put_creates_a_virtual_node_in_the_container_view(tmp_path):
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import actions, window

    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "c.txt").write_text("x")
    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    note = canvas.add_note("a", 0, 0)
    folder_box = canvas.element("sub")
    actions.open_container(canvas, folder_box.id)

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        window._open_container(canvas, folder_box.id)
        virtual_tag = window._put(canvas, note.id, folder_box.id)
        assert virtual_tag is not None, "putting must create a virtual node in the view"
        assert dpg.does_item_exist(virtual_tag)
        # The virtual node points at the real element it bridges to.
        assert virtual_tag == f"virtual-{note.id}"
        assert note.data["bridges"] == [{"container": folder_box.id, "direction": "in"}]
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# Destroying a virtual node removes it from the canvas.
def test_destroy_virtual_node_removes_it(tmp_path):
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        virtual_tag = window._create_virtual_node("editor_root", "elem-1")
        assert dpg.does_item_exist(virtual_tag)
        window._destroy_virtual_node(virtual_tag)
        assert not dpg.does_item_exist(virtual_tag)
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# Selecting two notes and running the toolbar Add Box must create a real
# group-box (group_mode + group_id stamps), not a plain hand-made box.
def test_add_box_creates_a_group_box_for_two_selected_notes(tmp_path, monkeypatch):
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import actions, window

    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    note_a = canvas.add_note("a", 10.0, 20.0)
    note_b = canvas.add_note("b", 60.0, 80.0)

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        tab_state = window._STATE["tabs"]["root"]
        note_tags = sorted(t for t in tab_state["nodes"] if t.startswith("node-"))
        assert len(note_tags) == 2, "the two notes should be drawn"
        real_get_alias = dpg.get_item_alias
        monkeypatch.setattr(dpg, "get_selected_nodes", lambda editor: list(note_tags))
        monkeypatch.setattr(dpg, "get_item_alias", lambda item: item if isinstance(item, str) else real_get_alias(item))
        window._on_add_box()
        group_id = note_a.data["group_id"]
        assert group_id is not None, "Add Box must create a group-box for two notes"
        group = canvas.elements[group_id]
        assert group.box["group_mode"] == "group"
        assert sorted(group.members) == sorted([note_a.id, note_b.id])
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# The named Add Box action creates a hand-made box that names the selected
# members without group behaviour (no group stamp, no hide/show).
def test_add_box_members_creates_a_hand_made_box(tmp_path, monkeypatch):
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    note_a = canvas.add_note("a", 10.0, 20.0)
    note_b = canvas.add_note("b", 60.0, 80.0)

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        tab_state = window._STATE["tabs"]["root"]
        note_tags = sorted(t for t in tab_state["nodes"] if t.startswith("node-"))
        assert len(note_tags) == 2, "the two notes should be drawn"
        real_get_alias = dpg.get_item_alias
        monkeypatch.setattr(dpg, "get_selected_nodes", lambda editor: list(note_tags))
        monkeypatch.setattr(dpg, "get_item_alias", lambda item: item if isinstance(item, str) else real_get_alias(item))
        window._on_add_box_members()
        new_boxes = [e for e in canvas.elements.values() if e.kind == "box"]
        assert len(new_boxes) == 1, "the named add-box should create exactly one box"
        box = new_boxes[0]
        assert sorted(box.members) == sorted([note_a.id, note_b.id])
        assert box.data["name"] == "box"
        assert box.box["representation"] == "closed"
        assert box.box.get("group_mode") is None
        assert note_a.data.get("group_id") is None, "a hand-made box must not group its members"
        assert note_b.data.get("group_id") is None, "a hand-made box must not group its members"
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# Sub-plan B: the container window is positioned by canvas-relative coordinates,
# so the renderer must know the scroll of the canvas it draws into.


def test_canvas_scroll_defaults_to_zero_without_a_tab():
    """Without an active tab there is no canvas scroll, so the offset is zero."""
    import dearpygui.dearpygui as dpg

    from editor import window

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        window._STATE["tabs"] = {}
        window._STATE["active_tab"] = None
        assert window._get_canvas_scroll() == (0.0, 0.0)
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


def test_open_container_window_lands_on_canvas_relative_pos_plus_scroll(tmp_path, monkeypatch):
    """The container window opens at the box's canvas-relative pos plus the scroll."""
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    sub = tmp_path / "sub"
    sub.mkdir(parents=True)
    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    box = canvas.element("sub")
    box.presentation.x, box.presentation.y = 100.0, 200.0

    monkeypatch.setattr(dpg, "get_x_scroll", lambda item: 30.0)
    monkeypatch.setattr(dpg, "get_y_scroll", lambda item: 50.0)

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        window_tag = window._open_container(canvas, box.id)
        assert window_tag is not None, "opening a container must create a window"
        assert dpg.get_item_pos(window_tag) == [130.0, 250.0], (
            "the window must open at canvas-relative pos + scroll, not raw canvas pos"
        )
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


def test_canvas_scroll_reads_the_active_tab_editor_scroll(tmp_path, monkeypatch):
    """The canvas scroll is read from the active tab's node editor."""
    import dearpygui.dearpygui as dpg

    from editor import window

    monkeypatch.setattr(dpg, "get_x_scroll", lambda item: 12.0)
    monkeypatch.setattr(dpg, "get_y_scroll", lambda item: 34.0)

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        with dpg.window(tag="w"):
            with dpg.tab_bar(tag="tab_bar"):
                with dpg.tab(label="Root", tag="root"):
                    with dpg.node_editor(tag="editor_root") as editor:
                        pass
        window._STATE["tabs"] = {
            "root": {
                "canvas": None,
                "editor": editor,
                "nodes": {},
                "drawn": {},
                "sizes": {},
                "box_id": None,
                "owner_canvas": None,
                "parent_tab": None,
            }
        }
        window._STATE["active_tab"] = "root"
        assert window._get_canvas_scroll() == (12.0, 34.0)
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


def test_moving_container_window_writes_canvas_relative_back(tmp_path, monkeypatch):
    """A container window drag end writes canvas-relative coords back to the box."""
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    sub = tmp_path / "sub"
    sub.mkdir(parents=True)
    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    folder_box = canvas.element("sub")

    monkeypatch.setattr(dpg, "get_x_scroll", lambda item: 30.0)
    monkeypatch.setattr(dpg, "get_y_scroll", lambda item: 50.0)

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        window_tag = window._open_container(canvas, folder_box.id)
        dpg.set_item_pos(window_tag, [150.0, 260.0])
        window._on_mouse_release()
        assert folder_box.presentation.x == 120.0, (
            "the drag end must write screen-minus-scroll back as canvas coords"
        )
        assert folder_box.presentation.y == 210.0
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# Sub-plan A: a drawn node must carry its kind's colour theme, so the colours
# in editor/colors.py actually reach the rendered object.
# Before fix: _draw_node sent every regular node to the shared default theme,
# which paints no background at all, and open boxes to a hardcoded green theme.
# After fix: _draw_node routes each element through the kind theme builder.


def _bound_node_theme_tag(node_tag: str) -> str:
    """Return the theme tag the drawn node is currently bound to."""
    import dearpygui.dearpygui as dpg

    return dpg.get_item_info(node_tag)["theme"]


def test_drawn_note_node_binds_the_note_kind_theme(tmp_path):
    """A drawn note must be bound to a theme that paints its note colour."""
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    note = canvas.add_note("hello", 0.0, 0.0)

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        state = window._STATE["tabs"]["root"]
        node_tag = window._node_tag(state, note.id)
        assert dpg.does_item_exist(node_tag), "the note must be drawn"
        assert _bound_node_theme_tag(node_tag) == "theme-node-note", (
            "the drawn note must be bound to its kind theme so the colour is applied"
        )
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


def test_drawn_file_node_binds_the_file_kind_theme(tmp_path):
    """A drawn file must be bound to a theme that paints its file colour."""
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    root = tmp_path / "root"
    root.mkdir()
    (root / "a.txt").write_text("x")
    canvas = Canvas.build(root, canvas_id=str(uuid.uuid4()))

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        state = window._STATE["tabs"]["root"]
        node_tag = window._node_tag(state, canvas.element("a.txt").id)
        assert dpg.does_item_exist(node_tag), "the file must be drawn"
        assert _bound_node_theme_tag(node_tag) == "theme-node-file", (
            "the drawn file must be bound to its kind theme so the colour is applied"
        )
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


def test_open_box_node_binds_the_open_box_kind_theme(tmp_path):
    """An open box must be bound to the open-box container theme, not the default."""
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import actions, window

    root = tmp_path / "root"
    (root / "sub").mkdir(parents=True)
    (root / "sub" / "inner.txt").write_text("x")
    canvas = Canvas.build(root, canvas_id=str(uuid.uuid4()))
    box = canvas.element("sub")
    actions.open_box(canvas, box.id)

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        state = window._STATE["tabs"]["root"]
        node_tag = window._node_tag(state, box.id)
        assert dpg.does_item_exist(node_tag), "the open box must be drawn"
        assert _bound_node_theme_tag(node_tag) == "theme-node-open-box", (
            "the drawn open box must be bound to the open-box kind theme so its colour is applied"
        )
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


def test_group_box_node_binds_the_group_kind_theme(tmp_path):
    """A group-box must be bound to the group kind theme, not the plain box theme."""
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import actions, window

    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    note_a = canvas.add_note("a", 10.0, 20.0)
    note_b = canvas.add_note("b", 60.0, 80.0)
    group_id = actions.make_group_box(canvas, [note_a.id, note_b.id], "team", 0.0, 0.0)
    # A closed group-box wears the group colour; a new one starts open.
    canvas.elements[group_id].box["representation"] = "closed"

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        state = window._STATE["tabs"]["root"]
        node_tag = window._node_tag(state, group_id)
        assert dpg.does_item_exist(node_tag), "the group-box must be drawn"
        assert _bound_node_theme_tag(node_tag) == "theme-node-group", (
            "the drawn group-box must be bound to the group kind theme so its colour is applied"
        )
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


def test_redraw_keeps_the_drawn_node_kind_theme(tmp_path):
    """A redraw must re-bind the node to its kind theme, not drop to the default."""
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    note = canvas.add_note("hello", 0.0, 0.0)

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        state = window._STATE["tabs"]["root"]
        node_tag = window._node_tag(state, note.id)
        assert _bound_node_theme_tag(node_tag) == "theme-node-note"

        # A redraw deletes and re-creates the node items, so the rebind must survive.
        window._redraw()
        assert _bound_node_theme_tag(node_tag) == "theme-node-note", (
            "the redrawn node must keep its kind theme after the re-created item is re-bound"
        )
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# Sub-plan B, task 5: an open container window must follow the main canvas when
# the user pans — it stays anchored to its logical canvas position.


def test_open_container_window_follows_a_canvas_scroll(tmp_path, monkeypatch):
    """A canvas scroll must move an open container window along with it."""
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    sub = tmp_path / "sub"
    sub.mkdir(parents=True)
    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    folder_box = canvas.element("sub")
    folder_box.presentation.x, folder_box.presentation.y = 100.0, 200.0

    monkeypatch.setattr(dpg, "get_x_scroll", lambda item: 30.0)
    monkeypatch.setattr(dpg, "get_y_scroll", lambda item: 50.0)

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        window_tag = window._open_container(canvas, folder_box.id)
        assert window_tag is not None
        assert dpg.get_item_pos(window_tag) == [130.0, 250.0], (
            "the window opens at canvas-relative pos plus the scroll"
        )

        # The user pans the canvas: the scroll moves, the window must follow.
        monkeypatch.setattr(dpg, "get_x_scroll", lambda item: 130.0)
        monkeypatch.setattr(dpg, "get_y_scroll", lambda item: 250.0)
        window._on_canvas_scroll(None, None)
        assert dpg.get_item_pos(window_tag) == [230.0, 450.0], (
            "the open container window must follow its canvas when the view scrolls"
        )
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# Sub-plan B follow-up: a canvas pan driven by the mouse wheel must re-anchor
# open container windows, same as a scrollbar drag does.


def test_canvas_pan_via_mouse_wheel_reanchors_open_container_windows(tmp_path, monkeypatch):
    """A mouse-wheel pan over the canvas must re-anchor open container windows."""
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    sub = tmp_path / "sub"
    sub.mkdir(parents=True)
    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    folder_box = canvas.element("sub")
    folder_box.presentation.x, folder_box.presentation.y = 100.0, 200.0

    monkeypatch.setattr(dpg, "get_x_scroll", lambda item: 30.0)
    monkeypatch.setattr(dpg, "get_y_scroll", lambda item: 50.0)

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        window_tag = window._open_container(canvas, folder_box.id)
        assert window_tag is not None
        assert dpg.get_item_pos(window_tag) == [130.0, 250.0], (
            "the window opens at canvas-relative pos plus the scroll"
        )

        # The user wheels the canvas: the scroll moves, the window must follow.
        monkeypatch.setattr(dpg, "get_x_scroll", lambda item: 130.0)
        monkeypatch.setattr(dpg, "get_y_scroll", lambda item: 250.0)
        window._on_mouse_wheel(None, None)
        assert dpg.get_item_pos(window_tag) == [230.0, 450.0], (
            "a mouse-wheel pan must re-anchor the open container window"
        )
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# Sub-plan B follow-up: opening a container through the element menu must drop
# the box from the canvas view while the container window stands for it.


def test_open_container_via_menu_drops_the_box_from_the_canvas(tmp_path):
    """The box must leave the canvas view when the container window opens."""
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    sub = tmp_path / "sub"
    sub.mkdir(parents=True)
    (sub / "c.txt").write_text("x")
    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    folder_box = canvas.element("sub")

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        node_tag = window._node_tag(window._STATE["tabs"]["root"], folder_box.id)
        assert dpg.does_item_exist(node_tag), "the box starts drawn"

        window._show_element_menu(folder_box.id, (10.0, 10.0))
        entries = window._element_menu_items(
            window._STATE["tabs"]["root"], canvas.elements[folder_box.id]
        )
        open_container = next(
            callback for label, callback in entries if label == "Open Container"
        )
        open_container()

        assert not dpg.does_item_exist(node_tag), (
            "the box must leave the canvas while its container window is open"
        )
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# Sub-plan B follow-up: closing the container window must restore the box.
def test_closing_the_container_restores_the_box(tmp_path):
    """Closing the container window must redraw the box back into the canvas."""
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    sub = tmp_path / "sub"
    sub.mkdir(parents=True)
    (sub / "c.txt").write_text("x")
    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    folder_box = canvas.element("sub")

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        node_tag = window._node_tag(window._STATE["tabs"]["root"], folder_box.id)
        assert dpg.does_item_exist(node_tag), "the box starts drawn"

        window._open_container(canvas, folder_box.id)
        assert not dpg.does_item_exist(node_tag), "the box must leave while open"

        window._close_container(canvas, folder_box.id)
        assert dpg.does_item_exist(node_tag), (
            "closing the container window must restore the box into the canvas"
        )
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)


# Sub-plan B follow-up: the X-button close path (reconcile) must restore the box too.
def test_closing_a_container_by_reconcile_restores_the_box(tmp_path):
    """Closing a container window through reconcile must redraw the box back."""
    import uuid

    import dearpygui.dearpygui as dpg

    from hypergraph_easy.canvas import Canvas
    from editor import window

    sub = tmp_path / "sub"
    sub.mkdir(parents=True)
    (sub / "c.txt").write_text("x")
    canvas = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    folder_box = canvas.element("sub")

    saved_state = dict(window._STATE)
    dpg.create_context()
    try:
        _build_root_tab_window(canvas)
        node_tag = window._node_tag(window._STATE["tabs"]["root"], folder_box.id)
        assert dpg.does_item_exist(node_tag), "the box starts drawn"

        window._open_container(canvas, folder_box.id)
        assert not dpg.does_item_exist(node_tag), "the box must leave while open"

        # The X-button close path: the window is gone, reconcile closes the box.
        dpg.delete_item(f"container-{folder_box.id}")
        window._reconcile_container_views()
        assert dpg.does_item_exist(node_tag), (
            "closing a container via reconcile must restore the box into the canvas"
        )
    finally:
        dpg.destroy_context()
        window._STATE.clear()
        window._STATE.update(saved_state)
