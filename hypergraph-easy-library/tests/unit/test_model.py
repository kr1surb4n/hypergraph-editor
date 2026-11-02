"""Unit tier: the element model. Covers R4 (deterministic ids) and R5 (unknown JSON keys survive a round-trip)."""

from pathlib import Path
from hypergraph_easy.model import Element
import uuid

from hypergraph_easy.model import derived_id, make_element


# R4: the same canvas and relative path always give the same id.
def test_derived_id_is_stable_and_canvas_scoped(tmp_path):
    canvas = str(uuid.uuid4())
    other = str(uuid.uuid4())
    a = derived_id(canvas, "café notes/über.txt")
    assert a == derived_id(canvas, "café notes/über.txt")
    assert a != derived_id(other, "café notes/über.txt")
    uuid.UUID(a)  # parses as a uuid


# R4: an element is named by one path, so its kind follows what the disk holds.
def test_make_element_kind_follows_disk(tmp_path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "f.txt").write_text("x")
    canvas = str(uuid.uuid4())
    assert make_element(tmp_path, "sub", canvas).kind == "folder"
    assert make_element(tmp_path, "f.txt", canvas).kind == "file"


# R5: element JSON keeps keys it does not know.
def test_element_round_trip_keeps_unknown_keys():
    canvas = str(uuid.uuid4())
    e = make_element(Path("."), "café notes/über.txt", canvas)
    e.hidden = True
    e.presentation.x = 12.5
    raw = e.to_dict()
    raw["future_field"] = {"kept": True}
    raw["presentation"]["future_style"] = "round"
    again = Element.from_dict(raw)
    assert again.id == e.id
    assert again.hidden is True
    assert again.uri == "café notes/über.txt"
    assert again.presentation.x == 12.5
    assert again.extra == {"future_field": {"kept": True}}
    assert again.presentation.extra == {"future_style": "round"}
    assert again.to_dict()["future_field"] == {"kept": True}
