"""What the analysis says, in plain words, checked against small hypergraphs and against counting by hand."""

import random
import subprocess
import sys

import pytest
from hypergraph_library import Edge, Library
from hypergraph_library.analysis import analyse
from hypergraph_library.whole import Joined as Tie
from hypergraph_library.whole import Named, Whole


# Make a hypergraph from short words: "name: a b c".
def made(*lines):
    edges = {}
    for line in lines:
        name, _sign, ends = line.partition(": ")
        edges[name] = Tie(name, "relation", tuple(ends.split()))
    return Whole({one: Named(one.upper(), "note") for edge in edges.values() for one in edge.ends}, edges)


# Two close groups, one bridge between them, and a pair that nothing joins to the rest.
SMALL = made("plan: a b c", "team: b c", "same: c b", "bridge: c d", "one: d e f", "two: e f", "far: x y")


# Give the finding of a kind, or None.
def found(whole, kind):
    return next((one for one in analyse(whole) if one.kind == kind), None)


# How much there is, and what nothing joins.
def test_parts():
    assert found(SMALL, "size").words == "8 things are joined by 7 relations. The biggest one, “plan”, joins 3 things."
    parts = found(SMALL, "parts")
    assert parts.words == "It falls into 2 parts that nothing joins. The biggest has 6 things; outside of it: X, Y."
    assert set(parts.things) == {"x", "y"}
    assert found(made("a: a b", "b: b c"), "parts").words == "Everything hangs together: from each thing a way leads to all others."


# What holds it together, and what would happen without it.
def test_between():
    first = found(SMALL, "between")
    assert first.things[0] in ("c", "d") and "would fall into 2 parts" in first.words
    # In a ring nothing is more important than the rest, and nothing falls apart.
    ring = made("1: a b", "2: b c", "3: c d", "4: d a")
    assert found(ring, "between") is None


# Which things belong closely together.
def test_close():
    groups = {frozenset(one.things) for one in analyse(SMALL) if one.kind == "close"}
    assert groups == {frozenset("abc"), frozenset("def")}


# Relations that say the same, and those inside others.
def test_repeated():
    same = found(SMALL, "same")
    assert set(same.relations) == {"team", "same"} and "exactly the same things" in same.words
    inside = [one for one in analyse(SMALL) if one.kind == "inside"]
    assert {one.relations for one in inside} == {("team", "plan"), ("two", "one")}


# The longest way.
def test_far():
    far = found(SMALL, "far")
    assert far.things[0] in "ab" and far.things[1] in "ef" and "3 steps" in far.words


# Nothing to say about nothing.
def test_empty():
    assert [one.words for one in analyse(Whole({}, {}))] == ["Nothing is joined here yet."]


# Whatever comes, the numbers are those that counting gives.
@pytest.mark.parametrize("seed", range(12))
def test_random(seed):
    chance = random.Random(seed)
    names = [f"n{number}" for number in range(chance.randint(2, 14))]
    whole = made(*(f"e{number}: {' '.join(chance.sample(names, chance.randint(1, min(4, len(names)))))}" for number in range(chance.randint(1, 14))))

    # Count the parts that are left without one thing.
    def parts(without=None):
        waiting = {one for one in whole.things if one != without}
        count = 0
        while waiting:
            near = [waiting.pop()]
            count += 1
            while near:
                one = near.pop()
                more = {end for edge in whole.edges.values() if one in edge.ends for end in edge.ends} & waiting
                waiting -= more
                near += more
        return count

    said = {one.kind: one for one in analyse(whole)}
    assert said["parts"].number == parts()
    if "between" in said:
        first = said["between"]
        assert first.number == parts(first.things[0]) - parts() + 1
    edges = {name: set(edge.ends) for name, edge in whole.edges.items()}
    for one in analyse(whole):
        if one.kind == "inside":
            assert edges[one.relations[0]] < edges[one.relations[1]]
        if one.kind == "same":
            assert len({frozenset(edges[name]) for name in one.relations}) == 1


# The command says the same sentences, and says plainly when the libraries are missing.
def test_command(tmp_path):
    Library(tmp_path).change(put=[Edge("r1", "relation", "uses", ("fs:a.txt", "fs:b.txt"))])
    run = lambda *more: subprocess.run([sys.executable, *more], capture_output=True, text=True, cwd=tmp_path, env={"PYTHONPATH": str(sys.modules["hypergraph_library"].__path__[0] + "/..")})
    done = run("-m", "hypergraph_library", "analyse")
    assert done.returncode == 0 and "2 things are joined by 1 relation." in done.stdout and not done.stderr
    without = "import sys; sys.modules['xgi'] = None; sys.argv = ['hypergraph', 'analyse']; from hypergraph_library.__main__ import run; sys.exit(run())"
    done = run("-c", without)
    assert done.returncode == 1 and "pip install hypernetx xgi" in done.stderr


# The library itself needs none of it.
def test_nothing_loaded():
    code = "import sys, hypergraph_library.whole, hypergraph_library; sys.exit(any(name in sys.modules for name in ('xgi', 'hypernetx', 'numpy')))"
    assert subprocess.run([sys.executable, "-c", code], env={"PYTHONPATH": str(sys.modules["hypergraph_library"].__path__[0] + "/..")}).returncode == 0


# What joins everything says nothing about anything, so it is named once and then left out.
def test_a_frame():
    whole = Whole(SMALL.things, {**SMALL.edges, "frame": Tie("Frame", "group", tuple(SMALL.things))})
    said = {one.kind: one for one in analyse(whole)}
    assert "“Frame” joins all of them" in said["all"].words and said["parts"].number == 2
    assert not any("frame" in one.relations for one in analyse(whole) if one.kind in ("inside", "same"))
