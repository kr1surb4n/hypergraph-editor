import uuid

from hypergraph_easy.model import derived_id, make_element


def test_derived_id_is_stable_and_canvas_scoped(tmp_path):
    canvas = str(uuid.uuid4())
    other = str(uuid.uuid4())
    a = derived_id(canvas, "café notes/über.txt")
    assert a == derived_id(canvas, "café notes/über.txt")
    assert a != derived_id(other, "café notes/über.txt")
    uuid.UUID(a)  # parses as a uuid


def test_make_element_kind_follows_disk(tmp_path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "f.txt").write_text("x")
    canvas = str(uuid.uuid4())
    assert make_element(tmp_path, "sub", canvas).kind == "folder"
    assert make_element(tmp_path, "f.txt", canvas).kind == "file"
