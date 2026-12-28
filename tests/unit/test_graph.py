"""The graph perspective: the same cards, shown by what they have to do with each other."""

import itertools
import random
import time

import pytest

from workspace_shell_dpg.graph import arrange
from workspace_shell_dpg.interaction import LEFT, CanvasInput
from workspace_shell_dpg.menu import (
    add_note_command,
    build_canvas_menu,
    build_context_menu,
    collapse_command,
    group_command,
    hide_command,
    level_command,
    move_command,
    relate_command,
    remove_command,
    tidy_graph_command,
)
from workspace_shell_dpg.session import CanvasSession

THING, WORD = (180.0, 80.0), (70.0, 20.0)


# Arrange relations given as name -> ends.
def arranged(ends, extra=()):
    things = {name for one in ends.values() for name in one if name not in ends} | set(extra)
    sizes = {**dict.fromkeys(things, THING), **dict.fromkeys(ends, WORD)}
    places = arrange(ends, sizes)
    return {name: (*places[name], *sizes[name]) for name in sizes}


# Check that no two boxes cover each other.
def assert_apart(boxes):
    for (one, a), (two, b) in itertools.combinations(boxes.items(), 2):
        assert not (a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]), (one, two)


# ---- arranging ----


# Every relation reads from left to right: the subject, the word, the objects.
def test_left_to_right():
    ends = {"r1": ("a", "b"), "r2": ("b", "c", "d"), "r3": ("a", "d")}
    boxes = arranged(ends)
    assert_apart(boxes)
    for word, (subject, *objects) in ends.items():
        assert boxes[subject][0] + THING[0] < boxes[word][0]
        assert all(boxes[word][0] + WORD[0] < boxes[name][0] for name in objects)


# Relations in a circle still get a word between the two things and no overlap.
def test_circles_are_arranged_too():
    boxes = arranged({"r1": ("a", "b"), "r2": ("b", "a"), "r3": ("b", "c"), "r4": ("c", "a")})
    assert_apart(boxes)
    for word in ("r1", "r2"):
        assert boxes["a"][0] + THING[0] < boxes[word][0] < boxes["b"][0]


# A relation about a relation stands beside it.
def test_a_relation_as_an_end():
    boxes = arranged({"r1": ("a", "b"), "r2": ("c", "r1")})
    assert_apart(boxes)
    assert boxes["c"][0] < boxes["r2"][0] < boxes["r1"][0] < boxes["b"][0]


# The same relations give the same picture, whatever the order they come in. What is apart stays apart.
def test_always_the_same_picture():
    ends = {"r1": ("a", "b"), "r2": ("c", "d"), "r3": ("d", "e", "f"), "r4": ("f", "c")}
    boxes = arranged(ends, extra=("alone",))
    assert_apart(boxes)
    assert boxes == arranged(dict(reversed(ends.items())), extra=("alone",))
    assert arrange({}, {}) == {}


# A big net is arranged without a noticeable wait.
def test_a_big_net_is_quick():
    pick = random.Random(1)
    ends = {f"r{i}": tuple(f"t{one}" for one in pick.sample(range(700), 3)) for i in range(1000)}
    started = time.perf_counter()
    boxes = arranged(ends)
    # This took three seconds while every long arrow had its own passage.
    assert time.perf_counter() - started < 1.5
    assert_apart(dict(list(boxes.items())[:300]))


# ---- the perspective ----


# Notes a, b, c and d; "a implements b" and "b explains c"; d has no relation.
@pytest.fixture
def related(session):
    for index, name in enumerate("abcd"):
        session.run(add_note_command(1000 + 300 * index, 0, placement_id=name, w=200, h=100, label=name, note_text=name))
    session.run(relate_command(["a", "b"], "implements"))
    session.run(relate_command(["b", "c"], "explains"))
    return session


# List the names of the visible things, without the words between them.
def things(session):
    return sorted(placed.card.placement_id for placed in session.scene.layout() if placed.card.ends is None)


# Give the place of a card in the perspective that is shown.
def place(session, name):
    return session.scene.bounds(name)[:2]


# Only what has a relation is shown, each perspective keeps its own view, and nothing is saved.
def test_switching(related, world):
    related.flush()
    before = (world / ".canvas" / "shell_canvas.json").read_text()
    related.camera.pan_x = 77
    related.set_perspective("graph")
    assert things(related) == ["a", "b", "c"] and related.wants_fit
    assert place(related, "a")[0] < place(related, "b")[0] < place(related, "c")[0]
    related.camera.zoom = 0.5
    related.set_perspective("canvas")
    assert (related.camera.pan_x, related.camera.zoom) == (77, 1.0) and "d" in things(related)
    related.set_perspective("graph")
    assert related.camera.zoom == 0.5
    related.flush()
    assert (world / ".canvas" / "shell_canvas.json").read_text() == before


# The graph also shows what lies in a folded group, but nothing that is hidden.
def test_folded_and_hidden(related):
    related.run(group_command(["a", "d"], group_id="g"))
    related.run(collapse_command("g", True))
    related.run(hide_command(["c"]))
    related.set_perspective("graph")
    assert things(related) == ["a", "b"]


# Dragging in the graph leaves the canvas as it is, is saved, undone and tidied up.
def test_moving_in_the_graph(related, world):
    on_canvas = place(related, "a")
    related.set_perspective("graph")
    natural = place(related, "a")
    word = next(card.placement_id for card in related.scene.cards if card.ends == ("a", "b"))
    beside = place(related, word)
    related.run(move_command(["a"], -50, 300))
    assert place(related, "a") == (natural[0] - 50, natural[1] + 300)
    # The word follows halfway, and can be moved by itself too.
    assert place(related, word) == pytest.approx((beside[0] - 25, beside[1] + 150))
    related.run(move_command([word], 5, 7))
    assert place(related, word) == pytest.approx((beside[0] - 20, beside[1] + 157))
    related.flush()
    again = CanvasSession(world)
    assert place(again, "a") == on_canvas
    again.set_perspective("graph")
    assert place(again, "a") == (natural[0] - 50, natural[1] + 300)
    assert place(again, word) == pytest.approx((beside[0] - 20, beside[1] + 157))
    again.run(tidy_graph_command())
    assert place(again, "a") == natural and place(again, word) == beside
    again.undo()
    assert place(again, "a") != natural
    again.run(tidy_graph_command())
    assert "tidy" in again.run(tidy_graph_command()).reason


# Moving on the canvas changes nothing in the graph.
def test_moving_on_the_canvas(related):
    related.set_perspective("graph")
    before = place(related, "a")
    related.set_perspective("canvas")
    related.run(move_command(["a"], 500, 500))
    related.set_perspective("graph")
    assert place(related, "a") == before


# The mouse works as on the canvas: drag a card, and its word follows halfway.
def test_dragging_with_the_mouse(related):
    related.set_perspective("graph")
    pointer = CanvasInput(related)
    x, y = place(related, "a")
    word = next(card.placement_id for card in related.scene.cards if card.ends == ("a", "b"))
    beside = place(related, word)
    pointer.press(LEFT, x + 20, y + 20)
    pointer.move(x + 20, y + 120)
    assert place(related, "a") == (x, y + 100)
    assert place(related, word) == pytest.approx((beside[0], beside[1] + 50))
    pointer.release(LEFT, x + 20, y + 120)
    assert place(related, "a") == (x, y + 100)
    # The corner is no resize handle here: it drags like the rest.
    pointer.press(LEFT, x + 175, y + 175)
    pointer.move(x + 175, y + 195)
    assert place(related, "a") == (x, y + 120)


# What belongs to the canvas is refused with a reason, and the menus do not offer it.
def test_canvas_things_are_refused(related):
    related.set_perspective("graph")
    for command in (level_command(["a"], 1), group_command(["a", "b"]), add_note_command(0, 0)):
        result = related.run(command)
        assert not result.ok and "canvas" in result.reason
    menu = build_context_menu(related.scene.card_by_id("a"), related.registry, selected=["a", "b"], group="G", perspective="graph")
    offered = {item.id for section in menu.sections for item in section.items}
    assert not offered & {"level", "group", "leave_group"} and {"relate", "hide", "edit_note"} <= offered
    canvas = [item.id for item in build_canvas_menu(0, 0, perspective="graph").sections[0].items]
    assert "tidy" in canvas and "add_note" not in canvas
    assert "tidy" not in [item.id for item in build_canvas_menu(0, 0).sections[0].items]


# A relation written in the graph gets a free place on the canvas, as if it was written there.
def test_relating_in_the_graph(related):
    related.set_perspective("graph")
    assert related.run(relate_command(["a", "c"], "needs")).ok
    word = related.scene.cards[-1]
    related.set_perspective("canvas")
    x, y, w, h = related.scene.bounds(word.placement_id)
    b = related.scene.bounds("b")
    assert not (x < b[0] + b[2] and b[0] < x + w and y < b[1] + b[3] and b[1] < y + h)


# What cannot be seen is not chosen, or Delete would remove it unseen.
def test_only_visible_things_stay_chosen(related):
    from workspace_shell_dpg.hittest import select_many

    select_many(related.scene, ["d", "a"])
    related.set_perspective("graph")
    assert related.scene.selected_ids() == ["a"]
    word = next(card.placement_id for card in related.scene.cards if card.ends == ("a", "b"))
    related.run(remove_command([word]))
    assert related.scene.selected_ids() == []


# The perspective belongs to the window: it stays when another folder is opened.
def test_it_stays_in_other_folders(related, world):
    related.set_perspective("graph")
    related.enter(world / "sub")
    assert related.scene.perspective == "graph" and things(related) == []
    related.go_to(0)
    assert things(related) == ["a", "b", "c"]


# Find goes to a thing in the graph, and says so when it has no relation.
def test_finding_in_the_graph(related):
    related.run(group_command(["a", "d"], group_id="g"))
    related.run(collapse_command("g", True))
    related.set_perspective("graph")
    assert [target for shown, _words, target in related.card_list() if shown.startswith("a ")] == ["a"]
    related.jump_to("a", 800, 600)
    assert related.scene.selected_ids() == ["a"] and not related.wants_fit
    related.jump_to("d", 800, 600)
    assert "no relation" in related.message


# The most connected things come first; relations count for things and for other relations.
def test_most_connected(related):
    word = next(card.placement_id for card in related.scene.cards if card.ends == ("a", "b"))
    related.run(relate_command(["d", word], "proves"))
    found = related.most_connected()
    assert found[0] == ("b — 2 relations", "b")
    assert ("(a — implements → b) — 1 relation", word) in found
    assert not any(target.startswith("fs:") for _shown, target in found)
