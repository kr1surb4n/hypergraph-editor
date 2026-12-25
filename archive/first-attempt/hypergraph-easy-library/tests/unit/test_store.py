"""Unit tier: the .canvas sidecar store. Covers R15 (save is atomic, load without a sidecar writes nothing) and R16 (unknown top-level keys survive a round-trip)."""

import json
import uuid

import pytest

from hypergraph_easy.canvas import Canvas
from hypergraph_easy.store import load, save


# R15: a save/load round-trip keeps positions and writes readable JSON.
def test_round_trip_keeps_positions_and_writes_readable_json(tmp_path):
    (tmp_path / "f.txt").write_text("x")
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    c.element("f.txt").presentation.x = 42.0
    save(c)
    doc = tmp_path / ".canvas" / "canvas.json"
    text = doc.read_text(encoding="utf-8")
    assert text.endswith("\n")
    assert json.loads(text)["canvas_id"] == c.canvas_id
    assert load(tmp_path).element("f.txt").presentation.x == 42.0


# R15: load without a sidecar writes nothing.
def test_load_without_sidecar_writes_nothing(tmp_path):
    (tmp_path / "f.txt").write_text("x")
    load(tmp_path)
    assert not (tmp_path / ".canvas").exists()


# R15: a taken sidecar path must raise with a clear message.
def test_sidecar_path_taken_by_a_file_raises_clearly(tmp_path):
    (tmp_path / ".canvas").write_text("not a dir")
    with pytest.raises(RuntimeError, match=r"\.canvas"):
        save(Canvas.build(tmp_path))


# R15: an empty folder still round-trips through the sidecar.
def test_empty_folder_round_trips(tmp_path):
    save(Canvas.build(tmp_path, canvas_id=str(uuid.uuid4())))
    assert load(tmp_path).elements == {}


# R15: load must take the stored canvas_id, not derive a new one.
def test_load_uses_the_stored_canvas_id(tmp_path):
    canvas_id = str(uuid.uuid4())
    (tmp_path / "f.txt").write_text("x")
    save(Canvas.build(tmp_path, canvas_id=canvas_id))
    assert load(tmp_path).canvas_id == canvas_id


# R16: unknown top-level keys survive a store round-trip.
def test_unknown_top_level_keys_survive_a_round_trip(tmp_path):
    (tmp_path / "f.txt").write_text("x")
    save(Canvas.build(tmp_path, canvas_id=str(uuid.uuid4())))
    doc = tmp_path / ".canvas" / "canvas.json"
    raw = json.loads(doc.read_text(encoding="utf-8"))
    raw["from_the_future"] = {"kept": True}
    doc.write_text(json.dumps(raw), encoding="utf-8")
    again = load(tmp_path)
    save(again)
    assert json.loads(doc.read_text(encoding="utf-8"))["from_the_future"] == {"kept": True}


# R15: Canvas.load is a thin delegate to the store's load.
def test_canvas_load_delegates_to_store(tmp_path):
    canvas_id = str(uuid.uuid4())
    (tmp_path / "f.txt").write_text("x")
    save(Canvas.build(tmp_path, canvas_id=canvas_id))
    assert Canvas.load(tmp_path).canvas_id == canvas_id
