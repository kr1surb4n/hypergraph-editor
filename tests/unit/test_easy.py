"""The library in everyday words."""

import subprocess
import sys
import threading

import pytest
from hypergraph_library import Hypergraph, Library, NotPossible


# An empty folder with one file.
@pytest.fixture
def graph(tmp_path):
    (tmp_path / "plan.md").write_text("plan")
    return Hypergraph(tmp_path)


# Sentences go in and come out, with any number of ends.
def test_join_and_find(graph):
    first = graph.join("Paint", "waits for", "Buy paint")
    graph.join("Anna", "gives", "book", "Tom")
    assert str(first) == "Paint — waits for → Buy paint" and first.word == "waits for" and first.names == ("Paint", "Buy paint")
    assert [str(one) for one in graph.find(about="Tom")] == ["Anna — gives → book, Tom"]
    assert graph.find(about="Paint", word="Waits  FOR") == [first] and graph.find(word="gives", about="Paint") == [] and graph.find(about="Nobody") == []
    assert graph.things() == ["Anna", "Buy paint", "Paint", "Tom", "book"] and len(graph.find()) == 2
    assert graph.get(first.id) == first and graph.get("nothing") is None


# Saying the same twice changes nothing, but the order matters.
def test_twice(graph):
    first = graph.join("a", "likes", "b")
    before = graph.library.path.read_bytes()
    assert graph.join("a", "likes", "b") == first and graph.library.path.read_bytes() == before
    assert graph.join("b", "likes", "a") != first and len(graph.find()) == 2


# A name of a file means the file, and the editor's cards have the same id.
def test_files(graph):
    assert graph.join("Paint", "is in", "plan.md").ends[1] == "fs:plan.md"
    assert graph.find(about="plan.md")[0].names == ("Paint", "plan.md")


# A relation can be joined too, and goes when what it joins goes.
def test_relations_about_relations(graph):
    first = graph.join("Anna", "gives", "book")
    second = graph.join("Tom", "knows that", first)
    assert str(second) == "Tom — knows that → (Anna — gives → book)" and graph.find(about=first) == [second]
    graph.take_out(first)
    assert graph.find() == []


# A thing goes out of everything; relations that still have two ends stay.
def test_forget(graph):
    graph.join("a", "x", "b"), graph.join("a", "y", "b", "c"), graph.group("G", ["a", "b"])
    graph.forget("a")
    assert [str(one) for one in graph.find()] == ["b — y → c"] and graph.groups() == {"G": ["b"]}
    with pytest.raises(NotPossible):
        graph.forget("nobody")


# Several changes count together, or none of them.
def test_all_or_nothing(graph):
    first = graph.join("a", "x", "b")
    with pytest.raises(NotPossible):
        graph.change(join=[("c", "x", "d"), ("alone", "x")], take_out=[first])
    assert graph.find() == [first]
    came = graph.change(join=[("c", "x", "d"), ("d", "x", "e")], take_out=[first])
    assert [one.names for one in came] == [("c", "d"), ("d", "e")] and graph.find() == came


# Things with the same name cannot be told apart, and nothing is guessed.
def test_same_name(graph):
    from hypergraph_library import Edge, Thing

    graph.library.change(put=[Edge("r", "relation", "x", ("1", "2"))], things=[Thing("1", "", "Tom"), Thing("2", "", "Tom")])
    with pytest.raises(NotPossible, match="Tom"):
        graph.join("Tom", "likes", "Anna")
    assert graph.join("1", "likes", "Anna").names == ("Tom", "Anna")


# Groups by their names: adding goes on with the same one.
def test_groups(graph):
    graph.group("Kitchen", ["pot", "pan"]), graph.group("Kitchen", ["spoon"])
    assert graph.groups() == {"Kitchen": ["pan", "pot", "spoon"]}


# Watching gives first what is there, then what came and what went.
def test_watch(graph):
    first = graph.join("a", "x", "b")
    news = graph.watch(every=0.01)
    assert next(news) == ([first], [])
    other = Hypergraph(graph.folder)
    threading.Timer(0.1, lambda: other.change(join=[("b", "x", "c")], take_out=[first])).start()
    came, went = next(news)
    assert [one.names for one in came] == [("b", "c")] and went == [first]


# Two programs that speak of a new thing at the same time mean the same one.
def test_together(tmp_path):
    code = "import sys; from hypergraph_library import Hypergraph; g = Hypergraph(sys.argv[1]); [g.join('Same', sys.argv[2], f'n{n}') for n in range(20)]"
    source = sys.modules["hypergraph_library"].__path__[0] + "/.."
    running = [subprocess.Popen([sys.executable, "-c", code, str(tmp_path), word], env={"PYTHONPATH": source}) for word in ("one", "two", "three")]
    assert [one.wait(30) for one in running] == [0, 0, 0]
    assert len([one for one in Library(tmp_path).things() if one.name == "Same"]) == 1 and len(Hypergraph(tmp_path).find()) == 60


# It works the same with a database.
def test_database(graph):
    graph.join("a", "x", "b")
    graph.library.keep_in("database")
    graph.join("b", "x", "c")
    assert [one.names for one in graph.find(about="b")] == [("a", "b"), ("b", "c")]
