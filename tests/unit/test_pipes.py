"""Pipes: what one card says goes to the next, and connected cards run and stop together."""

import time

import pytest

from workspace_shell_dpg.drawing import PIPE_COLOR, Line, draw_canvas
from workspace_shell_dpg.menu import (
    add_command_command,
    add_note_command,
    build_context_menu,
    label_command,
    relate_command,
    remove_command,
    set_note_text_command,
)
from workspace_shell_dpg.runner import STOP_AFTER


# End every program when a test is over.
@pytest.fixture
def session(session):
    yield session
    session.close()


# Put commands on the canvas, named a, b, c… and connect them as "ab bc".
@pytest.fixture
def flow(session):
    def make(arrows, **commands):
        for place, (name, text) in enumerate(commands.items()):
            assert session.run(add_command_command(900, place * 200, text, placement_id=name)).ok
        for ends in arrows.split():
            assert session.run(relate_command(list(ends), "|")).ok
        return session

    return make


# Give a program real time until something holds.
def until(session, check):
    deadline = time.time() + 10
    while not check():
        assert time.time() < deadline, "it took too long"
        session.tick()
        time.sleep(0.005)


# Give the last run of a card by its name.
def last(session, name):
    return session.output_of(session.scene.card_by_id(name))


# Run from one card and wait until everything has ended. Give the text of each card.
def finish(session, start, names="abcd"):
    assert session.run_script(session.scene.card_by_id(start)), session.message
    cards = [name for name in names if session.scene.find_card(name)]
    until(session, lambda: all(last(session, name) and not last(session, name).running for name in cards))
    return {name: last(session, name).text for name in cards}


# ---- what arrives ----


# Run on either card starts both, and each shows what it said.
@pytest.mark.parametrize("start", ["a", "b"])
def test_two_cards(flow, start):
    session = flow("ab", a="printf 'pear\\napple\\n'", b="sort")
    assert finish(session, start) == {"a": "pear\napple", "b": "apple\npear"}
    assert last(session, "b").status.endswith("ok")


# A chain passes things on; a file that is a script takes part like a command, in its own folder.
def test_a_chain_with_a_script(session, world):
    (world / "count.sh").write_text("wc -l < /dev/stdin; cat a.txt\n")
    session.reload()
    for name, text in (("a", "seq 1 500"), ("b", "grep 7"), ("d", "tr a-z A-Z")):
        session.run(add_command_command(900, 0, text, placement_id=name))
    for ends in (["a", "b"], ["b", "fs:count.sh"], ["fs:count.sh", "d"]):
        session.run(relate_command(ends, "|"))
    expected = sum("7" in str(number) for number in range(1, 501))
    assert finish(session, "a")["d"].split() == [str(expected), "ALPHA"]
    assert session.scene.card_by_id("fs:count.sh").representation_id == "output"


# Every reader gets everything, also when one arrow has several tips.
def test_several_readers(flow):
    session = flow("abc", a="seq 1 20000", b="wc -l", c="tail -1")
    said = finish(session, "c")
    assert (said["b"].strip(), said["c"]) == ("20000", "20000")


# Lines of several senders are mixed, but never torn.
def test_several_senders(flow):
    long = "for i in $(seq 1 3000); do echo {}; done"
    session = flow("ac bc", a=long.format("a" * 70), b=long.format("b" * 90), c="sort | uniq -c")
    lines = [line.split() for line in finish(session, "a")["c"].split("\n")]
    assert lines == [["3000", "a" * 70], ["3000", "b" * 90]]


# Two arrows between the same cards do not send everything twice.
def test_the_same_arrow_twice(flow):
    assert finish(flow("ab ab", a="echo x", b="wc -l"), "a")["b"].strip() == "1"


# The end of a file without a last line break arrives too.
def test_no_last_line_break(flow):
    assert finish(flow("ac bc", a="printf one", b="true", c="cat"), "a")["c"] == "one"


# Errors stay on their card and are not sent on.
def test_errors_stay(flow):
    session = flow("ab", a="echo bad >&2; echo good; exit 3", b="cat")
    said = finish(session, "a")
    assert said["b"] == "good" and set(said["a"].split()) == {"bad", "good"}
    assert last(session, "a").status.endswith("error 3")


# An ordinary word sends nothing and starts nothing else.
def test_other_words_send_nothing(session):
    session.run(add_command_command(0, 0, "echo x", placement_id="a"))
    session.run(add_command_command(0, 0, "echo y", placement_id="b"))
    session.run(relate_command(["a", "b"], "explains"))
    session.run_script(session.scene.card_by_id("a"))
    assert last(session, "b") is None


# ---- ending ----


# A sender without end stops when its reader has enough, and that is no error.
def test_an_endless_sender(flow):
    session = flow("ab", a="yes", b="head -3")
    assert finish(session, "a")["b"] == "y\ny\ny"
    assert last(session, "a").status.endswith("ended with its reader") and not last(session, "a").failed


# A slow reader holds its sender back.
def test_a_slow_reader(flow):
    session = flow("ab", a="seq 1 200000; echo done >&2", b="sleep 0.4; tail -1")
    session.run_script(session.scene.card_by_id("a"))
    waited = time.time() + 0.25
    until(session, lambda: time.time() > waited)
    assert "done" not in last(session, "a").text
    until(session, lambda: not last(session, "b").running)
    assert last(session, "b").text == "200000"


# Stop on one card ends all, also when that card itself has ended long ago.
def test_stop_ends_all(flow):
    session = flow("ab bc", a="echo x", b="cat; sleep 60", c="cat")
    card = session.scene.card_by_id("a")
    session.run_script(card)
    until(session, lambda: not last(session, "a").running)
    assert session.script_state(card) == "running"
    session.stop_script(card)
    until(session, lambda: not any(last(session, name).running for name in "abc"))
    assert session.script_state(card) == "ready"


# A flow that does not listen to the request to stop ends by force, and can be run again.
def test_stop_by_force(flow):
    session = flow("ab", a="trap '' TERM; echo ready; while :; do sleep 0.05; done", b="trap '' TERM; while :; do sleep 0.05; done")
    session.run_script(session.scene.card_by_id("a"))
    until(session, lambda: "ready" in last(session, "a").text)
    session.stop_script(session.scene.card_by_id("b"))
    session.clock.now += STOP_AFTER
    until(session, lambda: not last(session, "a").running and not last(session, "b").running)
    assert session.run_script(session.scene.card_by_id("a"))


# Without its card a program could not be stopped, so removing one ends the flow. Leaving the canvas too.
def test_removing_and_leaving(flow, world):
    session = flow("ab", a="sleep 60", b="cat")
    session.run_script(session.scene.card_by_id("a"))
    run = last(session, "b")
    session.run(remove_command(["a"]))
    until(session, lambda: not run.running)
    session.undo()
    session.run_script(session.scene.card_by_id("a"))
    runs = [last(session, "a"), last(session, "b")]
    session.enter(world / "sub")
    until(session, lambda: not any(run.running for run in runs))


# ---- input ----


# The first card can be typed to; one that is fed cannot.
def test_typing_to_the_first(flow):
    session = flow("ab", a="cat", b="tr a-z A-Z")
    a, b = session.scene.card_by_id("a"), session.scene.card_by_id("b")
    session.run_script(b)
    assert session.hears(a) and not session.hears(b)
    assert session.send_line(a, "hello")
    session.end_input(a)
    until(session, lambda: not last(session, "b").running)
    assert last(session, "b").text == "HELLO"


# ---- again and again ----


# Repeating one card repeats the flow, until something in it changes.
def test_repeating(flow):
    session = flow("ab", a="echo x", b="cat")
    a, b = session.scene.card_by_id("a"), session.scene.card_by_id("b")
    assert session.repeat_script(b, "5")
    until(session, lambda: not last(session, "a").running and not last(session, "b").running)
    first = last(session, "a")
    assert session.script_state(a) == "repeating"
    session.clock.now += 6
    session.tick()
    assert last(session, "a") is not first
    until(session, lambda: not last(session, "a").running and not last(session, "b").running)
    # Nobody pressed Run for the new words.
    session.run(set_note_text_command("a", "echo changed"))
    session.clock.now += 6
    session.tick()
    assert last(session, "a") is None and session.script_state(b) == "ready"


# Stop on the other card ends the repeating too.
def test_stop_repeating(flow):
    session = flow("ab", a="echo x", b="cat")
    session.repeat_script(session.scene.card_by_id("b"), "5")
    session.stop_script(session.scene.card_by_id("a"))
    assert session.script_state(session.scene.card_by_id("b")) != "repeating"
    until(session, lambda: not last(session, "b").running)
    assert session.script_state(session.scene.card_by_id("b")) == "ready"


# ---- refusals ----


# A circle is refused with the cards in it, and nothing starts.
def test_circles(flow):
    session = flow("ab bc cb", a="echo first", b="echo second", c="echo third")
    assert not session.run_script(session.scene.card_by_id("a"))
    assert "circle" in session.message and "second" in session.message and "third" in session.message
    assert "first" not in session.message and not session.runner.runs


# What cannot take part yet is named.
def test_what_cannot_take_part(session):
    session.run(add_command_command(0, 0, "cat", placement_id="a"))
    session.run(add_note_command(0, 0, placement_id="n", note_text="my words"))
    session.run(relate_command(["n", "a"], "|"))
    assert not session.run_script(session.scene.card_by_id("a"))
    assert "my words" in session.message and not session.runner.runs


# A filter is not taken for an ordinary word.
def test_a_filter_is_refused(flow):
    session = flow("ab", a="echo x", b="cat")
    arrow = next(card.placement_id for card in session.scene.cards if card.ends)
    session.run(label_command(arrow, "| grep x"))
    assert not session.run_script(session.scene.card_by_id("a"))
    assert "filter" in session.message and not session.runner.runs


# When one card cannot be started, the others do not stay running.
def test_one_cannot_start(session, world):
    (world / "odd.sh").write_text("#!/no/such/program\n")
    session.reload()
    session.run(add_command_command(0, 0, "sleep 60", placement_id="a"))
    session.run(relate_command(["a", "fs:odd.sh"], "|"))
    assert not session.run_script(session.scene.card_by_id("a"))
    assert "odd.sh" in session.message and not session.runner.runs


# ---- looks ----


# The menu says how many cards run together.
def test_the_menu(flow):
    session = flow("ab bc", a="echo x", b="cat", c="cat")
    card = session.scene.card_by_id("b")
    menu = build_context_menu(card, session.registry, script="ready", connected=session.connected_count(card))
    assert "Run 3 connected cards" in [item.label for item in menu.items]
    session.run(remove_command(["a", "c"]))
    assert session.connected_count(card) == 1


# A pipe has its own colour, an ordinary relation has not.
def test_the_colour(flow):
    session = flow("ab", a="echo x", b="cat")
    session.scene.card_by_id("a").x = 100
    session.fit(1000, 640)
    lines = lambda: {op.color for op in draw_canvas(session, 1000, 640) if isinstance(op, Line)}
    assert lines() == {PIPE_COLOR}
    arrow = next(card.placement_id for card in session.scene.cards if card.ends)
    session.run(label_command(arrow, "explains"))
    assert PIPE_COLOR not in lines()


# For scripts and commands the pipe is offered first.
def test_offered_first(flow):
    session = flow("", a="echo x", b="cat")
    assert session.words_to_offer(["a", "b"])[0] == "|"
    assert "|" not in session.words_to_offer(["a", "fs:a.txt"])
