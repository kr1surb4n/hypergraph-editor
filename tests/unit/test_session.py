"""One open canvas: when it saves, how it moves between folders, and how it looks into portals."""

import json
import os

import pytest

from workspace_shell_dpg.menu import add_note_command, move_command, set_portal_projection_command
from workspace_shell_dpg.session import MAX_LOOK_DEPTH, SAVE_DELAY, CanvasSession


# Read the saved canvas of a folder, or None.
def saved(folder):
    path = folder / ".canvas" / "shell_canvas.json"
    return json.loads(path.read_text()) if path.is_file() else None


# Opening, walking around and leaving write nothing anywhere.
def test_looking_writes_nothing(session, world):
    assert session.enter(world / "sub")
    session.go_to(0)
    session.flush()
    assert saved(world) is None and saved(world / "sub") is None


# A change is saved after a short rest, not at once and not twice.
def test_change_is_saved_after_a_short_rest(session, world):
    session.run(move_command(["fs:a.txt"], 5, 0))
    session.save_if_due()
    assert saved(world) is None
    session.clock.now += SAVE_DELAY + 0.01
    session.save_if_due()
    assert saved(world)["cards"][0]["x"] == 55
    before = (world / ".canvas" / "shell_canvas.json").stat().st_mtime_ns
    session.clock.now += 10
    session.save_if_due()
    assert (world / ".canvas" / "shell_canvas.json").stat().st_mtime_ns == before


# Leaving a canvas saves it first, and coming back finds the change and the same view.
def test_leaving_saves_and_coming_back_restores_the_view(session, world):
    session.run(move_command(["fs:a.txt"], 5, 0))
    session.camera.zoom, session.camera.pan_x = 2.0, 30.0
    session.enter(world / "sub")
    assert session.camera.zoom == 1.0
    assert [place.label for place in session.trail] == ["world", "sub"]
    session.go_to(0)
    assert session.scene.card_by_id("fs:a.txt").x == 55
    assert (session.camera.zoom, session.camera.pan_x) == (2.0, 30.0)


# Walking in a circle comes back to the earlier crumb instead of growing the trail forever.
def test_entering_a_folder_already_on_the_trail_goes_back(session, world):
    session.enter(world / "sub")
    session.enter(world)
    assert [place.label for place in session.trail] == ["world"]


# A folder that is not there is explained and nothing changes.
def test_entering_nowhere_stays_put(session, world):
    assert not session.enter(world / "gone")
    assert "not found" in session.message
    assert session.folder == world.resolve()


# Undo is saved like any change.
def test_undo_is_saved_too(session, world):
    session.run(move_command(["fs:a.txt"], 5, 0))
    session.flush()
    session.undo()
    session.flush()
    assert saved(world)["cards"][0]["x"] == 50


# A refused command leaves its reason for the user and nothing to save.
def test_refusal_is_explained_and_not_saved(session, world):
    from workspace_shell_dpg.menu import remove_command

    session.run(remove_command(["fs:a.txt"]))
    assert "Hide" in session.message
    session.flush()
    assert saved(world) is None


# When the folder cannot be written the work goes on, and the user is told.
@pytest.mark.skipif(os.geteuid() == 0, reason="root can write everywhere")
def test_unwritable_folder_is_reported(session, world):
    world.chmod(0o555)
    try:
        session.run(move_command(["fs:a.txt"], 5, 0))
        session.flush()
        assert "Not saved" in session.message
        assert session.scene.card_by_id("fs:a.txt").x == 55
    finally:
        world.chmod(0o755)
    # Once the folder can be written again, the change is still waiting.
    session.flush()
    assert saved(world)["cards"][0]["x"] == 55


# A damaged save is announced on opening.
def test_damaged_save_is_announced(world):
    (world / ".canvas").mkdir()
    (world / ".canvas" / "shell_canvas.json").write_text("{")
    assert "could not be read" in CanvasSession(world).message


# Reload finds new files and keeps the arrangement.
def test_reload_finds_new_files(session, world):
    session.run(move_command(["fs:a.txt"], 5, 0))
    (world / "b.txt").write_text("b")
    session.reload()
    assert session.scene.card_by_id("fs:a.txt").x == 55
    assert session.scene.find_card("fs:b.txt") is not None


# A portal shows the other folder; a wrong or empty target says what is wrong.
def test_look_inside_a_portal(session, world, add_portal):
    look = session.look_inside(add_portal(session, "sub"))
    assert [card.label for card in look.scene.cards] == ["inner.txt"]
    assert look.folder == (world / "sub").resolve()
    assert "not found" in session.look_inside(add_portal(session, "gone", "p2")).status
    assert session.look_inside(add_portal(session, "", "p3")).status == "No target"


# A portal that looks at its own canvas stops at once and says so.
def test_portal_to_itself_is_a_loop(session, add_portal):
    look = session.look_inside(add_portal(session, "."))
    assert look.scene is None and "loop" in look.status.lower()


# Two canvases that look at each other stop at the second look.
def test_portals_facing_each_other_stop(session, world, add_portal):
    inner = CanvasSession(world / "sub")
    add_portal(inner, "..", "back")
    inner.flush()
    look = session.look_inside(add_portal(session, "sub"))
    again = session.look_inside(look.scene.card_by_id("back"), look.chain)
    assert again.scene is None and "loop" in again.status.lower()


# A very deep row of portals stops at a fixed depth.
def test_deep_portals_stop(tmp_path, add_portal):
    folder = tmp_path / "d0"
    deepest = folder
    for level in range(1, MAX_LOOK_DEPTH + 3):
        deepest = deepest / f"d{level}"
    deepest.mkdir(parents=True)
    here = folder
    for level in range(1, MAX_LOOK_DEPTH + 3):
        one = CanvasSession(here)
        add_portal(one, f"d{level}", "down")
        one.flush()
        here = here / f"d{level}"
    session = CanvasSession(folder)
    card, chain, depth = session.scene.card_by_id("down"), None, 0
    while True:
        look = session.look_inside(card, chain)
        if look.scene is None:
            break
        card, chain, depth = look.scene.card_by_id("down"), look.chain, depth + 1
    assert depth == MAX_LOOK_DEPTH
    assert "Enter" in look.status


# Fit puts everything on screen.
def test_fit_shows_every_card(session):
    session.run(add_note_command(5000, 3000, placement_id="far"))
    session.fit(1000, 700)
    for placed in session.scene.layout():
        left, top = session.camera.world_to_screen(placed.x, placed.y)
        right, bottom = session.camera.world_to_screen(placed.x + placed.w, placed.y + placed.h)
        assert 0 <= left < right <= 1000 and 0 <= top < bottom <= 700


# An empty canvas fits without dividing by zero.
def test_fit_on_an_empty_canvas(tmp_path):
    session = CanvasSession(tmp_path)
    session.fit(1000, 700)
    assert session.camera.zoom == 1.0


# The inner camera is saved with the portal.
def test_inner_camera_is_saved(session, world, add_portal):
    add_portal(session, "sub")
    session.run(set_portal_projection_command("p1", open=True, zoom=0.5))
    session.flush()
    assert saved(world)["portals"][0]["portal"]["view_state"]["projection"]["zoom"] == 0.5


# Opening another folder saves this one and starts a new trail.
def test_open_another_folder(session, world, monkeypatch):
    session.run(move_command(["fs:a.txt"], 5, 0))
    assert session.open_folder("sub")
    assert saved(world)["cards"][0]["x"] == 55
    assert [place.label for place in session.trail] == ["sub"] and "fs:inner.txt" in session.scene.index()
    monkeypatch.setenv("HOME", str(world))
    assert session.open_folder(" ~ ") and session.folder == world.resolve()
    assert session.open_folder(str(world / "sub"))


# A folder that does not exist is explained, and everything stays open.
def test_open_nowhere(session, world):
    for path in ("nowhere", "", "a.txt"):
        assert not session.open_folder(path)
        assert "Folder not found" in session.message and session.folder == world.resolve()
