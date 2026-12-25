"""Unit tier: the default layout for fresh canvases. Covers R20 (a dynamic grid, not a fixed column count; files and folder boxes both land)."""

import uuid

from hypergraph_easy.canvas import Canvas, apply_default_layout
from hypergraph_easy.store import load, save


# R20: a dynamic grid, not a fixed column count; files and folder boxes both land.
def test_layout_places_files_and_folder_boxes(tmp_path):
    for name in ("a.txt", "b.txt", "c.txt", "d.txt", "e.txt"):
        (tmp_path / name).write_text("x")
    (tmp_path / "sub1").mkdir()
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    apply_default_layout(c)
    places = {(e.presentation.x, e.presentation.y) for e in c.elements.values()}
    assert len(places) == 6
    assert places == {(50.0, 50.0), (270.0, 50.0), (490.0, 50.0),
                      (50.0, 150.0), (270.0, 150.0), (490.0, 150.0)}


# R20: notes and saved positions are left alone.
def test_layout_skips_free_elements_and_saved_canvases(tmp_path):
    (tmp_path / "f.txt").write_text("x")
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    note = c.add_note("n", 7.0, 8.0)
    apply_default_layout(c)
    assert (note.presentation.x, note.presentation.y) == (7.0, 8.0)


def test_store_load_does_not_relayout_a_saved_canvas(tmp_path):
    (tmp_path / "f.txt").write_text("x")
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    c.element("f.txt").presentation.x = 999.0
    save(c)
    assert load(tmp_path).element("f.txt").presentation.x == 999.0


def test_store_load_lays_out_a_canvas_without_a_sidecar(tmp_path):
    (tmp_path / "f.txt").write_text("x")
    assert load(tmp_path).element("f.txt").presentation.x == 50.0
