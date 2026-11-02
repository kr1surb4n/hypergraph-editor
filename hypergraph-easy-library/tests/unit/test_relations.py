"""Unit tier: relations and the ancestor chain. Covers R10 (a relation is an element with two or more members), R11 (visible only where all members are visible) and R12 (the ancestor chain stops at the plateau)."""

import uuid

import pytest

from hypergraph_easy.canvas import Canvas


# R10: a relation is an element with two or more members.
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


# R10: a closed box can be an endpoint of a relation.
def test_closed_box_can_be_an_endpoint(tmp_path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "a.txt").write_text("x")
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    r = c.relate([c.element("sub").id, c.element("a.txt").id], "contains", 0.0, 0.0)
    assert r.members[0] == c.element("sub").id
    assert c.element("sub").box["representation"] == "closed"


# R10: a relation needs at least two members.
def test_a_relation_needs_at_least_two_members(tmp_path):
    (tmp_path / "a.txt").write_text("x")
    c = Canvas.build(tmp_path, canvas_id=str(uuid.uuid4()))
    with pytest.raises(ValueError, match="two"):
        c.relate([c.element("a.txt").id], "reads", 0.0, 0.0)


# R11: a relation drawn on the parent is visible in the child.
def test_relation_drawn_on_parent_is_visible_in_child(tmp_path):
    from hypergraph_easy.store import load, save

    plateau = tmp_path
    (plateau / ".canvas").mkdir()
    child = plateau / "child"
    child.mkdir()
    (child / "a.txt").write_text("x")
    (child / "b.txt").write_text("x")
    parent = Canvas.build(plateau, canvas_id=str(uuid.uuid4()))
    parent.open(parent.element("child").id)
    a = next(e for e in parent.visible().values() if e.uri == "a.txt")
    b = next(e for e in parent.visible().values() if e.uri == "b.txt")
    parent.relate([a.id, b.id], "reads", 0.0, 0.0)
    save(parent)
    assert [r.relation_kind for r in load(child).visible_relations(plateau)] == ["reads"]


# R11: a relation with a member outside the visible world is not visible.
def test_relation_with_a_member_outside_the_visible_world_is_not_visible(tmp_path):
    from hypergraph_easy.store import load, save

    plateau = tmp_path / "plateau"
    (plateau / ".canvas").mkdir(parents=True)
    child = plateau / "child"
    child.mkdir()
    (child / "a.txt").write_text("x")
    parent = Canvas.build(plateau, canvas_id=str(uuid.uuid4()))
    note = parent.add_note("only on the parent", 0.0, 0.0)
    parent.relate([note.id, parent.element("child").id], "uses", 0.0, 0.0)
    save(parent)
    assert load(child).visible_relations(plateau) == []


# R12: the ancestor chain lists only canvases up to the plateau.
def test_chain_lists_only_canvases_up_to_the_plateau(tmp_path):
    from hypergraph_easy.canvas import ancestor_chain

    plateau = tmp_path / "plateau"
    (plateau / ".canvas").mkdir(parents=True)
    mid = plateau / "mid"
    (mid / ".canvas").mkdir(parents=True)
    deep = mid / "deep"
    deep.mkdir()
    assert ancestor_chain(deep, plateau) == [mid.resolve(), plateau.resolve()]


# R12: a folder outside the plateau has no ancestor chain.
def test_folder_outside_the_plateau_has_no_chain(tmp_path):
    from hypergraph_easy.canvas import ancestor_chain

    plateau = tmp_path / "plateau"
    plateau.mkdir()
    other = tmp_path / "other"
    other.mkdir()
    assert ancestor_chain(other, plateau) == []
