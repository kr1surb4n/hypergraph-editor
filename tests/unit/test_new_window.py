"""Opening a folder or a portal in a window of its own."""

import json
import sys
import time

import pytest

from workspace_shell_dpg.menu import add_link_command, add_note_command, build_context_menu, move_command
from workspace_shell_dpg.session import CanvasSession
from workspace_shell_dpg.windows import Windows, command_for


# Which folder opens: that of a folder card, of a link to a folder, and the one a portal looks into.
def test_which_folder(session, world, add_portal):
    (world / "sub" / "deep").mkdir()
    portal = add_portal(session, "sub")
    assert session.folder_for_window(portal) == world / "sub"
    assert session.folder_for_window(session.scene.card_by_id("fs:sub")) == world / "sub"
    deep = session.canvas_of(world / "sub").card_by_id("fs:deep")
    session.run(add_link_command(deep, "sub", "fs:deep", 0, 0))
    assert session.folder_for_window(session.scene.cards[-1]) == world / "sub" / "deep"
    # This window stays where it is.
    assert session.folder == world and len(session.trail) == 1


# The new window reads the disk, so what was just changed here is saved first.
def test_changes_are_saved_first(session, world):
    session.run(move_command(["fs:a.txt"], 5, 0))
    session.folder_for_window(session.scene.card_by_id("fs:sub"))
    saved = json.loads((world / ".canvas" / "shell_canvas.json").read_text())
    assert next(card for card in saved["cards"] if card["label"] == "a.txt")["x"] == 55


# Without a place to go nothing opens, and the reason is said.
def test_reasons(session, world, add_portal):
    for number, (path, words) in enumerate((("", "no target"), ("nowhere", "not found"))):
        assert session.folder_for_window(add_portal(session, path, name=f"p{number}")) is None
        assert words in session.message
    assert session.folder_for_window(session.scene.card_by_id("fs:a.txt")) is None


# Folders and portals offer it, on the canvas and in the graph; files and notes do not.
@pytest.mark.parametrize("graph", [False, True])
def test_the_menu(session, add_portal, graph):
    offers = lambda card: "open_window" in [
        item.id for part in build_context_menu(card, session.registry, perspective="graph" if graph else "canvas").sections for item in part.items
    ]
    assert offers(session.scene.card_by_id("fs:sub")) and offers(add_portal(session, "sub"))
    assert not offers(session.scene.card_by_id("fs:a.txt"))


# The command starts this very program; a strange folder name stays a single argument.
def test_the_command(tmp_path):
    command = command_for(tmp_path / "-odd name; rm")
    assert command[0] == sys.executable and command[-1] == str(tmp_path / "-odd name; rm")
    assert "--graph" in command_for(tmp_path, "graph") and "--graph" not in command


# A window that breaks down is reported once; one that was closed is not.
def test_broken_windows_are_reported(tmp_path):
    windows = Windows(lambda folder, _view, _group: [sys.executable, "-c", f"raise SystemExit({int(folder.name == 'bad')})"])
    windows.open(tmp_path / "bad")
    windows.open(tmp_path / "good")
    broken, deadline = [], time.time() + 10
    while windows.running and time.time() < deadline:
        broken += windows.broken()
        time.sleep(0.01)
    assert broken == [tmp_path / "bad"] and windows.broken() == []
    # A program that cannot even start gives a reason instead of an exception.
    assert Windows(lambda folder, _view, _group: ["/nowhere/python"]).open(tmp_path)


# What is done in the window of a folder shows through a portal to it in another window.
def test_two_windows_see_each_other(session, world, add_portal):
    portal = add_portal(session, "sub")
    assert session.look_inside(portal).scene.find_card("n") is None
    other = CanvasSession(world / "sub")
    other.run(add_note_command(0, 200, placement_id="n", note_text="written next door"))
    other.flush()
    session.clock.now += 1
    assert session.watch()
    assert session.look_inside(portal).scene.card_by_id("n").note_text == "written next door"
