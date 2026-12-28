"""Named relations: writing, changing, saving, and finding them again in the folders below."""

import json

import pytest

from workspace_shell_dpg.menu import (
    add_link_command,
    add_note_command,
    collapse_command,
    group_command,
    hide_command,
    label_command,
    move_command,
    relate_command,
    remove_command,
    to_edge_command,
    turn_relation_command,
)
from workspace_shell_dpg.persistence import load_shell_canvas, read_document
from workspace_shell_dpg.session import CanvasSession


# Put notes a, b and c in a row, far from the files.
@pytest.fixture
def notes(session):
    for index, name in enumerate("abc"):
        session.run(add_note_command(1000 + 400 * index, 0, placement_id=name, w=200, h=100, label=name, note_text=name))
    return session


# Relate cards and give back the new relation.
def relate(session, *ends, label="implements"):
    result = session.run(relate_command(list(ends), label))
    assert result.ok, result.reason
    return next(card for card in reversed(session.scene.cards) if card.kind == "relation")


# List the ids that are visible.
def drawn(session):
    return [placed.card.placement_id for placed in session.scene.layout()]


# Give the middle of a card.
def middle(session, name):
    x, y, w, h = session.scene.bounds(name)
    return (x + w / 2, y + h / 2)


# ---- writing and changing ----


# The word stands halfway between the two cards.
def test_a_relation_lies_between_its_ends(notes):
    relation = relate(notes, "a", "b")
    assert relation.ends == ("a", "b")
    assert middle(notes, relation.placement_id) == pytest.approx((1300, 50))


# Three cards make one relation, not three.
def test_three_ends_are_one_relation(notes):
    relation = relate(notes, "a", "b", "c")
    assert relation.ends == ("a", "b", "c")
    assert sum(card.kind == "relation" for card in notes.scene.cards) == 1


# Senseless relations are refused with a reason.
@pytest.mark.parametrize("ends, label", [(["a"], "x"), (["a", "a"], "x"), (["a", "b"], "  "), (["a", "nobody"], "x")])
def test_senseless_relations_are_refused(notes, ends, label):
    before = len(notes.scene.cards)
    assert not notes.run(relate_command(ends, label)).ok
    assert len(notes.scene.cards) == before


# A relation can point at a relation: "c explains (a implements b)".
def test_a_relation_to_a_relation(notes):
    inner = relate(notes, "a", "b").placement_id
    outer = relate(notes, "c", inner, label="explains").placement_id
    top = relate(notes, outer, "a", label="refutes").placement_id
    assert drawn(notes)[-3:] == [inner, outer, top]
    assert notes.scene.depth(top) == 3
    assert notes.relation_list()[1].sentence() == "c — explains → (a — implements → b)"
    # All three words land exactly where they are dragged to, whatever the order of choosing.
    before = [middle(notes, name) for name in (top, outer, inner)]
    notes.run(move_command([top, inner, outer], 30, 40))
    for name, (x, y) in zip((top, outer, inner), before):
        assert middle(notes, name) == pytest.approx((x + 30, y + 40))


# What is built on a relation goes with it, hides with it and comes back with it.
def test_relations_built_on_relations_go_together(notes):
    inner = relate(notes, "a", "b").placement_id
    outer = relate(notes, "c", inner).placement_id
    notes.run(hide_command(["b"]))
    assert not {inner, outer} & set(drawn(notes))
    notes.undo()
    notes.run(remove_command(["b"]))
    assert not {inner, outer} & {card.placement_id for card in notes.scene.cards}
    notes.undo()
    assert {inner, outer} <= set(drawn(notes))


# Relations in a circle cannot be shown, but they are kept in the file.
def test_a_circle_is_kept_aside(notes, world):
    relate(notes, "a", "b")
    notes.flush()
    path = world / ".canvas" / "shell_canvas.json"
    document = json.loads(path.read_text())
    circle = [{"placement_id": one, "label": "x", "ends": [other, "a"], "x": 0, "y": 0, "w": 9, "h": 9} for one, other in ("pq", "qp")]
    document["relations"] += circle
    path.write_text(json.dumps(document))
    again = CanvasSession(world)
    assert len(again.relation_list()) == 1
    again.run(move_command(["a"], 1, 0))
    again.flush()
    assert [record for record in json.loads(path.read_text())["relations"] if record["placement_id"] in "pq"] == circle


# From above, a relation on a relation shows below too.
def test_a_relation_to_a_relation_from_above(below, world):
    inner = next(card for card in below.scene.cards if card.ends)
    relate(below, inner.ends[0], inner.placement_id, label="proves")
    # The order in the file must not matter.
    below.scene.cards.append(below.scene.cards.pop(below.scene.cards.index(inner)))
    below.enter(world / "sub")
    assert sorted(card.label for card in below.scene.inherited) == ["explains", "proves"]
    assert {card.placement_id for card in below.scene.inherited} <= set(drawn(below))
    # It has no lasting name here, so nothing new can be built on it from below.
    assert not below.run(relate_command([below.scene.inherited[0].placement_id, "idea"], "x")).ok


# The word follows its cards, and a dragged word lands exactly where it was dropped.
def test_moving(notes):
    name = relate(notes, "a", "b").placement_id
    notes.run(move_command(["a", "b"], 10, 20))
    assert middle(notes, name) == pytest.approx((1310, 70))
    notes.run(move_command([name], 0, 60))
    assert middle(notes, name) == pytest.approx((1310, 130))
    # Moving one card and the word together moves the word by the same distance, not more.
    notes.run(move_command(["a", name], -40, 0))
    assert middle(notes, name) == pytest.approx((1270, 130))


# While dragging, the word is already where it will land.
def test_drag_preview_matches_the_result(notes):
    name = relate(notes, "a", "b").placement_id
    for moving in (["a"], [name], ["a", name], ["a", "b", name]):
        for one in moving:
            notes.scene.set_drag_preview(one, 30, 50)
        preview = middle(notes, name)
        notes.scene.clear_drag_preview()
        notes.run(move_command(moving, 30, 50))
        assert middle(notes, name) == pytest.approx(preview)


# Two relations between the same cards do not cover each other, nor a card.
def test_words_do_not_cover_each_other(session, world):
    for number in range(4):
        relate(session, "fs:a.txt", "fs:sub", label=f"has something to do with {number}")
    boxes = [(p.x, p.y, p.x + p.w, p.y + p.h) for p in session.scene.layout()]
    for i, a in enumerate(boxes):
        for b in boxes[i + 1 :]:
            assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]


# A longer word gets a longer label, and the subject can be changed.
def test_rename_and_turn_around(notes):
    relation = relate(notes, "a", "b", "c", label="is")
    short = relation.w
    notes.run(label_command(relation.placement_id, "was derived from"))
    assert relation.label == "was derived from" and relation.w > short
    notes.run(turn_relation_command(relation.placement_id))
    assert relation.ends == ("b", "c", "a")


# Removing a card takes its relations along, and one undo brings both back.
def test_removing_a_card(notes):
    pair, three = relate(notes, "a", "b").placement_id, relate(notes, "a", "b", "c").placement_id
    notes.run(remove_command(["a"]))
    assert notes.scene.find_card(pair) is None
    assert notes.scene.card_by_id(three).ends == ("b", "c")
    notes.undo()
    assert notes.scene.card_by_id(pair).ends == ("a", "b")
    assert notes.scene.card_by_id(three).ends == ("a", "b", "c")


# Hiding or folding away an end hides the relation without losing it.
def test_hidden_and_folded_ends(notes):
    name = relate(notes, "a", "b").placement_id
    notes.run(hide_command(["a"]))
    assert name not in drawn(notes)
    notes.undo()
    assert name in drawn(notes)
    notes.run(group_command(["b", "c"], group_id="g"))
    notes.run(collapse_command("g", True))
    assert name not in drawn(notes)
    notes.run(collapse_command("g", False))
    assert name in drawn(notes)


# A relation follows its ends, so it is never put into a group itself.
def test_relations_stay_out_of_groups(notes):
    name = relate(notes, "a", "b").placement_id
    assert not notes.run(group_command(["a", name], group_id="g")).ok
    assert notes.run(group_command(["a", name, "b"], group_id="g")).ok
    assert notes.scene.card_by_id("g").members == ("a", "b")


# A relation lies with its highest end and does not get in the way of "to the top".
def test_levels(notes):
    name = relate(notes, "a", "b").placement_id
    assert notes.run(to_edge_command(["a"], top=True)).ok
    assert notes.scene.level(name) == notes.scene.level("a") == 1
    assert not notes.run(to_edge_command(["a"], top=True)).ok
    assert drawn(notes)[-1] == name


# ---- saving ----


# A relation survives closing, with where its word was dragged and fields a newer version added.
def test_saving(notes, world):
    name = relate(notes, "a", "b").placement_id
    notes.run(move_command([name], 5, 70))
    notes.flush()
    path = world / ".canvas" / "shell_canvas.json"
    document = read_document(world)
    assert [record["ends"] for record in document["relations"]] == [["a", "b"]]
    assert all(card["kind"] != "relation" for card in document["cards"])
    document["relations"][0]["strength"] = 3
    document["relations"].append({"placement_id": "strange"})
    # As a canvas from before the library, in one file.
    path.write_text(json.dumps(document))
    (path.parent / "hypergraph.json").unlink()

    again = CanvasSession(world)
    assert middle(again, name) == pytest.approx((1305, 120))
    again.run(move_command(["a"], 1, 0))
    again.flush()
    records = read_document(world)["relations"]
    assert records[0]["strength"] == 3 and records[1] == {"placement_id": "strange"}


# A renamed file keeps its relations; a vanished one gets them back when it returns.
def test_files_that_move_on_disk(session, world):
    name = relate(session, "fs:a.txt", "fs:sub").placement_id
    session.flush()
    (world / "a.txt").rename(world / "b.txt")
    session.reload()
    assert session.scene.card_by_id(name).ends == ("fs:b.txt", "fs:sub")
    session.run(move_command(["fs:sub"], 1, 0))
    session.flush()
    away = world.parent / "b.txt"
    (world / "b.txt").rename(away)
    session.reload()
    assert name not in drawn(session)
    assert "not found" in session.relation_list()[0].sentence()
    session.run(move_command(["fs:sub"], 1, 0))
    session.flush()
    away.rename(world / "b.txt")
    session.reload()
    assert name in drawn(session)


# ---- from the folders above ----


# In world, link two things that live in world/sub and relate the links.
@pytest.fixture
def below(session, world):
    sub = CanvasSession(world / "sub")
    sub.run(add_note_command(500, 0, placement_id="idea", label="Idea"))
    sub.flush()
    for name, x in (("fs:inner.txt", 1000), ("idea", 1500)):
        source = session.canvas_of((world / "sub").resolve()).card_by_id(name)
        session.run(add_link_command(source, "sub", name, x, 500))
    links = [card.placement_id for card in session.scene.cards if card.proxy is not None]
    relate(session, *links, label="explains")
    return session


# A relation written above shows below, where both its ends are at home.
def test_a_relation_shows_in_the_folder_below(below, world):
    assert below.enter(world / "sub")
    (relation,) = below.scene.inherited
    assert (relation.label, relation.ends) == ("explains", ("fs:inner.txt", "idea"))
    assert relation.written_in == str(world.resolve())
    assert relation.placement_id in drawn(below)


# It is stored once: the folder below never saves it.
def test_it_is_not_copied(below, world):
    below.enter(world / "sub")
    below.run(move_command(["idea"], 5, 0))
    below.flush()
    assert not load_shell_canvas(world / "sub").scene.find_card(below.scene.inherited[0].placement_id)
    assert json.loads((world / "sub" / ".canvas" / "shell_canvas.json").read_text()).get("relations") == []


# From below it cannot be changed, and the reason says where to go.
def test_it_is_changed_where_it_was_written(below, world):
    below.enter(world / "sub")
    name = below.scene.inherited[0].placement_id
    for command in (remove_command([name]), label_command(name, "x"), move_command([name], 5, 5), turn_relation_command(name)):
        result = below.run(command)
        assert not result.ok and "world" in result.reason


# Taking an end away below hides it there, and undo shows it again.
def test_it_needs_all_its_ends(below, world):
    below.enter(world / "sub")
    below.run(remove_command(["idea"]))
    assert below.scene.inherited == []
    below.undo()
    assert len(below.scene.inherited) == 1


# A look through a portal shows it too, at once, also before anything was saved.
def test_it_shows_through_a_portal(below, world, add_portal):
    look = below.look_inside(add_portal(below, "sub"))
    assert [card.label for card in look.scene.inherited] == ["explains"]
    below.run(remove_command([card.placement_id for card in below.scene.cards if card.kind == "relation"]))
    assert below.look_inside(below.scene.card_by_id("p1")).scene.inherited == []


# A damaged canvas above must not stop a folder from opening.
def test_a_damaged_parent_is_ignored(world):
    (world / ".canvas").mkdir()
    (world / ".canvas" / "shell_canvas.json").write_text("{ broken")
    session = CanvasSession(world / "sub")
    assert session.scene.inherited == [] and session.message == ""


# ---- the list ----


# The list says whole sentences and can be narrowed to one card.
def test_the_list(notes):
    relate(notes, "a", "b")
    relate(notes, "b", "c", "a", label="uses")
    assert [entry.sentence() for entry in notes.relation_list()] == ["a — implements → b", "b — uses → c, a"]
    assert [entry.label for entry in notes.relation_list(notes.scene.card_by_id("c"))] == ["uses"]


# Relations from above are listed even when only one end is here, and a click goes there.
def test_a_relation_with_one_end_here_is_listed(below, world):
    link = next(card.placement_id for card in below.scene.cards if card.proxy is not None)
    relate(below, link, "fs:a.txt", label="needs")
    below.enter(world / "sub")
    assert [(card.label, len(card.away)) for card in below.scene.inherited] == [("explains", 0), ("needs", 1)]
    entries = {entry.label: entry for entry in below.relation_list()}
    assert "from world" in entries["needs"].sentence(below.folder)
    below.show_relation(entries["explains"], 800, 600)
    assert below.folder == (world / "sub").resolve()
    # It shows its half as a tag here, and from there the way leads to where it was written.
    below.show_relation(entries["needs"], 800, 600)
    (tag,) = below.scene.selected_ids()
    assert below.folder == (world / "sub").resolve() and below.scene.card_by_id(tag).away
    below.go_home_of(below.scene.card_by_id(tag), 800, 600)
    assert below.folder == world.resolve()
    (chosen,) = below.scene.selected_ids()
    assert below.scene.card_by_id(chosen).label == "needs"
    assert below.camera.world_to_screen(*middle(below, chosen)) == pytest.approx((400, 300))


# Going to a hidden relation explains why there is nothing to see.
def test_showing_a_hidden_relation(notes):
    relate(notes, "a", "b")
    notes.run(hide_command(["a"]))
    notes.show_relation(notes.relation_list()[0], 800, 600)
    assert "hidden" in notes.message
