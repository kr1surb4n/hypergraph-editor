# Takes in lines of other programs and writes what they say into a library: all that came together in one step, or nothing.

from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from hypergraph_library.library import Library, edges_in, sentence_name, things_in
from hypergraph_library.lines import is_outside, records_of
from hypergraph_library.model import GROUP, RELATION, Edge, NotPossible, Thing

_FILE = "fs:"


@dataclass
class Changes:
    # What lines said since the last step.
    folder: Path
    said: list[tuple[str, dict[str, Any]]] = field(default_factory=list)

    # Take in one line. Give back the reason when it cannot be understood.
    def read(self, line: str) -> str | None:
        try:
            self.said += records_of(line)
        except (ValueError, RecursionError):
            return f"not understood: {line[:80]}"
        return None

    # Write what was said. Give sentences about what was done, and reasons for what was left as it is.
    def write(self) -> tuple[list[str], list[str]]:
        said, self.said = self.said, []
        library = Library(self.folder)
        document = library.near(_names_in(said))
        step = _Step(library.folder, {edge.id: edge for edge in edges_in(document)}, {thing.id: thing for thing in things_in(document)})
        step.take(said)
        put = [edge for name, edge in step.edges.items() if step.before.get(name) != edge]
        removed = step.before.keys() - step.edges.keys()
        library.change(put, removed, step.things.values())
        done = [sentence_name(edge.id, step.edges, step.things).strip("()") for edge in put]
        done += [f"removed: {sentence_name(name, step.before, step.things).strip('()')}" for name in sorted(removed)]
        return done, step.reasons


# List every name that lines speak of, also as the file that may be meant.
def _names_in(said: list[tuple[str, dict[str, Any]]]) -> set[str]:
    names = {str(one[key]).removeprefix(".//") for _section, one in said for key in ("edge", "node") if key in one}
    return names | {f"{_FILE}{name}" for name in names}


class _Step:
    # A working copy of the library's relations, groups and things.
    def __init__(self, folder: Path, edges: dict[str, Edge], things: dict[str, Thing]):
        self.folder, self.before, self.edges, self.things = folder, edges, dict(edges), dict(things)
        # Names under which programs speak of things that have another id here.
        self._ids: dict[str, str] = {}
        self._subjects: dict[str, list[str]] = {name: list(edge.joins[:1]) for name, edge in edges.items()}
        self.reasons: list[str] = []

    # Work through the records: first the things, so that relations find them.
    def take(self, said: list[tuple[str, dict[str, Any]]]) -> None:
        relations = {str(one["edge"]) for section, one in said if section == "edges"}
        for section, one in said:
            if section == "nodes" and one.get("gone") is not True and str(one["node"]) not in {*self.edges, *relations}:
                self._thing(self._own(one["node"]), one.get("attrs", {}))
        for section, one in said:
            if section == "nodes" and one.get("gone") is True:
                self._forget(self._id_of(self._own(one["node"])))
            elif section == "edges":
                self._relation(self._own(one["edge"]), one)
            elif section == "incidences":
                self._join(self._own(one["edge"]), self._own(one["node"]), one)

    # Give a name as it is used here, or refuse one that belongs to another folder.
    def _own(self, name: str | int) -> str:
        name = str(name)
        if is_outside(name):
            raise NotPossible(f"“{name}” is kept in another folder and can only be changed there")
        return name.removeprefix(".//")

    # Take in what is said about a thing.
    def _thing(self, name: str, attrs: dict[str, Any]) -> None:
        label = attrs.get("name", attrs.get("label"))
        known = self.things.get(self._known(name) or "")
        if known is None:
            # Without a name it is only spoken of; whether it exists shows when it is joined.
            if isinstance(label, (str, int, float)) and self._known(name) is None:
                self.things[name] = Thing(name, str(attrs.get("kind") or ""), " ".join(str(label).split()) or name)
        elif label is not None and " ".join(str(label).split()) != known.name:
            if known.kind:
                self.reasons.append(f"“{known.name}” has its name from its file or its note. Rename it there.")
            else:
                self.things[known.id] = replace(known, name=" ".join(str(label).split()))

    # Find the id of a thing, a relation or a group from its id, its path or its name, or give None.
    def _known(self, name: str) -> str | None:
        if name in self.edges or name in self.things:
            return name
        if name in self._ids:
            return self._ids[name]
        path = name.removeprefix(_FILE)
        found = None
        # Only what lies in this folder can have a card here.
        if path and "\0" not in path and not Path(path).is_absolute() and ".." not in Path(path).parts and (self.folder / path).exists():
            found = f"{_FILE}{path}"
            if found not in self.things:
                self.things[found] = Thing(found, "folder" if (self.folder / path).is_dir() else "file", path)
        else:
            named = [thing.id for thing in self.things.values() if thing.name == name]
            found = named[0] if len(named) == 1 else None
        if found is not None:
            self._ids[name] = found
        return found

    # The same, but something unknown is refused.
    def _id_of(self, name: str) -> str:
        found = self._known(name)
        if found is None:
            raise NotPossible(f"There is no “{name}” here that a relation could join")
        return found

    # Take in what is said about a relation or a group as a whole.
    def _relation(self, name: str, record: dict[str, Any]) -> None:
        if record.get("gone") is True:
            self._forget(name)
            return
        attrs, old = record.get("attrs", {}), self.edges.get(name)
        old = old or Edge(name, GROUP if attrs.get("kind") == GROUP else RELATION, name, ())
        label = attrs.get("name", attrs.get("label", old.label))
        values = attrs.get("values")
        values = {str(key): str(value) for key, value in values.items()} or None if old.kind == GROUP and isinstance(values, dict) else old.values
        more = {key: value for key, value in attrs.items() if key not in ("name", "label", *(("kind", "values") if old.kind == GROUP else ()))}
        kept = old.extra.get("attrs")
        more = {**(kept if isinstance(kept, dict) else {}), **more}
        self.edges[name] = replace(old, label=" ".join(str(label).split()) or old.label, values=values, extra={**old.extra, **({"attrs": more} if more else {})})

    # Take in that something is an end of a relation, or is not any more. What is spoken of last stands last, subjects first.
    def _join(self, name: str, end: str, record: dict[str, Any]) -> None:
        if name not in self.edges:
            if record.get("gone") is True:
                return
            self.edges[name] = Edge(name, RELATION, name, ())
        gone = record.get("gone") is True
        end = (self._known(end) or end) if gone else self._id_of(end)
        subjects = self._subjects.setdefault(name, [])
        edge = self.edges[name]
        others = [one for one in edge.joins if one != end]
        subjects[:] = [one for one in subjects if one != end]
        if not gone:
            others.append(end)
            if record.get("direction") == "tail":
                subjects.append(end)
        self.edges[name] = replace(edge, joins=(*subjects, *(one for one in others if one not in subjects)))

    # Take something out of everything that joins it. A relation needs two ends to stay.
    def _forget(self, name: str) -> None:
        self.edges.pop(name, None)
        for edge in list(self.edges.values()):
            if name in edge.joins and edge.id in self.edges:
                self.edges[edge.id] = replace(edge, joins=tuple(one for one in edge.joins if one != name))
                if edge.kind == RELATION and len(self.edges[edge.id].joins) < 2:
                    self._forget(edge.id)
