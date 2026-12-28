"""Talking with the library from any language: one line of JSON for a question, one for the answer."""

import json
import subprocess
import sys

import pytest
from hypergraph_library import Hypergraph

SOURCE = sys.modules["hypergraph_library"].__path__[0] + "/.."


# A program that talks with the library of a folder.
@pytest.fixture
def talk(tmp_path):
    running = subprocess.Popen([sys.executable, "-m", "hypergraph_library", "talk", str(tmp_path)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env={"PYTHONPATH": SOURCE})

    # Say something, and give the next line that comes.
    def ask(question=None):
        if question is not None:
            running.stdin.write((question if isinstance(question, str) else json.dumps(question)) + "\n")
            running.stdin.flush()
        return json.loads(running.stdout.readline())

    yield ask
    running.stdin.close()
    assert running.wait(10) == 0


# All doors, with the same words as in Python.
def test_doors(talk, tmp_path):
    first = talk({"id": 1, "do": "join", "things": ["Paint", "Buy paint"], "word": "waits for"})
    assert first["id"] == 1 and first["answer"]["sentence"] == "Paint — waits for → Buy paint"
    assert talk({"id": "x", "do": "find", "about": "Paint"}) == {"id": "x", "answer": [first["answer"]]}
    assert talk({"do": "get", "relation": first["answer"]["id"]})["answer"] == first["answer"]
    assert talk({"do": "things"})["answer"] == ["Buy paint", "Paint"]
    assert talk({"do": "group", "name": "G", "things": ["Paint"]})["answer"] == ["Paint"] and talk({"do": "groups"})["answer"] == {"G": ["Paint"]}
    came = talk({"do": "change", "join": [["a", "x", "b"]], "take_out": [first["answer"]["id"]]})["answer"]
    assert [one["names"] for one in came] == [["a", "b"]] and [str(one) for one in Hypergraph(tmp_path).find()] == ["a — x → b"]
    assert talk({"do": "take_out", "relation": came[0]["id"]}) == {"id": None, "answer": None} and Hypergraph(tmp_path).find() == []


# What cannot be done gets its reason, and the talk goes on.
@pytest.mark.parametrize("wrong", ["not json", "[]", "7", {"do": "dance"}, {}, {"do": "join", "things": ["one"], "word": "x"}, {"do": "join", "things": "ab", "word": "x"}, {"do": "join", "word": "x"}, {"do": "find", "about": 5}, {"do": "join", "things": ["a", "b"], "word": "x", "more": 1}, {"do": "__init__"}, {"do": "change", "join": [[]]}])
def test_wrong(talk, wrong):
    assert talk(wrong)["problem"]
    assert talk({"do": "find"})["answer"] == []


# Whoever watches hears what is there, and every change that somebody makes.
def test_watch(talk, tmp_path):
    first = Hypergraph(tmp_path).join("a", "x", "b")
    assert talk({"id": 5, "do": "watch"}) == {"id": 5, "answer": None}
    assert [one["id"] for one in talk()["came"]] == [first.id]
    Hypergraph(tmp_path).take_out(first)
    news = talk()
    assert news["came"] == [] and [one["id"] for one in news["went"]] == [first.id]
