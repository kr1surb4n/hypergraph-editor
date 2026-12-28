"""Commands typed on a card, input for running programs, and values in names and portal targets."""

import os
import time

import pytest

from workspace_shell_dpg.drawing import Words, draw_canvas
from workspace_shell_dpg.menu import (
    add_command_command,
    add_note_command,
    build_canvas_menu,
    build_context_menu,
    group_command,
    label_command,
    make_folder_command,
    relate_command,
    remove_command,
    rename_file_command,
    set_note_text_command,
    set_values_command,
)
from workspace_shell_dpg.session import CanvasSession


# End every program when a test is over.
@pytest.fixture
def session(session):
    yield session
    session.close()


# Put a command on the canvas and give its card.
def typed(session, words, name="c"):
    assert session.run(add_command_command(900, 0, words, placement_id=name)).ok, session.message
    return session.scene.card_by_id(name)


# Give a program real time until something holds.
def until(session, check):
    deadline = time.time() + 10
    while not check():
        assert time.time() < deadline, "it took too long"
        session.tick()
        time.sleep(0.005)


# Wait for the end of a card's program and give what it said.
def finished(session, card):
    until(session, lambda: not session.output_of(card).running)
    return session.output_of(card).lines


# Give everything that is written on the screen.
def written(session):
    session.fit(1000, 640)
    return " ".join(shape.text for shape in draw_canvas(session, 1000, 640) if isinstance(shape, Words))


# ---- typed commands ----


# A command waits for Run, works in the folder of the canvas, and is saved, but not what it said.
def test_a_command(session, world):
    card = typed(session, "ls | grep a.txt; echo $((40 + 2))words")
    session.tick()
    assert session.output_of(card) is None and "ls | grep" in written(session) and "Not run yet" in written(session)
    assert session.run_script(card) and finished(session, card) == ["a.txt", "42words"]
    assert "42words" in written(session)
    session.flush()
    assert "42words" not in (world / ".canvas" / "shell_canvas.json").read_text()
    again = CanvasSession(world).scene.card_by_id("c")
    assert (again.kind, again.note_text) == ("command", card.note_text)
    session.undo()
    assert session.scene.find_card("c") is None
    assert not session.run(add_command_command(0, 0, "  ")).ok


# Values come through the environment, so a value can never turn into a command. The card shows what was typed.
def test_values_cannot_become_commands(session, world):
    card = typed(session, 'echo "${place}"')
    session.run(group_command(["c", "fs:a.txt"], group_id="g"))
    session.run(set_values_command("g", {"place": '"; touch bad; echo "'}))
    session.run_script(card)
    assert finished(session, card) == ['"; touch bad; echo "'] and not (world / "bad").exists()
    assert "${place}" in written(session)


# Other words are another command: the old one ends, its output goes, and nothing repeats by itself.
@pytest.mark.parametrize("where", ["here", "other window"])
def test_editing_a_command(session, world, where):
    card = typed(session, "echo old; sleep 60")
    session.flush()
    session.repeat_script(card, "1")
    until(session, lambda: session.output_of(card).lines == ["old"])
    old = session.output_of(card)
    session.flush()
    one = session if where == "here" else CanvasSession(world, clock=type(session.clock)())
    one.run(set_note_text_command("c", "touch started"))
    one.flush()
    for _look in range(4):
        session.clock.now += 5
        session.watch()
        session.tick()
    assert card.note_text == "touch started" and session.output_of(card) is None
    until(session, lambda: not old.running)
    session.clock.now += 5
    session.tick()
    assert not (world / "started").exists() and session.script_state(card) == "ready"


# Removing the card ends its program, because Stop is gone with it.
def test_removing_a_command(session):
    card = typed(session, "echo here; sleep 60")
    session.run_script(card)
    run = session.output_of(card)
    session.run(remove_command(["c"]))
    until(session, lambda: not run.running)


# A command can be grouped, related, seen in a list, and goes along into a new folder.
def test_a_command_is_a_card_like_others(session, world):
    typed(session, "echo hi")
    session.run(add_note_command(0, 900, placement_id="n", note_text="why"))
    session.run(relate_command(["n", "c"], "explains"))
    session.set_perspective("table")
    assert "echo hi" in written(session) and "command" in written(session)
    session.set_perspective("canvas")
    session.run(group_command(["n", "c"], group_id="g"))
    assert session.run(make_folder_command("g", "New")).ok, session.message
    inside = CanvasSession(world / "New")
    card = inside.scene.card_by_id("c")
    assert inside.run_script(card) and finished(inside, card) == ["hi"]
    inside.close()


# The menus: adding needs an empty place; the card offers Run, Edit and Remove.
def test_the_menus(session):
    canvas = {item.id for part in build_canvas_menu(0, 0).sections for item in part.items}
    graph = {item.id for part in build_canvas_menu(0, 0, perspective="graph").sections for item in part.items}
    assert "ask_command" in canvas and "ask_command" not in graph
    card = typed(session, "sleep 60")

    # List what the card's menu offers right now.
    def offered():
        menu = build_context_menu(card, session.registry, script=session.script_state(card), hears=session.hears(card))
        return {item.id for part in menu.sections for item in part.items}

    assert {"run", "edit_command", "remove"} <= offered() and not {"send_line", "end_input", "edit_note"} & offered()
    session.run_script(card)
    assert {"stop", "send_line", "end_input"} <= offered()


# ---- input ----


# A program can be asked and answered line by line, and the talk reads as in a terminal.
def test_a_talk(session):
    card = typed(session, 'printf "Name? "; read name; echo "Hello $name"; cat; echo over')
    session.run_script(card)
    until(session, lambda: session.output_of(card).lines == ["Name?"])
    assert session.hears(card) and session.send_line(card, "Ada")
    until(session, lambda: session.output_of(card).lines == ["Name? Ada", "Hello Ada"])
    session.send_line(card, "żółw; echo $HOME")
    session.end_input(card)
    assert not session.hears(card) and not session.send_line(card, "late")
    assert finished(session, card)[-3:] == ["żółw; echo $HOME", "żółw; echo $HOME", "over"]


# A program that never listens cannot hold up the window, and one that is gone gets nothing.
def test_nobody_listens(session):
    card = typed(session, "sleep 60")
    session.run_script(card)
    started = time.time()
    while session.send_line(card, "x" * 3000):
        assert time.time() - started < 3
    assert "listen" in session.message
    assert not session.send_line(card, "x" * 100000) and "long" in session.message
    session.stop_script(card)
    finished(session, card)
    assert not session.hears(card) and not session.send_line(card, "x")


# A program that closed its ears refuses the line instead of breaking the window.
def test_closed_ears(session):
    card = typed(session, "exec 0<&-; echo ready; sleep 60")
    session.run_script(card)
    until(session, lambda: "ready" in session.output_of(card).text)
    assert not session.send_line(card, "x") and "listen" in session.message


# What repeats gets no input, so it never waits for somebody who is not there.
def test_repeated_programs_get_no_input(session):
    card = typed(session, "cat; echo done")
    session.repeat_script(card, "5")
    assert not session.hears(card) and finished(session, card) == ["done"]


# ---- values in names and portal targets ----


# A portal p to ${place}/, in a group whose name uses the group's own value.
@pytest.fixture
def named(session, add_portal):
    add_portal(session, "${place}", name="p")
    session.run(label_command("p", "The ${place} portal"))
    session.run(group_command(["p", "fs:a.txt"], group_id="g", label="All of ${place}"))
    session.run(set_values_command("g", {"place": "sub"}))
    return session


# Names are filled in wherever they are shown; what was typed stays.
def test_values_in_names(named):
    assert "The sub portal" in written(named) and "All of sub" in written(named) and "${" not in written(named)
    group = named.scene.card_by_id("g")
    assert group.label == "All of ${place}"
    assert any("All of sub" in shown for shown, *_rest in named.card_list())
    named.enter_group("g")
    assert named.trail[-1].label == "All of sub"
    named.run(set_values_command("g", {"place": "nowhere"}))
    assert named.trail[-1].label == "All of nowhere"


# The real name of a file is not filled in, whatever it looks like.
def test_file_names_stay(session, world):
    (world / "${place}.txt").write_text("odd")
    session.reload()
    session.run(group_command(["fs:${place}.txt", "fs:a.txt"], group_id="g"))
    session.run(set_values_command("g", {"place": "sub"}))
    assert "${place}.txt" in written(session)


# The portal leads where the value says: entered, in a new window, and seen from here.
def test_values_in_targets(named, world):
    portal = named.scene.card_by_id("p")
    assert named.folder_for_window(portal) == world / "sub" and named.look_inside(portal).folder == world / "sub"
    named.run(set_values_command("g", {"place": str(world)}))
    assert named.folder_for_window(portal) == world
    named.run(set_values_command("g", {}))
    assert named.folder_for_window(portal) is None and "${place}" in named.message
    named.run(set_values_command("g", {"place": "sub"}))
    assert named.enter_card(portal) and named.folder == world / "sub"


# A portal seen through another portal uses the values of its own canvas.
def test_values_deeper_inside(session, world, add_portal):
    (world / "sub" / "deep").mkdir()
    inner = CanvasSession(world / "sub")
    add_portal(inner, "${where}", name="q")
    inner.run(group_command(["q", "fs:inner.txt"], group_id="g"))
    inner.run(set_values_command("g", {"where": "deep"}))
    inner.flush()
    look = session.look_inside(add_portal(session, "sub"))
    portal = look.scene.card_by_id("q")
    assert session.look_inside(portal, look.chain).folder == world / "sub" / "deep"


# When the folder gets another name or moves into a new folder, the portal still leads there.
def test_portals_follow(named, world):
    named.scene.unlocked |= {"fs:sub", "fs:a.txt"}
    named.run(rename_file_command("fs:sub", "other"))
    assert named.folder_for_window(named.scene.card_by_id("p")) == world / "other"
    named.undo()
    assert named.scene.card_by_id("p").portal["target"]["path"] == "${place}"


# A complete path follows too, typed or from a value.
@pytest.mark.parametrize("target", ["{world}/sub/deep", "${{place}}/deep"])
def test_complete_paths_follow(session, world, add_portal, target):
    (world / "sub" / "deep").mkdir()
    portal = add_portal(session, target.format(world=world))
    session.run(group_command(["p1", "fs:a.txt"], group_id="g"))
    session.run(set_values_command("g", {"place": str(world / "sub")}))
    assert session.folder_for_window(portal) == world / "sub" / "deep"
    session.scene.unlocked.add("fs:sub")
    assert session.run(rename_file_command("fs:sub", "other")).ok
    assert session.folder_for_window(session.scene.card_by_id("p1")) == world / "other" / "deep"


# In a new folder made from the group, the portal leads to the same place, and keeps its value where it can.
@pytest.mark.parametrize("place", ["sub", "absolute"])
def test_a_new_folder(named, world, place):
    where = "sub" if place == "sub" else str(world / "sub")
    named.run(set_values_command("g", {"place": where}))
    named.scene.unlocked.add("fs:a.txt")
    assert named.run(make_folder_command("g", "New")).ok, named.message
    inside = CanvasSession(world / "New")
    portal = inside.scene.card_by_id("p")
    assert "${place}" in portal.portal["target"]["path"]
    assert inside.folder_for_window(portal) == world / "sub"


# ~ is the home folder.
def test_home(session, add_portal, world, monkeypatch):
    monkeypatch.setenv("HOME", str(world))
    assert session.folder_for_window(add_portal(session, "~/sub")) == world / "sub"
    assert os.path.isdir(world / "sub")
