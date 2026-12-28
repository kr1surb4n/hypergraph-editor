"""Names that files share, in the editor."""

import pytest
from hypergraph_library.gathered import Place
from hypergraph_library.marks import mark_of
from hypergraph_library.pieces import open_pieces
from hypergraph_library.shared_names import Name
from workspace_shell_dpg.menu import build_context_menu, build_list_menu, build_text_menu
from workspace_shell_dpg.session import CanvasSession
from workspace_shell_dpg.text_editor import TextEditor

PAGE = '<ul id="menu" class="big">\n  <li class="wide">One</li>\n</ul>\n'
STYLE = "#menu {\n  top: 0;\n}\n.big {\n  top: 1;\n}\n.other {\n  top: 2;\n}\n"
SCRIPT = 'function hide() {\n  document.querySelector(".big").hidden = true;\n}\n'


class Clip:
    # Nothing is copied here.
    def get(self):
        return ""

    # Forget it.
    def set(self, text):
        pass


# Open a folder with a small site.
@pytest.fixture
def session(tmp_path):
    for name, text in (("a.html", PAGE), ("a.css", STYLE), ("a.js", SCRIPT)):
        (tmp_path / name).write_text(text)
    session = CanvasSession(tmp_path)
    yield session
    session.close()


# The names under the cursor, or those of the chosen row without what is in it.
def test_names_here(session):
    editor = TextEditor(session.open_text(session.scene.find_card("fs:a.html")), Clip())
    editor.buffer.go((0, PAGE.index("big") + 1))
    assert editor.names_here() == [Name("class", "big")]
    editor.buffer.go((1, 0))
    assert editor.names_here() == []
    editor.show_list()
    editor.list.choose(editor.list.rows[0])
    assert editor.names_here() == [Name("id", "menu"), Name("class", "big")]


# One renaming is one step on the canvas, also over several files.
def test_rename_everywhere(session, tmp_path):
    big = Name("class", "big")
    assert session.rename_everywhere(big, "large", session.names.find(big))
    assert "large" in (tmp_path / "a.css").read_text() and "large" in (tmp_path / "a.js").read_text()
    assert "3 places" in session.message and "3 files" in session.message
    assert session.undo().ok
    assert (tmp_path / "a.css").read_text() == STYLE and (tmp_path / "a.html").read_text() == PAGE
    assert session.redo().ok and "large" in (tmp_path / "a.html").read_text()
    assert not session.rename_everywhere(Name("class", "large"), "a b", session.names.find(Name("class", "large")))
    assert "name" in session.message


# From an element to its rules and scripts, and each is added once.
def test_what_belongs_together(session, tmp_path):
    found = open_pieces(tmp_path / "a.html")
    menu = next(one for one in found.all() if one.kind == "element")
    session.show_pieces([Place("a.html", mark_of(found, menu))])
    card = session.piece_cards()[0]
    assert session.add_what_belongs(card, 0).ok
    assert [(one.file, one.mark.name) for one in session.places_on(card)] == [("a.html", menu.name), ("a.css", "#menu"), ("a.css", ".big"), ("a.js", "hide")]
    assert not session.add_what_belongs(card, 0).ok and session.message
    entries = {item.id for section in build_context_menu(card, session.registry, piece=(0, "x", 4, [])).sections for item in section.items}
    assert "add_belonging" in entries


# The menus offer each name.
def test_menus():
    names = [Name("class", "big"), Name("id", "menu")]
    for menu in (build_text_menu(False, True, names=names), build_list_menu(True, True, names=names)):
        labels = {item.id: item.label for section in menu.sections for item in section.items}
        assert labels["where:0"] == "Where is .big?   F12" and labels["where:1"] == "Where is #menu?"
        assert labels["rename:0"] == "Rename .big everywhere…   F2"
