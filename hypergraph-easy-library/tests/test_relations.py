import uuid

import pytest

from hypergraph_easy.canvas import Canvas


def test_relation_is_an_element_between_two_nodes(tmp_path):
    (tmp_path / "a.txt").write_text("x")
    (tmp_path / "b.txt").write_text("x")
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    r = c.relate([c.element("a.txt").id, c.element("b.txt").id], "reads", 5.0, 6.0)
    assert r.kind == "relation"
    assert r.relation_kind == "reads"
    assert r.members == [c.element("a.txt").id, c.element("b.txt").id]
    assert r.uri == f"free:{r.id}"
    assert c.elements[r.id] is r
    assert c.relations() == [r]


def test_closed_box_can_be_an_endpoint(tmp_path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "a.txt").write_text("x")
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    r = c.relate([c.element("sub").id, c.element("a.txt").id], "contains", 0.0, 0.0)
    assert r.members[0] == c.element("sub").id
    assert c.element("sub").box["representation"] == "closed"


def test_a_relation_needs_at_least_two_members(tmp_path):
    (tmp_path / "a.txt").write_text("x")
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    with pytest.raises(ValueError, match="two"):
        c.relate([c.element("a.txt").id], "reads", 0.0, 0.0)
