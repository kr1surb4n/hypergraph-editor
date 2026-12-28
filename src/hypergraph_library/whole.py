# Brings the libraries of a folder and all folders below it together into one hypergraph.

from __future__ import annotations

import os
from collections.abc import Iterator
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from hypergraph_library.library import Library
from hypergraph_library.model import Address, Damaged
from hypergraph_library.store import library_path

# What stands between the folder and the id of something that lives in another folder.
BETWEEN = "//"
# These folders hold what others wrote or what programs made.
_SKIPPED = {"node_modules", "__pycache__", "site-packages", "venv"}


@dataclass(frozen=True)
class Named:
    # A thing: what it is called, and what it is.
    name: str
    kind: str


@dataclass(frozen=True)
class Joined:
    # Something that joins things: its word, whether it is a relation or a group, and its ends.
    label: str
    kind: str
    ends: tuple[str, ...]


@dataclass
class Whole:
    # Many things and what joins them. Ids of other folders have the way to the folder in front.
    things: dict[str, Named]
    edges: dict[str, Joined]
    # The folders whose library could not be read.
    damaged: list[str] = field(default_factory=list)

    # Give it as something that can be written as text.
    def as_record(self) -> dict[str, Any]:
        return asdict(self)

    # Read it back.
    @classmethod
    def from_record(cls, record: dict[str, Any]) -> Whole:
        things = {name: Named(**one) for name, one in record["things"].items()}
        edges = {name: Joined(one["label"], one["kind"], tuple(one["ends"])) for name, one in record["edges"].items()}
        return cls(things, edges, list(record.get("damaged", [])))

    # Add what the folders below a folder have saved. What this one says about the folder itself counts more than its file.
    def with_below(self, top: Path) -> Whole:
        below = whole_of(top)
        edges = {name: edge for name, edge in below.edges.items() if BETWEEN in name}
        things = {name: thing for name, thing in below.things.items() if BETWEEN in name}
        edges, things = edges | self.edges, things | self.things
        # Only what something joins is looked at.
        used = {end for edge in edges.values() for end in edge.ends}
        # An end that has no name yet is called by its id, unless it is a relation itself.
        things |= {end: Named(_name_from(end), "thing") for end in used if end not in things and end not in edges}
        return Whole({name: thing for name, thing in things.items() if name in used}, edges, self.damaged + below.damaged)

    # Say what something is called. A relation can be an end too, and is called by its word.
    def name_of(self, id: str) -> str:
        return self.things[id].name if id in self.things else self.edges[id].label if id in self.edges else _name_from(id)


# Give an id that says also in which folder something lives, seen from the folder on top.
def id_from(top: Path, address: Address) -> str:
    folder, element = address
    return element if folder == top else f"{Path(os.path.relpath(folder, top)).as_posix()}{BETWEEN}{element}"


# Take such an id apart into the way to the folder and the id there.
def folder_and_id(id: str) -> tuple[str, str]:
    way, between, element = id.partition(BETWEEN)
    return (way, element) if between else (".", id)


# Give a thing a name that nobody gave it: that of its file.
def _name_from(id: str) -> str:
    element = folder_and_id(id)[1]
    return element.removeprefix("fs:").rstrip("/").rpartition("/")[2] or element


# Find all folders that have a library.
def folders_with(top: Path) -> Iterator[Path]:
    for folder, inside, _names in os.walk(top):
        if library_path(Path(folder)).is_file():
            yield Path(folder)
        inside[:] = sorted(name for name in inside if not name.startswith(".") and name not in _SKIPPED)


# Bring everything together that a folder and those below it say.
def whole_of(top: Path | str, below: bool = True) -> Whole:
    top = Path(top).resolve()
    whole = Whole({}, {})
    for folder in folders_with(top) if below else [top]:
        library = Library(folder)
        try:
            things, edges = {one.id: one for one in library.things()}, library.edges()
        except Damaged:
            whole.damaged.append(Path(os.path.relpath(folder, top)).as_posix())
            continue
        for edge in edges:
            ends = tuple(dict.fromkeys(id_from(top, library.address(things, end)) for end in edge.joins))
            whole.edges[id_from(top, (folder, edge.id))] = Joined(edge.label, edge.kind, ends)
            for end, id in zip(edge.joins, (id_from(top, library.address(things, one)) for one in edge.joins)):
                thing = things.get(end)
                if thing is not None:
                    whole.things.setdefault(id, Named(thing.name, thing.kind))
    # What only is an end of something is a thing as well, unless it is a relation itself.
    for edge in whole.edges.values():
        for end in edge.ends:
            if end not in whole.edges:
                whole.things.setdefault(end, Named(_name_from(end), "file" if folder_and_id(end)[1].startswith("fs:") else "thing"))
    return whole
