"""Notes that are written directly on the card: how Markdown looks there, and what the keys do."""

import random

import pytest

from workspace_shell_dpg import note_editor
from workspace_shell_dpg.drawing import PAGE_COLORS, Words, draw_canvas
from workspace_shell_dpg.menu import add_note_command
from workspace_shell_dpg.note_lines import plain_words, style_line
from workspace_shell_dpg.note_view import lay_out_note
from workspace_shell_dpg.relations import short_name
from workspace_shell_dpg.session import CanvasSession


# A clipboard of its own.
class Clip:
    text = ""

    def get(self):
        return self.text

    def set(self, text):
        self.text = text


# Open a session on an empty folder.
@pytest.fixture
def session(tmp_path):
    return CanvasSession(tmp_path)


# Put a note on the canvas and begin to write in it.
@pytest.fixture
def write(session, monkeypatch):
    monkeypatch.setattr(note_editor, "WAIT_AFTER_CLICK", 0.0)

    def begin(text="", w=300.0, h=200.0):
        assert session.run(add_note_command(50, 50, placement_id="n", w=w, h=h, note_text=text)).ok
        editor = session.write_on(session.scene.card_by_id("n"), Clip())
        draw_canvas(session, 1000, 600)
        return editor

    return begin


# Give what is seen of a line, away from the cursor or with the cursor at a column.
def seen(line, column=None):
    return "".join(piece.shown for piece in style_line(line, "text", column).pieces)


# Give the words that are drawn, with their font and colour.
def drawn(session):
    return [(op.text, op.font, op.color) for op in draw_canvas(session, 1000, 600) if isinstance(op, Words)]


# ---- how a line looks ----


# The signs are hidden, and show where the cursor touches them.
@pytest.mark.parametrize("line, away", [
    ("# Plan", "Plan"), ("- milk", "• milk"), ("  - oats", "• oats"), ("3. third", "3. third"), ("- [ ] buy", "☐ buy"), ("- [x] buy", "☑ buy"),
    ("a **bold** word", "a bold word"), ("*soft* and ~~gone~~", "soft and gone"), ("`a*b*`", "a*b*"), ("[here](http://x.y)", "here"), ("***both***", "both"),
    ("2 * 3 * 4", "2 * 3 * 4"), ("my_long_name", "my_long_name"), ("#tag", "#tag"), ("-5 degrees", "-5 degrees"), (r"\*no\*", "*no*"), ("    code", "    code"), ("", ""),
])
def test_hidden_signs(line, away):
    assert seen(line) == away


# Only the thing at the cursor is opened, and the beginning of a line only when the cursor is in it.
def test_signs_at_the_cursor():
    line = "**a** and **b**"
    assert seen(line, 0) == seen(line, 5) == "**a** and b" and seen(line, 7) == "a and b" and seen(line, 12) == "a and **b**"
    assert seen("- milk", 2) == "• milk" and seen("- milk", 1) == "- milk" and seen("# Plan", 6) == "Plan"


# Whatever is written, the pieces cover the line without gaps, and an opened line is exactly the text.
def test_pieces_cover_every_line():
    lucky = random.Random(5)
    for _try in range(3000):
        line = "".join(lucky.choice(["*", "**", "_", "`", "~~", "[", "](", ")", "# ", "- ", "> ", "1. ", "[ ] ", "a", "b c", " ", "\\", "é", "\t", "<http://a>"]) for _part in range(lucky.randrange(9)))
        for column in (None, lucky.randrange(len(line) + 1)):
            places = [place for piece in style_line(line, "text", column).pieces for place in (piece.start, piece.end)]
            assert places == sorted(places) and [*places[1:-1:2]] == [*places[2::2]] and (not line or (places[0], places[-1]) == (0, len(line)))


# Styles are seen in the font and the size.
def test_styles(session):
    session.run(add_note_command(50, 50, w=400, h=300, note_text="# Big\nold line\n**strong** *soft* `code`\n- [x] done"))
    words = drawn(session)
    fonts = {text.strip(): font for text, font, _color in words}
    assert fonts["Big"] == fonts["strong"] == "bold" and fonts["soft"] == "soft" and fonts["code"] == "mono" and fonts["old line"] == "plain"
    sizes = {op.text.strip(): op.size for op in draw_canvas(session, 1000, 600) if isinstance(op, Words)}
    assert sizes["Big"] > sizes["old line"]
    assert ("done", "plain", PAGE_COLORS["dim"]) in words


# Between fences nothing is Markdown.
def test_blocks_of_code():
    rows = lay_out_note("```\n# no **x**\n```\n# yes", 300.0, 13.0)
    texts = ["".join(run.text for run in row.runs) for row in rows]
    assert texts[1] == "# no **x**" and texts[3] == "yes" and rows[1].styled.shaded and not rows[3].styled.shaded


# Every line keeps its own row, and long ones are wrapped below their own words.
def test_rows():
    rows = lay_out_note("one\ntwo\n\n- " + "word " * 20, 200.0, 13.0)
    assert [row.line for row in rows[:4]] == [0, 1, 2, 3] and rows[4].line == 3
    assert rows[4].runs[0].x == rows[3].runs[1].x > 0
    assert all(row.edges[-1] <= 200.0 + 8.0 for row in rows)


# Names in lists, relations and files come without signs.
def test_names_without_signs(session):
    session.run(add_note_command(0, 0, placement_id="a", note_text="# The **big** plan\nmore"))
    assert short_name(session.scene.card_by_id("a")) == "The big plan" and plain_words("- [ ] buy [milk](x)") == "buy milk"


# ---- writing ----


# Words are typed on the card. Ending the writing saves them as one step.
def test_write_and_save(session, write):
    editor = write("one")
    editor.key("end")
    editor.type(" two\n# three")
    assert session.finish_note(editor) and session.scene.card_by_id("n").note_text == "one two\n# three"
    assert session.writing is None and session.undo().ok and session.scene.card_by_id("n").note_text == "one"


# What is seen on the card is what is typed, before it is saved.
def test_seen_while_typing(session, write):
    editor = write("")
    editor.type("# Plan\nfirst **bold** word")
    fonts = {text.strip(): font for text, font, _color in drawn(session)}
    assert fonts["Plan"] == fonts["bold"] == "bold" and "Empty note" not in fonts


# Lists go on by themselves, and Tab moves an item one level in.
def test_lists(write):
    editor = write("")
    editor.type("- a\nb\n\tc")
    assert editor.buffer.text() == "- a\n- b\n  - c"
    editor.key("tab", shift=True)
    assert editor.buffer.lines[2] == "- c"


# An empty inner item first goes one level out, and only then ends the list.
def test_the_end_of_a_list(write):
    editor = write("- a\n  - b")
    editor.buffer.go(editor.buffer.end())
    editor.type("\n")
    assert editor.buffer.text() == "- a\n  - b\n  - "
    editor.type("\n")
    assert editor.buffer.text() == "- a\n  - b\n- "
    editor.type("\n")
    assert editor.buffer.text() == "- a\n  - b\n"


# Numbers count on, also when an item is put between others. Boxes to tick begin empty, quotes go on.
def test_other_lists(write):
    editor = write("1. a\n2. b\n3. c\n- [x] d\n> e")
    editor.buffer.go((0, 4))
    editor.type("\nnew")
    assert editor.buffer.text() == "1. a\n2. new\n3. b\n4. c\n- [x] d\n> e"
    editor.buffer.go((4, 7))
    editor.type("\n")
    assert editor.buffer.lines[5] == "- [ ] "
    editor.buffer.go(editor.buffer.end())
    editor.type("\nf")
    assert editor.buffer.lines[-1] == "> f"


# Backspace at the beginning of an item gives an ordinary line, and Home stops there first.
def test_the_beginning_of_an_item(write):
    editor = write("# Plan\n- a")
    editor.buffer.go((0, 6))
    editor.key("home")
    assert editor.buffer.cursor == (0, 2)
    editor.key("backspace")
    assert editor.buffer.lines[0] == "Plan" and editor.buffer.cursor == (0, 0)
    editor.buffer.go((1, 2))
    editor.key("backspace")
    assert editor.buffer.lines[1] == "a"


# Bold and the others are put around words and taken away again.
def test_marks(write):
    editor = write("one two three")
    editor.buffer.go((0, 5))
    editor.key("b", control=True)
    assert editor.buffer.text() == "one **two** three"
    editor.key("i", control=True)
    assert editor.buffer.text() == "one ***two*** three"
    editor.key("b", control=True)
    assert editor.buffer.text() == "one *two* three"
    editor.key("i", control=True)
    assert editor.buffer.text() == "one two three" and editor.buffer.cursor == (0, 5)
    for _step in range(4):
        editor.key("z", control=True)
    assert editor.buffer.text() == "one two three" and not editor.buffer.changed


# Without a word at the cursor the next letters are bold. Selected lines each get their own signs.
def test_marks_without_and_with_many_words(write):
    editor = write("")
    editor.key("b", control=True)
    editor.type("x")
    assert editor.buffer.text() == "**x**"
    editor.buffer.become("- one\n\n- two ")
    editor.buffer.select_all()
    editor.do("bold")
    assert editor.buffer.text() == "- **one**\n\n- **two** "
    editor.do("bold")
    assert editor.buffer.text() == "- one\n\n- two "


# Anywhere in some bold words, and right behind them, the button takes the bold away from all of them.
@pytest.mark.parametrize("line, what, after", [
    ("a **two words** b", "bold", "a two words b"), ("a ***two words*** b", "italic", "a **two words** b"), ("a ***two words*** b", "bold", "a *two words* b"),
    ("a ~~two words~~ b", "strike", "a two words b"), ("a `two words` b", "mono", "a two words b"),
])
def test_marks_around_several_words(write, line, what, after):
    editor = write(line)
    first, last = line.index("two"), line.index(" b")
    for column in (first, first + 5, last):
        editor.buffer.go((0, column))
        editor.do(what)
        assert editor.buffer.text() == after
        editor.step()
        assert editor.buffer.text() == line


# The buttons change the beginnings of lines.
def test_beginnings_of_lines(write):
    editor = write("one\ntwo")
    editor.buffer.select_all()
    for what, text in (("list", "- one\n- two"), ("tasks", "- [ ] one\n- [ ] two"), ("numbers", "1. one\n2. two"), ("quote", "> one\n> two"), ("quote", "one\ntwo"), ("heading", "# one\n# two")):
        editor.do(what)
        assert editor.buffer.text() == text
    editor.buffer.go((0, 3))
    for start in ("## ", "### ", ""):
        editor.do("heading")
        assert editor.buffer.lines[0] == start + "one"


# A link takes the selected words, and the cursor waits where the address belongs.
def test_links(write):
    editor = write("see here")
    editor.buffer.anchor, editor.buffer.cursor = (0, 4), (0, 8)
    editor.key("k", control=True)
    editor.type("http://a.b")
    assert editor.buffer.text() == "see [here](http://a.b)"


# ---- mouse ----


# A click puts the cursor at the letter, although signs are hidden, and nothing gets selected by it.
def test_a_click(session, write):
    editor = write("some **bold** words\n- [ ] box")
    editor.buffer.go((1, 9))
    editor.reveal()
    for column in (2, 8, 16):
        draw_canvas(session, 1000, 600)
        x, y = editor.on_screen((0, column))
        editor.press(*editor.from_screen(x + 0.5, y + 4))
        for _frame in range(3):
            draw_canvas(session, 1000, 600)
            editor.drag(*editor.from_screen(x + 0.5, y + 4))
        editor.release()
        assert editor.buffer.cursor == (0, column) and editor.buffer.selection() is None
        editor.buffer.go((1, 9))
        editor.reveal()


# When a note is opened with a double-click, the signs at the cursor show a moment later.
def test_signs_after_opening(session, write):
    editor = write("some **bold** words")
    x, y = editor.on_screen((0, 9))
    editor.put_cursor(x + 0.5, y + 4)
    assert editor.buffer.cursor == (0, 9) and editor.view.opened is None
    assert editor.tick() and editor.view.opened == (0, 9) and not editor.tick()


# A click on a box ticks it.
def test_tick_a_box(session, write):
    editor = write("a\n- [ ] box")
    editor.reveal()
    row = editor.view.rows()[1]
    for text in ("a\n- [x] box", "a\n- [ ] box"):
        editor.press(5.0, row.y + 5.0)
        editor.release()
        assert editor.buffer.text() == text


# Every place is found again at the point where it is drawn, whatever is written.
def test_places(session, write):
    editor = write("# Title\nsome **bold** and *soft* words that go on over the edge of this card\n\n- item\n\tx")
    for line, text in enumerate(editor.buffer.lines):
        for column in range(len(text) + 1):
            editor.buffer.go((line, column))
            editor.reveal()
            editor.view.show_cursor()
            x, y = editor.view.place_of((line, column))
            found = editor.view.spot_at(x + 0.01, y + 3)
            assert abs(editor.view.place_of(found)[0] - x) < 0.02 and found[0] == line


# A long note scrolls with the cursor, and only whole rows are drawn.
def test_a_long_note(session, write):
    editor = write("\n".join(f"line {number}" for number in range(100)), h=120.0)
    editor.key("end", control=True)
    words = [text for text, _font, _color in drawn(session)]
    assert "line 99" in words and "line 0" not in words
    editor.key("home", control=True)
    assert "line 0" in [text for text, _font, _color in drawn(session)]


# ---- nothing gets lost ----


# Words that were not saved are there when the note is opened again.
def test_drafts(session, write, tmp_path):
    editor = write("one")
    editor.key("end")
    editor.type(" two")
    session.keep_draft(editor)
    session.writing = None
    session.flush()
    again = CanvasSession(tmp_path)
    editor = again.write_on(again.scene.card_by_id("n"), Clip())
    assert editor.buffer.text() == "one two" and "unsaved" in editor.status()
    assert again.finish_note(editor)
    assert again.write_on(again.scene.card_by_id("n"), Clip()).buffer.text() == "one two" and not list((tmp_path / ".canvas" / "drafts").glob("*.json"))


# A note that vanished meanwhile comes back with the new words.
def test_a_note_that_was_removed(session, write):
    editor = write("one")
    editor.type("my ")
    session.scene.cards.clear()
    draw_canvas(session, 1000, 600)
    assert session.finish_note(editor) and [card.note_text for card in session.scene.cards] == ["my one"]


# Small cards come nearer, so that the words can be read. Others stay where they are.
def test_come_near(session, write):
    editor = write("one")
    session.camera.zoom, session.camera.pan_x = 0.3, 5.0
    session.come_near(editor.file.card, 1000, 600)
    draw_canvas(session, 1000, 600)
    assert session.camera.zoom == 1.0
    left, top, right, bottom = editor.frame
    assert 0 <= left < right <= 1000 and 0 <= top < bottom <= 600
    before = (session.camera.zoom, session.camera.pan_x, session.camera.pan_y)
    session.come_near(editor.file.card, 1000, 600)
    assert before == (session.camera.zoom, session.camera.pan_x, session.camera.pan_y)


# Any keys in any order leave a text that undo takes back completely.
def test_anything(session, write):
    lucky = random.Random(8)
    start = "# a\n- b **c**\n1. d\n2. e\n> f\n```\ng\n```\n- [ ] h"
    editor = write(start)
    for _step in range(1500):
        spots = [(line, column) for line, words in enumerate(editor.buffer.lines) for column in range(len(words) + 1)]
        if lucky.random() < 0.4:
            editor.buffer.cursor, editor.buffer.anchor = lucky.choice(spots), lucky.choice(spots) if lucky.random() < 0.4 else None
        lucky.choice([
            lambda: editor.type(lucky.choice(["x", "\n", "\t", "*", "# ", "- ", "`", " "])), lambda: editor.key(lucky.choice(["backspace", "delete", "up", "down", "left", "right", "home", "end"]), lucky.random() < 0.3),
            lambda: editor.do(lucky.choice(["bold", "italic", "strike", "mono", "heading", "list", "numbers", "tasks", "quote", "link"])), lambda: editor.key("tab", shift=True),
        ])()
        if len(editor.buffer.text()) > 600:
            editor.buffer.select_all()
            editor.key("backspace")
        draw_canvas(session, 1000, 600)
    while editor.buffer.undo():
        pass
    assert editor.buffer.text() == start
