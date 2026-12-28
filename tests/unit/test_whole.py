"""The whole hypergraph of a folder and those below it."""

from hypergraph_library import Edge, Library, Thing
from hypergraph_library.whole import Whole, whole_of


# Relations of all folders come together, and a thing is the same one wherever it is spoken of.
def test_whole(tmp_path):
    (tmp_path / "sub" / "deep").mkdir(parents=True)
    (tmp_path / ".hidden").mkdir()
    link = Thing("link:1", "file", "b.txt", "sub", "fs:b.txt")
    Library(tmp_path).change(put=[Edge("r1", "relation", "uses", ("fs:a.txt", "link:1"))], things=[Thing("fs:a.txt", "file", "a.txt"), link])
    Library(tmp_path / "sub").change(put=[Edge("r1", "group", "Pair", ("fs:b.txt", "n1"))], things=[Thing("fs:b.txt", "file", "b.txt"), Thing("n1", "note", "A note")])
    Library(tmp_path / "sub" / "deep").change(put=[Edge("r2", "relation", "says", ("r3", "fs:c")), Edge("r3", "relation", "x", ("fs:c", "fs:d"))])
    Library(tmp_path / ".hidden").change(put=[Edge("r9", "relation", "no", ("a", "b"))])
    whole = whole_of(tmp_path)
    assert whole.edges["r1"].ends == ("fs:a.txt", "sub//fs:b.txt")
    assert whole.edges["sub//r1"].ends == ("sub//fs:b.txt", "sub//n1") and whole.edges["sub//r1"].kind == "group"
    assert whole.edges["sub/deep//r2"].ends[0] == "sub/deep//r3"
    assert whole.things["sub//n1"].name == "A note" and whole.things["sub/deep//fs:c"].name == "c"
    assert set(whole.edges) == {"r1", "sub//r1", "sub/deep//r2", "sub/deep//r3"}
    assert set(whole_of(tmp_path, below=False).edges) == {"r1"}


# It can be handed to another program and read back.
def test_as_text(tmp_path):
    Library(tmp_path).change(put=[Edge("r1", "relation", "uses", ("a", "b"))])
    whole = whole_of(tmp_path)
    assert Whole.from_record(whole.as_record()) == whole


# A damaged library says nothing here and stops nobody.
def test_damaged(tmp_path):
    (tmp_path / "sub").mkdir()
    Library(tmp_path / "sub").change(put=[Edge("r1", "relation", "uses", ("a", "b"))])
    (tmp_path / ".canvas").mkdir()
    (tmp_path / ".canvas" / "hypergraph.json").write_text("{")
    whole = whole_of(tmp_path)
    assert list(whole.edges) == ["sub//r1"] and whole.damaged == ["."]
