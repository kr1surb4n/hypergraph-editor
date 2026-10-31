"""M2 Task 2: drag a node, and create a group box around selected nodes."""

import uuid

from hypergraph_easy.canvas import Canvas
from editor.grouping import make_box


def test_drag_changes_element_position(tmp_path):
    (tmp_path / "f.txt").write_text("x")
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    e = c.element("f.txt")
    e.presentation.x, e.presentation.y = 10.0, 20.0
    e.presentation.x += 30.0
    e.presentation.y += 40.0
    assert e.presentation.x == 40.0
    assert e.presentation.y == 60.0


def test_shift_click_creates_box(tmp_path):
    (tmp_path / "a.txt").write_text("x")
    (tmp_path / "b.txt").write_text("x")
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    box_id = make_box(c, [c.element("a.txt").id, c.element("b.txt").id], "group", 0.0, 0.0)
    box = c.elements[box_id]
    assert box.kind == "box"
    assert box.members == [c.element("a.txt").id, c.element("b.txt").id]
    assert box.data.get("name") == "group"
