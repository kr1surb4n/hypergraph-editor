"""Unit tier: identity repair. Covers R13 (a rename keeps the element id via the fingerprint) and R14 (a deleted file is marked missing and its relation survives)."""

import uuid

from hypergraph_easy.canvas import Canvas
from hypergraph_easy.identity import fingerprint, repair, stamp
from hypergraph_easy.store import load, save


# R13: a rename keeps the element id and the relation through the fingerprint.
def test_rename_keeps_the_id_and_the_relation(tmp_path):
    (tmp_path / "a.txt").write_text("x")
    (tmp_path / "b.txt").write_text("x")
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    a, b = c.element("a.txt"), c.element("b.txt")
    c.relate([a.id, b.id], "reads", 0.0, 0.0)
    stamp(c)
    save(c)
    (tmp_path / "a.txt").rename(tmp_path / "renamed.txt")
    again = load(tmp_path)
    paths = {e.uri for e in again.elements.values()}
    assert "renamed.txt" in paths
    assert "a.txt" not in paths
    assert again.element(a.id).uri == "renamed.txt"
    assert again.visible_relations(tmp_path)[0].members == [a.id, b.id]


# R14: a deleted file is marked missing and its relation survives.
def test_deleted_file_is_missing_and_its_relation_survives(tmp_path):
    (tmp_path / "a.txt").write_text("x")
    (tmp_path / "b.txt").write_text("x")
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    a, b = c.element("a.txt"), c.element("b.txt")
    c.relate([a.id, b.id], "reads", 0.0, 0.0)
    stamp(c)
    save(c)
    (tmp_path / "a.txt").unlink()
    again = load(tmp_path)
    assert again.element(a.id).missing is True
    assert any(
        r.members == [a.id, b.id] for r in again.relations()
    )  # the relation survived the file deletion


# R13: the fingerprint is None for a missing path, so a rename away and back stays safe.
def test_fingerprint_is_none_for_a_missing_path(tmp_path):
    assert fingerprint(tmp_path, "nope.txt") is None
