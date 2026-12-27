"""Exchange with other hypergraph programs in the HIF format."""

import json

import pytest

from workspace_shell_dpg.hif import export_document
from workspace_shell_dpg.menu import (
    add_note_command,
    hide_command,
    label_command,
    move_command,
    relate_command,
    turn_relation_command,
)
from workspace_shell_dpg.persistence import load_shell_canvas
from workspace_shell_dpg.session import CanvasSession

# What the official schema allows: https://github.com/HIF-org/HIF-standard
ALLOWED = {
    "incidences": {"edge", "node", "weight", "direction", "attrs"},
    "nodes": {"node", "weight", "attrs"},
    "edges": {"edge", "weight", "attrs"},
}

# A file as another program writes it, with numbers as names and things we do not use.
FOREIGN = {
    "network-type": "directed",
    "metadata": {"name": "roads"},
    "nodes": [
        {"node": 0, "attrs": {"name": "Harbour", "depth": 12}, "weight": 2.5},
        {"node": 1},
        {"node": "1", "attrs": {"label": "Mill"}},
        {"node": 7, "attrs": {"name": "Lonely"}},
    ],
    "edges": [{"edge": 0, "attrs": {"name": "supplies", "since": 1900}, "weight": 3}, {"edge": 1}],
    "incidences": [
        {"edge": 0, "node": 1, "direction": "head"},
        {"edge": 0, "node": 0, "direction": "tail", "weight": 0.5, "attrs": {"role": "source"}},
        {"edge": 0, "node": "1", "direction": "head"},
        {"edge": 1, "node": 1},
    ],
}


# Two notes and a file: "idea explains a.txt", and "doubt questions (idea explains a.txt)".
@pytest.fixture
def related(session):
    session.run(add_note_command(600, 0, placement_id="idea", w=200, h=100, note_text="Big idea\nwith details"))
    session.run(add_note_command(900, 0, placement_id="doubt", w=200, h=100, note_text="Really?"))
    session.run(relate_command(["idea", "fs:a.txt"], "explains"))
    session.inner = session.scene.cards[-1].placement_id
    session.run(relate_command(["doubt", session.inner], "questions"))
    return session


# Write a document as a file in a folder.
def write(folder, document, name="net.hif.json"):
    (folder / name).write_text(document if isinstance(document, str) else json.dumps(document))
    return name


# Give the relations of a canvas as sentences.
def sentences(session):
    return sorted(entry.sentence() for entry in session.relation_list())


# Check a document against the rules of the format.
def assert_valid(document):
    assert set(document) <= {"network-type", "metadata", *ALLOWED} and isinstance(document["incidences"], list)
    for section, fields in ALLOWED.items():
        for record in document[section]:
            assert set(record) <= fields
            assert isinstance(record.get("attrs", {}), dict)


# ---- writing ----


# Cards become nodes, relations become edges, the subject is the tail and the objects are heads.
def test_what_is_written(related):
    document = export_document(related.folder, related.scene)
    assert_valid(document)
    assert document["network-type"] == "directed"
    nodes = {record["node"]: record["attrs"] for record in document["nodes"]}
    assert nodes["idea"] == {"name": "Big idea", "kind": "note", "text": "Big idea\nwith details"}
    assert nodes["fs:a.txt"] == {"name": "a.txt", "kind": "file", "path": "a.txt"}
    assert nodes[related.inner]["kind"] == "relation"
    ends = [(one["node"], one["direction"]) for one in document["incidences"] if one["edge"] == related.inner]
    assert ends == [("idea", "tail"), ("fs:a.txt", "head")]
    # Nothing tells where the folder lies on this computer.
    assert str(related.folder.parent) not in json.dumps(document)


# Hidden things stay private, together with the relations that need them.
def test_hidden_things_are_not_written(related):
    related.run(hide_command(["idea"]))
    document = export_document(related.folder, related.scene)
    assert "idea" not in json.dumps(document) and document["edges"] == [] and document["incidences"] == []


# Export makes a new file and never writes over one.
def test_export_to_a_file(related, world):
    assert related.export_hif("net.hif.json")
    assert json.loads((world / "net.hif.json").read_text())["edges"]
    assert "net.hif.json" in related.message and "2 relations" in related.message
    for bad in ("a.txt", "net.hif.json", "nowhere/net.json", "", "sub"):
        assert not related.export_hif(bad) and related.message
    assert (world / "a.txt").read_text() == "alpha"


# ---- reading ----


# What was exported comes back in an empty folder, with relations about relations.
def test_there_and_back(related, tmp_path):
    (tmp_path / "copy").mkdir()
    (tmp_path / "copy" / "a.txt").write_text("the same file")
    before = sentences(related)
    write(tmp_path / "copy", export_document(related.folder, related.scene))
    other = CanvasSession(tmp_path / "copy")
    assert other.import_hif("net.hif.json")
    assert sentences(other) == before
    assert other.scene.card_by_id("idea").note_text == "Big idea\nwith details"
    # The file that is here was used; no second card was made for it.
    assert [card.kind for card in other.scene.cards if card.label == "a.txt"] == ["file"]
    # One undo takes all of it back.
    other.undo()
    assert sentences(other) == [] and other.scene.find_card("idea") is None


# Importing the same file twice adds nothing.
def test_twice_is_once(related, world):
    for name, document in (("own.json", export_document(related.folder, related.scene)), ("roads.json", FOREIGN)):
        write(world, document, name)
        related.import_hif(name)
        count = len(related.scene.cards)
        assert not related.import_hif(name)
        assert len(related.scene.cards) == count and "already here" in related.message


# A file from another program: unknown nodes become notes, numbers and texts are different names.
def test_a_foreign_file(session, world):
    write(world, FOREIGN)
    assert session.import_hif("net.hif.json")
    assert sentences(session) == ["Harbour — supplies → 1, Mill"]
    assert {"Harbour", "1", "Mill", "Lonely"} <= {card.label for card in session.scene.cards}
    # The edge with one node cannot be shown, and that is said.
    assert "1 left out" in session.message
    # New notes cover neither each other nor what was here.
    boxes = [placed for placed in session.scene.layout() if placed.card.ends is None]
    for index, one in enumerate(boxes):
        for two in boxes[index + 1 :]:
            assert one.x + one.w <= two.x or two.x + two.w <= one.x or one.y + one.h <= two.y or two.y + two.h <= one.y


# Two files that both count from zero speak of different things.
def test_numbers_from_two_files(session, world):
    write(world, FOREIGN, "one.json")
    write(world, FOREIGN, "two.json")
    assert session.import_hif("one.json") and session.import_hif("two.json")
    assert len(sentences(session)) == 2 and sum(card.label == "Harbour" for card in session.scene.cards) == 2


# Weights and attributes we do not use survive saving and are written again.
def test_foreign_details_survive(session, world):
    write(world, FOREIGN)
    session.import_hif("net.hif.json")
    session.flush()
    document = export_document(world, CanvasSession(world).scene)
    assert_valid(document)
    harbour = next(one for one in document["nodes"] if one["attrs"]["name"] == "Harbour")
    assert harbour["weight"] == 2.5 and harbour["attrs"]["depth"] == 12
    assert document["edges"][0]["weight"] == 3 and document["edges"][0]["attrs"]["since"] == 1900
    tail = next(one for one in document["incidences"] if one["direction"] == "tail")
    assert tail["weight"] == 0.5 and tail["attrs"] == {"role": "source"} and tail["node"] == harbour["node"]


# A new name or a turned arrow here wins over what the file once said.
def test_changes_here_are_written(session, world):
    write(world, FOREIGN)
    session.import_hif("net.hif.json")
    relation = next(card for card in session.scene.cards if card.ends)
    session.run(label_command(relation.placement_id, "feeds"))
    session.run(turn_relation_command(relation.placement_id))
    document = export_document(world, session.scene)
    assert document["edges"][0]["attrs"]["name"] == "feeds"
    assert [one["node"] for one in document["incidences"] if one["direction"] == "tail"] == [relation.ends[0]]


# Without directions the ends stay in their order, and nothing claims a direction afterwards.
def test_undirected_files(session, world):
    ends = [{"edge": "e", "node": name} for name in "xyz"]
    write(world, {"network-type": "undirected", "incidences": ends})
    assert session.import_hif("net.hif.json")
    assert sentences(session) == ["x — e → y, z"]
    document = export_document(world, session.scene)
    assert document["network-type"] == "undirected"
    assert not any("direction" in one for one in document["incidences"])


# Relations that point at each other in a circle cannot be shown; the rest comes in.
def test_circles_are_left_out(session, world):
    node = lambda name: {"node": name, "attrs": {"kind": "relation"}}
    pairs = [("p", "q"), ("p", "x"), ("q", "p"), ("q", "x"), ("ok", "x"), ("ok", "y")]
    write(
        world,
        {
            "metadata": {"program": "hypergraph"},
            "nodes": [node("p"), node("q")],
            "incidences": [{"edge": edge, "node": name} for edge, name in pairs],
        },
    )
    assert session.import_hif("net.hif.json")
    assert sentences(session) == ["x — ok → y"] and "2 left out" in session.message
    assert session.scene.find_card("p") is None


# A file that is not here becomes a note, which must not take the place of a real file later.
def test_a_missing_file_becomes_a_note(related, tmp_path):
    (tmp_path / "empty").mkdir()
    write(tmp_path / "empty", export_document(related.folder, related.scene))
    other = CanvasSession(tmp_path / "empty")
    assert other.import_hif("net.hif.json")
    assert next(card for card in other.scene.cards if card.label == "a.txt").kind == "note"
    (tmp_path / "empty" / "a.txt").write_text("here now")
    other.reload()
    assert sorted(card.kind for card in other.scene.cards if card.label == "a.txt") == ["file", "note"]


# Damaged and foreign files are refused with a reason, and nothing changes.
@pytest.mark.parametrize(
    "content",
    [
        "not json",
        "[]",
        "{}",
        '{"incidences": 5}',
        '{"incidences": [5]}',
        '{"incidences": [{"edge": "e"}]}',
        '{"incidences": [{"edge": true, "node": "x"}]}',
        '{"incidences": [], "nodes": [{"node": "x", "attrs": 5}]}',
        '{"incidences": [{"edge": "e", "node": "x", "weight": NaN}]}',
        '{"incidences": [{"edge": "e", "node": "x", "weight": "heavy"}]}',
        '{"incidences": [{"edge": "e", "node": "x", "direction": "up"}]}',
    ],
)
def test_damaged_files(session, world, content):
    write(world, content)
    count = len(session.scene.cards)
    assert not session.import_hif("net.hif.json")
    assert "not a HIF file" in session.message and len(session.scene.cards) == count


# A file that is not there, or far too big for a canvas, is refused too.
def test_unusable_files(session, world):
    assert not session.import_hif("nowhere.json") and "nowhere.json" in session.message
    assert not session.import_hif("sub")
    write(world, {"incidences": [], "nodes": [{"node": index} for index in range(5001)]})
    assert not session.import_hif("net.hif.json") and "5000" in session.message


# Import works in the graph too, where the new relations show at once.
def test_import_in_the_graph(session, world):
    session.set_perspective("graph")
    write(world, FOREIGN)
    assert session.import_hif("net.hif.json")
    assert sum(placed.card.ends is None for placed in session.scene.layout()) == 3
    session.run(move_command([session.scene.layout()[0].card.placement_id], 5, 5))
    session.flush()
    assert any(card.graph for card in load_shell_canvas(world).scene.cards)
