# The library in everyday words, for people who build their own applications. Things are called by their names.

from __future__ import annotations

import time
import uuid
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from hypergraph_library.library import Library, edges_in, sentence_name, things_in
from hypergraph_library.model import GROUP, RELATION, Edge, NotPossible, Thing, word_key
from hypergraph_library.store import SIDECAR_DIR, locked


@dataclass(frozen=True)
class Relation:
    # One sentence: what is joined, by which word. The first thing is the subject.
    id: str
    word: str
    names: tuple[str, ...]
    # The ids of the same things, for when names are not enough.
    ends: tuple[str, ...]

    # Say it as a sentence.
    def __str__(self) -> str:
        return f"{self.names[0]} — {self.word} → {', '.join(self.names[1:])}"


# What can be meant: the name of a thing, or a relation.
Meant = str | Relation


class Hypergraph:
    # What is joined with what in one folder. Everything is saved at once.
    def __init__(self, folder: Path | str = "."):
        self.library = Library(folder)
        self.folder = self.library.folder

    # ---- get and find ----

    # Give one relation by its id, or None.
    def get(self, relation: Meant) -> Relation | None:
        name = _text(relation)
        return next((one for one in _relations(self.library.near([name], up=0)) if one.id == name), None)

    # Find relations: all that speak of something, all with one word, or simply all.
    def find(self, about: Meant | None = None, word: str | None = None) -> list[Relation]:
        if about is None:
            found = _relations(self.library.read())
        else:
            document = self.library.near(self._names([about]), up=1)
            meant = _Names(self.folder, document).known(about)
            found = [one for one in _relations(document) if meant in one.ends]
        return [one for one in found if word is None or word_key(one.word) == word_key(word)]

    # List the names of everything that is joined.
    def things(self) -> list[str]:
        return sorted({one.name for one in things_in(self.library.read())})

    # List the groups by name, each with the names of what is in it.
    def groups(self) -> dict[str, list[str]]:
        document = self.library.read()
        edges, things = _parts(document)
        return {edge.label: sorted(sentence_name(one, edges, things) for one in edge.joins) for edge in edges.values() if edge.kind == GROUP}

    # ---- change ----

    # Join things with a word: join("Anna", "gives", "book", "Tom"). The same sentence twice is one relation.
    def join(self, first: Meant, word: str, *others: Meant) -> Relation:
        return self.change(join=[(first, word, *others)])[0]

    # Take a relation out, and whatever speaks about it.
    def take_out(self, relation: Meant) -> None:
        self.change(take_out=[relation])

    # Do several things in one step, or nothing and say why. Give the relations that were asked for.
    def change(self, join: Iterable[tuple[Any, ...]] = (), take_out: Iterable[Meant] = ()) -> list[Relation]:
        join, take_out = [tuple(one) for one in join], [_text(one) for one in take_out]
        for one in join:
            if len(one) < 3 or not isinstance(one[1], str) or not word_key(one[1]):
                raise NotPossible("A relation needs a thing, a word and at least one more thing")
        spoken = [name for one in join for name in (one[0], *one[2:])]
        with self._alone():
            document = self.library.near([*self._names(spoken), *take_out])
            edges, _things = _parts(document)
            missing = [name for name in take_out if name not in edges or edges[name].kind != RELATION]
            if missing:
                raise NotPossible(f"There is no relation “{missing[0]}”")
            left = dict(edges)
            for name in take_out:
                _drop(left, name)
            names, asked, put = _Names(self.folder, document), [], {}
            there = {(word_key(edge.label), edge.joins): edge for edge in left.values() if edge.kind == RELATION}
            for first, word, *others in join:
                ends = tuple(names.id_of(one) for one in (first, *others))
                if len(set(ends)) != len(ends):
                    raise NotPossible(f"“{' '.join(word.split())}” joins the same thing twice")
                key = (word_key(word), ends)
                if key not in there:
                    there[key] = put[key] = Edge(f"relation:{uuid.uuid4().hex}", RELATION, " ".join(word.split()), ends)
                asked.append(there[key].id)
            changed = [edge for name, edge in left.items() if edge != edges[name]]
            self.library.change([*changed, *put.values()], edges.keys() - left.keys(), names.new)
            by_id = {one.id: one for one in _relations(self.library.near(asked, up=0))}
        return [by_id[name] for name in asked]

    # Put things into a group with this name. One that is there already goes on growing.
    def group(self, name: str, things: Iterable[Meant]) -> list[str]:
        things = list(things)
        if not word_key(name) or not things:
            raise NotPossible("A group needs a name and something in it")
        with self._alone():
            # Groups are found by their names, so all have to be looked at.
            document = self.library.read()
            edges, _things = _parts(document)
            names = _Names(self.folder, document)
            old = next((edge for edge in edges.values() if edge.kind == GROUP and word_key(edge.label) == word_key(name)), None)
            old = old or Edge(f"group:{uuid.uuid4().hex}", GROUP, " ".join(name.split()), ())
            self.library.change([replace(old, joins=tuple(dict.fromkeys((*old.joins, *map(names.id_of, things)))))], things=names.new)
        return self.groups()[old.label]

    # Take a thing out of everything that joins it. A relation with only one end left goes too.
    def forget(self, thing: Meant) -> None:
        with self._alone():
            document = self.library.near(self._names([thing]))
            edges, _things = _parts(document)
            name = _Names(self.folder, document).known(thing)
            if name is None:
                raise NotPossible(f"There is no “{_text(thing)}” here")
            left = dict(edges)
            _drop(left, name)
            self.library.change([edge for id, edge in left.items() if edge != edges[id]], edges.keys() - left.keys())

    # ---- watch ----

    # Give what came and what went, whenever somebody changes something. The first answer is what is there.
    def watch(self, every: float = 0.5) -> Iterator[tuple[list[Relation], list[Relation]]]:
        look = self.look()
        while True:
            news = look()
            if news is not None:
                yield news
            else:
                time.sleep(every)

    # Give a function that says what came and went since it was asked last, or None. For programs with a loop of their own.
    def look(self):
        watch, known = self.library.watch(), None

        # Compare what is there now with the last time.
        def news() -> tuple[list[Relation], list[Relation]] | None:
            nonlocal known
            if not watch.changed() and known is not None:
                return None
            now = {one.id: one for one in self.find()}
            before, known = known, now
            if before is None:
                return list(now.values()), []
            came = [one for name, one in now.items() if before.get(name) != one]
            went = [one for name, one in before.items() if now.get(name) != one]
            return (came, went) if came or went else None

        return news

    # ---- inside ----

    # Let nobody else change anything between reading and writing.
    def _alone(self):
        sidecar = self.folder / SIDECAR_DIR
        sidecar.mkdir(parents=True, exist_ok=True)
        return locked(sidecar)

    # List what may be meant by some words: names, ids and files.
    def _names(self, meant: Iterable[Meant]) -> list[str]:
        return [name for one in meant for name in (_text(one), f"fs:{_text(one)}")]


class _Names:
    # Finds out which things are meant, and makes new ones.
    def __init__(self, folder: Path, document: dict[str, Any]):
        self._folder = folder
        self._edges, self._things = _parts(document)
        self.new: list[Thing] = []

    # Give the id of what is meant, or None when there is no such thing.
    def known(self, meant: Meant) -> str | None:
        name = _text(meant)
        if name in self._edges or name in self._things:
            return name
        if f"fs:{name}" in self._things:
            return f"fs:{name}"
        named = [one.id for one in self._things.values() if one.name == name]
        if len(named) > 1:
            raise NotPossible(f"Several things are called “{name}”. Say the id of the one you mean: {', '.join(named)}")
        return named[0] if named else None

    # Give the id of what is meant. What nobody knows is a file of the folder, or something new.
    def id_of(self, meant: Meant) -> str:
        name = " ".join(_text(meant).split())
        if isinstance(meant, Relation) and meant.id not in self._edges:
            raise NotPossible(f"“{meant}” is not there any more")
        if not name:
            raise NotPossible("A thing needs a name")
        known = self.known(meant if isinstance(meant, Relation) else name)
        if known is not None:
            return known
        path = Path(name)
        if "\0" not in name and not path.is_absolute() and ".." not in path.parts and path.parts and (self._folder / path).exists():
            thing = Thing(f"fs:{path.as_posix()}", "folder" if (self._folder / path).is_dir() else "file", path.as_posix())
        else:
            thing = Thing(f"thing:{uuid.uuid4().hex}", "", name)
        self._things[thing.id] = thing
        self.new.append(thing)
        return thing.id


# Give the words of what is meant: a name, or the id of a relation.
def _text(meant: Meant) -> str:
    if isinstance(meant, Relation):
        return meant.id
    if not isinstance(meant, str):
        raise NotPossible(f"“{meant}” is neither a name nor a relation")
    return meant


# Sort a document into what joins and what is joined, by id.
def _parts(document: dict[str, Any]) -> tuple[dict[str, Edge], dict[str, Thing]]:
    return {edge.id: edge for edge in edges_in(document)}, {thing.id: thing for thing in things_in(document)}


# Give the relations of a document as sentences.
def _relations(document: dict[str, Any]) -> list[Relation]:
    edges, things = _parts(document)
    return [
        Relation(edge.id, edge.label, tuple(sentence_name(one, edges, things) for one in edge.joins), edge.joins)
        for edge in edges.values()
        if edge.kind == RELATION and not edge.copy
    ]


# Take something out of everything that joins it. A relation needs two ends to stay.
def _drop(edges: dict[str, Edge], name: str) -> None:
    edges.pop(name, None)
    for edge in list(edges.values()):
        if name in edge.joins and edge.id in edges:
            edges[edge.id] = replace(edge, joins=tuple(one for one in edge.joins if one != name))
            if edge.kind == RELATION and len(edges[edge.id].joins) < 2:
                _drop(edges, edge.id)
