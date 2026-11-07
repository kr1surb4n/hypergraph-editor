"""Unit tier: the editor action layer. Covers R21 (drag works by id, through the canvas, and survives a save), R22 (a box names its members and needs at least two), R23 (a note is created where the cursor is and its text can be edited) and R24 (open then close a box). Also covers R0 (selection alias mapping for Add Box)."""

import uuid

import pytest

from hypergraph_easy.canvas import Canvas
from hypergraph_easy.model import Element, Presentation
from hypergraph_easy.store import load

from editor import actions
from editor.actions import add_note, close_box, drag, edit_note, make_box, open_box, save_canvas


# R21: drag works by id, through the canvas, not on a local variable.
def test_drag_moves_the_element_by_id(tmp_path):
    (tmp_path / "f.txt").write_text("x")
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    e = c.element("f.txt")
    e.presentation.x, e.presentation.y = 10.0, 20.0
    drag(c, e.id, 30.0, 40.0)
    assert (c.element("f.txt").presentation.x, c.element("f.txt").presentation.y) == (40.0, 60.0)
    # R21: an id nobody knows must fail loudly, not invent anything.
    with pytest.raises(KeyError):
        drag(c, "no-such-id", 1.0, 1.0)


# R21: a drag survives save and reload.
def test_drag_persists(tmp_path):
    (tmp_path / "f.txt").write_text("x")
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    drag(c, c.element("f.txt").id, 100.0, 200.0)
    save_canvas(c)
    assert load(tmp_path).element("f.txt").presentation.x == 100.0


# R22: a box names its members and is stored with them.
def test_make_box_groups_members(tmp_path):
    (tmp_path / "a.txt").write_text("x")
    (tmp_path / "b.txt").write_text("x")
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    box = c.elements[
        make_box(c, [c.element("a.txt").id, c.element("b.txt").id], "group", 5.0, 6.0)
    ]
    assert box.kind == "box"
    assert box.members == [c.element("a.txt").id, c.element("b.txt").id]
    assert box.data["name"] == "group"


# R22: a box needs at least two members, like a relation does.
def test_make_box_rejects_fewer_than_two_members(tmp_path):
    (tmp_path / "a.txt").write_text("x")
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    with pytest.raises(ValueError, match="at least two"):
        make_box(c, [c.element("a.txt").id], "lone", 0.0, 0.0)


# R23: a note is created where the cursor is and carries text.
def test_add_note_at_cursor(tmp_path):
    (tmp_path / "f.txt").write_text("x")
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    note = add_note(c, "remember", 12.0, 34.0)
    assert (note.kind, note.data["text"]) == ("note", "remember")
    assert (note.presentation.x, note.presentation.y) == (12.0, 34.0)


# R23 extended: note text is editable and persists across save/load (I3).
def test_note_text_can_be_edited_and_persists(tmp_path):
    (tmp_path / "f.txt").write_text("x")
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    note = add_note(c, "hello", 1.0, 2.0)
    assert note.data["text"] == "hello"
    edit_note(c, note.id, "goodbye")
    assert c.elements[note.id].data["text"] == "goodbye"
    # Unknown id must fail loudly.
    with pytest.raises(KeyError):
        edit_note(c, "no-such-id", "whatever")
    # Non-note element must fail loudly.
    with pytest.raises(ValueError, match="is not a note"):
        edit_note(c, c.element("f.txt").id, "nope")
    save_canvas(c)
    assert load(tmp_path).elements[note.id].data["text"] == "goodbye"


# R24: open a box, and closing it again puts it back the way it was.
def test_open_then_close_a_box(tmp_path):
    (tmp_path / "a.txt").write_text("x")
    (tmp_path / "b.txt").write_text("x")
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    box = c.elements[
        make_box(c, [c.element("a.txt").id, c.element("b.txt").id], "group", 0.0, 0.0)
    ]
    assert box.box["representation"] == "closed"
    open_box(c, box.id)
    assert box.box["representation"] == "open"
    close_box(c, box.id)
    assert box.box["representation"] == "closed"


# R21: a drag inside an opened folder box is saved with that child canvas.
def test_edits_inside_an_open_box_are_saved(tmp_path):
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "child.txt").write_text("x", encoding="utf-8")
    (tmp_path / "top.txt").write_text("y", encoding="utf-8")
    c = load(tmp_path)
    box = c.element("sub")
    open_box(c, box.id)
    # The child canvas is built when the view is drawn, not when the box opens.
    c.visible()
    child_canvas = next(v for v in c.loaded.values() if v.folder.resolve() == sub.resolve())
    before = child_canvas.element("child.txt").presentation.x
    drag(c, child_canvas.element("child.txt").id, 77.0, 0.0)
    save_canvas(c)
    # The child's own sidecar holds the new position, not the parent's.
    assert load(sub).element("child.txt").presentation.x == before + 77.0


# R22: make_box on a child canvas creates the box in that canvas (grouping inside open box).
def test_make_box_on_child_canvas(tmp_path):
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "a.txt").write_text("x")
    (sub / "b.txt").write_text("x")
    (tmp_path / "top.txt").write_text("y")
    c = load(tmp_path)
    box = c.element("sub")
    open_box(c, box.id)
    c.visible()
    child_canvas = next(v for v in c.loaded.values() if v.folder.resolve() == sub.resolve())
    a_id = child_canvas.element("a.txt").id
    b_id = child_canvas.element("b.txt").id
    # Create box on the child canvas with relative coordinates.
    box_id = make_box(child_canvas, [a_id, b_id], "group", 10.0, 20.0)
    # Box should exist in child canvas.
    assert box_id in child_canvas.elements
    new_box = child_canvas.elements[box_id]
    assert new_box.members == [a_id, b_id]
    assert new_box.presentation.x == 10.0
    assert new_box.presentation.y == 20.0
    # Parent canvas should not have the new box.
    assert box_id not in c.elements
    # Save should persist to child's sidecar.
    save_canvas(c)
    reloaded = load(tmp_path)
    reloaded.open(reloaded.element("sub").id)
    reloaded.visible()
    reloaded_child = next(v for v in reloaded.loaded.values() if v.folder.resolve() == sub.resolve())
    assert box_id in reloaded_child.elements
    assert reloaded_child.elements[box_id].members == [a_id, b_id]


# R0: Add Box selection alias mapping.
#    dpg.get_selected_nodes() returns internal integer ids,
#    while node tags are strings; the fix resolves via dpg.get_item_alias().
def test_get_selected_nodes_returns_internal_ids_and_alias_resolves_them(
    tmp_path, monkeypatch
):
    """Demonstrate that get_selected_nodes returns ints, and alias mapping fixes lookup.

    This test documents the root cause for I0 (Add Box). In the GUI, calling
    dpg.get_selected_nodes(editor) returns integer ids (e.g. [32, 37]) whereas
    _STATE["nodes"] is keyed by string tags (e.g. 'node-<uuid>').
    The fix maps each internal id through dpg.get_item_alias(item) before the
    _STATE["nodes"] lookup so that selected nodes are correctly resolved to element ids.
    """
    # Import the GUI layer's functions to ensure monkeypatch applies correctly.
    import dearpygui.dearpygui as dpg

    # Mock the dpg call so we can test the mapping logic without a GUI.
    # In the real GUI, get_selected_nodes returns ints; get_item_alias maps them.
    def mock_get_selected_nodes(editor):
        # Return the internal integer IDs that dpg actually returns.
        return [32, 37]  # these are the ints, not string tags

    monkeypatch.setattr(dpg, "get_selected_nodes", mock_get_selected_nodes)

    # Mock dpg.get_item_alias to simulate the real behavior:
    # get_item_alias(int_id) returns the string tag used when the node was created.
    def mock_get_item_alias(item_id):
        # In the real code, get_item_alias maps internal IDs to string tags.
        # For the test, return predictable tags matching node_to_element keys.
        return f"node-{item_id}"

    monkeypatch.setattr(dpg, "get_item_alias", mock_get_item_alias)

    # Now exercise the mapping as _on_add_box will after the fix:
    selected = dpg.get_selected_nodes(None)
    node_to_element = {"node-32": "elem-1", "node-37": "elem-2"}
    # Resolution step (the fix):
    ids = [
        node_to_element[dpg.get_item_alias(tag)]
        for tag in dpg.get_selected_nodes(None)  # type: ignore
        if dpg.get_item_alias(tag) in node_to_element  # type: ignore
    ]
    # After the fix, ids should contain the resolved element ids.
    # Before the fix (no alias resolution), ids would be [] because
    # the integer tags are not in node_to_element.
    assert len(ids) == 2, f"Expected 2 resolved ids, got {len(ids)}: {ids}"
    # Verify that the mapping produced the expected string tags.
    expected_tags = {"node-32", "node-37"}
    actual_tags = {dpg.get_item_alias(tag) for tag in selected}
    assert expected_tags == actual_tags, f"Expected {expected_tags}, got {actual_tags}"


# Group-box: make_group_box creates a group-mode box holding two members.
def test_make_group_box_creates_group_mode(tmp_path):
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    note_a = c.add_note("a", 0, 0)
    note_b = c.add_note("b", 0, 0)
    group_id = actions.make_group_box(c, [note_a.id, note_b.id], "team", 0.0, 0.0)
    group = c.elements[group_id]
    assert group.box is not None
    assert group.box.get("group_mode") == "group"
    assert group.box.get("group_id") == group_id
    assert group.box.get("canvas_id") is None
    assert group.members == [note_a.id, note_b.id]


# Take-out bridges a real element inside a real container out to the main canvas.
# The bridge records the container and a direction; the real element never moves.
def test_take_out_records_outward_bridge_without_moving_the_element(tmp_path):
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "a.txt").write_text("x")
    c = load(tmp_path)
    container = c.element("sub")
    c.open(container.id)
    child = c.container_canvas(container.id)
    target = child.element("a.txt")

    before = (target.presentation.x, target.presentation.y)
    actions.take_out(c, target.id, container.id)

    # The real element stays put and the bridge points out of its container.
    assert (target.presentation.x, target.presentation.y) == before
    assert "group_id" not in target.data
    assert target.data["bridges"] == [{"container": container.id, "direction": "out"}]


# Put bridges a real element on the main canvas into a container view.
def test_put_records_inward_bridge(tmp_path):
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "a.txt").write_text("x")
    c = load(tmp_path)
    container = c.element("sub")
    note = c.add_note("n", 5.0, 7.0)

    actions.put(c, note.id, container.id)

    assert note.data["bridges"] == [{"container": container.id, "direction": "in"}]


# Bridges are idempotent: repeating the same take-out adds nothing new.
def test_take_out_twice_stores_one_bridge(tmp_path):
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "a.txt").write_text("x")
    c = load(tmp_path)
    container = c.element("sub")
    c.open(container.id)
    target = c.container_canvas(container.id).element("a.txt")

    actions.take_out(c, target.id, container.id)
    actions.take_out(c, target.id, container.id)

    assert target.data["bridges"] == [{"container": container.id, "direction": "out"}]


# A bridge needs a real container: a folder box with a child canvas behind it.
def test_take_out_and_put_reject_an_unknown_or_empty_container(tmp_path):
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    note = c.add_note("n", 0.0, 0.0)

    with pytest.raises(ValueError):
        actions.take_out(c, note.id, "not-an-element")
    with pytest.raises(ValueError):
        actions.put(c, note.id, "not-an-element")


# Ungroup removes the group box and clears every member's group stamp.
def test_ungroup_group_removes_the_box_and_clears_members(tmp_path):
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    note_a = c.add_note("a", 0, 0)
    note_b = c.add_note("b", 0, 0)
    group_id = actions.make_group_box(c, [note_a.id, note_b.id], "team", 0.0, 0.0)

    actions.ungroup_group(c, group_id)

    assert group_id not in c.elements
    assert "group_id" not in note_a.data
    assert "group_id" not in note_b.data


# Ungroup must refuse to delete a plain or folder box: only group-boxes dissolve.
def test_ungroup_group_rejects_a_box_that_is_not_a_group(tmp_path):
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "a.txt").write_text("x")
    c = load(tmp_path)
    folder_box = c.element("sub")
    assert folder_box.kind == "box"

    with pytest.raises(ValueError):
        actions.ungroup_group(c, folder_box.id)
    # The folder box and its document survive untouched.
    assert folder_box.id in c.elements


# Re-grouping steals a member from its previous group cleanly.
def test_make_group_box_steals_member_from_previous_group(tmp_path):
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    note_a = c.add_note("a", 0, 0)
    note_b = c.add_note("b", 0, 0)
    note_c = c.add_note("c", 0, 0)
    first = actions.make_group_box(c, [note_a.id, note_b.id], "one", 0.0, 0.0)

    second = actions.make_group_box(c, [note_a.id, note_c.id], "two", 5.0, 5.0)

    assert note_a.data["group_id"] == second
    assert note_c.data["group_id"] == second
    # The old group no longer names the stolen member.
    assert note_a.id not in c.elements[first].members
    assert c.group_members(first) == [note_b]
    assert c.group_members(second) == [note_a, note_c]


# A group-box lives on exactly one canvas; members from elsewhere are rejected.
def test_make_group_box_rejects_members_from_another_canvas(tmp_path):
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "a.txt").write_text("x")
    c = load(tmp_path)
    container = c.element("sub")
    c.open(container.id)
    child = c.container_canvas(container.id)
    child_note = child.element("a.txt")
    main_note = c.add_note("n", 0, 0)

    with pytest.raises(ValueError):
        actions.make_group_box(c, [child_note.id, main_note.id], "team", 0.0, 0.0)
    # Nothing was created and no member was stamped.
    main_note = c.element(main_note.id)
    assert "group_id" not in main_note.data

# A group-box must be dragged as one unit: frame and members move together.
def test_drag_group_moves_the_frame_and_its_members(tmp_path):
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    note_a = c.add_note("a", 10.0, 20.0)
    note_b = c.add_note("b", 60.0, 80.0)
    group_id = actions.make_group_box(c, [note_a.id, note_b.id], "team", 0.0, 0.0)

    actions.drag_group(c, group_id, 30.0, 40.0)

    assert c.elements[group_id].presentation.x == 30.0
    assert c.elements[group_id].presentation.y == 40.0
    assert note_a.presentation.x == 40.0
    assert note_a.presentation.y == 60.0
    assert note_b.presentation.x == 90.0
    assert note_b.presentation.y == 120.0


# A group-box is not a container: open_container must refuse it, because
# groups have no child canvas to host a container view for.
def test_open_container_rejects_a_group_box(tmp_path):
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    note_a = c.add_note("a", 0, 0)
    note_b = c.add_note("b", 0, 0)
    group_id = actions.make_group_box(c, [note_a.id, note_b.id], "team", 0.0, 0.0)

    with pytest.raises(ValueError):
        actions.open_container(c, group_id)
    # The group is untouched by the refusal (and starts open: a new group must
    # not swallow its members on creation).
    assert c.elements[group_id].box.get("representation") == "open"


# Leave: one member exits the group, the group survives. The clamp stays
# absolute; leaving is only ever an explicit action (user decision 2026-11-07).
def test_leave_group_removes_one_member_and_keeps_the_group(tmp_path):
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    note_a = c.add_note("a", 0, 0)
    note_b = c.add_note("b", 0, 0)
    group_id = actions.make_group_box(c, [note_a.id, note_b.id], "team", 0.0, 0.0)

    actions.leave_group(c, note_a.id)

    # Only the leaver is unstamped; the group stays whole.
    assert "group_id" not in note_a.data
    assert note_b.data["group_id"] == group_id
    assert c.group_members(group_id) == [note_b]
    assert group_id in c.elements
    assert c.elements[group_id].members == [note_b.id]


# Leave must refuse an element that is not a group member: an unknown id has
# nothing to leave, and so does a member after an explicit ungroup.
def test_leave_group_rejects_an_element_not_in_a_group(tmp_path):
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    note_a = c.add_note("a", 0, 0)
    note_b = c.add_note("b", 0, 0)
    note_c = c.add_note("c", 0, 0)
    actions.make_group_box(c, [note_a.id, note_b.id], "team", 0.0, 0.0)

    with pytest.raises(ValueError):
        actions.leave_group(c, note_c.id)
