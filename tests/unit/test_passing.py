"""What passes through pipes is seen on the arrows, flows go on and on, and everything can be stopped at once."""

import time

import pytest

from workspace_shell_dpg.drawing import Line, Words, draw_canvas
from workspace_shell_dpg.menu import (
    add_command_command,
    add_note_command,
    build_canvas_menu,
    build_relation_menu,
    relate_command,
)
from workspace_shell_dpg.session import CanvasSession


# End every program when a test is over.
@pytest.fixture
def session(session):
    yield session
    session.close()


# Put commands on the canvas, or notes where the text begins with “note:”.
def put(session, **cards):
    for place, (name, text) in enumerate(cards.items()):
        if text.startswith("note:"):
            command = add_note_command(900, place * 260, w=300, h=200, placement_id=name, note_text=text[5:])
        else:
            command = add_command_command(900, place * 260, text, placement_id=name)
        assert session.run(command).ok


# Connect cards and give the arrow.
def pipe(session, *ends, words="|"):
    assert session.run(relate_command(list(ends), words)).ok, session.message
    return session.scene.cards[-1]


# Give the last run of a card by its name.
def last(session, name):
    return session.output_of(session.scene.card_by_id(name))


# Give a program real time until something holds.
def until(session, check):
    deadline = time.time() + 10
    while not check():
        assert time.time() < deadline, "it took too long"
        session.tick()
        time.sleep(0.005)


# Wait until nothing runs any more.
def ended(session):
    until(session, lambda: not any(run.running for run in session.runner.runs.values()))


# Run from one card and wait until everything has ended.
def finish(session, start):
    assert session.run_script(session.scene.card_by_id(start)), session.message
    ended(session)


# Give everything that is written on the screen.
def written(session):
    session.fit(1400, 900)
    return [op.text for op in draw_canvas(session, 1400, 900) if isinstance(op, Words)]


# ---- on the arrow ----


# An arrow says how many lines went through and which was the last; errors do not pass.
def test_lines_on_the_arrow(session):
    put(session, a="seq 1 100; echo bad >&2", b="cat", c="cat")
    assert not any("line" in text or "passed" in text for text in written(session))
    pipe(session, "a", "b")
    pipe(session, "a", "c", words="| grep 7")
    finish(session, "a")
    seen = written(session)
    assert "100 lines · 100" in seen and "19 lines · 97" in seen


# One line is one, a last line without a break counts, and nothing is said as nothing.
@pytest.mark.parametrize("says, words", [("echo x", "1 line · x"), ("printf 'a\\nb'", "2 lines · b"), ("true", "nothing passed")])
def test_small_numbers(session, says, words):
    put(session, a=says, b="cat")
    pipe(session, "a", "b")
    finish(session, "a")
    assert words in written(session)


# Big numbers are easy to read, and a long line is cut.
def test_big_numbers(session):
    put(session, a="seq 1 1234567 | tail -1234567; printf 'long %.0s' $(seq 200)", b="cat >/dev/null")
    pipe(session, "a", "b")
    finish(session, "a")
    text = next(text for text in written(session) if "lines ·" in text)
    assert text.startswith("1 234 568 lines · long") and text.endswith("…") and len(text) < 60


# While it runs the number grows and the arrow is thicker.
def test_while_it_runs(session):
    put(session, a="echo one; read x; echo two", b="cat")
    pipe(session, "a", "b")
    a = session.scene.card_by_id("a")
    # Give the thickness of the arrow.
    def thickness():
        session.fit(1400, 900)
        return max(op.thickness for op in draw_canvas(session, 1400, 900) if isinstance(op, Line))

    session.run_script(a)
    until(session, lambda: "1 line · one" in written(session))
    thick = thickness()
    session.send_line(a, "go on")
    ended(session)
    assert "2 lines · two" in written(session) and thickness() < thick


# An arrow that was drawn later, or another word, says nothing about that run.
def test_only_what_took_part(session):
    put(session, a="echo x", b="cat", c="cat")
    pipe(session, "a", "b")
    finish(session, "a")
    later = pipe(session, "a", "c")
    assert session.passing(later, session.folder) is None
    assert written(session).count("1 line · x") == 1


# The menu of an arrow lists what passed. A failed filter says why there.
def test_what_passed(session):
    put(session, a="seq 1 5; echo bad >&2", b="cat", c="cat")
    plain, broken = pipe(session, "a", "b"), pipe(session, "a", "c", words="| no-such")
    assert "What passed…" in [item.label for item in build_relation_menu(plain, [], flow="ready").items]
    assert session.what_was_said(plain) is None
    finish(session, "a")
    assert session.what_was_said(plain)[1] == ["1", "2", "3", "4", "5"]
    assert "no-such" in " ".join(session.what_was_said(broken)[1])
    assert "bad" in session.what_was_said(session.scene.card_by_id("a"))[1]


# Many programs keep their lines back when no terminal is there. In a flow they come at once.
@pytest.mark.parametrize("words", ["| grep o", "| sed s/x/y/", "| tr a-z A-Z", "| cut -c1-9"])
def test_lines_come_at_once(session, words):
    put(session, a="echo one; sleep 60", b="cat")
    arrow = pipe(session, "a", "b", words=words)
    session.run_script(session.scene.card_by_id("a"))
    until(session, lambda: session.passing(arrow, session.folder).passed_count == 1)


# ---- on the cards ----


# A running program shows its newest lines; after a normal end the beginning is shown.
def test_the_newest_lines(session):
    put(session, a="seq 1 300; read x; true")
    card = session.scene.card_by_id("a")
    session.run_script(card)
    until(session, lambda: "300" in written(session))
    session.end_input(card)
    ended(session)
    assert "300" not in written(session) and "1" in written(session)
    session.run_script(card)
    until(session, lambda: "300" in written(session))
    session.stop_script(card)
    ended(session)
    # What was seen last stays when somebody stops it.
    assert "300" in written(session)


# ---- on and on ----


# A flow without any script can repeat too, asked for from any card or from the arrow.
@pytest.mark.parametrize("asked", ["fs:a.txt", "n", "arrow"])
def test_repeating_without_a_script(session, world, asked):
    put(session, n="note:screen")
    arrow = pipe(session, "fs:a.txt", "n")
    card = arrow if asked == "arrow" else session.scene.card_by_id(asked)
    assert session.repeat_script(card, "5"), session.message
    ended(session)
    (world / "a.txt").write_text("changed")
    session.clock.now += 6
    until(session, lambda: "changed" in written(session))
    # It is asked about in one place, wherever one asks, and 0 ends it.
    assert all(session.timekeeper(one).every == 5 for one in (arrow, session.scene.card_by_id("n")))
    assert session.repeat_script(session.scene.card_by_id("n"), "0")
    assert session.script_state(arrow) != "repeating" and not any(card.every for card in session.scene.cards)


# The number of seconds is saved for a note too, and nothing starts by itself.
def test_saving(session, world):
    put(session, n="note:x", b="cat")
    pipe(session, "n", "b")
    session.repeat_script(session.scene.card_by_id("n"), "7")
    session.flush()
    other = CanvasSession(world)
    assert other.scene.card_by_id("n").every == 7
    other.tick()
    assert not other.runner.runs and other.running_count() == 0


# Until the next run says something the last result stays, on cards, screens and arrows.
def test_no_blinking(session, world):
    put(session, a="test -e slow && sleep 0.5; echo first", n="note:")
    pipe(session, "a", "n")
    session.repeat_script(session.scene.card_by_id("a"), "5")
    ended(session)
    before = [text for text in written(session) if ":" not in text]
    assert before.count("first") == 2 and "1 line · first" in before
    # The next run takes its time.
    (world / "slow").touch()
    run = last(session, "a")
    session.clock.now += 6
    session.tick()
    assert last(session, "a") is not run and last(session, "a").text == ""
    after = [text for text in written(session) if ":" not in text]
    assert after.count("first") == 2 and "1 line · first" in after


# A run that was asked for by hand begins with an empty card.
def test_by_hand_begins_empty(session):
    put(session, a="read x; echo $x")
    card = session.scene.card_by_id("a")
    session.run_script(card)
    session.send_line(card, "old")
    ended(session)
    session.run_script(card)
    assert "old" not in written(session)


# ---- stopping ----


# What runs and what waits for its next turn is counted without filters, and all of it can be stopped at once.
def test_stop_everything(session):
    put(session, a="sleep 60", b="cat", c="echo x", d="sleep 60")
    pipe(session, "a", "b", words="| grep x")
    for name in ("a", "d"):
        session.run_script(session.scene.card_by_id(name))
    assert session.running_count() == 3
    session.repeat_script(session.scene.card_by_id("c"), "5")
    until(session, lambda: not last(session, "c").running)
    assert session.running_count() == 4
    assert "stop_all" in [item.id for item in build_canvas_menu(0, 0, running=4).items]
    assert "stop_all" not in [item.id for item in build_canvas_menu(0, 0).items]
    session.stop_everything()
    ended(session)
    session.clock.now += 6
    session.tick()
    assert session.running_count() == 0
