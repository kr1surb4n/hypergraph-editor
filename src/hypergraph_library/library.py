# The library of one folder, with its four doors: get, find, change and watch.

from __future__ import annotations

import time
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from hypergraph_library.database import Database
from hypergraph_library.model import GROUP, RELATION, Address, Damaged, Edge, Kind, NotPossible, Statement, Thing, word_key
from hypergraph_library.rules import in_circles, sound_groups
from hypergraph_library.store import DATABASE_NAME, LIBRARY_NAME, SIDECAR_DIR, VERSION, keep_copy, library_path, locked, read_library, stamp_of, text_of, write_text

# The fields of a saved relation or group that this version understands.
_EDGE_FIELDS = {"id", "kind", "label", "joins", "values", "copy"}

# The same for things.
_THING_FIELDS = {"id", "kind", "name", "canvas", "element"}

# Ids of files start with this, followed by the file's path in its folder.
_FILE_ID_PREFIX = "fs:"


# List the folders above a folder, nearest first, up to the home folder. That one is always the last.
def folders_above(folder: Path) -> list[Path]:
    home, found = Path.home().resolve(), []
    if folder == home:
        return found
    for parent in folder.parents:
        found.append(parent)
        if parent == home:
            return found
    # From another disk nothing leads to the home folder, but what has no other place is kept there.
    return [*found, home]


# Read one saved relation or group, or None when this version cannot use it.
def _edge_from(record: Any) -> Edge | None:
    if not isinstance(record, dict) or record.get("kind") not in (RELATION, GROUP):
        return None
    name, joins, values = record.get("id"), record.get("joins"), record.get("values")
    if not isinstance(name, str) or not name or not isinstance(joins, list) or not all(isinstance(one, str) for one in joins):
        return None
    joins = tuple(dict.fromkeys(joins))
    if record["kind"] == RELATION and len(joins) < 2:
        return None
    if isinstance(values, dict):
        values = {key: str(value) for key, value in values.items() if isinstance(value, (str, int, float))}
    else:
        values = None
    extra = {key: value for key, value in record.items() if key not in _EDGE_FIELDS}
    return Edge(name, record["kind"], str(record.get("label") or ""), joins, values or None, extra, record.get("copy") is True)


# Turn a relation or group into its saved form. What an older record says beyond our fields stays.
def _record_of(edge: Edge, old: dict[str, Any]) -> dict[str, Any]:
    unknown = {key: value for key, value in old.items() if key not in _EDGE_FIELDS}
    known = {"id": edge.id, "kind": edge.kind, "label": edge.label, "joins": list(edge.joins)}
    more = {**({"values": edge.values} if edge.values else {}), **({"copy": True} if edge.copy else {})}
    return {**known, **more, **unknown, **edge.extra}


# Read one saved thing, or None when this version cannot use it.
def _thing_from(record: Any) -> Thing | None:
    if not isinstance(record, dict) or not isinstance(record.get("id"), str):
        return None
    # Only both together say where a link leads.
    where = [record.get(key) for key in ("canvas", "element")]
    where = where if all(isinstance(one, str) for one in where) else [None, None]
    return Thing(record["id"], str(record.get("kind") or ""), str(record.get("name") or record["id"]), *where)


# Turn a thing into its saved form.
def _thing_record(thing: Thing) -> dict[str, Any]:
    where = {} if thing.canvas is None else {"canvas": thing.canvas, "element": thing.element}
    return {"id": thing.id, "kind": thing.kind, "name": thing.name, **where}


# The same, keeping what an older record says beyond our fields.
def _merged_thing(thing: Thing, old: dict[str, Any]) -> dict[str, Any]:
    return _thing_record(thing) | {key: value for key, value in old.items() if key not in _THING_FIELDS}


# Read one saved kind, or None when this version cannot use it. A part that makes no sense counts as not said.
def _kind_from(record: Any, folder: Path) -> Kind | None:
    if not isinstance(record, dict) or not isinstance(record.get("word"), str) or not word_key(record["word"]):
        return None
    said = {key: record[key] for key in ("line", "head", "color", "filter") if isinstance(record.get(key), str)}
    roles = record.get("roles")
    roles = tuple(roles) if isinstance(roles, list) and all(isinstance(one, str) for one in roles) else ()
    return Kind(record["word"], **said, roles=roles, folder=folder)


# Turn a kind into its saved form.
def _kind_record(kind: Kind) -> dict[str, Any]:
    return {"word": " ".join(kind.word.split()), "line": kind.line, "head": kind.head, "color": kind.color, "roles": list(kind.roles), "filter": kind.filter}


# List the usable relations and groups of a document. Relations in a circle cannot be used.
def edges_in(document: dict[str, Any]) -> list[Edge]:
    found: dict[str, Edge] = {}
    for record in document.get("edges", []):
        edge = _edge_from(record)
        if edge is not None:
            found.setdefault(edge.id, edge)
    circles = in_circles({edge.id: edge.joins for edge in found.values() if edge.kind == RELATION})
    return [edge for name, edge in found.items() if name not in circles]


# Say why these relations and groups cannot stand together, or nothing when they can.
def _check(edges: dict[str, Edge], new: Iterable[Edge]) -> None:
    for edge in new:
        if not edge.id or edge.kind not in (RELATION, GROUP):
            raise NotPossible(f"“{edge.kind}” is no kind of joining that is known here")
        if edge.kind == RELATION and len(set(edge.joins)) < 2:
            raise NotPossible(f"The relation “{edge.label}” needs at least two different things")
    circles = in_circles({edge.id: edge.joins for edge in edges.values() if edge.kind == RELATION})
    if circles:
        # Those that are only built on the circle are not to blame. What the new ones lead to is.
        reached, waiting = set(), [edge.id for edge in new]
        while waiting:
            name = waiting.pop()
            if name in circles and name not in reached:
                reached.add(name)
                waiting += edges[name].joins
        names = ", ".join(sorted(f"“{edges[name].label}”" for name in reached or circles))
        raise NotPossible(f"Relations would point at each other in a circle: {names}")
    groups = {edge.id: edge.joins for edge in edges.values() if edge.kind == GROUP}
    for name, members in sound_groups(groups, set(groups)).items():
        lost = [one for one in dict.fromkeys(groups[name]) if one not in members]
        if lost:
            raise NotPossible(f"“{lost[0]}” cannot be in the group “{edges[name].label}”: it is in another group, or the group would be inside itself")


class Library:
    # What is joined with what in one folder.
    def __init__(self, folder: Path | str):
        self.folder = Path(folder).resolve()

    # The file that is the library now. It can change its kind while a program runs.
    @property
    def path(self) -> Path:
        return library_path(self.folder)

    # Give the database, or None when a text file is the library.
    def _database(self) -> Database | None:
        path = self.path
        return Database(path) if path.name == DATABASE_NAME else None

    # Read the saved document. A folder without one has an empty library.
    def read(self) -> dict[str, Any]:
        return self._ask(lambda database: database.read())

    # Read only what has to do with some names, and what is needed to understand it. A text file is always read as a whole.
    def near(self, names: Iterable[str], up: int | None = None, label: str | None = None) -> dict[str, Any]:
        return self._ask(lambda database: database.near(names, up, label=label))

    # Ask the database when there is one, else read the text file.
    def _ask(self, question: Callable[[Database], dict[str, Any]]) -> dict[str, Any]:
        path = self.path
        if path.name == DATABASE_NAME:
            try:
                return question(Database(path))
            except Damaged:
                if path.exists():
                    raise
                # It went back to a text file at this very moment.
                return self._ask(question)
        try:
            content = path.read_bytes()
        except (FileNotFoundError, NotADirectoryError):
            # It may just have moved into a database. The new file is always there before the old one goes.
            if self.path != path:
                return self._ask(question)
            return {"version": VERSION, "edges": [], "things": []}
        except OSError as error:
            raise Damaged(f"{LIBRARY_NAME} cannot be opened: {error.strerror or error}") from error
        return read_library(content)

    # ---- the first door: get ----

    # Give one relation, group or thing by its id, or None.
    def get(self, name: str) -> Edge | Thing | None:
        document = self.near([name], up=0)
        return next((one for one in (*edges_in(document), *things_in(document)) if one.id == name), None)

    # List all relations and groups of this folder.
    def edges(self) -> list[Edge]:
        return edges_in(self.read())

    # List what the library knows of single things.
    def things(self) -> list[Thing]:
        return things_in(self.read())

    # List the kinds of relations, also those of the folders above. Of two with one word the nearest counts.
    def kinds(self, above: bool = False) -> list[Kind]:
        found: dict[str, Kind] = {}
        for library in (self, *map(Library, folders_above(self.folder) if above else ())):
            try:
                records = library.read().get("kinds", [])
            except Damaged:
                # Only the folder that was asked for has to be readable.
                if library is self:
                    raise
                continue
            for kind in (_kind_from(record, library.folder) for record in records):
                if kind is not None:
                    found.setdefault(kind.key, kind)
        return list(found.values())

    # ---- the second door: find ----

    # Find relations as sentences: about one thing, with one word, and also those written in the folders above.
    def find(self, thing: str | None = None, label: str | None = None, above: bool = False) -> list[Statement]:
        wanted: set[Address] = set()
        if thing is not None:
            # A link counts as what it leads to.
            wanted = {(self.folder, thing), self.address({one.id: one for one in things_in(self.near([thing], up=0))}, thing)}
        found = self._statements(self._about(wanted, label))
        for folder in folders_above(self.folder) if above else ():
            other = Library(folder)
            try:
                found += other._statements(other._about(wanted, label))
            except Damaged:
                # A library that cannot be read simply has nothing to say here.
                continue
        if thing is not None:
            found = [one for one in found if wanted & set(one.ends)]
        return [one for one in found if label is None or one.label == label]

    # Read what can have to do with some places or a word; without both, everything.
    def _about(self, wanted: set[Address], label: str | None) -> dict[str, Any]:
        if wanted:
            return self.near([element for _folder, element in wanted], up=1)
        return self.near([], up=0, label=label) if label is not None else self.read()

    # Read the relations of a document as sentences.
    def _statements(self, document: dict[str, Any]) -> list[Statement]:
        edges = {edge.id: edge for edge in edges_in(document)}
        things = {thing.id: thing for thing in things_in(document)}
        return [
            Statement(
                edge.id,
                edge.label,
                self.folder,
                tuple(self.address(things, end) for end in edge.joins),
                tuple(sentence_name(end, edges, things) for end in edge.joins),
            )
            for edge in edges.values()
            if edge.kind == RELATION
        ]

    # Say where a thing really lives. A link counts as its original.
    def address(self, things: dict[str, Thing], name: str) -> Address:
        thing = things.get(name)
        if thing is None or thing.canvas is None:
            return (self.folder, name)
        return ((self.folder / thing.canvas).resolve(), str(thing.element))

    # ---- the third door: change ----

    # Put in and take out relations, groups and kinds in one step, or do nothing and say why.
    def change(
        self, put: Iterable[Edge] = (), remove: Iterable[str] = (), things: Iterable[Thing] = (), kinds: Iterable[Kind] = (), drop_kinds: Iterable[str] = ()
    ) -> None:
        put, remove, things, kinds, dropped = list(put), set(remove), list(things), list(kinds), {word_key(word) for word in drop_kinds}
        if not all(kind.key for kind in kinds):
            raise NotPossible("A kind of relation needs its word")
        if not any((put, remove, things, kinds, dropped)):
            return
        sidecar = self.folder / SIDECAR_DIR
        # Nothing has to be made only to take something out of it.
        if not put and not kinds and not sidecar.is_dir():
            return
        sidecar.mkdir(parents=True, exist_ok=True)
        # Nobody else can write between reading and writing.
        with locked(sidecar):
            if not put and not kinds and not self.path.exists():
                return
            database = self._database()
            if database is not None:
                self._change_database(database, put, remove, things, kinds, dropped)
                return
            document = self.read()
            edges = {edge.id: edge for edge in edges_in(document) if edge.id not in remove} | {edge.id: edge for edge in put}
            _check(edges, put)
            changed = {**document, "edges": _put_edges(document.get("edges", []), put, remove)}
            changed["things"] = _put_things(document.get("things", []), things, changed["edges"])
            if kinds or dropped:
                changed["kinds"] = _put_kinds(document.get("kinds", []), kinds, dropped)
                if not changed["kinds"]:
                    del changed["kinds"]
            if changed != document:
                write_text(self.path, text_of(changed))

    # The same change in a database, where only what is near is looked at.
    def _change_database(self, database: Database, put: list[Edge], remove: set[str], things: list[Thing], kinds: list[Kind], dropped: set[str]) -> None:
        with database.change() as change:
            if put:
                near = change.near({name for edge in put for name in (edge.id, *edge.joins)})
                _check({edge.id: edge for edge in edges_in(near) if edge.id not in remove} | {edge.id: edge for edge in put}, put)
            change.edges({edge.id: lambda old, edge=edge: _record_of(edge, old) for edge in put}, remove)
            change.things({thing.id: lambda old, thing=thing: _merged_thing(thing, old) for thing in things})
            if kinds or dropped:
                change.kinds(lambda old: _put_kinds(old, kinds, dropped))

    # Keep the library in a “database” or as “text” from now on. Give back where the old file is kept, or None when nothing had to be done.
    def keep_in(self, kind: str) -> Path | None:
        sidecar = self.folder / SIDECAR_DIR
        sidecar.mkdir(parents=True, exist_ok=True)
        text, database, now = sidecar / LIBRARY_NAME, sidecar / DATABASE_NAME, time.strftime("%Y%m%d-%H%M%S")
        with locked(sidecar):
            if (kind == "database") == database.exists():
                return None
            document = self.read()
            if kind == "database":
                # From here on the database counts, and should the program end now, both say the same.
                Database(database).create(document)
                old = text
            else:
                # A text file beside a database did not count, but it may be somebody's.
                if text.exists():
                    keep_copy(text, f"{text.stem}.kept-{now}")
                write_text(text, text_of(document))
                old = database
            if not old.exists():
                return None
            kept = keep_copy(old, f"{old.stem}.before-{now}")
            old.unlink()
            return kept

    # Move a library that cannot be read out of the way under a new name.
    def keep_aside(self) -> Path:
        path = self.path
        kept = keep_copy(path, f"{path.stem}.kept-{time.strftime('%Y%m%d-%H%M%S')}")
        path.unlink()
        return kept

    # ---- the fourth door: watch ----

    # Begin to watch for changes that others make.
    def watch(self) -> Watch:
        return Watch(self.folder)


class Watch:
    # Remembers which version of a library was seen last.
    def __init__(self, folder: Path):
        self._paths = [folder / SIDECAR_DIR / name for name in (LIBRARY_NAME, DATABASE_NAME)]
        self._seen = self._stamps()

    # Describe both files that can be the library.
    def _stamps(self) -> list[Any]:
        return [stamp_of(path) for path in self._paths]

    # Say whether the library was written since the last question.
    def changed(self) -> bool:
        now = self._stamps()
        changed, self._seen = now != self._seen, now
        return changed


# List the usable things of a document.
def things_in(document: dict[str, Any]) -> list[Thing]:
    return [thing for thing in map(_thing_from, document.get("things", [])) if thing is not None]


# Name something that a relation joins. A relation is named by its whole sentence.
def sentence_name(name: str, edges: dict[str, Edge], things: dict[str, Thing]) -> str:
    edge = edges.get(name)
    if edge is None:
        return things[name].name if name in things else f"{name.removeprefix(_FILE_ID_PREFIX)} (not found)"
    if edge.kind == GROUP:
        return edge.label or name
    first, *others = [sentence_name(one, edges, things) for one in edge.joins]
    return f"({first} — {edge.label} → {', '.join(others)})"


# Say the id of a saved record, or None when it has none.
def _id_of(record: Any) -> str | None:
    name = record.get("id") if isinstance(record, dict) else None
    return name if isinstance(name, str) else None


# Put relations and groups into the saved list. Each keeps its place, and what is not understood stays.
def _put_edges(records: list[Any], put: list[Edge], remove: set[str]) -> list[Any]:
    new, found = {edge.id: edge for edge in put}, []
    for record in records:
        name = _id_of(record)
        if name in new:
            found.append(_record_of(new.pop(name), record))
        elif name not in remove:
            found.append(record)
    return found + [_record_of(edge, {}) for edge in new.values()]


# Put things into the saved list, and forget those that nothing joins any more.
def _put_things(records: list[Any], things: list[Thing], edges: list[Any]) -> list[Any]:
    joined = {one for edge in edges if isinstance(edge, dict) and isinstance(edge.get("joins"), list) for one in edge["joins"] if isinstance(one, str)}
    new, found = {thing.id: thing for thing in things if thing.id in joined}, []
    for record in records:
        name = _id_of(record)
        if name in new:
            found.append(_merged_thing(new.pop(name), record))
        elif name is None or name in joined:
            found.append(record)
    return found + [_thing_record(thing) for thing in new.values()]


# Put kinds into the saved list, each at its old place. What is not understood stays.
def _put_kinds(records: list[Any], kinds: list[Kind], dropped: set[str]) -> list[Any]:
    new, found = {kind.key: kind for kind in kinds}, []
    for record in records:
        word = record.get("word") if isinstance(record, dict) else None
        key = word_key(word) if isinstance(word, str) else None
        if key in new:
            found.append({**record, **_kind_record(new.pop(key))})
        elif key is None or key not in dropped:
            found.append(record)
    return found + [_kind_record(kind) for kind in new.values()]
