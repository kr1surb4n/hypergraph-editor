"""The connections of a project's code in the editor: as arrows, and in the analysis."""

import time

import pytest
from workspace_shell_dpg.menu import build_canvas_menu, relate_command
from workspace_shell_dpg.session import CanvasSession


# A small project in two languages, with a folder.
@pytest.fixture
def session(tmp_path):
    for name, text in {"a.py": "import b\nfrom pack import one, two\n", "b.py": "", "pack/__init__.py": "", "pack/one.py": "import b\n", "pack/two.py": "", "m.c": '#include "m.h"\n', "m.h": "", "note.txt": ""}.items():
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_text(text)
    session = CanvasSession(tmp_path)
    yield session
    session.close()


# Wait for the other process.
def wait(session, ready):
    until = time.time() + 60
    while time.time() < until and not ready():
        session.tick()
        time.sleep(0.02)
    assert ready(), session.message


# Give the arrows as pairs.
def arrows(session):
    return sorted((card.label, *card.ends) for card in session.scene.cards if card.ends is not None)


# Ask for the arrows and wait until they are there.
def show(session):
    assert session.show_code(), session.message
    wait(session, lambda: not session.reading_code)


ALL = [("uses", "fs:a.py", "fs:b.py"), ("uses", "fs:a.py", "fs:pack"), ("uses", "fs:m.c", "fs:m.h"), ("uses", "fs:pack", "fs:b.py")]


# The arrows join files and folders. Undo takes all of them back at once.
def test_arrows(session):
    show(session)
    assert arrows(session) == ALL and "4 arrows" in session.message
    assert session.undo().ok and arrows(session) == []


# Asking again brings them up to date, and leaves what somebody drew alone.
def test_again(session, tmp_path):
    session.run(relate_command(["fs:m.c", "fs:m.h"], "uses"))
    session.run(relate_command(["fs:b.py", "fs:note.txt"], "is told in"))
    show(session)
    assert arrows(session) == sorted([*ALL, ("is told in", "fs:b.py", "fs:note.txt")])
    show(session)
    assert "already" in session.message
    (tmp_path / "a.py").write_text("import b\n")
    (tmp_path / "m.c").write_text("")
    show(session)
    assert arrows(session) == sorted([ALL[0], ALL[2], ALL[3], ("is told in", "fs:b.py", "fs:note.txt")])


# Without code there is nothing to show, and that is said.
def test_no_code(tmp_path):
    (tmp_path / "note.txt").write_text("x")
    session = CanvasSession(tmp_path)
    show(session)
    assert arrows(session) == [] and "Python" in session.message
    session.close()


# The answer for a canvas that was left is not used on the next one.
def test_left(session, tmp_path):
    assert session.show_code() and session.enter(tmp_path / "pack")
    assert not session.reading_code
    for _ in range(50):
        session.tick()
        time.sleep(0.02)
    assert arrows(session) == []


# The analysis speaks of the code without a single arrow, and does not count drawn ones twice.
def test_analysis(session):
    # Give all sentences.
    def words():
        session.analyse()
        wait(session, lambda: session.findings is not None)
        return [one["words"] for one in session.findings]

    first = words()
    assert any("7 files (5 Python, 2 C) with 5 connections" in one for one in first), first
    assert any("Most used" in one and "b.py (by 2)" in one for one in first)
    show(session)
    assert words() == first


# The canvas menu offers it.
def test_menu():
    entries = {item.id: item.label for section in build_canvas_menu(0, 0).sections for item in section.items}
    assert entries["show_code"] == "Show how the code is connected"
