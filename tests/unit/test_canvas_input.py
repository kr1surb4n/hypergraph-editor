"""Mouse and wheel on the canvas, without a window."""

import pytest

from workspace_shell_dpg.interaction import CanvasInput
from workspace_shell_dpg.menu import add_note_command, set_portal_projection_command

LEFT, RIGHT, MIDDLE = 0, 1, 2


# A canvas with a.txt at (50,50), sub at (270,50) and a note at (600,50).
@pytest.fixture
def canvas(session):
    session.run(add_note_command(600, 50, placement_id="n", w=160, h=80))
    return session, CanvasInput(session)


# Press, move and release in one go.
def drag(pointer, start, end, button=LEFT):
    pointer.press(button, *start)
    pointer.move(*end)
    pointer.release(button, *end)


# Ctrl+click adds cards; dragging one of them moves them all, as one step.
def test_dragging_a_selection_moves_all_of_it(canvas):
    session, pointer = canvas
    pointer.press(LEFT, 60, 60)
    pointer.release(LEFT, 60, 60)
    pointer.press(LEFT, 610, 60, adding=True)
    pointer.release(LEFT, 610, 60)
    assert session.scene.selected_ids() == ["fs:a.txt", "n"]
    drag(pointer, (60, 60), (80, 90))
    assert (session.scene.card_by_id("fs:a.txt").x, session.scene.card_by_id("n").x) == (70, 620)
    session.undo()
    assert (session.scene.card_by_id("fs:a.txt").x, session.scene.card_by_id("n").x) == (50, 600)


# A plain click on one of several selected cards chooses just that one.
def test_plain_click_narrows_the_selection(canvas):
    session, pointer = canvas
    pointer.press(LEFT, 60, 60)
    pointer.release(LEFT, 60, 60)
    pointer.press(LEFT, 610, 60, adding=True)
    pointer.release(LEFT, 610, 60)
    pointer.press(LEFT, 610, 60)
    pointer.release(LEFT, 610, 60)
    assert session.scene.selected_ids() == ["n"]


# The right button on a selected card keeps the selection for the menu.
def test_right_click_keeps_a_selection_it_hits(canvas):
    session, pointer = canvas
    for name in ("fs:a.txt", "n"):
        session.scene.card_by_id(name).selected = True
    request = pointer.press(RIGHT, 610, 60)
    assert (request.kind, request.card.placement_id) == ("card_menu", "n")
    assert len(session.scene.selected_ids()) == 2
    assert pointer.press(RIGHT, 900, 600).kind == "canvas_menu"
    assert session.scene.selected_ids() == []


# A tiny wobble while clicking is a click, not a move.
def test_a_wobble_is_not_a_drag(canvas):
    session, pointer = canvas
    drag(pointer, (60, 60), (61, 61))
    assert session.scene.card_by_id("fs:a.txt").x == 50


# Double-click goes into a folder, opens a note, and folds a group.
def test_double_click_does_the_natural_thing(canvas, world):
    from workspace_shell_dpg.menu import group_command

    session, pointer = canvas
    assert pointer.double_click(610, 60).kind == "edit_note"
    session.run(group_command(["fs:a.txt", "n"], group_id="g"))
    x, y, _w, _h = session.scene.bounds("g")
    pointer.double_click(x + 5, y + 5)
    assert session.scene.card_by_id("g").collapsed
    session.undo()
    pointer.double_click(280, 60)
    assert session.folder == (world / "sub").resolve()


# Double-click on a portal goes through it.
def test_double_click_enters_a_portal(canvas, world, add_portal):
    session, pointer = canvas
    add_portal(session, "sub")
    pointer.double_click(1010, 10)
    assert session.folder == (world / "sub").resolve()


# The wheel over an open portal zooms the inside; what is under the pointer stays there.
def test_wheel_in_a_portal_keeps_the_point_under_the_pointer(canvas, add_portal):
    session, pointer = canvas
    card = add_portal(session, "sub")
    session.run(set_portal_projection_command("p1", open=True))
    session.camera.zoom = 0.5
    # A place inside the frame while the whole canvas is zoomed out.
    at = (580, 60)
    before = pointer.look_at(*at).place
    pointer.wheel(*at, up=True)
    after = pointer.look_at(*at).place
    assert after == pytest.approx(before)
    assert session.camera.zoom == 0.5
    assert card.portal["view_state"]["projection"]["zoom"] == pytest.approx(1.1)


# Dragging inside pans the inside by the same amount on screen, as one step.
def test_drag_in_a_portal_pans_the_inside(canvas, add_portal):
    session, pointer = canvas
    card = add_portal(session, "sub")
    session.run(set_portal_projection_command("p1", open=True))
    session.camera.zoom = 0.5
    drag(pointer, (580, 60), (590, 65))
    projection = card.portal["view_state"]["projection"]
    assert (projection["pan_x"], projection["pan_y"]) == pytest.approx((20, 10))
    assert card.x == 1000
    session.undo()
    assert session.scene.card_by_id("p1").portal["view_state"]["projection"]["pan_x"] == 0


# A card lying on top of a portal gets the click, not the portal below it.
def test_card_above_a_portal_wins(canvas, add_portal):
    session, pointer = canvas
    add_portal(session, "sub", x=100, y=400)
    session.run(set_portal_projection_command("p1", open=True))
    session.run(add_note_command(200, 480, placement_id="top"))
    drag(pointer, (250, 520), (260, 520))
    assert session.scene.card_by_id("top").x == 210


# Zooming has limits and keeps the pointer's place.
def test_canvas_zoom_is_limited(canvas):
    session, pointer = canvas
    for _ in range(100):
        pointer.wheel(300, 300, up=True)
    assert session.camera.zoom == 5.0
    for _ in range(100):
        pointer.wheel(300, 300, up=False)
    assert session.camera.zoom == 0.2


# Leaving the canvas in the middle of a drag forgets the drag.
def test_navigation_forgets_a_running_drag(canvas, world):
    session, pointer = canvas
    pointer.press(LEFT, 60, 60)
    session.enter(world / "sub")
    pointer.move(200, 200)
    pointer.release(LEFT, 200, 200)
    assert session.scene.card_by_id("fs:inner.txt").x == 50


# Draw a rectangle and let go.
def band(pointer, start, end, **keys):
    pointer.press(LEFT, *start, band=True, **keys)
    pointer.move(*end)
    pointer.release(LEFT, *end)


# Shift and a drag choose everything the rectangle touches, from any corner, and nothing moves.
def test_a_rectangle_chooses(canvas):
    session, pointer = canvas
    band(pointer, (440, 140), (200, 60))
    assert session.scene.selected_ids() == ["fs:a.txt", "fs:sub"]
    assert not session.dispatcher.undo().ok or session.scene.find_card("n") is None
    assert (session.camera.pan_x, session.scene.card_by_id("fs:a.txt").x) == (0, 50)
    assert pointer.band is None


# While drawing, the rectangle is visible and the choice follows it. It may start on a card.
def test_the_rectangle_is_live(canvas):
    session, pointer = canvas
    pointer.press(LEFT, 60, 60, band=True)
    pointer.move(650, 70)
    assert pointer.band == (60, 60, 650, 70) and pointer.busy
    assert len(session.scene.selected_ids()) == 3
    pointer.move(100, 70)
    assert session.scene.selected_ids() == ["fs:a.txt"]


# With Ctrl the rectangle adds to what is chosen; Shift+click adds a single card.
def test_adding_with_a_rectangle(canvas):
    session, pointer = canvas
    band(pointer, (590, 40), (700, 200))
    pointer.press(LEFT, 30, 30, adding=True)
    pointer.move(100, 100)
    pointer.release(LEFT, 100, 100)
    assert session.scene.selected_ids() == ["n", "fs:a.txt"]
    pointer.press(LEFT, 280, 60, band=True)
    pointer.release(LEFT, 280, 60)
    assert session.scene.selected_ids() == ["n", "fs:a.txt", "fs:sub"]


# An open group is chosen as a whole or not at all; the word of a relation is never chosen.
def test_a_rectangle_and_groups(canvas):
    from workspace_shell_dpg.menu import group_command, relate_command

    session, pointer = canvas
    session.run(relate_command(["fs:sub", "n"], "x"))
    session.run(group_command(["fs:a.txt", "fs:sub"], group_id="g"))
    band(pointer, (1, 1), (900, 400))
    assert session.scene.selected_ids() == ["g", "n"]
    band(pointer, (300, 60), (320, 70))
    assert session.scene.selected_ids() == ["fs:sub"]


# The rectangle is right also when the view is moved and zoomed.
def test_a_rectangle_in_a_zoomed_view(canvas):
    session, pointer = canvas
    session.camera.zoom, session.camera.pan_x = 0.5, 100
    band(pointer, (110, 10), (200, 100))
    assert session.scene.selected_ids() == ["fs:a.txt"]
