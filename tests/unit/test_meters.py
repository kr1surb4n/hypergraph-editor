"""Output as a big number, bars or a line over time, and the monitors that come with the program."""

import time

import pytest

from workspace_shell_dpg.drawing import METER, Box, Line, Words, draw_canvas
from workspace_shell_dpg.menu import (
    add_command_command,
    add_note_command,
    build_canvas_menu,
    build_context_menu,
    label_command,
    relate_command,
    set_representation_command,
)
from workspace_shell_dpg.meters import latest, read_value
from workspace_shell_dpg.monitors import MONITORS
from workspace_shell_dpg.session import CanvasSession


# End every program when a test is over.
@pytest.fixture
def session(session):
    yield session
    session.close()


# Put a command with a look on the canvas.
def meter(session, text, look, name="c"):
    assert session.run(add_command_command(900, 0, text, placement_id=name)).ok
    assert session.run(set_representation_command(name, look)).ok
    return session.scene.card_by_id(name)


# Give a program real time until something holds.
def until(session, check):
    deadline = time.time() + 10
    while not check():
        assert time.time() < deadline, "it took too long"
        session.tick()
        time.sleep(0.005)


# Run a card and wait for its end.
def finish(session, card):
    assert session.run_script(card), session.message
    until(session, lambda: not session.output_of(card).running)


# Give all shapes on the screen at life size.
def shapes(session):
    session.camera.pan_x, session.camera.pan_y, session.camera.zoom = -800, 50, 1.0
    return draw_canvas(session, 1400, 900)


# Give everything that is written on the screen.
def written(session):
    return [op.text for op in shapes(session) if isinstance(op, Words)]


# Give the bars as shares of their full length.
def shares(session):
    boxes = [op for op in shapes(session) if isinstance(op, Box)]
    bars = [box for box in boxes if box.fill == METER]
    # The track is the box that starts at the same corner.
    return [round((bar.x2 - bar.x1) / max(b.x2 - b.x1 for b in boxes if (b.x1, b.y1) == (bar.x1, bar.y1)), 2) for bar in bars]


# ---- reading numbers ----


# A line says a number, its name, its unit and how much there can be.
@pytest.mark.parametrize(
    "line, number, shown, label, most",
    [
        ("Processor 37%", 37, "37%", "Processor", 100),
        ("/dev/sda1  100G  45G  45% /home", 45, "45%", "/dev/sda1 100G 45G", 100),
        ("Memory 5.2/15.6 GB", 5.2, "5.2/15.6 GB", "Memory", 15.6),
        ("3 of 12 done", 3, "3 of 12", "done", 12),
        ("Received 12 kB/s", 12, "12 kB/s", "Received", None),
        ("load average: 0,52, 0,48, 0,40", 0.52, "0,52", "load average", None),
        ("temp:45.5°C", 45.5, "45.5°C", "temp", None),
        ("Mem: 15Gi", 15, "15Gi", "Mem", None),
        ("1,234,567", 1234567, "1,234,567", "", None),
        ("12 file2.txt", 12, "12", "file2.txt", None),
        ("python3 -4", -4, "-4", "python3", None),
    ],
)
def test_reading(line, number, shown, label, most):
    value = read_value(line)
    assert (value.number, value.shown, value.label, value.most) == (number, shown, label, most)


# Times, dates, versions, names and odd things are no numbers.
@pytest.mark.parametrize("line", ["", "hello", "09:18:49", "2026-12-28", "v1.2.3", "1.2.3", "sda1", "nan inf", "0x1f", "9" * 400, "5/0"])
def test_no_number(line):
    value = read_value(line)
    assert value is None or (line == "5/0" and value.most is None)


# Of every name the latest number counts, in the order in which the names came.
def test_the_latest_of_each_name():
    found = latest(["a 1", "b 2", "words", "a 3"])
    assert [(value.label, value.number) for value in found] == [("a", 3), ("b", 2)]


# ---- looks ----


# The last number stands big on the card, as big as fits, with its name below.
def test_a_big_number(session):
    card = meter(session, "echo Load 3; echo Load 42 W", "number")
    finish(session, card)
    big = next(op for op in shapes(session) if isinstance(op, Words) and op.text == "42 W")
    assert big.size > 30 and "Load" in written(session)
    # A long one has to be smaller.
    session.run(add_command_command(900, 300, "echo 123456789.123456 kB/s", placement_id="long"))
    session.run(set_representation_command("long", "number"))
    finish(session, session.scene.card_by_id("long"))
    long = next(op for op in shapes(session) if isinstance(op, Words) and op.text == "123456789.123456 kB/s")
    assert long.size < big.size


# Bars are as long as their share, with name and number on them.
def test_bars(session):
    card = meter(session, "echo a 50%; echo b 1/4; echo c 200%; echo d -5%", "bars")
    card.h = 260
    finish(session, card)
    assert shares(session)[:3] == [0.5, 0.25, 1.0]
    seen = written(session)
    assert {"a", "50%", "b", "1/4", "c", "d", "-5%"} <= set(seen)


# Without a natural end the highest number is the full length.
def test_bars_without_an_end(session):
    finish(session, meter(session, "echo a 10; echo b 40", "bars"))
    assert shares(session) == [0.25, 1.0]


# More bars than fit are said.
def test_many_bars(session):
    finish(session, meter(session, "for i in $(seq 50); do echo n$i $i%; done", "bars"))
    assert 2 <= len(shares(session)) < 50 and any("more" in text for text in written(session))


# Every line of a program is a point; a percentage has a fixed scale, other numbers fill the height.
@pytest.mark.parametrize("unit, high", [("%", 0.12), ("", 1.0)])
def test_a_curve(session, unit, high):
    finish(session, meter(session, f"for i in 0 5 10; do echo Load $i{unit}; done", "curve"))
    lines = [op for op in shapes(session) if isinstance(op, Line) and op.color == METER]
    assert len(lines) == 2 and lines[0].x2 == lines[1].x1 and lines[1].y2 < lines[0].y1
    frame = next(op for op in shapes(session) if isinstance(op, Box) and op.x1 == pytest.approx(lines[0].x1))
    assert (lines[0].y1 - lines[1].y2) / (frame.y2 - frame.y1) == pytest.approx(high, abs=0.1)
    assert f"10{unit}" in " ".join(written(session))


# A repeated program gives a point for each run, but not for one that failed. Run by hand begins anew.
def test_a_curve_over_runs(session, world):
    (world / "n").write_text("1")
    card = meter(session, "echo first 99; read n < n; echo $n; test $n != 3", "curve")
    session.repeat_script(card, "5")
    for number in ("2", "3", "4"):
        until(session, lambda: not session.output_of(card).running)
        (world / "n").write_text(number)
        session.clock.now += 6
        session.tick()
    until(session, lambda: not session.output_of(card).running)
    assert [value.number for value in session.numbers_of(session.output_of(card))] == [1, 2, 4]
    session.stop_script(card)
    finish(session, card)
    assert [value.number for value in session.numbers_of(session.output_of(card))] == [4]


# Very many lines keep the picture quick: only the latest are drawn.
def test_a_long_curve(session):
    finish(session, meter(session, "seq 1 20000", "curve"))
    assert len([op for op in shapes(session) if isinstance(op, Line) and op.color == METER]) == 299


# Without a number, after an error and before the first run the words are shown.
@pytest.mark.parametrize("look", ["number", "bars", "curve"])
@pytest.mark.parametrize("text, words", [("echo no such thing", "no such thing"), ("echo 5; echo broken; exit 2", "broken")])
def test_words_when_there_is_no_number(session, look, text, words):
    card = meter(session, text, look)
    assert any("Not run yet" in one for one in written(session))
    finish(session, card)
    assert words in written(session)


# Run keeps the look, also in a flow, and a screen note can be a meter too.
def test_a_screen_as_a_meter(session):
    card = meter(session, "echo 7%", "number")
    session.run(add_note_command(900, 300, w=260, h=160, placement_id="n", note_text="Battery"))
    note = session.scene.card_by_id("n")

    # List the looks that the menu of the note offers.
    def looks():
        menu = build_context_menu(note, session.registry, script=session.script_state(note))
        return [look.label for item in menu.items for look in item.items]

    assert "Big number" not in looks()
    session.run(relate_command(["c", "n"], "|"))
    assert "Big number" in looks()
    session.run(set_representation_command("n", "number"))
    assert "Nothing has arrived yet" in " ".join(written(session))
    finish(session, note)
    assert card.representation_id == "number" and written(session).count("7%") == 2


# ---- monitors ----


# Every monitor that comes with the program says a number, and has a name and a look.
def test_the_monitors(session):
    cards = [session.add_monitor(monitor, (900, place * 200)) for place, monitor in enumerate(MONITORS)]
    assert all(cards), session.message
    # They run side by side, because some need two seconds for their first number.
    until(session, lambda: all(session.numbers_of(session.output_of(card)) for card in cards))
    for monitor, card in zip(MONITORS, cards):
        assert (card.label, card.representation_id) == (monitor.name, monitor.look)
        assert not session.output_of(card).failed
    # Programs with the same name are one bar.
    said = session.output_of(cards[-1]).lines
    assert len(said) == len(latest(said)) > 1
    session.stop_everything()
    until(session, lambda: session.running_count() == 0)


# It is one step to undo, saved with its rhythm, and waits for Run when the canvas is opened again.
def test_a_monitor_is_a_card_like_others(session, world):
    disks = next(monitor for monitor in MONITORS if monitor.every)
    card = session.add_monitor(disks, (900, 0))
    session.flush()
    other = CanvasSession(world)
    saved = other.scene.card_by_id(card.placement_id)
    assert (saved.label, saved.every) == (disks.name, disks.every)
    other.tick()
    assert other.running_count() == 0
    assert session.undo().ok and session.scene.find_card(card.placement_id) is None
    assert "ask_monitor" in [item.id for item in build_canvas_menu(0, 0).items]


# A command can have a name; without one its words are the title.
def test_a_name_for_a_command(session):
    session.run(add_command_command(900, 0, "echo hello", placement_id="c"))
    assert "$ echo hello" in written(session)
    session.run(label_command("c", "Greeting"))
    assert "Greeting" in written(session) and "$ echo hello" not in written(session)
    assert "rename" in [item.id for item in build_context_menu(session.scene.card_by_id("c"), session.registry).items]
