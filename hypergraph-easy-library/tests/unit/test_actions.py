"""Unit tier: the editor action layer. Covers R21 (drag works by id, through the canvas, and survives a save), R22 (a box names its members and needs at least two), R23 (a note is created where the cursor is) and R24 (open then close a box)."""

import uuid

import pytest

from hypergraph_easy.canvas import Canvas
from hypergraph_easy.store import load

from editor.actions import add_note, close_box, drag, make_box, open_box, save_canvas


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
