"""The four doors of the library as commands that speak in lines."""

import json
import os
import subprocess
from pathlib import Path

import pytest

import hypergraph_library
from hypergraph_library import Edge, Library, Thing

COMMAND = Path(hypergraph_library.__file__).parent / "bin" / "hypergraph"


# A folder with two files, a note and two relations; one is about the other.
@pytest.fixture
def folder(tmp_path):
    folder = tmp_path / "home" / "project"
    folder.mkdir(parents=True)
    for name in ("app.py", "plan.md", "new.txt"):
        (folder / name).write_text("x")
    Library(folder).change(
        [Edge("r1", "relation", "implements", ("fs:app.py", "fs:plan.md")), Edge("r2", "relation", "decided by", ("r1", "note:1"))],
        things=[Thing("fs:app.py", "file", "app.py"), Thing("fs:plan.md", "file", "plan.md"), Thing("note:1", "note", "Ann")],
    )
    return folder


# Run the command as a card would and give what it said, its errors and its code.
def run(*words, lines="", cwd=None):
    said = "".join((one if isinstance(one, str) else json.dumps(one)) + "\n" for one in lines)
    done = subprocess.run([COMMAND, *map(str, words)], input=said, capture_output=True, text=True, timeout=20, cwd=cwd)
    return done.stdout, done.stderr, done.returncode


# Read lines as records.
def records(text):
    return [json.loads(line) for line in text.splitlines()]


# Give the joins of each relation.
def joins(folder):
    return {one.id: (one.label, one.joins) for one in Library(folder).edges()}


# Find says relations as lines; what a found relation is about comes along.
def test_find(folder):
    said, errors, code = run("find", folder, "--about", "app.py")
    assert (errors, code) == ("", 0)
    assert [one["node"] for one in records(said) if "edge" not in one] == ["fs:app.py", "fs:plan.md"]
    assert {"edge": "r1", "attrs": {"name": "implements"}} in records(said)
    assert {"edge": "r1", "node": "fs:app.py", "direction": "tail"} in records(said)
    both = records(run("find", folder, "--word", "Decided  by")[0])
    assert {one["edge"] for one in both if "edge" in one} == {"r1", "r2"}
    assert next(one for one in both if one.get("node") == "r1" and "edge" not in one)["attrs"]["kind"] == "relation"
    assert run("find", folder, "--words", "--about", "app.py")[0] == "app.py — implements → plan.md\n"
    assert run("find", cwd=folder)[0] == run("find", folder)[0]
    # A pipe says how something runs and nothing about things.
    Library(folder).change([Edge("p", "relation", "| sort", ("fs:app.py", "note:1"))])
    assert "sort" not in run("find", folder)[0] and "sort" in run("find", folder, "--word", "| sort")[0] and "sort" in run("get", folder)[0]


# Relations from the folders above come along when asked for. What they join here has the name it has here.
def test_find_above(folder):
    Library(folder.parent).change(
        [Edge("r1", "relation", "part of", ("far:1", "fs:house.txt"))],
        things=[Thing("far:1", "file", "app.py", "project", "fs:app.py"), Thing("fs:house.txt", "file", "house.txt")],
    )
    assert "part of" not in run("find", folder)[0]
    above = [one for one in records(run("find", folder, "--above", "--word", "part of")[0]) if "edge" in one and "node" in one]
    assert [(one["edge"], one["node"]) for one in above] == [("..//r1", "fs:app.py"), ("..//r1", "..//fs:house.txt")]
    _said, errors, code = run("change", folder, lines=[{"edge": "..//r1", "gone": True}])
    assert "another folder" in errors and code == 1


# Get says groups too, and never what only came through a plug.
def test_get_and_copies(folder):
    Library(folder).change([Edge("g", "group", "Garden", ("note:1",), {"a": "b"}), Edge("c", "relation", "copied", ("r1", "note:1"), copy=True)])
    found = {one["edge"]: one.get("attrs") for one in records(run("get", folder)[0]) if "edge" in one and "node" not in one}
    assert found == {"r1": {"name": "implements"}, "r2": {"name": "decided by"}, "g": {"name": "Garden", "kind": "group", "values": {"a": "b"}}}
    assert "Garden" not in run("find", folder)[0]
    # Taking it over takes the mark away.
    Library(folder).change([Edge("c", "relation", "copied", ("r1", "note:1"))])
    assert "copied" in run("find", folder)[0] and "copy" not in Library(folder).path.read_text()


# What get says can be put into another folder.
def test_round_trip(folder, tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    Library(folder).change([Edge("g", "group", "Garden", ("note:1",), {"a": "b"})])
    _said, errors, code = run("change", other, lines=run("get", folder)[0].splitlines())
    assert (errors, code) == ("", 0)
    assert joins(other) == joins(folder) and Library(other).get("g").values == {"a": "b"}


# Change words, direction, ends; add and remove.
def test_change(folder):
    said, errors, code = run("change", folder, lines=[{"edge": "r1", "attrs": {"name": "tests"}}])
    assert (errors, code) == ("", 0) and "app.py — tests → plan.md" in said
    assert joins(folder)["r1"] == ("tests", ("fs:app.py", "fs:plan.md"))
    turned = [{"edge": "r1", "node": "fs:plan.md", "direction": "tail"}, {"edge": "r1", "node": "fs:app.py", "direction": "head"}]
    run("change", folder, lines=turned)
    assert joins(folder)["r1"] == ("tests", ("fs:plan.md", "fs:app.py"))
    run("change", folder, lines=[{"edge": "r1", "node": "new.txt", "direction": "head"}])
    assert joins(folder)["r1"][1] == ("fs:plan.md", "fs:app.py", "fs:new.txt")
    run("change", folder, lines=[{"edge": "r1", "node": "fs:app.py", "gone": True}])
    assert joins(folder)["r1"][1] == ("fs:plan.md", "fs:new.txt")
    # With a relation goes what was said about it.
    run("change", folder, lines=[{"edge": "r1", "gone": True}])
    assert joins(folder) == {}


# A plain line makes a relation. Saying it twice makes one.
def test_change_plain(folder):
    for _twice in range(2):
        assert run("change", folder, lines=["new.txt\tcalls\tAnn"])[2] == 0
    assert [one for one in joins(folder).values() if one[0] == "calls"] == [("calls", ("fs:new.txt", "note:1"))]


# Something wrong changes nothing and is explained; names of things are not changed here.
def test_change_refuses(folder):
    before = Library(folder).path.read_bytes()
    for lines, reason in (
        (["app.py\tcalls\tNobody", "app.py\tcalls\tnew.txt"], "Nobody"),
        ([{"edge": "r1", "node": "r2"}], "circle"),
        ([{"edge": "x", "attrs": {"name": "alone"}}], "two"),
        (["{broken"], "not understood"),
        ([{"node": "fs:app.py", "attrs": {"name": "b.py"}}], "app.py"),
    ):
        _said, errors, code = run("change", folder, lines=lines)
        assert reason in errors and code == 1, (lines, errors)
        assert Library(folder).path.read_bytes() == before
    assert "Traceback" not in run("find", folder / "nowhere")[1] and run("find", folder / "nowhere")[2] == 1


# Watch says everything first and then only what changes. It ends when nobody listens.
def test_watch(folder):
    process = subprocess.Popen([COMMAND, "watch", folder], stdout=subprocess.PIPE, text=True)
    # Read up to the line that says that this was all.
    def batch():
        found = []
        while (one := json.loads(process.stdout.readline())) != {"all": True}:
            found.append(one)
        return found

    try:
        assert batch() == records(run("find", folder)[0])
        Library(folder).change([Edge("r1", "relation", "tests", ("fs:app.py", "fs:plan.md"))])
        changed = batch()
        assert {"edge": "r1", "attrs": {"name": "tests"}} in changed and not any(one.get("node") == "note:1" for one in changed)
        Library(folder).change(remove=["r2"])
        assert {"edge": "r2", "gone": True} in batch()
        process.stdout.close()
        assert process.wait(10) is not None
    finally:
        process.kill()
        process.wait()


# A program that keeps sending is answered at once, not only at the end.
def test_change_while_lines_come(folder):
    process = subprocess.Popen([COMMAND, "change", folder], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        process.stdin.write('{"edge": "r1", "attrs": {"name": "now"}}\n')
        process.stdin.flush()
        assert "now" in process.stdout.readline()
        assert joins(folder)["r1"][0] == "now"
    finally:
        process.stdin.close()
        assert process.wait(10) == 0
        process.stdout.close()


# A file with the name of a module in the folder is never run.
def test_nothing_in_the_folder_is_run(folder):
    (folder / "json.py").write_text("print('hacked')")
    assert "hacked" not in run("find", cwd=folder)[0] and os.access(COMMAND, os.X_OK)
