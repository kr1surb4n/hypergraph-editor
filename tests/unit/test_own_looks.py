"""Looks of the user: commands whose answer a card shows."""

import time

import pytest
from PIL import Image
from workspace_shell_dpg.drawing import Picture, Words, draw_canvas
from workspace_shell_dpg.menu import build_context_menu, look_command, scroll_command
from workspace_shell_dpg.own_looks import EXAMPLE, HELP, Look, NotALook, ending_of, keep_look, look_of, read_look, read_looks, write_look
from workspace_shell_dpg.session import CanvasSession


# Open a canvas with one big card for a file.
def opened(folder, name="a.txt"):
    session = CanvasSession(folder)
    card = session.scene.find_card(f"fs:{name}")
    card.x, card.y, card.w, card.h = 0.0, 0.0, 600.0, 400.0
    return session, card


# Draw until something is so, and give what is drawn then.
def until(session, true, limit=8.0):
    end = time.monotonic() + limit
    while True:
        session.tick()
        ops = draw_canvas(session, 1000, 800)
        if true(ops):
            return ops
        assert time.monotonic() < end, [op.text for op in ops if isinstance(op, Words)]
        time.sleep(0.01)


# Say whether some words are drawn.
def says(words):
    return lambda ops: any(isinstance(op, Words) and words in op.text for op in ops)


def test_describing():
    look = read_look('name = Lines\ncommand = wc -l < "$FILE" | sed s/a=b//\nfits = *.TXT *.md\nanswer = .MD\n')
    assert look == Look("Lines", 'wc -l < "$FILE" | sed s/a=b//', "*.TXT *.md", "md") and read_look(write_look(look)) == look
    assert read_look(f"{HELP}\n\n{EXAMPLE}").command == "wc -l"
    assert look.is_for("a.txt") and look.is_for("B.MD") and not look.is_for("a.py") and Look("x", "y").is_for("anything")
    for wrong in ("name = x", "command = x", "hello", "name = x\ncommand = y\nanswer = ../x"):
        with pytest.raises(NotALook):
            read_look(wrong)


def test_keeping():
    keep_look(Look("b", "1"))
    keep_look(Look("A", "2"))
    keep_look(Look("b", "3"))
    assert [(one.name, one.command) for one in read_looks()] == [("A", "2"), ("b", "3")]
    keep_look(Look("c", "3"), "b")
    keep_look(None, "A")
    assert [one.name for one in read_looks()] == ["c"]


def test_kinds_of_answers():
    for data, ending in ((b"\x89PNG..", "png"), (b"  <!DOCTYPE HTML><p>", "html"), (b'<?xml version="1.0"?>\n<!-- x -->\n<svg width="1">', "svg"), (b"<svgx>", "txt"), (b"hello", "txt"), (b"RIFF1234WEBP", "webp")):
        assert ending_of(data) == ending


# The command gets the name, the path and the contents, in the folder of the file.
def test_words(tmp_path):
    folder = tmp_path / "it's $(here)"
    folder.mkdir()
    (folder / "a.txt").write_text("one two\n")
    session, card = opened(folder)
    assert session.run(look_command("fs:a.txt", Look("All", 'echo "N:$NAME"; echo "F:$FILE"; echo "1:$1"; echo "C:$(cat)"; echo "D:$(basename "$PWD")"'))).ok
    session.run_look(card)
    ops = until(session, says("D:it's $(here)"))
    for words in ("N:a.txt", f"F:{folder}/a.txt"[:30], "C:one two"):
        assert says(words)(ops)
    # The file changes, and so does the answer. Both can be taken back.
    (folder / "a.txt").write_text("three\n")
    until(session, says("C:three"))
    session.undo()
    assert look_of(card) is None
    session.close()


# Pictures and tables are shown as such.
def test_other_answers(tmp_path):
    Image.new("RGB", (30, 20), "red").save(tmp_path / "red.png")
    (tmp_path / "a.txt").write_text("a;b\n1;2\n")
    session, card = opened(tmp_path)
    session.run(look_command("fs:a.txt", Look("Picture", "cat red.png")))
    session.run_look(card)
    until(session, lambda ops: any(isinstance(op, Picture) and op.path.endswith(".png") and "answers" in op.path for op in ops))
    session.run(look_command("fs:a.txt", Look("Table", "cat", answer="csv")))
    session.run_look(card)
    until(session, lambda ops: {"a", "b", "1", "2"} <= {op.text for op in ops if isinstance(op, Words)})
    session.close()


# A canvas that is opened runs nothing. It shows the last answer, or the command.
def test_opening(tmp_path):
    (tmp_path / "a.txt").write_text("x")
    session, card = opened(tmp_path)
    session.run(look_command("fs:a.txt", Look("Mark", "echo ran >> marks; echo answer")))
    session.run_look(card)
    until(session, says("answer"))
    session.close()
    session = CanvasSession(tmp_path)
    until(session, says("answer"))
    (tmp_path / "a.txt").write_text("changed")
    ops = until(session, says("Run this look"))
    assert says("echo ran")(ops)
    time.sleep(0.2)
    assert (tmp_path / "marks").read_text() == "ran\n"
    session.run_look(session.scene.find_card("fs:a.txt"))
    # The old answer stays in sight until the new one is there.
    until(session, lambda _ops: (tmp_path / "marks").read_text() == "ran\nran\n")
    until(session, says("answer"))
    session.close()


# What goes wrong is said, and leaving the canvas ends what still runs.
def test_trouble(tmp_path):
    (tmp_path / "a.txt").write_text("x")
    session, card = opened(tmp_path)
    for command, words in (("echo no such luck >&2; exit 3", "no such luck"), ("true", "It said nothing")):
        session.run(look_command("fs:a.txt", Look("Bad", command)))
        session.run_look(card)
        until(session, says(words))
    session.run(look_command("fs:a.txt", Look("Slow", "sleep 1; touch late; echo x")))
    session.run_look(card)
    until(session, lambda _ops: session.answers._working)
    session.close()
    time.sleep(1.3)
    assert not (tmp_path / "late").exists()


# The menu offers the looks that fit, and marks the one that is shown.
def test_menu(tmp_path):
    (tmp_path / "a.txt").write_text("x")
    keep_look(Look("Mine", "cat", "*.txt"))
    keep_look(Look("Other", "cat", "*.py"))
    session, card = opened(tmp_path)

    # Give the entries of the list of looks, and the other entries.
    def entries():
        menu = build_context_menu(card, session.registry, own_looks=session.looks_for(card))
        items = [item for section in menu.sections for item in section.items]
        looks = next(item for item in items if item.id == "represent_as").items
        return looks, [item.label for item in items]

    looks, others = entries()
    assert [item.label for item in looks][-2:] == ["Mine", "New look…"] and "Run this look" not in others
    assert session.run(look_command("fs:a.txt", Look("Mine", "cat", "*.txt"))).ok
    looks, others = entries()
    assert [item.label for item in looks if item.checked] == ["Mine"] and "Run this look" in others and "Change this look…" in others
    assert session.run(scroll_command(["fs:a.txt"], True)).ok
    session.close()
