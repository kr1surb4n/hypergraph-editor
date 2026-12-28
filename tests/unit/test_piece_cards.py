"""Cards that show pieces of any files."""

import os

import pytest
from hypergraph_library.gathered import Place
from hypergraph_library.marks import mark_of
from hypergraph_library.pieces import open_pieces
from workspace_shell_dpg.drawing import Words, draw_canvas
from workspace_shell_dpg.menu import build_context_menu, build_list_menu, group_command, make_folder_command, move_file_command, remove_command, rename_file_command
from workspace_shell_dpg.session import CanvasSession
from workspace_shell_dpg.text_editor import TextEditor

PAGE = '<body>\n  <ul id="menu">\n    <li>Home</li>\n  </ul>\n  <p>One</p>\n</body>\n'
STYLE = "#menu {\n  color: red;\n}\n"


class Clip:
    # Nothing is copied here.
    def get(self):
        return ""

    # Forget it.
    def set(self, text):
        pass


# Open a folder with a page and its style, and one card with a piece of each.
@pytest.fixture
def shop(tmp_path):
    (tmp_path / "a.html").write_text(PAGE)
    (tmp_path / "a.css").write_text(STYLE)
    session = CanvasSession(tmp_path)
    assert session.show_pieces([place(tmp_path, "a.html", "ul#menu")], beside="fs:a.html").ok
    card = session.piece_cards()[0]
    assert session.add_pieces(card.placement_id, [place(tmp_path, "a.css", "#menu")]).ok
    yield session, session.piece_cards()[0]
    session.close()


# Remember a piece of a file.
def place(folder, file, name):
    found = open_pieces(folder / file)
    return Place(file, mark_of(found, next(one for one in found.all() if one.name == name)))


# Read the words drawn on the canvas.
def drawn(session):
    return [op.text for op in draw_canvas(session, 1000, 800) if isinstance(op, Words)]


# Open a piece in the editor.
def edit(session, card, number):
    file = session.open_piece(card, number)
    return TextEditor(file, Clip())


# Both pieces are on the card, and both come back when the canvas is opened again.
def test_shown_and_kept(shop, tmp_path):
    session, card = shop
    words = "".join(drawn(session))
    assert "a.html" in words and "a.css" in words and "color" in words and "Home" in words
    session.flush()
    again = CanvasSession(tmp_path)
    assert [one.file for one in again.places_on(again.piece_cards()[0])] == ["a.html", "a.css"]
    again.close()


# A piece is edited alone and saved into its file; the canvas takes it back.
def test_edit(shop, tmp_path):
    session, card = shop
    editor = edit(session, card, 0)
    assert editor.buffer.text() == '<ul id="menu">\n  <li>Home</li>\n</ul>'
    assert "ul#menu" in editor.status() and "a.html" in editor.status()
    editor.buffer.become(editor.buffer.text().replace("</li>", "</li>\n  <li>Shop</li>"))
    # Something else in the file changes meanwhile, and that is no trouble.
    (tmp_path / "a.html").write_text(PAGE.replace("One", "Two"))
    assert session.save_text(editor) == "saved"
    assert (tmp_path / "a.html").read_text() == PAGE.replace("One", "Two").replace("</li>\n", "</li>\n    <li>Shop</li>\n")
    assert not editor.buffer.changed and "Shop" in "".join(drawn(session))
    assert session.undo().ok
    assert (tmp_path / "a.html").read_text() == PAGE.replace("One", "Two")


# When somebody else changed this very piece, saving asks. What would break the file is refused with the reason.
def test_edit_trouble(shop, tmp_path):
    session, card = shop
    editor = edit(session, card, 1)
    editor.buffer.become("#menu {\n  color: blue;\n}")
    (tmp_path / "a.css").write_text(STYLE.replace("red", "green"))
    assert session.save_text(editor) == "changed"
    assert "green" in (tmp_path / "a.css").read_text()
    assert session.save_text(editor, sure=True) == "saved" and "blue" in (tmp_path / "a.css").read_text()
    editor.buffer.become("#menu {\n  color: blue;")
    assert session.save_text(editor) == "failed" and session.message.startswith("Not saved")
    assert (tmp_path / "a.css").read_text() == STYLE.replace("red", "blue")


# Changes by others show in the open editor and on the card.
def test_follow(shop, tmp_path):
    session, card = shop
    editor = edit(session, card, 1)
    path = tmp_path / "a.css"
    path.write_text("/* new */\n" + STYLE.replace("red", "green"))
    os.utime(path, ns=(1, 1))
    session.clock = lambda: 1e9
    assert session.watch()
    assert session.follow_text(editor) and "green" in editor.buffer.text()
    assert "green" in "".join(drawn(session))


# The unsaved words of a piece are not taken for those of the whole file.
def test_drafts(shop, tmp_path):
    session, card = shop
    editor = edit(session, card, 1)
    editor.buffer.become("draft")
    session.keep_draft(editor)
    assert session.open_text(session.scene.find_card("fs:a.css")).draft is None
    assert session.open_piece(card, 1).draft == "draft"


# A renamed file is followed, also when the renaming is taken back.
def test_renamed(shop, tmp_path):
    session, card = shop
    session.set_unlocked(session.scene.find_card("fs:a.css"), True)
    assert session.run(rename_file_command("fs:a.css", "b.css")).ok
    assert [one.file for one in session.places_on(card)] == ["a.html", "b.css"]
    assert session.undo().ok
    assert [one.file for one in session.places_on(session.piece_cards()[0])] == ["a.html", "a.css"]


# A piece can be taken off the card, and the card off the canvas. The files stay.
def test_take_off(shop, tmp_path):
    session, card = shop
    menu = build_context_menu(card, session.registry, piece=(1, "#menu", 2, []))
    entries = {item.id: item for section in menu.sections for item in section.items}
    assert {"edit_piece", "piece_in_file", "drop_piece", "remove", "rename"} <= set(entries)
    assert session.run(entries["drop_piece"].action.build_command()).ok
    assert [one.file for one in session.places_on(card)] == ["a.html"]
    # The last one goes with its card.
    menu = build_context_menu(card, session.registry, piece=(0, "ul#menu", 1, []))
    assert "drop_piece" not in {item.id for section in menu.sections for item in section.items}
    assert session.run(remove_command([card.placement_id])).ok
    assert (tmp_path / "a.html").exists() and not session.piece_cards()


# The list offers to show rows on the canvas, also on the cards that are there.
def test_list_menu():
    menu = build_list_menu(True, True, [("p1", "Menu")])
    names = {item.id: item.label for section in menu.sections for item in section.items}
    assert names["on_canvas"] == "Show on the canvas" and names["onto:p1"] == "Add to “Menu”"


# A file that moves into another folder, or gets another name outside, is followed.
def test_moved_and_renamed_outside(shop, tmp_path):
    session, card = shop
    (tmp_path / "css").mkdir()
    session.reload()
    session.set_unlocked(session.scene.find_card("fs:a.css"), True)
    assert session.run(move_file_command("fs:a.css", "css")).ok
    assert [one.file for one in session.places_on(session.piece_cards()[0])] == ["a.html", "css/a.css"]
    assert "color" in "".join(drawn(session))
    # A new list of files counts only when it stays, so everything takes two looks.
    for now in (1e9, 1.1e9):
        session.clock = lambda now=now: now
        session.watch()
    (tmp_path / "css").rename(tmp_path / "looks")
    (tmp_path / "a.html").rename(tmp_path / "b.html")
    for now in (2e9, 3e9):
        session.clock = lambda now=now: now
        session.watch()
    assert [one.file for one in session.places_on(session.piece_cards()[0])] == ["b.html", "looks/a.css"]


# When a group becomes a folder, its card of pieces finds the files that went along and those that did not.
@pytest.mark.parametrize("inside", [True, False])
def test_into_a_folder(shop, tmp_path, inside):
    session, card = shop
    (tmp_path / "c.txt").write_text("c")
    session.reload()
    card = session.piece_cards()[0]
    session.set_unlocked(session.scene.find_card("fs:c.txt"), True)
    chosen = ["fs:a.css", "fs:c.txt", *([card.placement_id] if inside else [])]
    assert session.run(group_command(chosen, "Part")).ok
    group = next(one for one in session.scene.cards if one.members is not None)
    session.set_unlocked(session.scene.find_card("fs:a.css"), True)
    assert session.run(make_folder_command(group.placement_id, "part")).ok
    there = CanvasSession(tmp_path / "part") if inside else session
    assert [one.file for one in there.places_on(there.piece_cards()[0])] == (["../a.html", "a.css"] if inside else ["a.html", "part/a.css"])
    words = "".join(drawn(there))
    assert "color" in words and "Home" in words
    if inside:
        there.close()


# When several places fit, the menu offers them, and choosing one settles it.
def test_choosing_a_place(shop, tmp_path):
    session, card = shop
    path = tmp_path / "a.css"
    path.write_text("a { x: 0 }\n@media print {\n  #menu { color: red; }\n}\n@media print {\n  #menu { color: red; }\n}\n")
    assert "It could be one of 2 places" in "".join(drawn(session))
    top = session.scene.bounds(card.placement_id)[1]
    about = session.about_piece(card, top + session.piece_areas[card.placement_id][1][1] - 1)
    assert about[0] == 1 and [line for line, _words, _record in about[3]] == [3, 6]
    menu = build_context_menu(card, session.registry, piece=about)
    second = next(item for section in menu.sections for item in section.items if item.id == "place:1")
    assert session.run(second.action.build_command()).ok
    assert session.gathered.look(tmp_path, session.places_on(session.piece_cards()[0])[1]).line == 6


# A list of cards says what is on such a card.
def test_in_rows(shop):
    session, _card = shop
    session.set_perspective("table")
    assert "ul#menu in a.html, #menu in a.css" in " ".join(drawn(session))
