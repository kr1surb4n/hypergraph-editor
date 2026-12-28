"""A file seen as lists in lists: rows, folding, choosing, copying, searching."""

from workspace_shell_dpg.drawing import Box, Words
from workspace_shell_dpg.menu import build_context_menu, build_list_menu
from workspace_shell_dpg.session import CanvasSession
from workspace_shell_dpg.text_editor import TextEditor
from workspace_shell_dpg.text_files import open_text

PAGE = '<body>\n  <ul id="menu">\n    <li>Home</li>\n    <li>Shop</li>\n  </ul>\n  <p>One <b>two</b></p>\n</body>\n'


class Clip:
    text = ""

    # Give what was copied last.
    def get(self):
        return self.text

    # Keep something for pasting.
    def set(self, text):
        self.text = text


# Open a text as a nested list in a window of a usual size.
def listed(tmp_path, text=PAGE, name="a.html", size=(600.0, 400.0)):
    (tmp_path / name).write_text(text)
    editor = TextEditor(open_text(tmp_path / name), Clip())
    editor.show_list()
    editor.settle(*size)
    return editor


# List the rows that are not folded away, each with how deep it lies.
def rows(editor):
    return [(row.depth, row.words) for row in editor.list.seen]


# Click the row with these words.
def click(editor, words, **keys):
    number = next(number for number, row in enumerate(editor.list.seen) if row.words.startswith(words))
    editor.press(200.0, editor.list.y_of(number) + 3.0, **keys)
    editor.release()


# An element says its attributes, and its words when it holds nothing else.
def test_rows_of_html(tmp_path):
    assert rows(listed(tmp_path)) == [(0, "body"), (1, 'ul id="menu"'), (2, "li Home"), (2, "li Shop"), (1, "p"), (2, "One"), (2, "b two")]


# Pairs and items show their values.
def test_rows_of_data(tmp_path):
    text = '{"name": "shop", "items": [1, {"a": true}, []]}'
    assert rows(listed(tmp_path, text, "a.json")) == [(0, 'name: "shop"'), (0, "items:"), (1, "– 1"), (1, "–"), (2, "a: true"), (1, "– []")]
    text = "name: shop\nitems:\n  - apple\n# note\n"
    assert rows(listed(tmp_path, text, "a.yaml")) == [(0, "name: shop"), (0, "items:"), (1, "– apple"), (0, "# note")]


# The sign before a row folds it, and the arrows do that too.
def test_folding(tmp_path):
    editor = listed(tmp_path)
    editor.press(editor.list.sign_x(editor.list.seen[1]) + 3.0, editor.list.y_of(1) + 3.0)
    assert rows(editor) == [(0, "body"), (1, 'ul id="menu"'), (1, "p"), (2, "One"), (2, "b two")]
    click(editor, "ul")
    editor.key("right")
    assert len(rows(editor)) == 7
    # Once more goes into it, and left goes back out before it folds.
    editor.key("right")
    assert editor.list.current.words == "li Home"
    editor.key("left")
    editor.key("left")
    assert len(rows(editor)) == 5
    editor.list.fold_all(True)
    assert rows(editor) == [(0, "body")]
    # What is chosen stays in sight.
    assert editor.list.current.words == "body"
    editor.list.fold_all(False)
    assert len(rows(editor)) == 7


# A click takes a row with all in it, and what is coloured is copied.
def test_choosing(tmp_path):
    editor = listed(tmp_path)
    click(editor, "ul")
    assert editor.list.chosen_words() == ['ul id="menu"', "li Home", "li Shop"]
    editor.key("c", control=True)
    assert editor.clip.text == '<ul id="menu">\n  <li>Home</li>\n  <li>Shop</li>\n</ul>'
    click(editor, "li Home", control=True)
    editor.key("c", control=True)
    assert editor.clip.text == '<ul id="menu">\n  <li>Shop</li>\n</ul>'
    # Taking a row out and in again gives the same.
    click(editor, "li Home", control=True)
    click(editor, "p", control=True)
    editor.copy()
    assert editor.clip.text == '<ul id="menu">\n  <li>Home</li>\n  <li>Shop</li>\n</ul>\n<p>One <b>two</b></p>'
    editor.list.only_this()
    editor.copy()
    assert editor.clip.text == "<p></p>"


# Shift takes everything up to there, with the mouse and with the keys.
def test_ranges(tmp_path):
    editor = listed(tmp_path)
    click(editor, "li Shop")
    click(editor, "b two", shift=True)
    assert editor.list.chosen_words() == ["li Shop", "p", "One", "b two"]
    click(editor, "li Home")
    editor.key("down", shift=True)
    assert editor.list.chosen_words() == ["li Home", "li Shop"]
    editor.key("up", shift=True)
    assert editor.list.chosen_words() == ["li Home"]
    editor.key("a", control=True)
    assert len(editor.list.chosen_words()) == 7
    editor.copy()
    assert editor.clip.text == PAGE.rstrip()


# A folded row takes what is hidden in it along.
def test_copying_what_is_folded(tmp_path):
    editor = listed(tmp_path)
    editor.list.fold_all(True)
    click(editor, "body")
    editor.copy()
    assert editor.clip.text == PAGE.rstrip()


# Nothing chosen is said, and the clipboard keeps what it had.
def test_nothing_to_copy(tmp_path):
    editor = listed(tmp_path, "", "a.yaml")
    editor.clip.text = "old"
    editor.key("down")
    editor.key("c", control=True)
    assert editor.clip.text == "old" and "Nothing is chosen" in editor.status()
    editor.draw()


# The list changes nothing: typing, cutting and pasting are refused in words.
def test_the_list_changes_nothing(tmp_path):
    editor = listed(tmp_path)
    editor.type("x")
    for name in ("x", "v"):
        editor.key(name, control=True)
        assert "Text" in editor.message
    editor.key("delete")
    editor.key("backspace")
    assert editor.buffer.text() == PAGE and not editor.buffer.changed


# The place is kept when going to the list and back.
def test_the_place_is_kept(tmp_path):
    (tmp_path / "a.html").write_text(PAGE)
    editor = TextEditor(open_text(tmp_path / "a.html"), Clip())
    editor.settle(600.0, 400.0)
    editor.buffer.go((3, 9))
    editor.show_list()
    assert editor.list.current.words == "li Shop"
    editor.settle(600.0, 400.0)
    click(editor, "p")
    editor.show_text()
    assert editor.list is None and editor.buffer.cursor == (5, 2)


# The list follows its text, and folded rows stay folded.
def test_following_the_text(tmp_path):
    editor = listed(tmp_path)
    editor.press(editor.list.sign_x(editor.list.seen[1]) + 3.0, editor.list.y_of(1) + 3.0)
    click(editor, "p")
    editor.buffer.become(PAGE.replace("<body>\n", "<body>\n  <h1>New</h1>\n"))
    editor.draw()
    assert rows(editor) == [(0, "body"), (1, "h1 New"), (1, 'ul id="menu"'), (1, "p"), (2, "One"), (2, "b two")]
    assert editor.list.current.words == "p"
    editor.step()
    editor.draw()
    assert len(rows(editor)) == 5
    # Undo takes back what was typed as text before.
    assert not editor.buffer.changed


# The search goes from row to row and opens what is folded.
def test_searching(tmp_path):
    editor = listed(tmp_path)
    editor.list.fold_all(True)
    editor.key("f", control=True)
    editor.type("O")
    assert editor.list.current.words == "body" or "o" in editor.list.current.words.lower()
    editor.type("ne")
    assert editor.list.current.words == "One"
    editor.key("backspace", control=True)
    editor.type("li")
    assert editor.list.current.words == "li Home" and "1 of 2" in " ".join(op.text for op in editor.draw() if isinstance(op, Words))
    editor.key("enter")
    assert editor.list.current.words == "li Shop"
    editor.key("f3")
    assert editor.list.current.words == "li Home"
    editor.key("escape")
    assert not editor.searching and editor.key("escape") == "close"


# Only what is in sight is drawn, inside the window, and the chosen row is coloured.
def test_drawing(tmp_path):
    items = "".join(f"  - item {number}\n" for number in range(5000))
    editor = listed(tmp_path, "items:\n" + items, "a.yaml", size=(300.0, 200.0))
    # A long file opens with its first levels only.
    assert len(rows(editor)) == 1
    editor.key("right")
    assert len(rows(editor)) == 5001
    editor.key("end", control=True)
    ops = editor.draw()
    assert any("item 4999" in op.text for op in ops if isinstance(op, Words)) and len(ops) < 80
    assert all(op.y1 >= 0 and op.y2 <= 200.0 and op.x2 <= 300.0 for op in ops if isinstance(op, Box))
    assert "row 5001 of 5001" in editor.status()
    editor.wheel(up=True)
    assert not any("item 4999" in op.text for op in editor.draw() if isinstance(op, Words))
    # The bar at the side can be pulled.
    editor.press(297.0, 100.0)
    editor.drag(297.0, 0.0)
    editor.release()
    assert any("item 3" in op.text for op in editor.draw() if isinstance(op, Words))


# Lines that are not understood are named.
def test_broken_files(tmp_path):
    editor = listed(tmp_path, '{"a": 1,\n "b": }\n', "a.json")
    assert "line 2" in editor.status() and rows(editor)[0] == (0, "a: 1")


# The menus offer it for the right files.
def test_menus(tmp_path):
    for name in ("a.html", "b.txt", "c.yaml", "d.json"):
        (tmp_path / name).write_text("a: 1\n")
    session = CanvasSession(tmp_path)
    able = {card.source_path for card in session.scene.cards if session.can_list(card)}
    assert able == {"a.html", "c.yaml", "d.json"}
    card = session.scene.cards[0]
    ids = lambda menu: [item.id for section in menu.sections for item in section.items]
    assert "open_list" in ids(build_context_menu(card, session.registry, listable=True))
    assert "open_list" not in ids(build_context_menu(card, session.registry))
    assert {"copy", "only_this", "unfold_all", "fold_all", "list", "close"} <= set(ids(build_list_menu(True)))


# A file of another kind says why it has no list, and stays as text.
def test_no_list(tmp_path):
    (tmp_path / "a.txt").write_text("words")
    editor = TextEditor(open_text(tmp_path / "a.txt"), Clip())
    assert not editor.show_list() and editor.list is None and "HTML, YAML and JSON" in editor.message
