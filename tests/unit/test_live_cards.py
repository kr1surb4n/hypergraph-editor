"""Scripts that show their latest output, and groups that carry values."""

import json
import os
import time

import pytest

from workspace_shell_dpg.drawing import Words, draw_canvas
from workspace_shell_dpg.menu import (
    add_link_command,
    add_note_command,
    build_context_menu,
    group_command,
    remove_command,
    repeat_command,
    set_values_command,
)
from workspace_shell_dpg.persistence import load_shell_canvas, read_document
from workspace_shell_dpg.runner import MOST_OUTPUT, STOP_AFTER
from workspace_shell_dpg.session import CanvasSession
from workspace_shell_dpg.values import NotValues, fill, read_values, values_around


# Write a shell script into the folder and give its card a session.
@pytest.fixture
def script(world):
    sessions = []

    def make(text, name="job.sh"):
        (world / name).write_text(text)
        session = CanvasSession(world, clock=Clock())
        sessions.append(session)
        return session, session.scene.card_by_id(f"fs:{name}")

    yield make
    # No program may outlive its test.
    for session in sessions:
        session.close()


# A clock the test moves by hand.
class Clock:
    now = 0.0

    def __call__(self):
        return self.now


# Give a script real time until something holds.
def until(session, check):
    deadline = time.time() + 10
    while not check():
        assert time.time() < deadline, "it took too long"
        session.tick()
        time.sleep(0.005)


# Run a card's script and wait for its end.
def run(session, card):
    assert session.run_script(card), session.message
    until(session, lambda: not session.output_of(card).running)
    return session.output_of(card)


# Give everything that is written on the screen.
def written(session):
    session.fit(1000, 640)
    return " ".join(shape.text for shape in draw_canvas(session, 1000, 640) if isinstance(shape, Words))


# ---- running ----


# Run shows the output on the card, errors too, and says how it ended. The output is not saved.
def test_the_latest_output(script, world):
    session, card = script("echo hello $((1 + 1)); echo oops >&2; pwd")
    assert run(session, card).lines == ["hello 2", "oops", str(world)]
    assert card.representation_id == "output" and "hello 2" in written(session) and "ok" in written(session)
    session.flush()
    assert "hello" not in (world / ".canvas" / "shell_canvas.json").read_text()
    session.undo()
    assert card.representation_id == "path_name"


# After an error the end of the output is shown, because that is where the reason is.
def test_an_error(script):
    session, card = script("for i in $(seq 100); do echo line $i; done; exit 3")
    assert run(session, card).code == 3
    assert "line 100" in written(session) and "line 1 " not in written(session) and "3" in written(session)


# What a script is: a known ending or a first line that names a program. Colours and odd bytes do no harm.
def test_what_is_a_script(script, world):
    session, card = script("#!/bin/sh\nprintf '\\033[31mred\\033[0m\\r10%%\\r20%%\\n\\000\\377end\\n'", name="tool")
    assert session.is_script(card) and not session.is_script(session.scene.card_by_id("fs:a.txt"))
    assert not session.is_script(session.scene.card_by_id("fs:sub"))
    assert run(session, card).lines == ["20%", "\ufffdend"]
    other, python = script("import os; print('from python')", name="x.py")
    assert run(other, python).lines == ["from python"]
    (world / "tool").write_text("#!/nowhere/program\n")
    assert not session.run_script(card) and "not" in session.message.lower()


# A script that talks without end does not fill the memory, and Stop ends it together with what it started.
def test_stop(script, world):
    session, card = script("sleep 60 & echo $! > child; while :; do echo aaaaaaaaaaaaaaaaaaaaaaaaaaaa; done")
    session.run_script(card)
    assert not session.run_script(card) and "running" in session.message
    until(session, lambda: len(session.output_of(card).text) > MOST_OUTPUT / 2 and (world / "child").exists())
    for _turn in range(20):
        session.tick()
    assert len(session.output_of(card).text) <= MOST_OUTPUT
    session.stop_script(card)
    until(session, lambda: not session.output_of(card).running)
    assert "stopped" in written(session)
    child = int((world / "child").read_text())
    until(session, lambda: not os.path.exists(f"/proc/{child}") or "Z" in open(f"/proc/{child}/stat").read().split()[2])


# A script that ignores the request to stop is ended by force a little later.
def test_stop_by_force(script):
    session, card = script("trap '' TERM; echo ready; while :; do sleep 0.01; done")
    session.run_script(card)
    until(session, lambda: "ready" in session.output_of(card).text)
    session.stop_script(card)
    time.sleep(0.05)
    session.tick()
    assert session.output_of(card).running
    session.clock.now += STOP_AFTER + 0.1
    until(session, lambda: not session.output_of(card).running)


# A program left behind by a finished script does not keep the card waiting.
def test_a_child_that_stays(script):
    session, card = script("sleep 5 & echo done")
    started = time.time()
    assert run(session, card).lines == ["done"] and time.time() - started < 3


# Repeating is saved, runs again when it is time, waits for the run before, and ends with the card.
def test_repeating(script, world):
    session, card = script("echo x >> count; wc -l < count")
    assert session.repeat_script(card, "5")
    until(session, lambda: session.output_of(card).lines == ["1"] and not session.output_of(card).running)
    session.tick()
    assert not session.output_of(card).running
    session.clock.now += 5.1
    until(session, lambda: session.output_of(card).lines == ["2"])
    session.flush()
    assert load_shell_canvas(world).scene.card_by_id("fs:job.sh").every == 5
    assert not session.repeat_script(card, "often") and "seconds" in session.message
    # Stop ends the repeating too, but keeps the wish on the card.
    until(session, lambda: not session.output_of(card).running)
    session.stop_script(card)
    session.clock.now += 60
    session.tick()
    assert not session.output_of(card).running and card.every == 5
    session.repeat_script(card, "0")
    assert card.every is None


# Opening, reloading and merging a canvas that asks for repeated runs start nothing.
def test_nothing_starts_by_itself(script, world):
    session, card = script("echo x >> ran")
    session.run(repeat_command(card.placement_id, 1))
    session.flush()
    other = CanvasSession(world, clock=Clock())
    for one in (session, other):
        for _turn in range(5):
            one.clock.now += 10
            one.tick(), one.watch()
        one.reload()
        one.clock.now += 10
        one.tick()
    assert not (world / "ran").exists() and other.scene.card_by_id("fs:job.sh").every == 1


# Leaving the canvas ends its programs; coming back shows the last output, and nothing runs.
def test_leaving(script, world):
    session, card = script("echo here; sleep 60")
    session.repeat_script(card, "1")
    until(session, lambda: "here" in session.output_of(card).text)
    session.enter(world / "sub")
    session.go_to(0)
    card = session.scene.card_by_id("fs:job.sh")
    until(session, lambda: not session.output_of(card).running)
    session.clock.now += 10
    session.tick()
    assert not session.output_of(card).running and session.output_of(card).lines == ["here"]


# The menu offers what fits the moment, and nothing for ordinary files.
def test_the_menu(script):
    session, card = script("sleep 60")

    def offered(one):
        menu = build_context_menu(one, session.registry, script=session.script_state(one))
        return {item.id for part in menu.sections for item in part.items}

    assert {"run", "repeat"} <= offered(card) and "stop" not in offered(card)
    assert not {"run", "repeat", "stop"} & offered(session.scene.card_by_id("fs:a.txt"))
    session.run_script(card)
    assert "stop" in offered(card) and "run" not in offered(card)


# ---- values ----


# Lines of name = value are read with room for mistakes; names that could change which program runs are refused.
def test_reading_values():
    assert read_values(" a = 1 \n\nurl=http://x?a=b\nempty =\n") == {"a": "1", "url": "http://x?a=b", "empty": ""}
    for wrong in ("just words", "1x = 3", "a b = 3", "PATH = /tmp", "LD_PRELOAD = x", "PYTHONSTARTUP = x"):
        with pytest.raises(NotValues):
            read_values(wrong)
    assert fill("${a} ${b} $a ${", {"a": "1"}) == "1 ${b} $a ${"


# Notes n (inner group), m (outer group) and a script in the inner group.
@pytest.fixture
def nested(script):
    session, card = script("echo $place $colour")
    session.run(add_note_command(900, 0, placement_id="n", w=300, note_text="${place} is ${colour} and ${odd}"))
    session.run(add_note_command(900, 300, placement_id="m", w=300, note_text="in ${place}"))
    session.run(group_command(["n", card.placement_id], group_id="inner"))
    session.run(group_command(["inner", "m"], group_id="outer"))
    session.run(set_values_command("outer", {"place": "Garden", "colour": "green"}))
    session.run(set_values_command("inner", {"place": "Bed"}))
    return session, card


# The innermost group decides, in notes, in the table and for scripts.
def test_values_from_inside_out(nested):
    session, card = nested
    assert "Bed is green and ${odd}" in written(session) and "in Garden" in written(session)
    assert run(session, card).lines == ["Bed green"]
    session.set_perspective("table")
    assert "in Garden" in written(session)
    # The words themselves stay as they were typed.
    assert session.scene.card_by_id("n").note_text.startswith("${place}")
    session.undo(), session.undo()
    assert values_around(session.scene, "n") == {"place": "Garden", "colour": "green"}


# Values are saved with the group, shared between windows value by value, and only groups have them.
def test_values_are_saved_and_shared(nested, world):
    session, _card = nested
    session.flush()
    other = CanvasSession(world, clock=Clock())
    session.run(set_values_command("outer", {"place": "Park", "colour": "green"}))
    other.run(set_values_command("outer", {"place": "Garden", "colour": "red"}))
    session.flush(), other.flush()
    assert load_shell_canvas(world).scene.card_by_id("outer").values == {"place": "Park", "colour": "red"}
    assert not session.run(set_values_command("n", {"a": "1"})).ok


# A canvas from elsewhere cannot smuggle in a reserved name or break anything with odd values.
def test_values_from_elsewhere(nested, world):
    session, _card = nested
    session.flush()
    path = world / ".canvas" / "shell_canvas.json"
    document = read_document(world)
    for group in document["groups"]:
        group["values"] = {"LD_PRELOAD": "evil.so", "PATH": "/evil", "colour": 7} if group["placement_id"] == "outer" else ["odd"]
    next(one for one in document["cards"] if one["placement_id"] == "fs:job.sh")["every"] = "soon"
    # As a canvas from before the library, in one file.
    path.write_text(json.dumps(document))
    (path.parent / "hypergraph.json").unlink()
    session.reload()
    assert values_around(session.scene, "n") == {"colour": "7"}
    assert run(session, session.scene.card_by_id("fs:job.sh")).lines == ["7"]


# A linked note takes the values of the place where the link is.
def test_a_link_takes_the_values_here(world):
    inner = CanvasSession(world / "sub", clock=Clock())
    inner.run(add_note_command(0, 300, placement_id="t", w=300, note_text="hello ${name}"))
    inner.flush()
    session = CanvasSession(world, clock=Clock())
    session.run(add_link_command(session.canvas_of(world / "sub").card_by_id("t"), "sub", "t", 0, 500))
    link = session.scene.cards[-1].placement_id
    session.run(group_command([link, "fs:a.txt"], group_id="g"))
    session.run(set_values_command("g", {"name": "Ada"}))
    assert "hello Ada" in written(session)
    session.run(remove_command(["g"]))
    assert "hello ${name}" in written(session)
