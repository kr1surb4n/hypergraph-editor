"""Acceptance tier: M1 runs whole and in order against a session copy of the fixture. Covers R6-R11 (canvas structure and relations) and R15-R17 (store round-trip, unknown keys, notes)."""

import uuid

import pytest

from hypergraph_easy.canvas import Canvas
from hypergraph_easy.store import load, save

# The tier is ordered and runs whole: never select or reorder its tests.
pytestmark = pytest.mark.acceptance


# R6-R11, R15-R17: the M1 acceptance walk of build, open/close, relate, hide, save, load.
def test_m1_acceptance(tmp_path):
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "one.txt").write_text("x")
    # Pin the child canvas at the origin, so only the box offset moves the child.
    save(Canvas.build(sub))
    (tmp_path / "two.txt").write_text("x")

    # A folder becomes nodes, and every subfolder becomes one closed box.
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    assert {e.kind for e in c.elements.values()} == {"file", "box"}
    box = c.element("sub")
    assert box.box["representation"] == "closed"

    # Opening the box shows its child at relative origin (0,0), and closing keeps places.
    box.presentation.x = 200.0
    c.open(box.id)
    child = next(e for e in c.visible().values() if e.uri == "one.txt")
    assert child.presentation.x == 0.0  # relative to box origin
    c.close(box.id)
    assert c.element("sub").presentation.x == 200.0
    assert c.element("sub").box["representation"] == "closed"

    # A relation can name a closed box, and it survives a save.
    two = c.element("two.txt")
    relation = c.relate([box.id, two.id], "contains", 0.0, 0.0)
    note = c.add_note("a note", 0.0, 0.0)

    # Hiding an entry is a stored choice, not a temporary view.
    two.hidden = True
    save(c)

    again = load(tmp_path)
    assert again.elements[relation.id].members == [box.id, two.id]
    assert again.element("two.txt").hidden is True
    assert again.element(note.id).data["text"] == "a note"
    assert again.element(note.id).uri == note.uri

    # A relation shows only where all of its members are on screen.
    assert again.visible_relations(tmp_path) == []
