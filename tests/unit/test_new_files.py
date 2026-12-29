"""New text files and folders on the canvas, and notes that become text files."""

import os
from pathlib import Path

import pytest
from workspace_shell_dpg.menu import add_note_command, build_canvas_menu, build_context_menu, group_command, new_file_command, note_to_file_command, relate_command
from workspace_shell_dpg.scene import WRITTEN
from workspace_shell_dpg.session import CanvasSession


# A trash of its own, so that the tests leave the real one alone.
@pytest.fixture(autouse=True)
def own_trash(tmp_path_factory, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path_factory.mktemp("share")))


# A canvas with one file.
@pytest.fixture
def session(tmp_path):
    (tmp_path / "plan.md").write_text("plan")
    session = CanvasSession(tmp_path)
    yield session
    session.close()


# A new file and a new folder are on the disk and where they were asked for. Undo takes them away, and redo brings them back.
@pytest.mark.parametrize("folder", [False, True])
def test_new(session, tmp_path, folder):
    result = session.run(new_file_command(900, 700, "fresh.txt", folder=folder))
    assert result.ok, result.reason
    made, card = tmp_path / "fresh.txt", session.scene.find_card("fs:fresh.txt")
    assert (made.is_dir() if folder else made.read_text() == "") and "fresh.txt" in session.message
    assert (card.x, card.y, card.kind) == (900, 700, "folder" if folder else "file")
    assert session.undo().ok and not made.exists() and session.scene.find_card("fs:fresh.txt") is None
    assert session.redo().ok and made.exists() and session.scene.find_card("fs:fresh.txt").x == 900


# A name that is taken or cannot be one is refused, and nothing changes.
@pytest.mark.parametrize("name", ["plan.md", "", "a/b", ".hidden", ".."])
def test_refused(session, tmp_path, name):
    assert not session.run(new_file_command(0, 0, name)).ok and session.message
    assert (tmp_path / "plan.md").read_text() == "plan"
    assert [path.name for path in tmp_path.iterdir() if path.name != ".canvas"] == ["plan.md"]


# A note becomes a file with its words. The card, its group and its relation go on, and undo gives the note back.
def test_note_to_file(session, tmp_path):
    for name in ("n", "other"):
        session.run(add_note_command(500, 500, placement_id=name, w=300, h=200, note_text="# Shopping\nmilk, ż"))
    session.run(relate_command(["n", "fs:plan.md"], "belongs to"))
    session.run(group_command(["n", "other"], group_id="g"))
    result = session.run(note_to_file_command("n", "shopping.md"))
    assert result.ok, result.reason
    assert (tmp_path / "shopping.md").read_text(encoding="utf-8") == "# Shopping\nmilk, ż\n"
    card = session.scene.find_card("fs:shopping.md")
    assert (card.x, card.y, card.w, card.h, card.kind, card.representation_id) == (500, 500, 300, 200, "file", "text_preview")
    assert session.scene.find_card("n") is None
    assert next(one for one in session.scene.cards if one.label == "belongs to").ends == ("fs:shopping.md", "fs:plan.md")
    assert set(session.scene.find_card("g").members) == {"fs:shopping.md", "other"}
    session.reload()
    assert session.scene.find_card("fs:shopping.md").x == 500


# Undo gives back the note with its relation.
def test_undo_note_to_file(session, tmp_path):
    session.run(add_note_command(500, 500, placement_id="n", note_text="words"))
    session.run(relate_command(["n", "fs:plan.md"], "belongs to"))
    session.run(note_to_file_command("n", "words.md"))
    assert session.undo().ok and not (tmp_path / "words.md").exists()
    assert session.scene.find_card("n").note_text == "words"
    assert next(one for one in session.scene.cards if one.label == "belongs to").ends == ("n", "fs:plan.md")
    assert session.redo().ok and (tmp_path / "words.md").read_text() == "words\n"


# What was written into the new file meanwhile is in the trash after undo, not lost.
def test_undo_keeps_words(session, tmp_path, monkeypatch):
    session.run(new_file_command(0, 0, "fresh.txt"))
    (tmp_path / "fresh.txt").write_text("precious")
    assert session.undo().ok

    assert [path.read_text() for path in Path(os.environ["XDG_DATA_HOME"]).rglob("fresh.txt")] == ["precious"]


# The words of a program or of another canvas do not become a file.
def test_not_every_note(session, tmp_path):
    session.run(add_note_command(0, 0, placement_id="n", note_text="words"))
    card = session.scene.find_card("n")
    card.extra = {WRITTEN: True}
    assert not session.run(note_to_file_command("n", "a.md")).ok and "program" in session.message
    card.extra, card.proxy = {}, {"canvas": "x", "element": "y"}
    assert not session.run(note_to_file_command("n", "a.md")).ok
    assert not (tmp_path / "a.md").exists()


# Both menus offer it.
def test_menus(session):
    # List the entries of a menu, also those in smaller menus.
    def entries(menu):
        return {item.id: item.label for section in menu.sections for item in section.items}

    assert entries(build_canvas_menu(3, 4))["ask_new_file"] == "New text file…"
    assert entries(build_canvas_menu(3, 4))["ask_new_folder"] == "New folder…"
    assert "ask_new_file" not in entries(build_canvas_menu(3, 4, perspective="graph"))
    session.run(add_note_command(0, 0, placement_id="n", note_text="words"))
    assert entries(build_context_menu(session.scene.find_card("n"), session.registry))["ask_note_to_file"] == "Turn into a text file…"
    assert "ask_note_to_file" not in entries(build_context_menu(session.scene.find_card("fs:plan.md"), session.registry))
