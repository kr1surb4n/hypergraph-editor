"""Scrolling inside a card: a whole file can be read without changing the shape of its card."""

import sqlite3
import time

import pytest
from workspace_shell_dpg.drawing import Words, draw_canvas
from workspace_shell_dpg.interaction import LEFT, CanvasInput
from workspace_shell_dpg.menu import add_note_command, build_context_menu, scroll_command, set_part_command, set_representation_command
from workspace_shell_dpg.scene import scrolls
from workspace_shell_dpg.session import CanvasSession

SIZE = (1000, 800)


# Draw until everything was read, and give the words on the screen.
def words(session):
    until = time.time() + 20
    while time.time() < until:
        found = [op.text for op in draw_canvas(session, *SIZE) if isinstance(op, Words)]
        if not session.tick() and found and "…" not in found:
            return found
        time.sleep(0.01)
    raise AssertionError("never read")


# Open a folder with one file, shown in a small card that scrolls.
@pytest.fixture
def opened(tmp_path):
    sessions = []

    # Make the file and give its canvas and card.
    def open_it(name, content, look="text"):
        (tmp_path / name).write_text(content) if isinstance(content, str) else content(tmp_path / name)
        session = CanvasSession(tmp_path)
        sessions.append(session)
        card = session.scene.find_card(f"fs:{name}")
        card.x, card.y, card.w, card.h = 0.0, 0.0, 300.0, 200.0
        session.run(set_representation_command(card.placement_id, look))
        assert session.run(scroll_command([card.placement_id], True)).ok
        words(session)
        return session, CanvasInput(session), session.scene.find_card(f"fs:{name}")

    yield open_it
    for session in sessions:
        session.close()


# The wheel goes down line by line to the very end, and up again; the canvas does not move.
def test_down(opened):
    session, pointer, card = opened("a.txt", "\n".join(f"line {number}" for number in range(5000)))
    assert "line 0" in words(session)
    pointer.wheel(100, 100, up=False)
    now = words(session)
    assert "line 0" not in now and session.camera.zoom == 1.0
    for _ in range(4000):
        pointer.wheel(100, 100, up=False)
    assert "line 4999" in words(session)
    for _ in range(4000):
        pointer.wheel(100, 100, up=True)
    assert "line 0" in words(session)


# Long lines of code go on at the side, and Shift with the wheel leads there.
def test_aside(opened):
    session, pointer, card = opened("a.py", "x = 1  # " + "word " * 60 + "END\ny = 2\n")
    assert not any("END" in one for one in words(session)) and any("y" in one for one in words(session))
    for _ in range(100):
        pointer.wheel(100, 100, up=False, aside=True)
    assert any("END" in one for one in words(session))


# A table shows all its columns and rows, also one of a database.
def test_table(opened):
    # Write a database with a big table.
    def fill(path):
        with sqlite3.connect(path) as base:
            base.execute("create table t (" + ", ".join(f"c{number}" for number in range(12)) + ")")
            base.executemany("insert into t values (" + ",".join("?" * 12) + ")", ([f"r{row}c{number}" for number in range(12)] for row in range(1000)))
        base.close()

    session, pointer, card = opened("a.db", fill, "preview")
    assert session.run(set_part_command(card.placement_id, 2)).ok
    until = time.time() + 20
    while "r0c0" not in words(session) and time.time() < until:
        time.sleep(0.01)
    assert "r0c0" in words(session) and not any("more" in one for one in words(session))
    for _ in range(3000):
        pointer.wheel(100, 100, up=False)
    for _ in range(300):
        pointer.wheel(100, 100, up=False, aside=True)
    assert "r999c11" in words(session)


# Without scrolling, with Ctrl, and beside the card, the wheel zooms as ever.
def test_zoom_stays(opened):
    session, pointer, card = opened("a.txt", "x\n" * 500)
    pointer.wheel(100, 100, up=True, zoom=True)
    assert session.camera.zoom > 1.0
    session.camera.zoom = 1.0
    pointer.wheel(900, 700, up=True)
    assert session.camera.zoom > 1.0
    session.camera.zoom, session.camera.pan_x, session.camera.pan_y = 1.0, 0.0, 0.0
    assert session.run(scroll_command([card.placement_id], False)).ok and not scrolls(card)
    pointer.wheel(100, 100, up=True)
    assert session.camera.zoom > 1.0


# The bar at the side can be dragged, and the card stays where it is.
def test_bar(opened):
    session, pointer, card = opened("a.txt", "\n".join(f"line {number}" for number in range(5000)))
    bar = session.scrolled[card.placement_id].bars[1]
    x, y = (bar[0] + bar[2]) / 2, (bar[1] + bar[3]) / 2
    assert pointer.press(LEFT, x, y) is None and pointer.busy
    pointer.move(x, y + 500)
    pointer.release(LEFT, x, y + 500)
    assert "line 4999" in words(session) and (card.x, card.y) == (0.0, 0.0)


# A long note scrolls too.
def test_note(tmp_path):
    session = CanvasSession(tmp_path)
    session.run(add_note_command(0, 0, placement_id="n", w=300, h=200, note_text="\n".join(f"- point {number}" for number in range(300))))
    session.run(scroll_command(["n"], True))
    pointer = CanvasInput(session)
    words(session)
    for _ in range(500):
        pointer.wheel(100, 100, up=False)
    assert any("point 299" in one for one in words(session))
    session.close()


# It is remembered with the canvas, can be taken back, and the menu says how to turn it on and off.
def test_remembered(opened, tmp_path):
    session, _pointer, card = opened("a.txt", "x\n" * 500)

    # Give the entry of the menu.
    def entry():
        return next(item.label for section in build_context_menu(session.scene.find_card("fs:a.txt"), session.registry).sections for item in section.items if item.id == "scroll")

    assert entry() == "Do not scroll its contents"
    session.flush()
    session.reload()
    assert scrolls(session.scene.find_card("fs:a.txt"))
    session.run(scroll_command(["fs:a.txt"], False))
    assert entry() == "Scroll its contents"
    session.undo()
    assert scrolls(session.scene.find_card("fs:a.txt"))
