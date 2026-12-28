"""Code in the text editor: colours that follow the typing, line numbers, and help with indenting."""

import random
import time

import pytest

from workspace_shell_dpg import colouring
from workspace_shell_dpg.code_colours import colour_lines, follow, lexer_for
from workspace_shell_dpg.colouring import Colouring
from workspace_shell_dpg.drawing import PAGE_COLORS, Words
from workspace_shell_dpg.indenting import unit_of
from workspace_shell_dpg.text_buffer import TextBuffer
from workspace_shell_dpg.text_editor import TextEditor
from workspace_shell_dpg.text_files import open_text


# A clipboard of its own.
class Clip:
    text = ""

    def get(self):
        return self.text

    def set(self, text):
        self.text = text


# Open editors on files with some text, and end their helpers afterwards.
@pytest.fixture
def edit(tmp_path):
    opened = []

    def open_one(text, name="a.py", code=None):
        (tmp_path / name).write_text(text)
        editor = TextEditor(open_text(tmp_path / name), Clip(), code=code)
        editor.view.settle(700, 400)
        opened.append(editor)
        return editor

    yield open_one
    for editor in opened:
        editor.close()


# Go on until something holds.
def until(editor, check):
    deadline = time.time() + 15
    while not check():
        assert time.time() < deadline, "it took too long"
        editor.tick()
        time.sleep(0.005)


# Give the drawn words of a colour.
def words_in(editor, style):
    return [op.text for op in editor.draw() if isinstance(op, Words) and op.color == PAGE_COLORS[style]]


# ---- colours ----


# Every colour is at its exact place, also behind signs that Pygments likes to change.
def test_places_of_colours():
    text = '\n\ndef f():\r\n\t"""two\nlines""" # é\n'
    lines = colour_lines(text, lexer_for("a.py", text))
    assert len(lines) == len(text.split("\n"))
    found = [(row[start:end], style) for row, spans in zip(text.split("\n"), lines) for start, end, style in spans]
    assert ("def", "keyword") in found and ("f", "name") in found and ('"""two', "string") in found and ('lines"""', "string") in found and ("# é", "comment") in found


# While the helper works, colours move with the words, and each line keeps its own.
def test_colours_follow():
    lines = [[(0, 3, "keyword"), (4, 7, "name")], [], [(0, 2, "string")]]
    follow(lines, (0, 5), (0, 5), (0, 7))
    assert lines[0] == [(0, 3, "keyword"), (4, 9, "name")]
    follow(lines, (0, 3), (0, 3), (1, 1))
    assert lines == [[(0, 3, "keyword")], [(2, 7, "name")], [], [(0, 2, "string")]]
    follow(lines, (0, 1), (3, 1), (0, 1))
    assert lines == [[(0, 1, "keyword"), (1, 2, "string")]]


# After any changes there are as many coloured lines as lines, and no colour stands beside its line.
def test_colours_follow_anything():
    lucky = random.Random(4)
    text = "def f(a):\n    return 'x'\n\n# end\n" * 3
    buffer, lines = TextBuffer(text), colour_lines(text, lexer_for("a.py", text))
    buffer.watchers.append(lambda *change: follow(lines, *change))
    for _step in range(500):
        spots = [(line, column) for line, words in enumerate(buffer.lines) for column in range(len(words) + 1)]
        buffer.cursor, buffer.anchor = lucky.choice(spots), lucky.choice(spots) if lucky.random() < 0.3 else None
        lucky.choice([lambda: buffer.insert(lucky.choice(["x", "\n", "a\nb c\nd"])), buffer.undo, buffer.redo, lambda: buffer.delete(-1)])()
        assert len(lines) == len(buffer.lines)
        for words, spans in zip(buffer.lines, lines):
            ends = [0, *(place for start, end, _style in spans for place in (start, end)), len(words)]
            assert ends == sorted(ends) and all(start < end for start, end, _style in spans)


# The colours come from the helper, and change with the text.
def test_the_helper(edit):
    editor = edit("x = 1\n")
    until(editor, lambda: words_in(editor, "number") == ["1"])
    editor.type("import os # ")
    until(editor, lambda: words_in(editor, "comment") == ["# x = 1"])
    assert words_in(editor, "keyword") == ["import"]
    editor.key("z", control=True)
    editor.key("z", control=True)
    until(editor, lambda: "1" in words_in(editor, "number"))


# A language that never ends is stopped, and one that breaks is left out. The text can be edited all the time.
def test_bad_languages(edit, monkeypatch):
    monkeypatch.setattr(colouring, "MOST_TIME", 0.3)
    monkeypatch.setattr(colouring, "helper_command", lambda: ["sleep", "60"])
    editor = edit("x = 1\n")
    began = time.time()
    until(editor, lambda: "without colours" in editor.status())
    assert time.time() - began < 5
    editor.type("y")
    editor.tick()
    assert editor.buffer.text() == "yx = 1\n" and "yx = 1" in words_in(editor, "text")
    monkeypatch.setattr(colouring, "helper_command", lambda: ["false"])
    other = edit("x = 1\n")
    until(other, lambda: "without colours" in other.status())


# A very big text is not coloured, but has its line numbers.
def test_a_big_text(edit, monkeypatch):
    monkeypatch.setattr(colouring, "MOST_COLOURED", 20)
    editor = edit("x = 1\n" * 10)
    editor.tick()
    assert "too big for colours" in editor.status() and "10" in words_in(editor, "dim")


# When the editor closes, the helper ends too.
def test_the_helper_ends(edit):
    editor = edit("x = 1\n")
    until(editor, lambda: words_in(editor, "number") == ["1"])
    helper = editor.colours.process
    editor.close()
    assert helper.wait(timeout=3) is not None
    # Closing at once, before anything was coloured, works as well.
    edit("x = 1\n").close()


# ---- code or plain ----


# Code is known by its name or its first line. Text and Markdown are plain until one switches.
def test_what_is_code(edit):
    for name, text, code in (("a.py", "", True), ("run", "#!/bin/bash\n", True), ("a.txt", "x", False), ("a.md", "# x", False), ("a.json", "{}", True)):
        assert edit(text, name).code == code, name
    editor = edit("one\ntwo", "a.txt")
    assert words_in(editor, "dim") == []
    editor.set_code(True)
    assert words_in(editor, "dim") == ["2"] and "no colours for this kind of file" in editor.status()
    editor.set_code(False)
    assert words_in(editor, "dim") == []
    assert not edit("x = 1", "b.py", code=False).code


# Only the first row of a line has a number. A click on it takes the line.
def test_line_numbers(edit):
    editor = edit("short\n" + "long words " * 30 + "\nlast\n")
    assert words_in(editor, "dim") == ["2", "3", "4"]
    editor.press(6, editor.view.place_of((2, 0))[1] + 3)
    editor.release()
    assert editor.buffer.selected() == "last\n"
    # What is clicked is still where the cursor stands.
    for spot in ((0, 3), (1, 200), (2, 4)):
        x, y = editor.view.place_of(spot)
        assert editor.view.spot_at(x + 0.5, y + 2) == spot


# The room for the numbers grows with them.
def test_many_line_numbers(edit):
    small, big = edit("x\n" * 5), edit("x\n" * 12345, "b.py")
    assert big.view.left > small.view.left


# ---- indenting ----


# The step comes from the file, or from what is usual.
@pytest.mark.parametrize("name, text, unit", [
    ("a.py", "", "    "), ("a.py", "def f():\n  x\n  if y:\n    z\n", "  "), ("a.c", "f {\n\tx;\n}\n", "\t"), ("Makefile", "", "\t"), ("a.yaml", "", "  "),
    ("a.js", "/**\n * x\n */\nf(\n    a)\n", "    "), ("a.py", "x\n\n\n        deep\n", "        "),
])
def test_the_step(name, text, unit):
    assert unit_of(name, text.split("\n")) == unit


# Enter goes on where the last line began, and deeper after an opening sign.
def test_enter(edit):
    editor = edit("")
    editor.type("def f(a):\nif a:\nreturn [\n1,\n]")
    assert editor.buffer.text() == "def f(a):\n    if a:\n        return [\n            1,\n        ]"
    # A comment with a colon opens nothing, and neither does one in JavaScript.
    other = edit("")
    other.type("# note:\nx")
    assert other.buffer.text() == "# note:\nx"
    script = edit("", "a.js")
    script.type("f({\na:\nb\n})")
    assert script.buffer.text() == "f({\n  a:\n  b\n})"
    # In the middle of the indentation the line is only pushed down.
    middle = edit("        x")
    middle.buffer.cursor = (0, 4)
    middle.type("\n")
    assert middle.buffer.text() == "    \n        x"


# Plain text gets no help that nobody asked for.
def test_plain_text_is_left_alone(edit):
    editor = edit("", "a.txt")
    editor.type("  one (\n\ttwo")
    editor.key("backspace")
    assert editor.buffer.text() == "  one (\n\ttw"


# Tab goes to the next step, and moves several lines together. One undo takes it back.
def test_tab(edit):
    editor = edit("ab\n\n  cd\nef")
    editor.unit = "    "
    editor.buffer.cursor = (0, 2)
    editor.type("\t")
    assert editor.buffer.lines[0] == "ab  "
    editor.key("z", control=True)
    editor.buffer.anchor, editor.buffer.cursor = (0, 1), (3, 0)
    editor.type("\t")
    # Empty lines stay empty, and a line of which nothing is selected stays where it is.
    assert editor.buffer.text() == "    ab\n\n      cd\nef" and editor.buffer.selection() == ((0, 5), (3, 0))
    editor.key("tab", shift=True)
    editor.key("tab", shift=True)
    assert editor.buffer.text() == "ab\n\ncd\nef"
    for _step in range(3):
        editor.key("z", control=True)
    assert editor.buffer.text() == "ab\n\n  cd\nef"
    editor.key("tab", shift=False)
    assert editor.buffer.text() == "ab\n\n  cd\nef"


# Backspace, closing signs and Home know about the beginning of a line.
def test_the_beginning_of_a_line(edit):
    editor = edit("        x\n      y")
    editor.unit = "    "
    editor.buffer.cursor = (0, 8)
    editor.key("backspace")
    assert editor.buffer.lines[0] == "    x"
    editor.buffer.cursor = (1, 6)
    editor.key("backspace")
    assert editor.buffer.lines[1] == "    y"
    editor.key("end")
    editor.key("home")
    assert editor.buffer.cursor == (1, 4)
    editor.key("home")
    assert editor.buffer.cursor == (1, 0)
    editor.key("end")
    editor.key("backspace")
    assert editor.buffer.lines[1] == "    "
    editor.type("}")
    assert editor.buffer.lines[1] == "}"
    # Behind words a closing sign is an ordinary one.
    editor.type(" a)")
    assert editor.buffer.lines[1] == "} a)"


# What may not be changed is not indented either.
def test_a_file_that_may_not_be_changed(edit):
    editor = edit("one\ntwo")
    editor.file.writable = False
    editor.buffer.select_all()
    editor.type("\t")
    editor.key("tab", shift=True)
    assert editor.buffer.text() == "one\ntwo"
