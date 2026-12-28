# Relations between things on two canvases: where they are kept, how they are changed, and what waits for its other end.
# No window code here.

from __future__ import annotations

import errno
import json
import os
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path

from hypergraph_library import Address, Edge, Library, Thing
from hypergraph_library.library import folders_above
from hypergraph_library.model import RELATION
from hypergraph_library.store import SIDECAR_DIR, locked, write_text

# The ids of things that a relation joins but that lie on another canvas start with this.
FAR = "far:"

# How long the first end of a relation waits for the other one, in seconds.
WAIT = 1800.0


@dataclass(frozen=True)
class End:
    # A thing that a relation is going to join, wherever it is.
    folder: Path
    element: str
    kind: str
    name: str

    # Say where it lives.
    @property
    def address(self) -> Address:
        return (self.folder, self.element)


# ---- where a relation is kept ----


# Say whether the library of a folder could be written.
def _can_be_written(folder: Path) -> bool:
    sidecar = folder / SIDECAR_DIR
    return os.access(sidecar if sidecar.exists() else folder, os.W_OK | os.X_OK)


# Find the nearest folder that all these folders are or lie in. Without a usable one it is the home folder.
def home_for(folders: list[Path]) -> Path:
    first = folders[0]
    for place in (first, *folders_above(first)):
        # Every canvas reads only its own folder and those above it, so the place must be among them for each.
        if all(place in (folder, *folders_above(folder)) for folder in folders) and _can_be_written(place):
            return place
    return Path.home().resolve()


# ---- changing one ----


# Keep the library of a folder to ourselves while it is changed. Whatever is wrong with it comes as one sort of error.
@contextmanager
def changing(home: Path) -> Iterator[Library]:
    library = Library(home)
    try:
        library.path.parent.mkdir(exist_ok=True)
        with locked(library.path.parent):
            yield library
    except ValueError as error:
        # A damaged library, or something that the library refuses.
        raise OSError(errno.EINVAL, str(error)) from error


@dataclass
class EdgeStep:
    # One change of a relation in the library of some folder, which can be taken back.
    home: Path
    before: Edge | None
    after: Edge | None
    # What the joined things are called, so that nothing is nameless when the relation comes back.
    things: tuple[Thing, ...] = ()
    # The folder whose canvas made the change.
    made_in: Path | None = None

    # Follow files of this canvas that were renamed, when the relation is kept here too.
    def renamed(self, names: dict[str, str]) -> EdgeStep:
        if self.home != self.made_in:
            return self
        # Give a relation the new names.
        follow = lambda edge: edge and replace(edge, joins=tuple(names.get(one, one) for one in edge.joins))
        things = tuple(replace(one, id=names.get(one.id, one.id)) for one in self.things)
        return replace(self, before=follow(self.before), after=follow(self.after), things=things)

    # Put one side in place of the other, but only when nobody changed the relation since.
    def _swap(self, expected: Edge | None, wanted: Edge | None) -> None:
        with changing(self.home) as library:
            now = library.get((expected or wanted).id)
            if (now and (now.label, now.joins)) != (expected and (expected.label, expected.joins)):
                raise OSError(errno.ESTALE, "this relation was changed somewhere else in the meantime")
            if wanted is None:
                library.change(remove=[expected.id])
            else:
                library.change(put=[wanted], things=self.things)

    # Make the change.
    def do(self) -> None:
        self._swap(self.before, self.after)

    # Take it back.
    def undo(self) -> None:
        self._swap(self.after, self.before)


# Prepare a new relation between things on any canvases, its subject first.
def new_relation(ends: list[End], label: str, made_in: Path) -> EdgeStep:
    home = home_for([end.folder for end in ends])
    known = {((home / one.canvas).resolve(), one.element): one.id for one in Library(home).things() if one.id.startswith(FAR)}
    joins, things = [], []
    for end in ends:
        if end.folder == home:
            joins.append(end.element)
            things.append(Thing(end.element, end.kind, end.name))
            continue
        # One thing has one entry, however many relations join it.
        name = known.get(end.address) or f"{FAR}{uuid.uuid4().hex}"
        joins.append(name)
        things.append(Thing(name, end.kind, end.name, os.path.relpath(end.folder, home), end.element))
    return EdgeStep(home, None, Edge(f"relation:{uuid.uuid4().hex}", RELATION, label, tuple(joins)), tuple(things), made_in)


# Prepare a change of a relation that is there: other words, another subject, or none of it at all.
def changed_relation(home: Path, name: str, made_in: Path, label: str | None = None, turn: bool = False, remove: bool = False) -> EdgeStep | None:
    library = Library(home)
    edge = library.get(name)
    if not isinstance(edge, Edge):
        return None
    joins = (*edge.joins[1:], edge.joins[0]) if turn else edge.joins
    after = None if remove else replace(edge, label=edge.label if label is None else label, joins=joins)
    return EdgeStep(home, edge, after, tuple(one for one in library.things() if one.id in edge.joins), made_in)


# Tell the library of a folder what the things of one canvas are called now. Files may have other ids by now too.
# Say whether anything was news there.
def tell(home: Path, folder: Path, renames: dict[str, str], names: dict[str, str]) -> bool:
    library, news = Library(home), []
    try:
        for thing in library.things():
            if not thing.id.startswith(FAR) or (home / thing.canvas).resolve() != folder:
                continue
            element = renames.get(thing.element, thing.element)
            fresh = replace(thing, element=element, name=names.get(element, thing.name))
            if fresh != thing:
                news.append(fresh)
        library.change(things=news)
    except (OSError, ValueError):
        # The relation is as it was; only its name is old.
        return False
    return bool(news)


# ---- waiting for the other end ----


# Say where the ends that wait are written, so that all windows of this person know them.
def waiting_file() -> Path:
    place = os.environ.get("XDG_RUNTIME_DIR") or Path.home() / ".cache"
    return Path(place) / "hypergraph-workspace" / "relating.json"


# Let these ends wait for the other one.
def begin_waiting(ends: list[End]) -> None:
    path = waiting_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    write_text(path, json.dumps([{"folder": str(one.folder), "element": one.element, "kind": one.kind, "name": one.name} for one in ends]))


# Stop waiting, in every window.
def end_waiting() -> None:
    waiting_file().unlink(missing_ok=True)


# Read which ends wait. After a while nobody remembers them, so they do not count any more.
def read_waiting() -> list[End]:
    path = waiting_file()
    try:
        if time.time() - path.stat().st_mtime > WAIT:
            return []
        found = [End(Path(one["folder"]), str(one["element"]), str(one["kind"]), str(one["name"])) for one in json.loads(path.read_text(encoding="utf-8"))]
    except (OSError, ValueError, TypeError, KeyError):
        return []
    return [one for one in found if one.folder.is_absolute()]
