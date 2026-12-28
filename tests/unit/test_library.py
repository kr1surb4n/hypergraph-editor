"""The library: relations and groups in a file of their own, without any editor."""

import json
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from hypergraph_library import Damaged, Edge, Library, NotPossible, Thing
from hypergraph_library.rules import in_circles, sound_groups

SOURCE = Path(__file__).parents[2] / "src"


# Open the library of an empty folder.
@pytest.fixture
def library(tmp_path):
    return Library(tmp_path)


# Build a relation.
def relation(name, *joins, label="uses", **more):
    return Edge(name, "relation", label, joins, **more)


# The library works alone: nothing of the editor is loaded with it, and no other package is needed.
def test_it_knows_no_editor():
    code = "import sys, hypergraph_library; print([m for m in sys.modules if m.split('.')[0] in ('workspace_core', 'workspace_shell_dpg', 'PIL', 'dearpygui', 'pygments')])"
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env={"PYTHONPATH": str(SOURCE)})
    assert done.stdout.strip() == "[]", done.stderr
    for path in (SOURCE / "hypergraph_library").glob("*.py"):
        assert "import workspace" not in path.read_text() and "from workspace" not in path.read_text()


# What is put in can be got again, also by another program, and is readable text with one line for each.
def test_put_and_get(library, tmp_path):
    assert library.get("r") is None and library.edges() == []
    library.change(put=[relation("r", "a", "b"), Edge("g", "group", "Zażółć", ("a",), {"place": "Park"})], things=[Thing("a", "note", "Alpha")])
    again = Library(tmp_path)
    assert again.get("r") == relation("r", "a", "b") and again.get("g").values == {"place": "Park"} and again.get("a").name == "Alpha"
    lines = library.path.read_text().splitlines()
    assert sum('"id"' in line for line in lines) == 3 and any("Zażółć" in line for line in lines)
    library.change(remove=["r"])
    assert again.get("r") is None and [edge.id for edge in again.edges()] == ["g"]


# Looking creates nothing, and saving the same again does not touch the file.
def test_nothing_is_written_without_need(library, tmp_path):
    library.find(above=True)
    library.change()
    assert list(tmp_path.iterdir()) == []
    library.change(put=[relation("r", "a", "b")])
    before = library.path.stat()
    library.change(put=[relation("r", "a", "b")])
    assert library.path.stat() == before


# A change is made completely or not at all, and the reason is in plain words.
@pytest.mark.parametrize("bad, words", [
    (relation("x", "a"), "two"), (relation("x", "a", "a"), "two"), (relation("x", "x", "a"), "circle"), (relation("x", "r", "a"), None), (relation("r", "s", "a"), "circle"),
])
def test_refused_changes(library, bad, words):
    library.change(put=[relation("r", "a", "b"), relation("s", "r", "c")])
    before = library.path.read_bytes()
    if words is None:
        library.change(put=[bad])
        return
    with pytest.raises(NotPossible, match=words):
        library.change(put=[relation("fine", "a", "c"), bad])
    assert library.path.read_bytes() == before


# Relations are found by what they join, by their word, and in the folders above.
def test_find(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    inner = tmp_path / "in" / "deep"
    inner.mkdir(parents=True)
    top, below = Library(tmp_path), Library(inner)
    top.change(put=[relation("t", "link", "n", label="explains")], things=[Thing("link", "file", "a.txt", "in/deep", "fs:a.txt"), Thing("n", "note", "Plan")])
    below.change(put=[relation("r", "fs:a.txt", "fs:b.txt"), relation("s", "r", "gone")], things=[Thing("fs:a.txt", "file", "a.txt"), Thing("fs:b.txt", "file", "b.txt")])
    assert [one.sentence() for one in below.find()] == ["a.txt — uses → b.txt", "(a.txt — uses → b.txt) — uses → gone (not found)"]
    assert [one.relation_id for one in below.find(label="uses")] == ["r", "s"] and below.find(label="explains") == []
    found = below.find(thing="fs:a.txt", above=True)
    assert [one.relation_id for one in found] == ["r", "t"] and found[1].ends == ((inner, "fs:a.txt"), (tmp_path, "n"))
    assert found[1].sentence(inner) == f"a.txt — explains → Plan  (from {tmp_path.name})"


# What is not understood stays in the file: other kinds, other fields, damaged lines and circles.
def test_unknown_things_stay(library):
    library.path.parent.mkdir()
    strange = [{"id": "k", "kind": "test", "of": 5}, 7, {"id": "p", "kind": "relation", "label": "", "joins": ["q", "a"]}, {"id": "q", "kind": "relation", "label": "", "joins": ["p", "a"]}, {"id": "one", "kind": "relation", "joins": ["a"]}]
    known = {"id": "r", "kind": "relation", "label": "uses", "joins": ["a", "b"], "strength": 3}
    library.path.write_text(json.dumps({"version": 1, "future": {"x": 1}, "edges": [known, *strange]}))
    assert [edge.id for edge in library.edges()] == ["r"] and library.get("r").extra == {"strength": 3}
    library.change(put=[relation("r", "a", "c"), relation("n", "a", "b")])
    document = json.loads(library.path.read_text())
    assert document["future"] == {"x": 1} and all(one in document["edges"] for one in strange)
    assert {**known, "joins": ["a", "c"]} in document["edges"]


# A damaged file, or one from a newer version, is never written over.
@pytest.mark.parametrize("content", ["{ broken", "[]", '{"version": 99, "edges": []}', '{"version": 1, "edges": 5}', "\udcff"])
def test_damaged(library, content):
    library.path.parent.mkdir()
    library.path.write_bytes(content.encode("utf-8", "surrogateescape"))
    for door in (library.edges, library.find, lambda: library.change(put=[relation("r", "a", "b")])):
        with pytest.raises(Damaged):
            door()
    kept = library.keep_aside()
    library.change(put=[relation("r", "a", "b")])
    assert kept.read_bytes() == content.encode("utf-8", "surrogateescape") and library.get("r")


# Somebody who watches hears of every change of others once.
def test_watch(library, tmp_path):
    watch = library.watch()
    assert not watch.changed()
    Library(tmp_path).change(put=[relation("r", "a", "b")])
    assert watch.changed() and not watch.changed()


# Many programs can change it at the same time, and nothing gets lost.
def test_many_at_once(tmp_path):
    threads = [threading.Thread(target=lambda n=n: [Library(tmp_path).change(put=[relation(f"r{n}-{i}", "a", "b")]) for i in range(10)]) for n in range(6)]
    [thread.start() for thread in threads]
    [thread.join() for thread in threads]
    assert len(Library(tmp_path).edges()) == 60


# The rules about circles and groups hold for any names.
def test_rules():
    assert in_circles({"a": ("b", "x"), "b": ("a", "y"), "c": ("a", "z"), "d": ("x", "y")}) == {"a", "b", "c"}
    assert sound_groups({"a": ("x",), "b": ("x",)}, set()) == {"a": ("x",)}
    assert sound_groups({"a": (), "b": ("a",)}, {"a"}) == {"a": (), "b": ("a",)}
