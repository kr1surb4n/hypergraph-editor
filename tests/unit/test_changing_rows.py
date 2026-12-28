"""Changing the nested list of a file row by row."""

import json

from test_nested_lists import PAGE, click, listed, rows

from workspace_shell_dpg.drawing import Words


# Give all words that are drawn.
def drawn(editor):
    return [op.text for op in editor.draw() if isinstance(op, Words)]


# Enter opens the row, typing changes it, Enter keeps it, and one undo takes it back.
def test_change_a_row(tmp_path):
    editor = listed(tmp_path)
    click(editor, "li Home")
    editor.type("\n")
    assert editor.list.line.words == "<li>Home"
    editor.type("run")
    editor.key("backspace")
    editor.type("ny\n")
    assert editor.list.line is None and editor.buffer.text() == PAGE.replace("Home", "Homeruny")
    assert editor.list.current.words == "li Homeruny" and "unsaved" in editor.status()
    editor.step()
    editor.draw()
    assert editor.buffer.text() == PAGE and not editor.buffer.changed


# Esc leaves everything as it was, and only then closes the list.
def test_give_up(tmp_path):
    editor = listed(tmp_path)
    click(editor, "ul")
    editor.type("\nx")
    assert editor.key("escape") is None
    assert editor.list.line is None and not editor.buffer.changed
    assert editor.key("escape") == "close"


# What would break the file is refused, and the words stay for a second try.
def test_refused(tmp_path):
    editor = listed(tmp_path)
    click(editor, "ul")
    editor.type("\n")
    editor.key("a", control=True)
    editor.type("words\n")
    assert editor.list.line.words == "words" and editor.message and not editor.buffer.changed
    editor.key("a", control=True)
    editor.type("<ol>\n")
    assert "<ol>" in editor.buffer.text() and "</ol>" in editor.buffer.text()


# A new row stands below, begins like its neighbour, and Esc makes it vanish.
def test_new_rows(tmp_path):
    editor = listed(tmp_path)
    click(editor, "li Shop")
    editor.key("enter", control=True)
    assert editor.list.line.words == "<li>" and "<li>" in drawn(editor)
    editor.type("Last\n")
    assert rows(editor)[4] == (2, "li Last") and editor.list.current.words == "li Last"
    click(editor, "ul")
    editor.key("enter", control=True, shift=True)
    editor.type("In\n")
    assert rows(editor)[5] == (2, "li In")
    before = editor.buffer.text()
    editor.key("enter", control=True)
    editor.key("escape")
    assert editor.buffer.text() == before
    # An untouched new row is no row.
    editor.key("enter", control=True)
    editor.type("\n")
    assert editor.buffer.text() == before and editor.list.line is None


# An empty file gets its first row, and data its quotes.
def test_first_row(tmp_path):
    editor = listed(tmp_path, "", "a.yaml")
    editor.key("enter", control=True)
    editor.type("a: 1\n")
    assert editor.buffer.text() == "a: 1\n"
    editor = listed(tmp_path, "{}", "a.json")
    editor.key("enter", control=True)
    editor.type("name: my shop\n")
    assert json.loads(editor.buffer.text()) == {"name": "my shop"}


# Rows move with the keys and stay chosen.
def test_moving_with_keys(tmp_path):
    editor = listed(tmp_path)
    click(editor, "li Home")
    editor.key("down", alt=True)
    assert [words for _depth, words in rows(editor)][2:4] == ["li Shop", "li Home"] and editor.list.chosen_words() == ["li Home"]
    editor.key("down", alt=True)
    assert "last" in editor.message
    editor.key("left", alt=True)
    assert rows(editor)[1:5] == [(1, 'ul id="menu"'), (2, "li Shop"), (1, "li Home"), (1, "p")]
    editor.key("up", alt=True)
    assert rows(editor)[1:3] == [(1, "li Home"), (1, 'ul id="menu"')]
    editor.key("down", alt=True)
    editor.key("right", alt=True)
    assert rows(editor)[1:4] == [(1, 'ul id="menu"'), (2, "li Shop"), (2, "li Home")]
    editor.step()
    editor.draw()
    assert (1, "li Home") in rows(editor)


# Chosen rows are pulled with the mouse, before, behind or into another row.
def test_moving_with_the_mouse(tmp_path):
    editor = listed(tmp_path)
    list_ = editor.list
    click(editor, "li Shop")
    editor.press(200.0, list_.y_of(3) + 8.0)
    editor.drag(200.0, list_.y_of(2) + 1.0)
    assert list_.target is not None
    editor.draw()
    editor.release()
    assert [words for _depth, words in rows(editor)][2:4] == ["li Shop", "li Home"] and list_.target is None
    editor.press(200.0, list_.y_of(2) + 8.0)
    editor.drag(200.0, list_.y_of(4) + list_.row_h / 2)
    editor.release()
    assert (2, "li Shop") in rows(editor) and "<b>two</b><li>Shop</li></p>" in editor.buffer.text()
    # A click on a chosen row without pulling chooses only that one.
    editor.key("a", control=True)
    editor.press(200.0, list_.y_of(1) + 8.0)
    editor.release()
    assert editor.list.chosen_words()[0] == 'ul id="menu"'


# Rows are taken out, cut, and put in again.
def test_cut_and_paste(tmp_path):
    editor = listed(tmp_path)
    click(editor, "li Home")
    editor.key("x", control=True)
    assert editor.clip.text == "<li>Home</li>" and "Home" not in editor.buffer.text()
    click(editor, "p")
    editor.key("v", control=True)
    assert rows(editor)[-1] == (1, "li Home") and editor.list.current.words == "li Home"
    editor.key("delete")
    assert "Home" not in editor.buffer.text() and editor.list.current is not None
    text = '{"a": [1, 2], "b": {"c": 3}}'
    editor = listed(tmp_path, text, "a.json")
    click(editor, "c")
    editor.copy()
    click(editor, "– 1")
    editor.paste()
    assert json.loads(editor.buffer.text()) == {"a": [1, {"c": 3}, 2], "b": {"c": 3}}
    editor.clip.text = "}{"
    editor.paste()
    assert editor.message and json.loads(editor.buffer.text())["a"][2] == 2


# Suggestions stand below the line. Tab takes the first, the arrows choose another.
def test_suggestions(tmp_path):
    editor = listed(tmp_path)
    click(editor, "li Home")
    editor.type("\n")
    for _letter in "Home>":
        editor.key("left")
    editor.type(" cl")
    assert "class" in drawn(editor)
    editor.type("\t")
    assert editor.list.line.words == '<li class="">Home'
    editor.type("a")
    editor.key("end")
    editor.type("\n")
    assert '<li class="a">Home</li>' in editor.buffer.text()
    click(editor, "ul")
    editor.key("enter", control=True)
    editor.key("a", control=True)
    editor.type("<t")
    first = editor.list.line.words_offered()[0]
    editor.key("down")
    editor.type("\n")
    assert editor.list.line.words == "<" + editor.list.line.taken_last != "<" + first


# A click beside the line keeps the words, and one in the line moves its cursor.
def test_clicks_while_typing(tmp_path):
    editor = listed(tmp_path)
    click(editor, "li Home")
    editor.type("\n")
    place = next(op for op in editor.draw() if isinstance(op, Words) and op.text == "<li>Home")
    editor.press(place.x + 4.2 * editor.view.letter_w, place.y + 5.0)
    editor.release()
    editor.type("My ")
    click(editor, "p")
    assert "<li>My Home</li>" in editor.buffer.text() and editor.list.current.words == "p"


# Another program may change the file while a row is typed in.
def test_changed_meanwhile(tmp_path):
    editor = listed(tmp_path)
    click(editor, "li Shop")
    editor.type("\n!")
    editor.buffer.become(PAGE.replace("<body>\n", "<body>\n  <h1>x</h1>\n"))
    editor.draw()
    editor.type("\n")
    assert "<li>Shop!</li>" in editor.buffer.text()
    editor.type("\n")
    editor.buffer.become("<p>new</p>")
    editor.draw()
    assert editor.list.line is None and "not there any more" in editor.message


# A file that may not be changed says so.
def test_read_only(tmp_path):
    editor = listed(tmp_path)
    editor.file.writable = False
    click(editor, "li Shop")
    for act in (lambda: editor.type("\n"), lambda: editor.key("delete"), lambda: editor.key("down", alt=True), editor.paste, editor.cut, lambda: editor.key("enter", control=True)):
        editor.message = ""
        act()
        assert "may not be changed" in editor.message and editor.list.line is None and not editor.buffer.changed


# Pulling right after a click works too, although the window calls that a double-click.
def test_pulling_at_once(tmp_path):
    editor = listed(tmp_path)
    click(editor, "li Shop")
    y = editor.list.y_of(3) + 8.0
    editor.press(200.0, y)
    editor.double_click(200.0, y)
    editor.drag(200.0, editor.list.y_of(2) + 1.0)
    editor.release()
    assert [words for _depth, words in rows(editor)][2:4] == ["li Shop", "li Home"]


# Code shows the first lines of its blocks, and blocks move with the keys.
def test_blocks_of_code(tmp_path):
    text = "import os\n\n\n# One.\ndef one():\n    return 1\n\n\ndef two(a):\n    if a:\n        return 2\n    else:\n        pass\n"
    editor = listed(tmp_path, text, "a.py")
    assert rows(editor) == [(0, "import os"), (0, "# One."), (0, "def one()"), (1, "return 1"), (0, "def two(a)"), (1, "if a"), (2, "return 2"), (2, "else"), (3, "pass")]
    click(editor, "def two")
    editor.key("up", alt=True)
    assert [words for depth, words in rows(editor) if not depth] == ["import os", "def two(a)", "# One.", "def one()"]
    editor.key("down", alt=True)
    assert editor.buffer.text() == text
    click(editor, "if a")
    editor.type("\n")
    assert editor.list.line.words == "if a"
    editor.type(" and o")
    assert "os" in drawn(editor)
    editor.type("\t\n")
    assert "    if a and os:\n" in editor.buffer.text()
    click(editor, "return 2")
    editor.key("enter", control=True)
    editor.type("for i in a\n")
    assert (3, "pass") in rows(editor) and "        for i in a:\n            pass\n    else:" in editor.buffer.text()
    # Behind a branch only another branch fits.
    click(editor, "else")
    editor.key("enter", control=True)
    editor.type("x()\n")
    assert editor.list.line is not None and "branch" in editor.message
