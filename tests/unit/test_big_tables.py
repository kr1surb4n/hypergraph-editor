"""Every row of a database, read in portions."""

import sqlite3
import time

import pytest
from workspace_shell_dpg.drawing import Words, draw_canvas
from workspace_shell_dpg.menu import scroll_command, set_part_command, set_representation_command
from workspace_shell_dpg.session import CanvasSession


# Make a database with a long and wide table, and a card that shows it scrolling.
@pytest.fixture
def session(tmp_path):
    with sqlite3.connect(tmp_path / "a.db") as base:
        base.execute("create table things (name text, amount int, " + ", ".join(f"c{number} text" for number in range(20)) + ")")
        base.executemany(f"insert into things values ({', '.join('?' * 22)})", ((f"thing {row}", row, *(f"{row}.{number}" for number in range(20))) for row in range(100_000)))
        base.execute("create table empty (a, b)")
        base.execute("create view few as select name, amount from things where amount < 3")
    base.close()
    session = CanvasSession(tmp_path)
    card = session.scene.find_card("fs:a.db")
    card.x, card.y, card.w, card.h = 0.0, 0.0, 500.0, 400.0
    for command in (set_representation_command("fs:a.db", "preview"), scroll_command(["fs:a.db"], True), set_part_command("fs:a.db", 2)):
        assert session.run(command).ok
    yield session
    session.close()


# Draw until some words are seen, and give all words that are seen then.
def words(session, wanted):
    seen = []
    for _again in range(500):
        seen = [op.text for op in draw_canvas(session, 1000, 800) if isinstance(op, Words)]
        if wanted in seen:
            return seen
        time.sleep(0.01)
    raise AssertionError(f"{wanted} not in {seen}")


def test_down_and_across(session):
    seen = words(session, "thing 0")
    assert "name" in seen and "amount" in seen and "thing 100" not in seen and len(seen) < 400
    place = session.scrolled["fs:a.db"]
    # The very last row, with the names of the columns still above it, and its number.
    place.go(0.0, 1e12)
    seen = words(session, "thing 99999")
    assert "name" in seen and "100000" in seen and "thing 0" not in seen
    # The very last column.
    place.go(1e12, 0.0)
    seen = words(session, "99999.19")
    assert "c19" in seen and "thing 99999" not in seen and "100000" in seen
    # The middle is quick too.
    place.go(-1e12, -place.full[1] / 2)
    assert words(session, "name")


# Another table has other rows, also at the same place. Views and empty tables work as well.
def test_other_tables(session):
    words(session, "thing 0")
    assert session.run(set_part_command("fs:a.db", 3)).ok
    assert "thing 0" not in words(session, "This table is empty")
    assert session.run(set_part_command("fs:a.db", 4)).ok
    seen = words(session, "thing 2")
    assert "thing 3" not in seen and "c0" not in seen


# New rows are seen once the file changed.
def test_changes(session):
    words(session, "thing 0")
    with sqlite3.connect(session.folder / "a.db") as base:
        base.execute("update things set name = 'new name' where amount = 0")
    base.close()
    assert "thing 1" in words(session, "new name")
