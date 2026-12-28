"""Links to other canvases: one click follows, dragging moves, and the menu opens a new window."""

import json

import pytest

from workspace_shell_dpg.drawing import Line, Words, draw_canvas
from workspace_shell_dpg.interaction import LEFT, RIGHT, CanvasInput
from workspace_shell_dpg.menu import (
    add_canvas_link_command,
    build_canvas_menu,
    build_context_menu,
    letters_command,
    set_portal_projection_command,
    set_representation_command,
)
from workspace_shell_dpg.persistence import load_shell_canvas
from workspace_shell_dpg.scene import is_canvas_link


# A link to the inner folder, at the place 0, 400.
@pytest.fixture
def link(session):
    assert session.run(add_canvas_link_command(0, 400, "sub", placement_id="k")).ok
    return session.scene.card_by_id("k")


@pytest.fixture
def pointer(session, link):
    return CanvasInput(session)


# Press and release at one place.
def click(pointer, x, y, **held):
    pointer.press(LEFT, x, y, **held)
    pointer.release(LEFT, x, y)


# One click goes there, and the trail leads back.
def test_a_click_follows(session, pointer, world):
    click(pointer, 20, 420)
    assert session.folder == world / "sub"
    assert [step.folder for step in session.trail] == [world, world / "sub"]


# Dragging moves it and stays here.
def test_dragging_moves(session, pointer, world):
    pointer.press(LEFT, 20, 420)
    pointer.move(120, 470)
    pointer.release(LEFT, 120, 470)
    card = session.scene.card_by_id("k")
    assert (session.folder, card.x, card.y) == (world, 100, 450)


# Ctrl+click, Shift+click and right-click choose it without going there.
@pytest.mark.parametrize("held", [{"adding": True}, {"band": True}])
def test_choosing_without_following(session, pointer, world, held):
    click(pointer, 20, 420, **held)
    assert (session.folder, session.scene.selected_ids()) == (world, ["k"])


def test_right_click_chooses(session, pointer, world):
    request = pointer.press(RIGHT, 20, 420)
    pointer.release(RIGHT, 20, 420)
    assert (request.kind, session.folder, session.scene.selected_ids()) == ("card_menu", world, ["k"])


# The second half of a double-click does nothing on the canvas that just opened.
def test_a_double_click_goes_only_one_step(session, pointer, world):
    (world / "sub" / "deep").mkdir()
    click(pointer, 20, 420)
    # Put the inner folder and one more link right under the pointer.
    deep = session.scene.card_by_id("fs:deep")
    deep.x, deep.y = 0, 400
    pointer.press(LEFT, 20, 420)
    pointer.double_click(20, 420)
    pointer.release(LEFT, 20, 420)
    assert session.folder == world / "sub"
    # A moment later the mouse works as always.
    session.clock.now += 1
    pointer.double_click(20, 420)
    assert session.folder == world / "sub" / "deep"


# In a list a click chooses, as for every row.
def test_in_a_list_a_click_chooses(session, pointer, world):
    session.set_perspective("list")
    session.settle(1000, 800)
    row = next(placed for placed in session.scene.layout() if placed.card.placement_id == "k")
    x, y = session.camera.world_to_screen(20, row.y + 5)
    click(pointer, x, y)
    assert (session.folder, session.scene.selected_ids()) == (world, ["k"])
    pointer.double_click(x, y)
    assert session.folder == world / "sub"


# It looks like a link: an underlined name and where it leads.
def test_it_looks_like_a_link(session, link):
    ops = draw_canvas(session, 2000, 1500)
    name = next(op for op in ops if isinstance(op, Words) and op.text == "sub" and op.y > 400)
    under = next(op for op in ops if isinstance(op, Line))
    assert under.y1 == under.y2 and name.y < under.y1 < name.y + 1.5 * name.size
    assert under.x1 == pytest.approx(name.x)


# A folder that is gone is said on the card; the click stays here and says it too.
def test_the_folder_is_gone(session, pointer, world):
    (world / "sub" / "inner.txt").unlink()
    (world / "sub").rmdir()
    texts = [op.text for op in draw_canvas(session, 2000, 1500) if isinstance(op, Words)]
    assert any("not found" in text for text in texts)
    click(pointer, 20, 420)
    assert session.folder == world and "not found" in session.message


# A portal can be shown as a link and back; its open inside is remembered but not shown meanwhile.
def test_a_portal_becomes_a_link_and_back(session, add_portal, world):
    card = add_portal(session, "sub", x=0, y=600)
    session.run(set_portal_projection_command("p1", open=True))
    session.run(set_representation_command("p1", "canvas_link"))
    pointer = CanvasInput(session)
    assert is_canvas_link(card) and pointer.look_at(100, 700) is None
    assert "inner.txt" not in [op.text for op in draw_canvas(session, 2000, 1500) if isinstance(op, Words)]
    session.run(set_representation_command("p1", "portal_frame"))
    assert pointer.look_at(100, 700) is not None


# The look and the size of the letters are saved.
def test_saving(session, link, world):
    assert session.run(letters_command(["k"], 1)).ok
    session.flush()
    record = json.loads((world / ".canvas" / "shell_canvas.json").read_text())["portals"][0]
    assert (record["representation_id"], record["letters"]) == ("canvas_link", 1.25)
    loaded = load_shell_canvas(world).scene.card_by_id("k")
    assert is_canvas_link(loaded) and loaded.letters == 1.25


# The menus offer to make one, to follow it, to open a window, and to change it into a portal.
def test_the_menus(session, link, add_portal):
    assert "ask_canvas_link" in [item.id for item in build_canvas_menu(0, 0).items]
    ids = [item.id for item in build_context_menu(link, session.registry).items]
    assert ids[:2] == ["enter_portal", "open_window"]
    assert "as_portal" in ids and "open_portal_projection" not in ids
    ids = [item.id for item in build_context_menu(add_portal(session, "sub"), session.registry).items]
    assert "as_link" in ids


# The name is that of the folder, also for places that have no name of their own in the path.
def test_names(session, world):
    from workspace_shell_dpg.navigation import name_of_target

    assert name_of_target(world, "sub") == "sub"
    assert name_of_target(world, "..") == world.parent.name
    assert name_of_target(world, "/") == "/"
    assert name_of_target(world, "${place}/x") == "x"
