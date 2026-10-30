import uuid

from hypergraph_easy.canvas import Canvas
from hypergraph_easy.model import derived_id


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


def test_unsaved_folder_gets_a_deterministic_canvas_id(tmp_path):
    assert Canvas.build(tmp_path).canvas_id == Canvas.build(tmp_path).canvas_id


def test_hidden_entries_arrive_hidden(tmp_path):
    (tmp_path / ".secret").write_text("x")
    assert Canvas.build(tmp_path).element(".secret").hidden is True
