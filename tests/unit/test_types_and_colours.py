"""What type a file is, and cards with a colour of their own."""

import pytest
from workspace_shell_dpg.drawing import Box, Words, draw_canvas
from workspace_shell_dpg.file_types import type_of
from workspace_shell_dpg.menu import add_note_command, build_context_menu, color_command
from workspace_shell_dpg.session import CanvasSession


# The name says the type; big letters and double endings do not disturb.
@pytest.mark.parametrize("name, words", [
    ("a.py", "Python"), ("A.PY", "Python"), ("a.c", "C"), ("a.h", "C header"), ("a.cpp", "C++"), ("a.rs", "Rust"), ("a.java", "Java"), ("a.sh", "Shell script"), ("a.xml", "XML"),
    ("a.html", "HTML"), ("a.png", "Picture"), ("a.mp4", "Video"), ("a.mp3", "Sound"), ("a.db", "Database"), ("a.tar.gz", "Archive"), ("Makefile", "Makefile"), ("README", "file"), ("a.xyz", "XYZ file"),
    ("strange.", "file"), ("a.averyveryverylongending", "file"),
])  # fmt: skip
def test_type(name, words):
    assert type_of(name).words == words


# A canvas with a Python file and a note.
@pytest.fixture
def session(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\n")
    session = CanvasSession(tmp_path)
    session.run(add_note_command(400, 0, placement_id="n", note_text="words"))
    yield session
    session.close()


# The type stands on the card, and its colour at the edge.
def test_on_the_card(session):
    ops = draw_canvas(session, 1000, 800)
    assert any(isinstance(op, Words) and op.text == "Python" for op in ops)
    assert any(isinstance(op, Box) and op.fill[:3] == type_of("a.py").color[:3] for op in ops)
    session.set_perspective("table")
    assert any(isinstance(op, Words) and op.text == "Python" for op in draw_canvas(session, 1000, 800))


# A colour is given to several cards at once, kept with the canvas, and taken back.
def test_colour(session):
    assert session.run(color_command(["n", "fs:a.py"], "#e05050")).ok

    # Say whether a frame has the colour.
    def coloured():
        return sum(isinstance(op, Box) and op.border == (0xE0, 0x50, 0x50, 255) for op in draw_canvas(session, 1000, 800))

    assert coloured() == 2
    session.flush()
    session.reload()
    assert coloured() == 2
    assert session.run(color_command(["n"], None)).ok and coloured() == 1
    session.undo()
    assert coloured() == 2


# What is no colour is refused.
@pytest.mark.parametrize("color", ["red", "#12", "#12345g", 5])
def test_no_colour(session, color):
    assert not session.run(color_command(["n"], color)).ok


# The menu of every card offers colours.
def test_menu(session):
    menu = build_context_menu(session.scene.find_card("n"), session.registry)
    item = next(item for section in menu.sections for item in section.items if item.id == "color")
    assert [one.label for one in item.items][-2:] == ["Another one…", "The usual one"] and len(item.items) >= 8
