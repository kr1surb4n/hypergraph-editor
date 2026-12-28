# The lines by which programs tell each other about things and relations: a name, words with tabs between, or a record
# of the Hypergraph Interchange Format. This reads them, and writes what a library keeps.

from __future__ import annotations

import json
import math
import os
from pathlib import Path
from typing import Any

from hypergraph_library.library import Library, edges_in, folders_above, sentence_name, things_in
from hypergraph_library.model import GROUP, RELATION, Damaged, Edge, Thing, word_key

# A line longer than this is not understood.
LONGEST = 1_000_000

# The names that a record of each section must have.
NAMES = {"nodes": ("node",), "edges": ("edge",), "incidences": ("edge", "node")}

# The record which says that this was everything, so that what was not spoken of is gone.
ALL = {"all": True}


# ---- reading ----


# Refuse NaN and infinity, which are no weights.
def refuse_constant(name: str) -> float:
    raise ValueError(f"{name} is not a number")


# Check one record. The words say where it stands.
def check_record(section: str, record: Any, where: str) -> None:
    if not isinstance(record, dict):
        raise ValueError(f"{where} is damaged")
    if any(isinstance(record.get(name), bool) or not isinstance(record.get(name), (str, int)) for name in NAMES[section]):
        raise ValueError(f"{where} has no usable name")
    weight = record.get("weight", 1)
    if isinstance(weight, bool) or not isinstance(weight, (int, float)) or not math.isfinite(weight):
        raise ValueError(f"{where} has a weight that is no number")
    if not isinstance(record.get("attrs", {}), dict):
        raise ValueError(f"{where} has damaged attributes")
    if section == "incidences" and record.get("direction") not in (None, "head", "tail"):
        raise ValueError(f"{where} has an unknown direction")


# Turn one line into its records, each with its section: "nodes", "edges", "incidences", or "all". Raise ValueError when it says nothing usable.
def records_of(line: str) -> list[tuple[str, dict[str, Any]]]:
    if len(line) > LONGEST:
        raise ValueError("this line is too long")
    if not line.startswith("{"):
        return _plain(line)
    record = json.loads(line, parse_constant=refuse_constant)
    # Half of a letter that needs two parts could not be saved.
    json.dumps(record, ensure_ascii=False).encode()
    if record == ALL:
        return [("all", record)]
    if not isinstance(record.get("incidences"), list):
        found = [record]
    else:
        groups = [record.get(section, []) for section in NAMES]
        if not all(isinstance(group, list) and all(isinstance(one, dict) for one in group) for group in groups):
            raise ValueError("a damaged document")
        found = [one for group in groups for one in group]
    # All of them are checked before any is used, so half a document is never taken in.
    records = [("incidences" if "edge" in one and "node" in one else "nodes" if "node" in one else "edges", one) for one in found]
    for section, one in records:
        check_record(section, one, "this line")
    return records


# Read a line without any marks: a thing, or a relation when there are at least three parts between tabs.
def _plain(line: str) -> list[tuple[str, dict[str, Any]]]:
    parts = [" ".join(part.split()) for part in line.split("\t")]
    parts = [part for part in parts if part]
    if len(parts) < 3:
        return [("nodes", {"node": " ".join(parts)})]
    subject, word, *others = parts
    name = "\t".join(parts)
    joins = [{"edge": name, "node": one, "direction": "head" if place else "tail"} for place, one in enumerate(dict.fromkeys((subject, *others)))]
    return [("edges", {"edge": name, "attrs": {"name": word}}), *(("incidences", one) for one in joins)]


# ---- writing ----


# Turn records into lines.
def as_lines(records: list[dict[str, Any]]) -> str:
    return "".join(f"{json.dumps(one)}\n" for one in records)


# Say whether a name belongs to another folder.
def is_outside(name: str) -> bool:
    return name.startswith((".", "/")) and "//" in name and not name.startswith(".//")


# Give something the name by which another folder knows it.
def _seen_from(folder: Path, home: Path, name: str) -> str:
    if folder == home:
        # An own name that looks like one from elsewhere says that it is from here.
        return f".//{name}" if name.startswith((".", "/")) and "//" in name else name
    return f"{os.path.relpath(home, folder)}//{name}"


# Say everything about some relations and groups of one library: the things they join, their words, and who takes part.
def _records(folder: Path, home: Path, document: dict[str, Any], edges: list[Edge], known: dict[str, Edge], own_links: dict) -> list[dict[str, Any]]:
    things = {thing.id: thing for thing in things_in(document)}

    # Name an end of a relation. What lies here has the name it has here.
    def name_of(end: str) -> str:
        thing = things.get(end)
        address = (home, end) if thing is None or thing.canvas is None else ((home / thing.canvas).resolve(), str(thing.element))
        if home == folder:
            return _seen_from(folder, home, end)
        return own_links.get(address) or _seen_from(folder, *address)

    nodes, words, joins = {}, [], []
    for edge in edges:
        name = _seen_from(folder, home, edge.id)
        kind = {"kind": GROUP, **({"values": edge.values} if edge.values else {})} if edge.kind == GROUP else {}
        more = edge.extra.get("attrs")
        words.append({"edge": name, "attrs": {**(more if isinstance(more, dict) else {}), "name": edge.label, **kind}})
        for place, end in enumerate(edge.joins):
            joined = known.get(end)
            what = joined.kind if joined is not None else things[end].kind if end in things else ""
            nodes[name_of(end)] = {"node": name_of(end), "attrs": {"name": sentence_name(end, known, things), **({"kind": what} if what else {})}}
            joins.append({"edge": name, "node": name_of(end), "direction": "head" if place else "tail"})
    return [*nodes.values(), *words, *joins]


# Add the relations that others are about, so that nothing is left hanging.
def _with_inner(edges: list[Edge], known: dict[str, Edge]) -> list[Edge]:
    wanted, waiting = {}, list(edges)
    while waiting:
        edge = waiting.pop()
        if edge.id not in wanted:
            wanted[edge.id] = edge
            waiting += [known[end] for end in edge.joins if end in known and known[end].kind == RELATION]
    return [edge for name, edge in known.items() if name in wanted]


# Say what a library keeps, as records. Only relations about one thing or with one word when that is asked for;
# groups and pipes only when everything is wanted, because a pipe says how something runs and nothing about things. What merely came through a plug is left out.
def records_in(folder: Path, about: str | None = None, word: str | None = None, above: bool = False, groups: bool = False) -> list[dict[str, Any]]:
    library = Library(folder)
    document = library.read()
    # The things of other folders that have a card here.
    own_links = {((library.folder / one.canvas).resolve(), str(one.element)): one.id for one in things_in(document) if one.canvas is not None}
    found: list[dict[str, Any]] = []
    for home in (library.folder, *(folders_above(library.folder) if above else ())):
        try:
            document = Library(home).read()
        except Damaged:
            # Only the folder that was asked for has to be readable.
            if home == library.folder:
                raise
            continue
        known = {edge.id: edge for edge in edges_in(document) if not edge.copy}
        things = {thing.id: thing for thing in things_in(document)}
        # Name everything that the question could mean.
        meant = {end for edge in known.values() for end in edge.joins if about is not None and _is_meant(about, end, things, home, library.folder)}
        wanted = [
            edge for edge in known.values()
            if (groups or edge.kind == RELATION) and (about is None or meant & set(edge.joins)) and (word_key(edge.label) == word_key(word) if word is not None else groups or not edge.label.strip().startswith("|"))
        ]
        found += _records(library.folder, home, document, _with_inner(wanted, known), known, own_links)
    # The same thing may be spoken of in several folders. What this folder calls it counts.
    kept: dict[tuple, dict[str, Any]] = {}
    for one in found:
        kept.setdefault((one.get("edge"), one.get("node")), one)
    order = lambda one: ("edge" in one) + ("edge" in one and "node" in one)
    return sorted(kept.values(), key=order)


# Say whether an end is what somebody asked for: by its id, its name, or the path of its file.
def _is_meant(about: str, end: str, things: dict[str, Thing], home: Path, folder: Path) -> bool:
    thing = things.get(end)
    if home != folder:
        # From above, only what lies in the folder that was asked is meant.
        if thing is None or thing.canvas is None or (home / thing.canvas).resolve() != folder:
            return False
        end = str(thing.element)
    return about in (end, end.removeprefix("fs:"), thing.name if thing is not None else end)


# Say what has to be told to somebody who knows the old records, so that they know the new ones.
def differences(old: list[dict[str, Any]], new: list[dict[str, Any]]) -> list[dict[str, Any]]:
    key = lambda one: (one.get("edge"), one.get("node"))
    before, after = {key(one): one for one in old}, {key(one): one for one in new}
    # The order of the ends says something too, so all of them are repeated when one differs.
    ends = lambda records: {edge: [one for one in records.values() if one.get("edge") == edge and "node" in one] for edge, node in records if node is None}
    was, now = ends(before), ends(after)
    gone = [name for name in before if name not in after]
    # With a relation its ends are gone, so they need no words of their own.
    said = [{k: v for k, v in (("edge", edge), ("node", node)) if v is not None} | {"gone": True} for edge, node in gone if node is None or (edge, None) in after]
    said += [one for name, one in after.items() if None in name and before.get(name) != one]
    return said + [one for edge, records in now.items() if records != was.get(edge) for one in records]
