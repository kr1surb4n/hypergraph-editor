"""Unit tier: the in-memory canvas. Covers R6 (folder entry becomes a closed box), R7 (open shows members), R8 (close restores), R9 (boxes nest), R2 (hidden entries arrive hidden) and R17 (notes keep id, text and position)."""

import uuid

import pytest

from hypergraph_easy.canvas import Canvas
from hypergraph_easy.model import Element, Presentation, derived_id
from hypergraph_easy.store import save


# R6: one node per entry, and every subfolder is a closed box.
def test_build_gives_one_node_per_entry_and_closed_boxes(tmp_path):
    canvas_id = str(uuid.uuid4())
    (tmp_path / "sub").mkdir()
    (tmp_path / "f.txt").write_text("x")
    c = Canvas.build(tmp_path, canvas_id=canvas_id)
    assert len(c.elements) == 2
    sub = c.element("sub")
    assert sub.kind == "box"
    assert sub.box["representation"] == "closed"
    assert c.element("f.txt").kind == "file"
    assert sub.id == derived_id(canvas_id, "sub")


# R6: build must give the same canvas id to the same folder even before the first save.
def test_unsaved_folder_gets_a_deterministic_canvas_id(tmp_path):
    assert Canvas.build(tmp_path).canvas_id == Canvas.build(tmp_path).canvas_id


# R2: hidden entries arrive hidden.
def test_hidden_entries_arrive_hidden(tmp_path):
    (tmp_path / ".secret").write_text("x")
    assert Canvas.build(tmp_path).element(".secret").hidden is True


# R7 + R8: opening shows members at the box origin, closing restores the box position.
def test_open_shows_members_at_box_origin_and_close_restores(tmp_path):
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "child.txt").write_text("x")
    # Pin the child canvas at the origin, so only the box offset moves the child.
    save(Canvas.build(sub))
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    box = c.element("sub")
    box.presentation.x, box.presentation.y = 100.0, 50.0
    c.open(box.id)
    seen = c.visible()
    # Open box stays visible as a container (with representation="open")
    open_box = next(e for e in seen.values() if e.uri == "sub")
    assert open_box.box is not None
    assert open_box.box.get("representation") == "open"
    # Children have RELATIVE coords (0,0) when box is open
    child = next(e for e in seen.values() if e.uri == "child.txt")
    assert child.presentation.x == 0.0
    assert child.presentation.y == 0.0
    c.close(box.id)
    assert c.element("sub").presentation.x == 100.0


# R7 + R8 (container): children use relative coords when box is open.
def test_open_box_children_have_relative_coords(tmp_path):
    """R7, R8: Open box children positioned relative to box origin."""
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "child.txt").write_text("x")
    save(Canvas.build(sub))
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    box = c.element("sub")
    box.presentation.x, box.presentation.y = 100.0, 50.0
    c.open(box.id)
    seen = c.visible()
    # Open box itself visible
    open_box = next(e for e in seen.values() if e.uri == "sub")
    assert open_box.box is not None
    assert open_box.box.get("representation") == "open"
    # Child coords relative to box origin (0,0) not absolute (100,50)
    child = next(e for e in seen.values() if e.uri == "child.txt")
    assert child.presentation.x == 0.0
    assert child.presentation.y == 0.0
    # Close restores absolute coords
    c.close(box.id)
    closed_box = c.element("sub")
    assert closed_box.presentation.x == 100.0
    assert closed_box.presentation.y == 50.0


# R9: boxes nest without fighting each other.
def test_box_in_box_nests(tmp_path):
    outer = tmp_path / "outer"
    outer.mkdir()
    inner = outer / "inner"
    inner.mkdir()
    (inner / "leaf.txt").write_text("x")
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    c.open(c.element("outer").id)
    inner_box = next(e for e in c.visible().values() if e.uri == "inner")
    c.open(inner_box.id)
    assert any(e.uri == "leaf.txt" for e in c.visible().values())


# R6: a closed box stays visible as one node.
def test_closed_box_stays_visible_as_one_node(tmp_path):
    (tmp_path / "sub").mkdir()
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    assert [e.uri for e in c.visible().values()] == ["sub"]


# R17: a note keeps its id, text and position across save/load.
def test_note_keeps_its_id_across_save_and_load(tmp_path):
    from hypergraph_easy.store import load, save

    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    note = c.add_note("remember this", 10.0, 20.0)
    assert note.kind == "note"
    assert note.uri == f"free:{note.id}"
    save(c)
    again = load(tmp_path).element(note.id)
    assert again.data["text"] == "remember this"
    assert again.presentation.x == 10.0
    assert again.missing is False


# Tabs show one canvas level, so open boxes can stay single nodes.
def test_visible_can_keep_open_boxes_as_single_nodes(tmp_path):
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "child.txt").write_text("x")
    save(Canvas.build(sub))
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    box = c.element("sub")
    c.open(box.id)

    expanded = c.visible()
    assert any(e.uri == "child.txt" for e in expanded.values())

    flat = c.visible(include_children=False)
    assert any(e.uri == "sub" for e in flat.values())
    assert not any(e.uri == "child.txt" for e in flat.values())


# A folder box can hand its child canvas to a tab; other boxes have none.
def test_child_canvas_returns_the_folder_canvas(tmp_path):
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "child.txt").write_text("x")
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    box = c.element("sub")

    child = c.child_canvas(box.id)

    assert child is not None
    assert child.folder.resolve() == sub.resolve()
    assert child.element("child.txt").uri == "child.txt"

    with pytest.raises(KeyError):
        c.child_canvas("no-such-id")

    note = c.add_note("n", 0, 0)
    with pytest.raises(ValueError):
        c.child_canvas(note.id)

    free = Element(
        id="free-box",
        kind="box",
        uri="free:free-box",
        presentation=Presentation(),
        box={"mode": "frame", "representation": "closed", "canvas_id": None},
    )
    c.elements[free.id] = free
    assert c.child_canvas(free.id) is None


# Group-box helpers: list the members of a group-box and detect group mode.
def test_group_members_returns_only_members_of_group(tmp_path):
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    note_a = c.add_note("a", 0, 0)
    note_b = c.add_note("b", 0, 0)
    group = Element(
        id="group-1",
        kind="box",
        uri="free:group-1",
        presentation=Presentation(x=0.0, y=0.0, w=200.0, h=120.0),
        members=[note_a.id, note_b.id],
        box={"mode": "frame", "representation": "closed", "canvas_id": None, "group_mode": "group"},
        data={"name": "team", "group_id": "group-1"},
    )
    c.elements[group.id] = group
    note_a.data["group_id"] = "group-1"
    note_b.data["group_id"] = "group-1"

    members = c.group_members(group.id)
    ids = {m.id for m in members}
    assert ids == {note_a.id, note_b.id}
    assert c.is_group_box(group.id) is True
    assert c.is_group_box(note_a.id) is False
    assert c.is_group_box("no-such-id") is False


def test_container_canvas_returns_child_for_folder_box(tmp_path):
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "child.txt").write_text("x")
    save(Canvas.build(sub))
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    box = c.element("sub")

    child = c.container_canvas(box.id)

    assert child is not None
    assert child.folder.resolve() == sub.resolve()
    assert child.element("child.txt").uri == "child.txt"

    # A group-box has no child canvas behind it.
    group = Element(
        id="group-1",
        kind="box",
        uri="free:group-1",
        presentation=Presentation(),
        box={"mode": "frame", "representation": "closed", "canvas_id": None, "group_mode": "group"},
        data={"name": "team"},
    )
    c.elements[group.id] = group
    assert c.container_canvas(group.id) is None


# An unknown id must not raise: container_canvas is the quiet face; callers
# get None and decide, unlike the strict internal child_canvas.
def test_container_canvas_returns_none_for_an_unknown_id(tmp_path):
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))

    assert c.container_canvas("not-an-element") is None


# Closing a group-box hides its members; opening shows them again.
def test_visible_hides_members_of_closed_groups(tmp_path):
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    note_a = c.add_note("a", 0, 0)
    note_b = c.add_note("b", 0, 0)
    group_id = str(uuid.uuid4())
    group = Element(
        id=group_id,
        kind="box",
        uri=f"free:{group_id}",
        presentation=Presentation(x=0.0, y=0.0, w=200.0, h=120.0),
        members=[note_a.id, note_b.id],
        box={"mode": "frame", "representation": "open", "canvas_id": None, "group_mode": "group"},
        data={"name": "team", "group_id": group_id},
    )
    c.elements[group_id] = group
    note_a.data["group_id"] = group_id
    note_b.data["group_id"] = group_id

    # Open group: members are visible.
    shown = c.visible()
    assert note_a.id in shown and note_b.id in shown and group_id in shown

    # Closed group: members step out of the view, the group stays.
    group.box["representation"] = "closed"
    shown = c.visible()
    assert group_id in shown
    assert note_a.id not in shown
    assert note_b.id not in shown

    # Opened again: the members return.
    group.box["representation"] = "open"
    shown = c.visible()
    assert note_a.id in shown and note_b.id in shown


# The group box's self-stamp must not hide the group itself.
def test_visible_never_hides_the_group_by_its_own_stamp(tmp_path):
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    note_a = c.add_note("a", 0, 0)
    note_b = c.add_note("b", 0, 0)
    group_id = actions_group_id(c, [note_a.id, note_b.id])
    group = c.elements[group_id]
    group.box["representation"] = "closed"

    assert group_id in c.visible()


def actions_group_id(canvas, member_ids):
    import uuid as _uuid

    gid = str(_uuid.uuid4())
    member_ids = list(member_ids)
    notes = [canvas.elements[mid] for mid in member_ids]
    group = Element(
        id=gid,
        kind="box",
        uri=f"free:{gid}",
        presentation=Presentation(x=0.0, y=0.0, w=200.0, h=120.0),
        members=member_ids,
        box={"mode": "frame", "representation": "open", "canvas_id": None, "group_mode": "group"},
        data={"name": "team", "group_id": gid},
    )
    canvas.elements[gid] = group
    for note in notes:
        note.data["group_id"] = gid
    return gid
