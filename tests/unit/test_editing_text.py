"""Editing text files: reading and saving without loss, cursor, selection, undo, search, and what is seen."""

import os
import random
import time

import pytest

from workspace_shell_dpg.drawing import Box, Words
from workspace_shell_dpg.menu import build_context_menu, rename_file_command
from workspace_shell_dpg.session import CanvasSession
from workspace_shell_dpg.text_buffer import TextBuffer
from workspace_shell_dpg.text_editor import TextEditor
from workspace_shell_dpg.text_files import MOST_EDITED, NotText, open_text
from workspace_shell_dpg.text_view import wrap


# ---- files ----


# Every kind of text comes back byte for byte when nothing was changed.
@pytest.mark.parametrize("data", [
    b"", b"one", b"one\ntwo\n", b"one\r\ntwo\r\n", b"one\r\ntwo\nthree\r", b"\n\n\n", "zażółć\n".encode(), b"\xef\xbb\xbfwith a mark\r\n",
    "wide ł\r\n".encode("utf-16-le").join([b"\xff\xfe", b""]), "wide ł\n".encode("utf-16-be").join([b"\xfe\xff", b""]), "caf\xe9 au lait\n".encode("cp1252"), b"caf\xe9 \x81 au lait\n",
])
def test_nothing_is_lost(tmp_path, data):
    (tmp_path / "a.txt").write_bytes(data)
    file = open_text(tmp_path / "a.txt")
    assert file.encode(file.text) == data


# New lines get the line breaks of the file.
def test_line_breaks_stay(tmp_path):
    (tmp_path / "a.txt").write_bytes(b"one\r\ntwo")
    file = open_text(tmp_path / "a.txt")
    assert file.text == "one\ntwo" and file.encode("one\nnew\ntwo") == b"one\r\nnew\r\ntwo"


# What is no text, too big, or no ordinary file is not opened.
def test_what_cannot_be_edited(tmp_path):
    (tmp_path / "a.bin").write_bytes(bytes(range(256)) * 9)
    (tmp_path / "late.txt").write_bytes(b"x" * 20000 + b"\0\0")
    (tmp_path / "big.txt").write_bytes(b"x\n" * (MOST_EDITED // 2 + 1))
    os.mkfifo(tmp_path / "pipe")
    for name, words in (("a.bin", "not text"), ("late.txt", "not text"), ("big.txt", "too big"), ("pipe", "ordinary"), ("gone", "No such"), (".", "ordinary")):
        with pytest.raises(NotText, match=words):
            open_text(tmp_path / name)


# ---- the text and its cursor ----


# Make a text with the cursor at a place.
def buffer(text, cursor=(0, 0), anchor=None):
    made = TextBuffer(text)
    made.cursor, made.anchor = cursor, anchor
    return made


# Typing, line breaks, and typing over a selection.
def test_typing():
    text = buffer("one two", (0, 3))
    text.insert("!\nnew")
    assert text.text() == "one!\nnew two" and text.cursor == (1, 3)
    text.cursor, text.anchor = (0, 1), (1, 1)
    text.insert("X")
    assert text.text() == "oXew two" and text.cursor == (0, 2) and text.selection() is None


# Deleting forwards and backwards, by letters and words, over the ends of lines.
def test_deleting():
    text = buffer("one two\nthree", (1, 0))
    text.delete(-1)
    assert text.text() == "one twothree" and text.cursor == (0, 7)
    text.delete(-1, words=True)
    assert text.text() == "one three"
    text.delete(1, words=True)
    text.delete(1)
    assert text.text() == "one "
    text.cursor = (0, 0)
    text.delete(-1)
    assert text.text() == "one "


# A letter with its accent is one step, although it is written as two.
def test_letters_of_two_signs():
    text = buffer("ae\u0301b", (0, 1))
    text.move(1)
    assert text.cursor == (0, 3)
    text.delete(-1)
    assert text.text() == "ab"


# Moving by words stops at their beginnings going back and at their ends going forward.
def test_moving_by_words():
    text, stops = buffer("  one, two_2\nthree"), []
    while text.cursor != (1, 5):
        text.move(1, words=True)
        stops.append(text.cursor)
    assert stops == [(0, 5), (0, 6), (0, 12), (1, 0), (1, 5)]
    text.move(-1, words=True, select=True)
    assert text.selected() == "three"


# With a selection an arrow goes to its edge.
def test_leaving_a_selection():
    text = buffer("one two", (0, 6), (0, 2))
    text.move(-1)
    assert text.cursor == (0, 2) and text.selection() is None


# Undo goes word by word, and the text is unchanged again when all is taken back.
def test_undo():
    text = buffer("")
    for letter in "one two":
        text.insert(letter)
    assert text.changed
    assert text.undo() and text.text() == "one "
    assert text.undo() and text.text() == "" and not text.changed and not text.undo()
    assert text.redo() and text.redo() and text.text() == "one two" and not text.redo()
    text.mark_saved()
    text.insert("!")
    assert text.changed and text.undo() and not text.changed
    text.undo()
    assert text.changed


# What was pasted is a step of its own, also when typing goes on right after it.
def test_pasting_is_one_step():
    text = buffer("")
    for piece in ("a", "pasted words", "!", "?"):
        text.insert(piece)
    text.undo()
    assert text.text() == "apasted words"
    text.undo()
    assert text.text() == "a"


# Whatever is done, undoing all of it gives the first text, and redoing all of it the last.
@pytest.mark.parametrize("seed", range(12))
def test_undo_after_anything(seed):
    lucky = random.Random(seed)
    first = "one two\n\n\tthree ł é\nfour"
    text, mirror = TextBuffer(first), first
    for _step in range(250):
        spots = [(line, column) for line, words in enumerate(text.lines) for column in range(len(words) + 1)]
        a, b = sorted((lucky.choice(spots), lucky.choice(spots)))
        # The same change on an ordinary string, for comparison.
        start, end = (sum(len(words) + 1 for words in text.lines[: spot[0]]) + spot[1] for spot in (a, b))
        new = lucky.choice(["x", " ", "\n", "a\nb\n", "", "word"])
        if lucky.random() < 0.7:
            b, end = a, start
        text.cursor, text.anchor = b, a if a != b else None
        text.insert(new)
        mirror = mirror[:start] + new + mirror[end:]
        assert text.text() == mirror
        if lucky.random() < 0.2 and text.changed:
            before = text.text()
            assert text.undo() and text.redo() and text.text() == before
    while text.undo():
        pass
    assert text.text() == first and not text.changed
    while text.redo():
        pass
    assert text.text() == mirror


# Small words find big ones too; a big letter means exactly this.
def test_finding():
    text = buffer("Ann and ann\n(ann)")
    assert text.find("ann") == [(0, 0, 3), (0, 8, 11), (1, 1, 4)]
    assert text.find("Ann") == [(0, 0, 3)] and text.find("(") == [(1, 0, 1)] and text.find("") == []


# ---- rows ----


# Lines break at spaces, very long words anywhere, and no letter is lost.
@pytest.mark.parametrize("text", ["", "one two three four", "abcdefghijklmnopqrstuvwxyz", "a\tb\tc\td e f", "zażółć gęślą jaźń ąąąąąąąąąąąąąąąą", "   lots     of      room      "])
def test_wrapping(text):
    rows = wrap(text, 9.0)
    assert "".join(text[a:b] for a, b in rows) == text and rows[0][0] == 0
    assert all(b > a for a, b in rows) or text == ""
    assert wrap("one two three", 9.0) == ((0, 8), (8, 13))


# A line of a million letters does not hold up the window.
def test_a_very_long_line():
    began = time.perf_counter()
    assert len(wrap("word " * 200_000, 80.0)) > 10_000
    assert len(wrap("wörd " * 200_000, 80.0)) > 10_000
    assert time.perf_counter() - began < 2.0


# ---- the editor ----


# A clipboard of its own.
class Clip:
    def __init__(self):
        self.text = ""

    def get(self):
        return self.text

    def set(self, text):
        self.text = text


# Open an editor on some text in a window of a usual size.
def editor_on(folder, text, size=(600, 200)):
    (folder / "e.txt").write_text(text)
    editor = TextEditor(open_text(folder / "e.txt"), Clip())
    editor.view.settle(*size)
    return editor


# Give the rows that are drawn.
def shown(editor):
    return [op.text for op in editor.draw() if isinstance(op, Words)]


# Copy, cut and paste, also what another program copied with its own line breaks.
def test_copy_and_paste(tmp_path):
    editor = editor_on(tmp_path, "one\ntwo")
    editor.key("a", control=True)
    editor.key("c", control=True)
    assert editor.clip.text == "one\ntwo"
    editor.key("x", control=True)
    assert editor.buffer.text() == ""
    editor.clip.text = "a\r\nb\0"
    editor.key("v", control=True)
    assert editor.buffer.text() == "a\nb"
    # Without a selection the clipboard stays as it is.
    editor.key("c", control=True)
    assert editor.clip.text == "a\r\nb\0" and "selected" in editor.message


# Up and down keep the place in the row, also over short rows and through a wrapped line.
def test_moving_through_rows(tmp_path):
    editor = editor_on(tmp_path, "a long first line\nx\nanother long line")
    editor.buffer.cursor = (0, 10)
    editor.key("down")
    assert editor.buffer.cursor == (1, 1)
    editor.key("down")
    assert editor.buffer.cursor == (2, 10)
    editor.key("home")
    editor.key("end", shift=True)
    assert editor.buffer.selected() == "another long line"
    editor.key("home", control=True)
    assert editor.buffer.cursor == (0, 0)
    editor.key("down", control=False)
    editor.key("up")
    editor.key("up")
    assert editor.buffer.cursor == (0, 0)
    narrow = editor_on(tmp_path, "word " * 60)
    narrow.key("down")
    assert narrow.buffer.cursor[0] == 0 and narrow.buffer.cursor[1] > 20


# The cursor never leaves the window, and the wheel stops at both ends.
def test_scrolling(tmp_path):
    editor = editor_on(tmp_path, "\n".join(f"line {n}" for n in range(1000)))
    assert shown(editor)[0] == "line 0" and len(shown(editor)) < 20
    editor.key("end", control=True)
    assert shown(editor)[-1] == "line 999"
    editor.wheel(up=True)
    assert "line 999" not in shown(editor)
    # Typing brings the cursor back into sight.
    editor.type("!")
    assert shown(editor)[-1] == "line 999!"
    for _turn in range(500):
        editor.wheel(up=True)
    assert shown(editor)[0] == "line 0"
    editor.key("home", control=True)
    editor.key("pagedown")
    assert 5 < editor.buffer.cursor[0] < 20


# The mouse puts the cursor, drags a selection, takes a word with two clicks, and longer with Shift.
def test_mouse(tmp_path):
    editor = editor_on(tmp_path, "one two\nthree\tfour")
    place = editor.view.place_of
    x, y = place((0, 4))
    editor.press(x + 1, y + 3)
    assert editor.buffer.cursor == (0, 4)
    editor.drag(*(value + 1 for value in place((1, 8))))
    editor.release()
    assert editor.buffer.selected() == "two\nthree\tfo"
    editor.press(x + 2, y + 3)
    editor.double_click(x + 2, y + 3)
    assert editor.buffer.selected() == "two"
    editor.press(*(value + 1 for value in place((1, 0))), shift=True)
    assert editor.buffer.cursor == (1, 0)
    # Beside and below the text is the nearest place in it.
    editor.press(590, 199)
    assert editor.buffer.cursor == (1, 10)


# Places and rows agree everywhere: what is clicked is where the cursor stands.
def test_places_agree(tmp_path):
    editor = editor_on(tmp_path, "one\ttwo\n\nzażółć " + "gęślą jaźń " * 20 + "\nend", (300, 400))
    for line, words in enumerate(editor.buffer.lines):
        for column in range(len(words) + 1):
            x, y = editor.view.place_of((line, column))
            assert editor.view.spot_at(x + 0.5, y + 2) == (line, column)


# Search shows how many there are, goes round, and leaves the cursor there.
def test_searching(tmp_path):
    editor = editor_on(tmp_path, "ann\nbob\nAnn\nann")
    editor.key("f", control=True)
    editor.type("ann\n")
    assert editor.words == "ann" and any("1 of 3" in words for words in shown(editor))
    editor.key("enter")
    assert editor.buffer.selection() == ((2, 0), (2, 3))
    editor.key("enter", shift=True)
    editor.key("enter", shift=True)
    assert editor.buffer.selection()[0] == (3, 0)
    editor.key("backspace")
    assert editor.words == "an"
    editor.type("xyz")
    assert any("not found" in words for words in shown(editor))
    assert editor.key("escape") is None and not editor.searching and editor.buffer.text() == "ann\nbob\nAnn\nann"
    assert editor.key("escape") == "close"


# A selection is drawn behind its letters, and signs that cannot be seen have a mark.
def test_drawing(tmp_path):
    editor = editor_on(tmp_path, "ab\x07c\td\n" + "more ordinary words " * 5)
    boxes = lambda: sum(isinstance(op, Box) for op in editor.draw())
    before = boxes()
    assert shown(editor)[:2] == ["ab·c", "d"]
    editor.key("a", control=True)
    assert boxes() > before


# ---- saving ----


# Open the editor of a card.
def edit(session, name):
    file = session.open_text(session.scene.card_by_id(f"fs:{name}"))
    assert file is not None, session.message
    return TextEditor(file, Clip())


# Saving changes only the content, and Ctrl+Z on the canvas takes it back. No unlocking is needed.
def test_saving(session, world):
    path = world / "a.txt"
    path.chmod(0o751)
    editor = edit(session, "a.txt")
    editor.type("new ")
    assert session.save_text(editor) == "saved" and path.read_text() == "new alpha" and not editor.buffer.changed
    assert path.stat().st_mode & 0o777 == 0o751 and sorted(p.name for p in world.iterdir() if p.name != ".canvas") == ["a.txt", "sub"]
    editor.type("er ")
    assert session.save_text(editor) == "saved"
    assert session.undo().ok and path.read_text() == "new alpha"
    assert session.undo().ok and path.read_text() == "alpha"
    assert session.redo().ok and path.read_text() == "new alpha"
    assert "edited" in (world / ".canvas" / "file_changes.log").read_text()


# What someone else wrote is not overwritten without a question, and it can be brought back.
def test_two_writers(session, world):
    path = world / "a.txt"
    editor = edit(session, "a.txt")
    path.write_text("theirs")
    # Without own changes the new version simply appears.
    assert session.follow_text(editor) and editor.buffer.text() == "theirs" and not editor.buffer.changed
    editor.type("mine ")
    path.write_text("theirs again")
    session.follow_text(editor)
    assert editor.buffer.text() == "mine theirs" and "another program" in editor.message
    assert session.save_text(editor) == "changed" and path.read_text() == "theirs again"
    assert session.save_text(editor, sure=True) == "saved" and path.read_text() == "mine theirs"
    assert session.undo().ok and path.read_text() == "theirs again"
    # Undo does not overwrite what came later either.
    session.redo()
    path.write_text("later")
    assert not session.undo().ok and path.read_text() == "later"


# A file that went away is made again only when that is wanted.
def test_a_file_that_is_gone(session, world):
    editor = edit(session, "a.txt")
    editor.type("still ")
    (world / "a.txt").unlink()
    session.follow_text(editor)
    assert session.save_text(editor) == "gone" and not (world / "a.txt").exists()
    assert session.save_text(editor, sure=True) == "saved" and (world / "a.txt").read_text() == "still alpha"


# A letter that an old encoding does not know needs a decision.
def test_an_old_encoding(session, world):
    (world / "a.txt").write_bytes(b"caf\xe9 au lait, please")
    editor = edit(session, "a.txt")
    editor.type("ł")
    assert session.save_text(editor) == "letters" and (world / "a.txt").read_bytes() == b"caf\xe9 au lait, please"
    assert session.save_text(editor, as_utf8=True) == "saved" and (world / "a.txt").read_text() == "łcafé au lait, please"
    session.undo()
    assert (world / "a.txt").read_bytes() == b"caf\xe9 au lait, please"


# A Unix link stays a link, and both names of a file keep the same content.
def test_links_stay(session, world):
    (world / "soft.txt").symlink_to("a.txt")
    os.link(world / "a.txt", world / "hard.txt")
    session.reload()
    editor = edit(session, "soft.txt")
    editor.type("x")
    assert session.save_text(editor) == "saved"
    assert (world / "soft.txt").is_symlink() and (world / "hard.txt").read_text() == (world / "a.txt").read_text() == "xalpha"


# A file on another canvas is edited there, and the message says how to get to it.
def test_through_a_link(session, world):
    sub = (world / "sub").resolve()
    assert session.use_here(session.canvas_of(sub).card_by_id("fs:inner.txt"), sub, (0, 0)).ok
    link = session.scene.cards[-1]
    assert not session.can_edit(link) and session.open_text(link) is None and "Go to the source" in session.message


# Where nothing may be written, one can read, copy and search.
@pytest.mark.skipif(os.geteuid() == 0, reason="root may write everywhere")
def test_a_file_that_may_not_be_changed(session, world):
    (world / "a.txt").chmod(0o444)
    editor = edit(session, "a.txt")
    editor.type("x")
    editor.key("backspace")
    assert editor.buffer.text() == "alpha" and "may not" in editor.message


# Failing to write leaves the old file and says so.
def test_a_full_disk(session, world, monkeypatch):
    editor = edit(session, "a.txt")
    editor.type("x")

    # Fail like a full disk.
    def full(*_args):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr("workspace_shell_dpg.text_files.os.fsync", full)
    assert session.save_text(editor) == "failed" and "No space" in session.message
    assert (world / "a.txt").read_text() == "alpha" and editor.buffer.changed and [p.name for p in world.glob(".*")] in ([], [".canvas"])


# After a rename on the canvas the save can still be taken back, step by step.
def test_undo_through_a_rename(session, world):
    editor = edit(session, "a.txt")
    editor.type("x")
    session.save_text(editor)
    session.set_unlocked(session.scene.card_by_id("fs:a.txt"), True)
    assert session.run(rename_file_command("fs:a.txt", "b.txt")).ok
    assert session.undo().ok and session.undo().ok and (world / "a.txt").read_text() == "alpha"


# ---- drafts ----


# Unsaved text survives the end of the window, and is given up only when it was saved or thrown away.
def test_drafts(session, world):
    editor = edit(session, "a.txt")
    editor.type("precious ")
    session.follow_text(editor)
    session.clock.now += 3
    session.follow_text(editor)
    again = CanvasSession(world)
    other = edit(again, "a.txt")
    assert other.buffer.text() == "precious alpha" and other.buffer.changed and "unsaved" in other.message
    assert (world / "a.txt").read_text() == "alpha"
    other.key("z", control=True)
    assert other.buffer.text() == "alpha"
    other.key("y", control=True)
    assert again.save_text(other) == "saved"
    assert edit(again, "a.txt").buffer.text() == "precious alpha" and not list((world / ".canvas" / "drafts").iterdir())
    third = edit(again, "a.txt")
    third.type("no ")
    again.keep_draft(third)
    again.drop_draft(third)
    assert edit(again, "a.txt").buffer.text() == "precious alpha"


# ---- the menu ----


# Only text offers to be edited.
def test_menu(session, world):
    (world / "b.bin").write_bytes(b"\0\1\2" * 50)
    session.reload()
    for name, wanted in (("fs:a.txt", True), ("fs:b.bin", False), ("fs:sub", False)):
        card = session.scene.card_by_id(name)
        menu = build_context_menu(card, session.registry, editable=session.can_edit(card))
        assert ("Edit text" in [item.label for item in menu.items]) == wanted
    assert session.open_text(session.scene.card_by_id("fs:b.bin")) is None and "not text" in session.message
