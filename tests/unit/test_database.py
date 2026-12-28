"""A library kept in a database says and does the same as one kept in a text file."""

import json
import random
import sqlite3
import subprocess
import sys
import threading
import time

import pytest
from hypergraph_library import Damaged, Edge, Kind, Library, NotPossible, Thing
from hypergraph_library.changing import Changes
from hypergraph_library.whole import whole_of


# Two empty libraries: one in a text file, one in a database.
@pytest.fixture
def both(tmp_path):
    (tmp_path / "text").mkdir()
    (tmp_path / "base").mkdir()
    text, base = Library(tmp_path / "text"), Library(tmp_path / "base")
    base.keep_in("database")
    return text, base


# Say what a library answers, leaving out where it lies.
def said(library, thing=None, label=None):
    return [(one.relation_id, one.label, one.names, [end for _folder, end in one.ends]) for one in library.find(thing, label)]


# Do something with a library and give the reason when it refuses.
def tried(action):
    try:
        action()
    except NotPossible as reason:
        return str(reason)


# Whatever is changed, both say the same afterwards, also when they refuse.
@pytest.mark.parametrize("seed", range(25))
def test_the_same(both, seed):
    chance, (text, base) = random.Random(seed), both
    names, edges = [f"n{number}" for number in range(9)], [f"e{number}" for number in range(8)]
    refused = 0
    for _step in range(40):
        put = []
        for _ in range(chance.choice([0, 1, 1, 2, 3])):
            ends = tuple(chance.sample([*names, *edges], chance.randint(1, 4)))
            put.append(Edge(chance.choice(edges), chance.choice(["relation", "relation", "group"]), chance.choice(["uses", "says"]), ends, extra=chance.choice([{}, {"own": 1}])))
        remove = chance.sample(edges, chance.choice([0, 0, 1, 2]))
        things = [Thing(name, "note", f"{name} {chance.randint(1, 3)}", *chance.choice([(), ("..", chance.choice(names))])) for name in chance.sample(names, 3)]
        kinds, drop = [Kind(chance.choice(["uses", "says"]), color="red")] * chance.randint(0, 1), chance.choice([[], [], ["says"]])
        reasons = [tried(lambda one=one: one.change(put, remove, things, kinds, drop)) for one in (text, base)]
        assert reasons[0] == reasons[1]
        refused += reasons[0] is not None
        assert text.read() == base.read()
        name = chance.choice([*names, *edges])
        assert text.get(name) == base.get(name)
        assert said(text, name) == said(base, name) and said(text, label="uses") == said(base, label="uses") and said(text) == said(base)
    assert 0 < refused < 40


# Lines of other programs do the same in both.
@pytest.mark.parametrize("seed", range(8))
def test_lines(both, seed):
    chance = random.Random(seed)
    for _step in range(25):
        lines = []
        for _ in range(chance.randint(1, 4)):
            edge, node = f"e{chance.randint(1, 5)}", chance.choice(["a", "b", "c", "Name 1", "e1", "e2"])
            lines.append(chance.choice([
                {"node": node, "attrs": {"name": f"Name {chance.randint(1, 4)}"}},
                {"edge": edge, "node": node},
                {"edge": edge, "node": node, "direction": "tail"},
                {"edge": edge, "node": node, "gone": True},
                {"edge": edge, "attrs": {"name": "word", "kind": chance.choice(["group", "relation"])}},
                {"edge": edge, "gone": True},
                {"node": node, "gone": True},
            ]))
        answers = []
        for library in both:
            changes = Changes(library.folder)
            unread = [changes.read(json.dumps(line)) for line in lines]
            try:
                answers.append((unread, changes.write()))
            except NotPossible as reason:
                answers.append((unread, str(reason)))
        assert answers[0] == answers[1]
        assert both[0].read() == both[1].read()


# Going there and back loses nothing, not even what this version does not understand, and the old file is kept.
def test_there_and_back(tmp_path):
    library = Library(tmp_path)
    library.path.parent.mkdir()
    document = {
        "version": 1,
        "future": {"x": [1, None]},
        "edges": [{"id": "r", "kind": "relation", "label": "ü", "joins": ["a", "b"], "new": 1.5}, 7, {"kind": "odd"}, {"id": "r", "kind": "relation", "label": "twice", "joins": ["a", "c"]}],
        "things": [{"id": "a", "kind": "", "name": "A", "more": True}, "strange"],
        "kinds": [{"word": "ü", "color": "red"}, {"no": "word"}],
    }
    library.path.write_text(json.dumps(document))
    kept = library.keep_in("database")
    assert library.path.name == "hypergraph.db" and json.loads(kept.read_text()) == document
    assert library.read() == document and [edge.label for edge in library.edges()] == ["ü"]
    assert library.keep_in("database") is None
    kept = library.keep_in("text")
    assert library.path.name == "hypergraph.json" and json.loads(library.path.read_text()) == document and kept.suffix == ".db"


# A damaged database is said to be damaged, and can be moved out of the way.
@pytest.mark.parametrize("content", [b"", b"no database at all" * 100])
def test_damaged(tmp_path, content):
    library = Library(tmp_path)
    library.keep_in("database")
    library.path.write_bytes(content)
    for action in (library.read, library.edges, lambda: library.find("a"), lambda: library.change(put=[Edge("r", "relation", "x", ("a", "b"))])):
        with pytest.raises(Damaged):
            action()
    kept = library.keep_aside()
    assert kept.read_bytes() == content and library.edges() == []


# A database of somebody else, or of a later version, is not touched.
def test_foreign(tmp_path):
    (tmp_path / ".canvas").mkdir()
    base = sqlite3.connect(tmp_path / ".canvas" / "hypergraph.db")
    base.execute("CREATE TABLE edges (x)")
    base.commit()
    base.close()
    with pytest.raises(Damaged):
        Library(tmp_path).change(put=[Edge("r", "relation", "x", ("a", "b"))])


# Watching sees each change, also the change from one kind of file to the other, and nothing when nothing changed.
def test_watch(tmp_path):
    library = Library(tmp_path)
    edge = Edge("r", "relation", "x", ("a", "b"))
    library.change(put=[edge])
    watch = library.watch()
    library.keep_in("database")
    assert watch.changed() and not watch.changed()
    library.change(put=[edge])
    assert not watch.changed()
    library.change(put=[Edge("r2", "relation", "x", ("a", "b"))])
    assert watch.changed()


# Many programs can write at the same time, and nothing gets lost.
def test_many_writers(both):
    base = both[1]
    code = "import sys; from hypergraph_library import *; [Library(sys.argv[1]).change(put=[Edge(f'{sys.argv[2]}-{n}', 'relation', 'x', ('a', 'b'))]) for n in range(25)]"
    source = sys.modules["hypergraph_library"].__path__[0] + "/.."
    writers = [subprocess.Popen([sys.executable, "-c", code, str(base.folder), str(number)], env={"PYTHONPATH": source}) for number in range(4)]
    while any(writer.poll() is None for writer in writers):
        base.edges()
    assert [writer.returncode for writer in writers] == [0] * 4 and len(base.edges()) == 100


# Reading goes on while the library moves from one kind of file to the other.
def test_reading_while_moving(tmp_path):
    library, problems, done = Library(tmp_path), [], threading.Event()
    library.change(put=[Edge("r", "relation", "x", ("a", "b"))])

    # Read again and again.
    def read():
        while not done.is_set():
            try:
                if len(Library(tmp_path).edges()) != 1:
                    problems.append("empty")
            except Damaged as error:
                problems.append(str(error))

    reader = threading.Thread(target=read)
    reader.start()
    try:
        for _ in range(20):
            library.keep_in("database")
            library.keep_in("text")
    finally:
        done.set()
        reader.join()
    assert problems == []


# In a big library one question or change looks only at what is near.
def test_big(both):
    base = both[1]
    base.change(put=[Edge(f"e{number}", "relation", "uses", (f"n{number}", f"n{number + 1}")) for number in range(30000)])
    began = time.perf_counter()
    for number in range(20):
        base.change(put=[Edge(f"new{number}", "relation", "says", (f"n{number}", "n29999"))])
        assert len(base.find(f"n{number * 100 + 200}")) == 2
    assert time.perf_counter() - began < 1.5


# The command moves it, and a folder below with a database belongs to the whole.
def test_command(tmp_path):
    (tmp_path / "sub").mkdir()
    Library(tmp_path / "sub").change(put=[Edge("r", "relation", "x", ("a", "b"))])
    source = sys.modules["hypergraph_library"].__path__[0] + "/.."
    done = subprocess.run([sys.executable, "-m", "hypergraph_library", "store", "database", "sub"], cwd=tmp_path, env={"PYTHONPATH": source}, capture_output=True, text=True)
    assert done.returncode == 0 and "1 relation" in done.stdout and "database" in done.stdout, done.stderr
    assert (tmp_path / "sub/.canvas/hypergraph.db").exists() and list(whole_of(tmp_path).edges) == ["sub//r"]


# Should the library move at the very moment between looking for it and reading it, nobody sees an empty one.
@pytest.mark.parametrize("to", ["database", "text"])
def test_moving_at_the_worst_moment(tmp_path, monkeypatch, to):
    from hypergraph_library import store
    from workspace_shell_dpg import persistence

    library = Library(tmp_path)
    library.change(put=[Edge("r", "relation", "x", ("a", "b"))])
    if to == "text":
        library.keep_in("database")
    real, moved = store.library_path, []

    # Say where the library is, and move it right after that.
    def then_move(folder):
        found = real(folder)
        if not moved:
            moved.append(True)
            Library(tmp_path).keep_in(to)
        return found

    for read in (lambda: len(library.edges()), lambda: persistence.read_saved(tmp_path).library.count(b'"relation"')):
        moved.clear()
        monkeypatch.setattr("hypergraph_library.library.library_path", then_move)
        monkeypatch.setattr(persistence, "library_path", then_move)
        assert read() == 1 and moved
        monkeypatch.undo()
        library.keep_in("text" if to == "database" else "database")


# No change is skipped or lost while another program moves the library back and forth.
def test_changing_while_moving(tmp_path):
    library = Library(tmp_path)
    library.change(put=[Edge("stays", "relation", "x", ("a", "b"))])
    code = "import sys; from hypergraph_library import Library; l = Library(sys.argv[1])\nwhile True: l.keep_in('database'); l.keep_in('text')"
    mover = subprocess.Popen([sys.executable, "-c", code, str(tmp_path)], env={"PYTHONPATH": sys.modules["hypergraph_library"].__path__[0] + "/.."})
    try:
        for number in range(150):
            library.change(put=[Edge("r", "relation", "x", ("a", f"n{number}"))])
            assert {edge.id for edge in library.edges()} == {"stays", "r"}
            library.change(remove=["r"])
            assert {edge.id for edge in library.edges()} == {"stays"}
        assert mover.poll() is None
    finally:
        mover.kill()
        mover.wait()
