"""Filters on arrows, and notes and files at the ends of pipes."""

import time

import pytest

from workspace_shell_dpg.drawing import PIPE_COLOR, WARN, Box, Words, draw_canvas
from workspace_shell_dpg.menu import (
    add_command_command,
    add_note_command,
    build_context_menu,
    build_relation_menu,
    group_command,
    label_command,
    relate_command,
    remove_command,
    set_note_text_command,
    set_values_command,
)


# End every program when a test is over.
@pytest.fixture
def session(session):
    yield session
    session.close()


# Put a command on the canvas.
def command(session, name, text, y=0):
    assert session.run(add_command_command(900, y, text, placement_id=name)).ok


# Put a note on the canvas.
def note(session, name, text, y=0):
    assert session.run(add_note_command(500, y, w=300, h=200, placement_id=name, note_text=text)).ok
    return session.scene.card_by_id(name)


# Connect cards and give the arrow.
def pipe(session, *ends, words="|"):
    before = {card.placement_id for card in session.scene.cards}
    assert session.run(relate_command(list(ends), words)).ok, session.message
    return next(card for card in session.scene.cards if card.placement_id not in before)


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


# Run from one card and wait until everything has ended.
def finish(session, start):
    card = session.scene.card_by_id(start)
    assert session.run_script(card), session.message
    until(session, lambda: not any(run.running for run in session.runner.runs.values()))


# Give all shapes on the screen, and all words among them.
def shapes(session):
    session.fit(1400, 900)
    return draw_canvas(session, 1400, 900)


# Give everything that is written on the screen.
def written(session):
    return [op.text for op in shapes(session) if isinstance(op, Words)]


# ---- filters ----


# Only what the filter lets through arrives; the sender still shows all.
def test_a_filter(session):
    command(session, "a", "printf 'error 1\\nfine\\nerror 2\\n'")
    command(session, "b", "cat")
    pipe(session, "a", "b", words="| grep error | tail -1")
    finish(session, "b")
    assert (last(session, "a").text, last(session, "b").text) == ("error 1\nfine\nerror 2", "error 2")


# Two arrows from one card can let different things through, to two cards or to one.
def test_different_filters(session):
    command(session, "a", "seq 1 9")
    command(session, "b", "sort | tr -d '\\n'")
    command(session, "c", "cat")
    pipe(session, "a", "b", words="| grep 3")
    pipe(session, "a", "b", words="| grep 7")
    pipe(session, "a", "b", words="| grep 7")
    pipe(session, "a", "c", words="| tail -1")
    finish(session, "a")
    assert (last(session, "b").text, last(session, "c").text) == ("37", "9")


# One arrow with several tips filters once for all of them.
def test_a_filter_for_several(session):
    for name, text in (("a", "seq 1 9"), ("b", "cat"), ("c", "cat")):
        command(session, name, text)
    pipe(session, "a", "b", "c", words="| wc -l")
    finish(session, "a")
    assert last(session, "b").text.strip() == last(session, "c").text.strip() == "9"


# A filter knows the values of its sender.
def test_a_filter_takes_values(session):
    command(session, "a", "seq 1 9")
    command(session, "b", "cat")
    note(session, "n", "x")
    session.run(group_command(["a", "n"], group_id="g"))
    session.run(set_values_command("g", {"WHICH": "4"}))
    pipe(session, "a", "b", words="| grep $WHICH")
    finish(session, "a")
    assert last(session, "b").text == "4"


# A filter that fails is seen on its arrow, and its menu shows why. One that finds nothing is no failure.
@pytest.mark.parametrize("words, bad", [("| no-such-program", True), ("| grep nothing", False)])
def test_a_failing_filter(session, words, bad):
    command(session, "a", "echo x")
    command(session, "b", "cat", y=300)
    arrow = pipe(session, "a", "b", words=words)
    finish(session, "a")
    borders = {op.border for op in shapes(session) if isinstance(op, Box)}
    assert (WARN in borders, PIPE_COLOR in borders) == (bad, not bad)
    assert ("no-such-program" in session.output_of(arrow).text) == bad


# Another filter was not asked for by anybody, so the flow ends.
def test_changing_a_running_filter(session):
    command(session, "a", "sleep 60")
    command(session, "b", "cat")
    arrow = pipe(session, "a", "b", words="| grep x")
    session.run_script(session.scene.card_by_id("a"))
    runs = [last(session, "a"), last(session, "b")]
    session.run(label_command(arrow.placement_id, "| grep y"))
    until(session, lambda: not any(run.running for run in runs))


# A circle through filters is found, and only cards are named.
def test_a_circle_through_filters(session):
    command(session, "a", "cat 1")
    command(session, "b", "cat 2")
    pipe(session, "a", "b", words="| grep x")
    pipe(session, "b", "a", words="| grep y")
    assert not session.run_script(session.scene.card_by_id("a"))
    assert "cat 1" in session.message and "circle" in session.message and "grep" not in session.message


# ---- where a flow begins ----


# A note sends its words, with values filled in and a line break at the end.
def test_a_note_sends_its_words(session):
    note(session, "n", "pear\n${FRUIT}")
    command(session, "b", "sort; echo end")
    note(session, "other", "x")
    session.run(group_command(["n", "other"], group_id="g"))
    session.run(set_values_command("g", {"FRUIT": "apple"}))
    pipe(session, "n", "b")
    finish(session, "b")
    assert last(session, "b").text == "apple\npear\nend"
    # New words are sent at the next run.
    session.run(set_note_text_command("n", "fig"))
    finish(session, "n")
    assert last(session, "b").text == "fig\nend"


# A long note does not hold up the window, also when nobody reads it.
def test_a_long_note(session):
    note(session, "n", "word " * 200_000)
    # Whoever waits for this program waits a second. A busy computer needs far less only to start it.
    command(session, "b", "sleep 1; true")
    pipe(session, "n", "b")
    began = time.time()
    assert session.run_script(session.scene.card_by_id("n"))
    assert time.time() - began < 0.5
    until(session, lambda: not last(session, "n").running)


# A file sends its contents and keeps its look. The file stays as it is.
def test_a_file_sends_its_contents(session, world):
    command(session, "b", "tr a-z A-Z")
    pipe(session, "fs:a.txt", "b")
    look = session.scene.card_by_id("fs:a.txt").representation_id
    finish(session, "b")
    assert last(session, "b").text == "ALPHA"
    assert session.scene.card_by_id("fs:a.txt").representation_id == look and (world / "a.txt").read_text() == "alpha"


# A file linked from another folder is read there. A script there is not run from here.
def test_a_linked_file(session, world):
    (world / "sub" / "job.sh").write_text("echo ran")
    sub = (world / "sub").resolve()
    command(session, "b", "cat")
    for name in ("fs:inner.txt", "fs:job.sh"):
        session.use_here(session.canvas_of(sub).card_by_id(name), sub, (0, 600))
        link = session.scene.cards[-1].placement_id
        pipe(session, link, "b")
        if name == "fs:inner.txt":
            finish(session, "b")
            assert last(session, "b").text == "inner words"
            session.run(remove_command([link]))
    assert not session.run_script(session.scene.card_by_id("b"))
    assert "job.sh" in session.message


# A file that is gone or may not be read is named, and nothing stays running.
def test_a_file_that_cannot_be_read(session, world):
    command(session, "b", "cat")
    pipe(session, "fs:a.txt", "b")
    (world / "a.txt").chmod(0)
    assert not session.run_script(session.scene.card_by_id("b")) and "a.txt" in session.message
    (world / "a.txt").unlink()
    assert not session.run_script(session.scene.card_by_id("b")) and "a.txt" in session.message
    assert not session.runner.runs


# ---- where a flow ends ----


# A note shows what arrives below its own words, which stay as they are. Nothing of it is saved.
def test_a_note_as_a_screen(session, world):
    command(session, "a", "echo news")
    screen = note(session, "n", "My screen")
    arrow = pipe(session, "a", "n")
    finish(session, "n")
    seen = written(session)
    assert seen.index("My screen") < seen.index("news", seen.index("My screen"))
    assert screen.note_text == "My screen"
    session.flush()
    assert "news\"" not in (world / ".canvas" / "shell_canvas.json").read_text().replace("echo news", "")
    # Without the pipe it is an ordinary note again.
    session.run(remove_command([arrow.placement_id]))
    assert written(session).count("news") == 1


# Of much that arrives the latest is shown, and the note's own words keep their place.
def test_a_screen_shows_the_latest(session):
    command(session, "a", "seq 1 5000")
    note(session, "n", "long words " * 200)
    pipe(session, "a", "n")
    finish(session, "a")
    seen = written(session)
    assert "5000" in seen and "4999" in seen and any("long words" in text for text in seen)


# A note in the middle passes on what arrives, not its own words.
def test_a_note_in_the_middle(session):
    command(session, "a", "echo through")
    note(session, "n", "my words")
    command(session, "b", "cat")
    pipe(session, "a", "n")
    pipe(session, "n", "b")
    finish(session, "a")
    assert last(session, "b").text == last(session, "n").text == "through"


# A file sent straight to a note, without any script.
def test_a_file_to_a_note(session):
    note(session, "n", "")
    pipe(session, "fs:a.txt", "n", words="| rev")
    finish(session, "n")
    assert "ahpla" in written(session)


# ---- menus ----


# Notes, files and arrows of a flow can run and stop it; others say nothing about running.
def test_the_menus(session):
    command(session, "a", "cat")
    screen = note(session, "n", "x")
    alone = note(session, "m", "y")
    arrow = pipe(session, "a", "n", words="| sort")
    word = pipe(session, "a", "m", words="explains")

    # List the labels in the menu of a card.
    def labels(card):
        state = session.script_state(card)
        menu = build_context_menu(card, session.registry, script=state, connected=session.connected_count(card), scripted=session.is_script(card))
        return [item.label for item in menu.items]

    # List the labels in the menu of an arrow.
    def on_arrow(card):
        menu = build_relation_menu(card, [], flow=session.script_state(card), connected=session.connected_count(card))
        return [item.label for item in menu.items]

    assert {"Run 2 connected cards", "Run every…"} <= set(labels(screen))
    assert not any(label.startswith("Run") for label in [*labels(alone), *on_arrow(word)])
    assert {"Run 2 connected cards", "What passed…"} <= set(on_arrow(arrow))
    assert session.run_script(arrow), session.message
    assert "Stop 2 connected cards" in on_arrow(arrow) and "Stop 2 connected cards" in labels(screen)
    session.stop_script(arrow)
    until(session, lambda: not any(run.running for run in session.runner.runs.values()))


# The pipe is offered where one can be drawn and something in it can run.
def test_the_offer(session):
    command(session, "a", "cat")
    note(session, "n", "x")
    note(session, "m", "y")
    pipe(session, "a", "n", words="| sort")
    assert session.words_to_offer(["n", "a"])[0] == "|" and "| sort" in session.words_to_offer(["a", "n"])
    for chosen in (["n", "m"], ["a", "fs:a.txt"]):
        assert not any(word.startswith("|") for word in session.words_to_offer(chosen))
