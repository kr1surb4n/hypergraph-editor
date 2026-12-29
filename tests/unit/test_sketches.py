"""Drawing on the canvas: shapes, styles, lining up, and copying cards."""

import pytest
from workspace_shell_dpg.drawing import Area, Line, Words, draw_canvas
from workspace_shell_dpg.interaction import LEFT, CanvasInput
from workspace_shell_dpg.menu import add_note_command, align_command, color_command, group_command, relate_command, remove_command, style_command
from workspace_shell_dpg.session import CanvasSession
from workspace_shell_dpg.sketches import Sketch, by_hand, cut_area, drawn, hatching, lined_up, sketch_from, sketch_of, touches, unpacked


# Open an empty canvas with a mouse.
@pytest.fixture
def canvas(tmp_path):
    session = CanvasSession(tmp_path)
    yield session, CanvasInput(session)
    session.close()


# Draw something with a tool, from point to point, and give its card.
def draw(canvas, tool, *points, straight=False):
    session, pointer = canvas
    before = {card.placement_id for card in session.scene.cards}
    pointer.take_tool(tool)
    pointer.press(LEFT, *points[0], band=straight)
    for point in points[1:]:
        pointer.move(*point)
    pointer.release(LEFT, *points[-1])
    return next((card for card in session.scene.cards if card.placement_id not in before), None)


# Give the place of a card.
def box(card):
    return card.x, card.y, card.w, card.h


def test_shapes(canvas):
    session, pointer = canvas
    card = draw(canvas, "rectangle", (300, 200), (100, 100))
    assert box(card) == (100, 100, 200, 100) and sketch_of(card).shape == "rectangle" and card.selected
    # One shape for one choice of the tool; the pen stays.
    assert pointer.tool is None
    assert box(draw(canvas, "ellipse", (0, 0), (50, 20), straight=True)) == (0, 0, 50, 50)
    line = draw(canvas, "line", (0, 100), (100, 103), straight=True)
    assert line.h == 1 and line.w == pytest.approx(100, abs=0.1)
    stroke = draw(canvas, "pen", (0, 0), (10, 0), (20, 0), (30, 0), (30, 40))
    assert sketch_of(stroke).points == ((0, 0), (1, 0), (1, 1)) and pointer.tool == "pen"
    # A click without a way draws nothing.
    assert draw(canvas, "diamond", (5, 5), (6, 5)) is None
    session.undo()
    assert session.scene.find_card(stroke.placement_id) is None


# Everything is there again after closing, and what is damaged does no harm.
def test_saving(canvas):
    session, pointer = canvas
    pointer.style |= {"fill": "hatch", "line": "dashed", "width": 6.0, "rough": True}
    card = draw(canvas, "arrow", (10, 20), (210, 120))
    session.close()
    again = CanvasSession(session.folder)
    kept = again.scene.find_card(card.placement_id)
    assert box(kept) == box(card) and sketch_of(kept) == sketch_of(card) == Sketch("arrow", ((0, 0), (1, 1)), "hatch", 6.0, "dashed", True)
    again.close()
    assert sketch_from({"shape": "arrow", "points": "x", "width": "wide", "fill": 7}) == Sketch("arrow", ((0, 0), (1, 1)))
    assert sketch_from({"shape": "circle"}) is None and sketch_from({"shape": "pen", "points": [[float("nan"), 0], [5, 0], [0, 1]]}).points == ((1, 0), (0, 1))


# An empty shape is hit at its line only, so what lies in it can be used.
def test_touching(canvas):
    session, pointer = canvas
    session.run(add_note_command(150, 150, placement_id="note", w=120, h=80))
    card = draw(canvas, "rectangle", (100, 100), (500, 400))
    pointer.press(LEFT, 200, 190)
    pointer.release(LEFT, 200, 190)
    assert session.scene.selected_ids() == ["note"]
    pointer.press(LEFT, 101, 300)
    pointer.release(LEFT, 101, 300)
    assert session.scene.selected_ids() == [card.placement_id]
    session.run(style_command([card.placement_id], {"fill": "light"}))
    pointer.press(LEFT, 200, 190)
    pointer.release(LEFT, 200, 190)
    assert session.scene.selected_ids() == [card.placement_id]
    diagonal = Sketch("line", ((0, 0), (1, 1)))
    assert touches(diagonal, (0, 0, 100, 100), 52, 48, 1.0) and not touches(diagonal, (0, 0, 100, 100), 80, 20, 1.0)
    round_one = Sketch("ellipse", fill="full")
    assert touches(round_one, (0, 0, 100, 100), 50, 50, 1.0) and not touches(round_one, (0, 0, 100, 100), 4, 4, 1.0)


# A drawing is as small as it is, moves, and gets its corner back.
def test_resizing(canvas):
    session, pointer = canvas
    card = draw(canvas, "rectangle", (100, 100), (140, 130))
    pointer.press(LEFT, 139, 129)
    pointer.move(180, 170)
    pointer.release(LEFT, 180, 170)
    assert (card.w, card.h) == (pytest.approx(81, abs=1), pytest.approx(71, abs=1))


def test_eraser(canvas):
    session, pointer = canvas
    (session.folder / "a.txt").write_text("x")
    session.reload()
    pointer.cancel()
    one, other = draw(canvas, "line", (300, 0), (300, 100)), draw(canvas, "line", (400, 0), (400, 100))
    session.run(add_note_command(500, 0, placement_id="note", w=120, h=80))
    draw(canvas, "eraser", (250, 50), (300, 50), (350, 50), (400, 50), (450, 50), (550, 40))
    # Only drawings go, both in one step.
    assert session.scene.find_card(one.placement_id) is None and session.scene.find_card(other.placement_id) is None
    assert session.scene.find_card("note") is not None and session.scene.find_card("fs:a.txt") is not None
    session.undo()
    assert session.scene.find_card(one.placement_id) is not None and session.scene.find_card(other.placement_id) is not None


# An arrow from thing to thing asks to be a relation.
def test_sticking_arrow(canvas):
    session, pointer = canvas
    for number in range(2):
        session.run(add_note_command(number * 300, 0, placement_id=f"n{number}", w=120, h=80))
    assert draw(canvas, "arrow", (60, 40), (360, 40)) is None and pointer.wants_relation == ("n0", "n1")
    assert draw(canvas, "arrow", (60, 40), (60, 300)) is not None and pointer.wants_relation is None


def test_pictures(canvas):
    session, pointer = canvas
    card = draw(canvas, "rectangle", (100, 100), (300, 200))
    session.run(color_command([card.placement_id], "#ff0000"))

    # Give the shapes that are drawn without the marks of a chosen card.
    def ops():
        card.selected = False
        return draw_canvas(session, 1000, 800)

    assert [op.color for op in ops() if isinstance(op, Line)] == [(255, 0, 0, 255)] * 4 and not any(isinstance(op, Area) for op in ops())
    for style, check in (({"fill": "full"}, lambda seen: any(isinstance(op, Area) for op in seen)), ({"fill": "hatch"}, lambda seen: sum(isinstance(op, Line) for op in seen) > 15), ({"line": "dashed"}, lambda seen: sum(isinstance(op, Line) for op in seen) > 40)):
        assert session.run(style_command([card.placement_id], style)).ok and check(ops())
    session.run(style_command([card.placement_id], {"text": "Hello\nyou"}))
    assert [op.text for op in ops() if isinstance(op, Words)] == ["Hello", "you"]
    # Half out of the window nothing sticks out.
    session.camera.pan_x = -200
    for op in ops():
        if isinstance(op, Area):
            assert all(0 <= x <= 1000 for x, _y in op.points)


def test_geometry():
    square = [(0, 0), (10, 0), (10, 10), (0, 10), (0, 0)]
    assert sorted(cut_area(square[:4], (5, 5, 20, 20))) == [(5, 5), (5, 10), (10, 5), (10, 10)] and cut_area(square[:4], (50, 50, 60, 60)) == []
    assert len(hatching(square, 5)) == 3
    assert by_hand(square, "a", 2) == by_hand(square, "a", 2) != by_hand(square, "b", 2)
    assert drawn("line", [(0, 0), (0, 50)], {})[:4] == (0, 0, 1, 50)


def test_lining_up(canvas):
    boxes = {"a": (0, 0, 10, 10), "b": (100, 50, 20, 20), "c": (30, 200, 10, 40)}
    assert lined_up(boxes, "left") == {"a": (0, 0), "b": (-100, 0), "c": (-30, 0)}
    assert lined_up(boxes, "bottom")["a"] == (0, 230) and lined_up(boxes, "center")["a"] == (55, 0)
    assert lined_up(boxes, "across") == {"a": (0, 0), "c": (20, 0), "b": (0, 0)}
    session, _pointer = canvas
    for number in range(3):
        session.run(add_note_command(number * 200, number * 37, placement_id=f"n{number}", w=120, h=80))
    assert session.run(align_command(["n0", "n1", "n2"], "top")).ok
    assert {card.y for card in session.scene.cards} == {0}
    session.undo()
    assert [session.scene.find_card(f"n{number}").y for number in range(3)] == [0, 37, 74]


# Copies are new cards with the arrows between them, here or on another canvas.
def test_copying(canvas, tmp_path, tmp_path_factory):
    session, _pointer = canvas
    (tmp_path / "a.txt").write_text("x")
    session.reload()
    session.run(add_note_command(300, 0, placement_id="n0", w=120, h=80, note_text="one"))
    session.run(add_note_command(500, 0, placement_id="n1", w=120, h=80, note_text="two"))
    session.run(relate_command(["n0", "n1"], "before"))
    session.run(group_command(["n0", "n1"]))
    group = next(card for card in session.scene.cards if card.kind == "group")
    text = session.copy_cards([group.placement_id, "fs:a.txt"])
    assert len(unpacked(text)) == 4 and "a.txt" not in text
    for target in (session, CanvasSession(tmp_path_factory.mktemp("other"))):
        before = {card.placement_id for card in target.scene.cards}
        assert target.paste(text, (1000.0, 1000.0))
        new = [card for card in target.scene.cards if card.placement_id not in before]
        assert sorted(card.kind for card in new) == ["group", "note", "note", "relation"]
        notes = {card.placement_id: card.note_text for card in new if card.kind == "note"}
        relation, frame = next(card for card in new if card.ends), next(card for card in new if card.members)
        assert [notes[name] for name in relation.ends] == ["one", "two"] and set(frame.members) == set(notes)
        assert [card.placement_id for card in target.scene.cards if card.selected] == [frame.placement_id]
        target.undo()
        assert {card.placement_id for card in target.scene.cards} == before
    target.close()
    # Files alone cannot be copied, and other words become a note.
    assert session.copy_cards(["fs:a.txt"]) is None and "Copy file" in session.message
    assert session.paste("just words", (0.0, 0.0)) and session.scene.cards[-1].note_text == "just words"
    for broken in ('{"type": "hypergraph-cards", "cards": [{"kind": "file", "source_path": "/etc/passwd"}, {"x": "?"}, 5]}', '{"type": "hypergraph-cards"', ""):
        assert not session.paste(broken, (0.0, 0.0)) or session.scene.cards[-1].kind == "note"
    assert session.run(remove_command([session.scene.cards[-1].placement_id])).ok
