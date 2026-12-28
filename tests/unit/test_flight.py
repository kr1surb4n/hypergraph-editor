"""Flying: where things appear, what a click meets, and how the eye moves. No window needed."""

import math

import pytest
from hypergraph_library.whole import Joined, Named, Whole
from workspace_shell_dpg.drawing import Ball, Line, Words
from workspace_shell_dpg.flight import Eye, Flight

SIZE = (800, 600)


# Three things in a row, a relation between the first two, and a group of all.
@pytest.fixture
def flight():
    things = {name: Named(name.upper(), kind) for name, kind in (("a", "file"), ("b", "folder"), ("c", "note"))}
    whole = Whole(things, {"r": Joined("uses", "relation", ("a", "b")), "g": Joined("All", "group", ("a", "b", "c"))})
    flight = Flight()
    flight.show(whole, {"a": (-2, 0, 0), "b": (0, 0, 0), "c": (2, 0, 0), "g": (0, 1, 0)}, 0)
    flight.see_all(*SIZE)
    return flight


# Say where a thing is drawn.
def where(flight, name):
    flight.draw(*SIZE)
    return next((x, y) for x, y, _r, _depth, one in flight.seen if one == name)


# The middle of what is looked at is the middle of the picture; near things are bigger.
def test_eye():
    eye = Eye(far=10.0)
    x, y, depth = eye.see((0.0, 0.0, 0.0), *SIZE)
    assert (x, y) == (400, 300) and depth == pytest.approx(10)
    right, up = eye.see((1.0, 0.0, 0.0), *SIZE), eye.see((0.0, 1.0, 0.0), *SIZE)
    assert right[0] > 400 and right[1] == pytest.approx(300) and up[1] < 300 and up[0] == pytest.approx(400)
    eye.turn(math.pi / 2, 0)
    assert eye.see((1.0, 0.0, 0.0), *SIZE)[0] == pytest.approx(400)
    # Looking straight down is allowed, turning over is not.
    eye.turn(0, 100)
    assert abs(eye.tilt) < math.pi / 2


# Everything is in sight at the beginning, with a line for the relation and a knot for the group.
def test_everything(flight):
    shapes = flight.draw(*SIZE)
    assert len([one for one in shapes if isinstance(one, Ball)]) == 4 and len([one for one in shapes if isinstance(one, Line)]) == 4
    assert all(0 < x < 800 and 0 < y < 600 for x, y, *_ in flight.seen)
    assert {"A", "B", "C", "All"} <= {one.text for one in shapes if isinstance(one, Words)}


# A click chooses what is under it, the nearest first; beside everything it chooses nothing.
def test_choose(flight):
    flight.press(*where(flight, "b"))
    flight.release(*where(flight, "b"))
    assert flight.chosen == "b" and flight.beside == {"a", "b", "c", "r", "g"}
    assert "B" in flight.status() and "2 relations" in flight.status()
    # The word of a chosen relation is told.
    assert "uses" in {one.text for one in flight.draw(*SIZE) if isinstance(one, Words)}
    flight.press(5, 5), flight.release(5, 5)
    assert flight.chosen is None
    eye = flight.eye
    eye.turn(math.pi / 2, 0)
    flight.draw(*SIZE)
    # Seen from the side all three lie behind each other.
    nearest = min((one for one in flight.seen if one[4] in "abc"), key=lambda one: one[3])
    assert flight.at(400, nearest[1]) == nearest[4]


# Dragging turns and chooses nothing; the wheel comes nearer; the keys fly.
def test_moving(flight):
    before = where(flight, "a")
    flight.press(400, 300), flight.move(500, 300), flight.release(500, 300)
    assert flight.chosen is None and where(flight, "a") != before
    far = flight.eye.far
    flight.wheel(True)
    assert flight.eye.far < far
    middle = list(flight.eye.middle)
    flight.fly({"forward"}, 0.5)
    assert flight.eye.middle != middle and all(map(math.isfinite, flight.eye.middle))
    for _ in range(500):
        flight.wheel(True)
    flight.draw(*SIZE)
    for _ in range(1000):
        flight.wheel(False)
    assert len(flight.draw(*SIZE)) and math.isfinite(flight.eye.far)


# Flying to a thing takes a moment and ends there.
def test_look_at(flight):
    flight.look_at("c")
    steps = 0
    while flight.tick(0.05):
        steps += 1
    assert 3 < steps < 40 and flight.chosen == "c" and where(flight, "c") == pytest.approx((400, 300), abs=1)


# What lies behind the eye is not drawn, and a line that comes from there ends at the eye.
def test_behind(flight):
    flight.eye.middle, flight.eye.far = [1.0, 0.0, 0.0], 0.5
    flight.eye.turn(math.pi / 2, 0)
    for shape in flight.draw(*SIZE):
        numbers = [getattr(shape, name) for name in ("x", "y", "x1", "y1", "x2", "y2") if hasattr(shape, name)]
        assert all(math.isfinite(one) and abs(one) < 1e6 for one in numbers)


# A new answer keeps the view and the choice, as long as the thing is there.
def test_new_answer(flight):
    flight.chosen = "a"
    flight.eye.turn(0.3, 0.1)
    turned = flight.eye.around
    flight.show(Whole({"a": Named("A", "file"), "z": Named("Z", "file")}, {"r": Joined("x", "relation", ("a", "z"))}), {"a": (0, 0, 0), "z": (1, 0, 0)}, 3)
    assert flight.chosen == "a" and flight.eye.around == turned and flight.beside == {"a", "z", "r"}
    flight.chosen = None
    assert "3 left out" in flight.status()


# Without anything it says so and can still be used.
def test_nothing():
    flight = Flight()
    assert "Arranging" in flight.status() and flight.draw(*SIZE) == []
    flight.show(Whole({}, {}), {}, 0)
    flight.see_all(*SIZE), flight.press(1, 1), flight.release(1, 1), flight.wheel(True)
    assert "No relations" in flight.status() and flight.draw(*SIZE) == [] and flight.entries() == []
