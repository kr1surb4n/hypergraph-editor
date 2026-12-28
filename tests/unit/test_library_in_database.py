"""The editor with a library that is kept in a database."""

import sqlite3

import pytest
from hypergraph_library import Edge, Library
from workspace_shell_dpg.menu import MANY_RELATIONS, add_note_command, build_canvas_menu, group_command, relate_command
from workspace_shell_dpg.persistence import document_of, load_shell_canvas
from workspace_shell_dpg.session import CanvasSession


# A canvas with two related notes in a group, kept in a database.
@pytest.fixture
def session(tmp_path):
    session = CanvasSession(tmp_path)
    for name in "abc":
        session.run(add_note_command(0, 0, placement_id=name, note_text=name))
    session.run(relate_command(["a", "b"], "explains"))
    session.run(group_command(["b", "c"], "Garden", "g"))
    session.keep_library_in("database")
    yield session
    session.close()


# Everything goes on as before: changing, undoing, and reading it again.
def test_goes_on(session, tmp_path):
    assert Library(tmp_path).path.suffix == ".db" and "database" in session.message
    before = document_of(tmp_path, session._data)
    session.run(relate_command(["b", "c"], "needs"))
    session.flush()
    assert {edge.label for edge in Library(tmp_path).edges()} == {"explains", "needs", "Garden"}
    assert document_of(tmp_path, load_shell_canvas(tmp_path)) == document_of(tmp_path, session._data)
    session.undo()
    session.flush()
    assert document_of(tmp_path, load_shell_canvas(tmp_path)) == before
    session.keep_library_in("text")
    assert Library(tmp_path).path.suffix == ".json" and document_of(tmp_path, load_shell_canvas(tmp_path)) == before


# What another program writes into the database comes onto the canvas.
def test_others(session, tmp_path):
    Library(tmp_path).change(put=[Edge("new", "relation", "from outside", ("a", "c"))])
    session._watch_own_canvas()
    assert session.scene.find_card("new").label == "from outside"


# A damaged database costs no card, and is kept under another name.
def test_damaged(session, tmp_path):
    session.close()
    path = Library(tmp_path).path
    path.write_bytes(b"damaged" * 500)
    again = CanvasSession(tmp_path)
    assert "could not be read" in again.message and {"a", "b", "c"} <= {card.placement_id for card in again.scene.cards}
    again.run(relate_command(["a", "c"], "again"))
    again.flush()
    assert [edge.label for edge in Library(tmp_path).edges()] == ["again"]
    assert [one.read_bytes() for one in path.parent.glob("hypergraph.kept-*.db")] == [b"damaged" * 500]
    again.close()


# A copy that is kept aside does not change when the database does.
def test_kept_copy(session, tmp_path):
    kept = next(one for one in session._file.keep_aside() if one.suffix == ".db")
    session.run(relate_command(["b", "c"], "later"))
    session.flush()
    assert sqlite3.connect(kept).execute("SELECT count(*) FROM edges WHERE label = 'later'").fetchone() == (0,)


# The menu offers it where it is of use: with many relations, or to go back.
def test_menu():
    # List the entries of a menu.
    def entries(**more):
        return {item.id for section in build_canvas_menu(0, 0, **more).sections for item in section.items}

    assert "keep_in_database" not in entries(relations=MANY_RELATIONS - 1) and "keep_in_database" in entries(relations=MANY_RELATIONS)
    assert "keep_in_text" in entries(relations=1, in_database=True) and "keep_in_database" not in entries(relations=MANY_RELATIONS, in_database=True)
