"""Places in space: what is joined is near, nothing lies on another, and it is the same every time."""

import json
import math
import random
import subprocess
import sys
import time

import pytest
from hypergraph_library import Edge, Library
from hypergraph_library.space import arrange, most_joined
from hypergraph_library.whole import Joined, Named, Whole


# Make a hypergraph from pairs, triples and so on.
def made(*ends):
    edges = {f"e{number}": Joined("w", "relation", tuple(one)) for number, one in enumerate(ends)}
    return Whole({name: Named(name, "note") for one in ends for name in one if name not in edges}, edges)


# Two rings of twelve things that nothing joins.
RINGS = made(*([f"{side}{number}", f"{side}{(number + 1) % 12}"] for side in "ab" for number in range(12)))


# Say how far two places are apart.
def apart(places, one, other):
    return math.dist(places[one], places[other])


# Everything gets a place, neighbours are nearer than others, and no two are at one point.
def test_near_and_far():
    places = arrange(RINGS)
    assert set(places) >= set(RINGS.things)
    beside = [apart(places, *edge.ends) for edge in RINGS.edges.values()]
    across = [apart(places, f"{side}{number}", f"{side}{number + 6}") for side in "ab" for number in range(6)]
    other = [apart(places, f"a{number}", f"b{number}") for number in range(12)]
    assert max(beside) < min(across) and sum(beside) / len(beside) < sum(other) / len(other) / 2
    names = list(RINGS.things)
    assert min(apart(places, one, two) for number, one in enumerate(names) for two in names[:number]) > 0.5


# The same question gets the same answer, and a small change moves little.
def test_steady():
    places = arrange(RINGS)
    assert arrange(RINGS) == places
    more = Whole({**RINGS.things, "new": Named("new", "note")}, {**RINGS.edges, "n": Joined("w", "relation", ("a0", "new"))})
    later = arrange(more, places)
    size = max(math.dist(one, (0, 0, 0)) for one in places.values())
    assert sum(math.dist(places[name], later[name]) for name in places) / len(places) < size * 0.35
    assert apart(later, "new", "a0") < apart(later, "new", "a6")


# Whatever is joined with whatever, all places are real numbers.
@pytest.mark.parametrize("seed", range(10))
def test_random(seed):
    chance = random.Random(seed)
    names = [f"n{number}" for number in range(chance.randint(1, 40))]
    ends = [chance.sample([*names, *(f"e{one}" for one in range(number))], chance.randint(1, min(5, len(names)))) for number in range(chance.randint(1, 40))]
    whole = made(*ends)
    places = arrange(whole)
    assert set(whole.things) <= set(places) and all(math.isfinite(one) for place in places.values() for one in place)
    # What joins more than two things, or is joined itself, has its own place.
    assert {name for name, edge in whole.edges.items() if len(edge.ends) != 2} <= set(places)


# Of too many only those that are joined most are kept, and relations between them.
def test_most_joined():
    whole = made(*(["hub", f"n{number}"] for number in range(50)), ["n1", "n2"], ["n1", "n2", "n3"])
    less = most_joined(whole, 10)
    assert "hub" in less.things and "n1" in less.things and len(less.things) + len(less.edges) <= 10
    assert all(set(edge.ends) <= {*less.things, *less.edges} for edge in less.edges.values()) and most_joined(whole, 1000) is whole


# Three thousand are arranged in reasonable time.
def test_many():
    chance = random.Random(1)
    whole = made(*([f"n{chance.randint(0, number)}", f"n{number + 1}"] for number in range(1500)), *(chance.sample([f"n{one}" for one in range(1500)], 3) for _ in range(500)))
    began = time.perf_counter()
    arrange(whole)
    assert time.perf_counter() - began < 12


# As a program it brings together what it is told and what the folders below have saved.
def test_program(tmp_path):
    (tmp_path / "sub").mkdir()
    Library(tmp_path / "sub").change(put=[Edge("r", "relation", "x", ("a", "b"))])
    source = sys.modules["hypergraph_library"].__path__[0] + "/.."
    question = {"whole": made(["one", "two"]).as_record(), "below": str(tmp_path), "before": {"one": [1, 2, 3]}}
    done = subprocess.run([sys.executable, "-m", "hypergraph_library.space"], input=json.dumps(question), env={"PYTHONPATH": source}, capture_output=True, text=True)
    answer = json.loads(done.stdout)
    assert set(answer["places"]) == {"one", "two", "sub//a", "sub//b"} and set(answer["whole"]["edges"]) == {"e0", "sub//r"}
    assert answer["left_out"] == 0
