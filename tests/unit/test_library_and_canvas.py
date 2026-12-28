"""The editor and the library together: two files, one canvas."""

import json
import random

import pytest

from hypergraph_library import Edge, Library
from workspace_shell_dpg.menu import add_note_command, group_command, label_command, move_command, relate_command, remove_command, set_values_command
from workspace_shell_dpg.persistence import CanvasFile, document_of, load_shell_canvas, read_document
from workspace_shell_dpg.session import CanvasSession
from workspace_shell_dpg.sources import SourceEdit, write_source_note


# Say where the two files of a folder are.
def files(folder):
    return folder / ".canvas" / "shell_canvas.json", folder / ".canvas" / "hypergraph.json"


# A folder with two related notes and a group.
@pytest.fixture
def full(tmp_path):
    session = CanvasSession(tmp_path)
    for name in "abc":
        session.run(add_note_command(0, 0, placement_id=name, note_text=f"# note {name}"))
    session.run(relate_command(["a", "b"], "explains"))
    session.run(group_command(["b", "c"], "Garden", "g"))
    session.run(set_values_command("g", {"place": "Park"}))
    session.flush()
    return session


# What is joined is in the library, places are in the canvas, and each fact is written once.
def test_who_keeps_what(full, tmp_path):
    canvas, _library = files(tmp_path)
    library, document = Library(tmp_path), json.loads(canvas.read_text())
    assert {(edge.kind, edge.label, edge.joins, str(edge.values)) for edge in library.edges()} == {("relation", "explains", ("a", "b"), "None"), ("group", "Garden", ("b", "c"), str({"place": "Park"}))}
    assert library.get("a").name == "note a" and library.find()[0].sentence() == "note a — explains → note b"
    assert document["version"] == 5 and document["relations"] == document["groups"] == []
    assert "explains" not in canvas.read_text() and "Garden" not in canvas.read_text() and len(document["edges"]) == 2
    assert document_of(tmp_path, load_shell_canvas(tmp_path)) == document_of(tmp_path, full._data)


# A canvas without relations stays one file.
def test_one_file_is_enough(tmp_path):
    session = CanvasSession(tmp_path)
    session.run(add_note_command(0, 0, placement_id="a"))
    session.flush()
    assert files(tmp_path)[0].exists() and not files(tmp_path)[1].exists()


# An old canvas opens without being changed. The first save moves its relations and keeps the old file.
def test_old_canvases(full, tmp_path):
    canvas, library = files(tmp_path)
    old = json.dumps(read_document(tmp_path))
    assert json.loads(old)["version"] == 4 and len(json.loads(old)["relations"]) == 1
    canvas.write_text(old)
    library.unlink()
    session = CanvasSession(tmp_path)
    assert canvas.read_text() == old and not library.exists()
    session.run(move_command(["a"], 500, 500))
    session.flush()
    assert (canvas.parent / "shell_canvas.v4.json").read_text() == old and Library(tmp_path).edges()
    assert CanvasSession(tmp_path).scene.card_by_id("g").members == ("b", "c")


# A line written by another program shows up as an arrow, at once and with a place.
def test_another_program_writes(full, tmp_path):
    Library(tmp_path).change(put=[Edge("new", "relation", "needs", ("c", "a")), Edge("h", "group", "Made", ("a",))])
    full._next_look = full._next_canvas_look = 0
    full.watch()
    for session in (full, CanvasSession(tmp_path)):
        card = session.scene.card_by_id("new")
        assert (card.label, card.ends) == ("needs", ("c", "a")) and card.w > 20 and card.h > 10
        assert session.scene.card_by_id("h").members == ("a",) and {"new", "h"} <= {one.card.placement_id for one in session.scene.layout()}
    Library(tmp_path).change(remove=["new"])
    full._next_look = full._next_canvas_look = 0
    full.watch()
    assert full.scene.find_card("new") is None


# Another program's change and one made here at the same time are both kept.
def test_both_change(full, tmp_path):
    full.run(label_command("g", "Orchard"))
    Library(tmp_path).change(put=[Edge("new", "relation", "needs", ("c", "a"))])
    full.flush()
    assert {(edge.id, edge.label) for edge in Library(tmp_path).edges()} >= {("new", "needs"), ("g", "Orchard")}


# A damaged library does not hide the cards, and nothing of it is lost.
def test_damaged_library(full, tmp_path):
    library = files(tmp_path)[1]
    library.write_text("{ broken")
    session = CanvasSession(tmp_path)
    assert session.scene.find_card("a") and session.scene.find_card("g") is None and "relations" in session.message
    session.run(move_command(["a"], 500, 500))
    session.flush()
    assert [one.read_text() for one in library.parent.glob("hypergraph.kept-*.json")] == ["{ broken"]
    assert list(library.parent.glob("shell_canvas.kept-*.json"))


# When the program ends between the two files, everything can still be opened.
def test_ended_in_between(full, tmp_path):
    canvas, library = files(tmp_path)
    before = canvas.read_bytes()
    full.run(relate_command(["a", "c"], "later"))
    full.run(remove_command(["g"]))
    full.flush()
    canvas.write_bytes(before)
    scene = CanvasSession(tmp_path).scene
    assert scene.find_card("g") is None and sorted(card.label for card in scene.cards if card.ends) == ["explains", "later"]


# Whatever is done, what is read again is what was there.
def test_anything_comes_back(tmp_path):
    lucky, session = random.Random(3), CanvasSession(tmp_path)
    for number in range(12):
        session.run(add_note_command(number * 200, 0, placement_id=f"n{number}", note_text=f"n {number}"))
    for step in range(150):
        names = [card.placement_id for card in session.scene.cards]
        some = lucky.sample(names, min(len(names), lucky.randrange(1, 4)))
        lucky.choice([lambda: session.run(relate_command(some, f"word {step}")), lambda: session.run(group_command(some, f"group {step}")), session.undo,
                      lambda: session.run(remove_command(some[:1])) if some[0][0] != "n" else None, lambda: session.run(label_command(some[0], f"name {step}"))])()
        if step % 5 == 0:
            session._changed_at = 0.0
            session.flush()
            assert document_of(tmp_path, CanvasFile(tmp_path).load()) == document_of(tmp_path, session._data)
            assert not list((tmp_path / ".canvas").glob("*kept*"))


# A canvas file without its library says so, and nothing is thrown away.
def test_missing_library(full, tmp_path):
    canvas, library = files(tmp_path)
    before = canvas.read_text()
    library.unlink()
    session = CanvasSession(tmp_path)
    assert "missing" in session.message and session.scene.find_card("a")
    session.run(move_command(["a"], 5, 0))
    session.flush()
    assert [one.read_text() for one in canvas.parent.glob("shell_canvas.kept-*.json")] == [before]


# An open window goes on with its relations while the library cannot be read, and saves them again.
def test_library_breaks_while_open(full, tmp_path):
    library = files(tmp_path)[1]
    library.write_text("{ broken")
    full._next_look = full._next_canvas_look = 0
    full.watch()
    assert "cannot be read" in full.message and full.scene.find_card("g")
    full.run(move_command(["a"], 5, 0))
    full.flush()
    assert {edge.label for edge in Library(tmp_path).edges()} == {"explains", "Garden"}
    assert [one.read_text() for one in library.parent.glob("hypergraph.kept-*.json")] == ["{ broken"]


# When two windows give a group different names, the message says where the other name is.
def test_two_names(full, tmp_path):
    other = CanvasSession(tmp_path)
    full.run(label_command("g", "Mine"))
    other.run(label_command("g", "Theirs"))
    other.flush()
    full.flush()
    kept = list((tmp_path / ".canvas").glob("hypergraph.kept-*.json"))
    assert Library(tmp_path).get("g").label == "Mine" and "Theirs" in kept[0].read_text() and kept[0].name in full.message


# Things that somebody put into two groups by hand are in one group here.
def test_two_groups_by_hand(full, tmp_path):
    path = files(tmp_path)[1]
    document = json.loads(path.read_text())
    document["edges"].append({"id": "h", "kind": "group", "label": "Second", "joins": ["b", "a"]})
    path.write_text(json.dumps(document))
    session = CanvasSession(tmp_path)
    assert (session.scene.card_by_id("g").members, session.scene.card_by_id("h").members) == (("b", "c"), ("a",))


# A note that is changed through a link is called by its new words in the library of its own folder.
def test_names_follow_a_link(full, tmp_path):
    write_source_note(tmp_path, SourceEdit({"canvas": ".", "element": "a"}, "# note a", "# new words"))
    assert Library(tmp_path).get("a").name == "new words" and Library(tmp_path).find()[0].names[0] == "new words"


# A link is known in the library by where it leads.
def test_links_in_the_library(tmp_path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "a.txt").write_text("x")
    session = CanvasSession(tmp_path)
    session.run(add_note_command(0, 0, placement_id="n", note_text="Plan"))
    below = CanvasSession(tmp_path / "sub")
    session.use_here(below.scene.card_by_id("fs:a.txt"), (tmp_path / "sub").resolve(), (0, 300))
    link = next(card.placement_id for card in session.scene.cards if card.proxy)
    session.run(relate_command([link, "n"], "explains"))
    session.flush()
    assert Library(tmp_path).find()[0].ends == (((tmp_path / "sub").resolve(), "fs:a.txt"), (tmp_path.resolve(), "n"))
    assert [one.label for one in Library(tmp_path / "sub").find(thing="fs:a.txt", above=True)] == ["explains"]
