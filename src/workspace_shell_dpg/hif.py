# Writes and reads the Hypergraph Interchange Format, so other hypergraph programs can use the relations of a canvas.
# The format: https://github.com/HIF-org/HIF-standard. No window code here.

from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from workspace_shell_dpg.graph import arrange
from workspace_shell_dpg.persistence import SIDECAR_DIR
from workspace_shell_dpg.relations import name_of_end, relation_size, short_name, shown_words
from workspace_shell_dpg.scene import Scene, SceneCard
from workspace_shell_dpg.sources import FILE_ID_PREFIX

# How this program signs its files. The names in a signed file are the ids of cards.
PROGRAM = "hypergraph"

# Where a card keeps the details of the format that nothing here uses.
KEPT = "hif"

# A canvas with more things than this would be too slow to work with.
MOST_THINGS = 5000
MOST_BYTES = 50_000_000

NOTE_W, NOTE_H = 180.0, 120.0


class NotUsable(ValueError):
    # Says why a file cannot be read.
    pass


# ---- writing ----


# Build one record from what this program knows and the details that were kept.
def _record(name: dict[str, str], attrs: dict[str, Any], kept: dict[str, Any]) -> dict[str, Any]:
    weight = {"weight": kept["weight"]} if "weight" in kept else {}
    return {**name, **weight, **({"attrs": attrs} if attrs else {})}


# Read the kept details of a card.
def _kept(card: SceneCard) -> dict[str, Any]:
    kept = card.extra.get(KEPT)
    return kept if isinstance(kept, dict) else {}


# Turn a canvas into a document of the format. Hidden things and relations from folders above are left out.
def export_document(folder: Path, scene: Scene) -> dict[str, Any]:
    shown = {name: card for name, card in scene.not_hidden().items() if card.written_in is None}
    relations = [card for card in shown.values() if card.ends is not None]
    used_as_ends = {name for card in relations for name in card.ends}
    nodes, edges, incidences = [], [], []
    for name, card in shown.items():
        if card.ends is not None:
            # A relation that others point at is also a node, because edges can only join nodes.
            if name in used_as_ends:
                nodes.append({"node": name, "attrs": {"name": name_of_end(name, shown), "kind": "relation"}})
            continue
        attrs = {"kind": card.kind, **_kept(card).get("attrs", {}), "name": short_name(card)}
        if card.source_path and card.proxy is None:
            attrs["path"] = card.source_path
        if card.note_text:
            attrs["text"] = card.note_text
        nodes.append(_record({"node": name}, attrs, _kept(card)))
    directed = not relations
    for card in relations:
        kept = _kept(card)
        edges.append(_record({"edge": card.placement_id}, {**kept.get("attrs", {}), "name": card.label}, kept))
        details = kept.get("ends", {})
        given = any("direction" in details.get(name, {}) for name in card.ends)
        for place, name in enumerate(card.ends):
            detail = details.get(name, {})
            # The first end is the subject, unless the file this came from said something else.
            direction = detail.get("direction") if given else "head" if place else "tail"
            directed = directed or direction is not None
            record = _record({"edge": card.placement_id, "node": name}, detail.get("attrs", {}), detail)
            incidences.append({**record, **({"direction": direction} if direction else {})})
    return {
        "network-type": "directed" if directed else "undirected",
        "metadata": {"program": PROGRAM, "name": Path(folder).name},
        "nodes": nodes,
        "edges": edges,
        "incidences": incidences,
    }


# Write a document as a new file. Give back the reason when it was not done.
def write_new_file(path: Path, document: dict[str, Any]) -> str | None:
    if "\0" in str(path) or path.is_dir() or not path.parent.is_dir() or SIDECAR_DIR in path.parts:
        return f"Not written: “{path.name}” is no place for a file"
    # File names can hold signs that no text file can; those are written as codes.
    data = json.dumps(document, indent=2, ensure_ascii=not _is_plain(document)).encode()
    try:
        # This way of opening fails when something is there already, so nothing is ever overwritten.
        with open(path, "xb") as file:
            try:
                file.write(data)
                file.flush()
            except OSError:
                # Half a file helps nobody, and it is ours.
                path.unlink(missing_ok=True)
                raise
    except FileExistsError:
        return f"There is already something called “{path.name}”. Nothing was changed."
    except OSError as error:
        return f"Not written: {error.strerror or error}"
    return None


# Say whether a document can be written as readable text.
def _is_plain(document: dict[str, Any]) -> bool:
    try:
        json.dumps(document, ensure_ascii=False).encode()
    except UnicodeEncodeError:
        return False
    return True


# ---- reading ----


@dataclass
class Found:
    # What a file brings that is not on the canvas yet.
    notes: list[SceneCard] = field(default_factory=list)
    relations: list[SceneCard] = field(default_factory=list)
    # How many relations cannot be shown, and how many things and relations the file speaks of.
    left_out: int = 0
    mentioned: int = 0


# Refuse NaN and infinity, which are no weights.
def refuse_constant(name: str) -> float:
    raise ValueError(f"{name} is not a number")


# Read the text of a file into a document of the format, or say what is wrong with it.
def read_text(path: Path) -> dict[str, Any]:
    try:
        if os.stat(path).st_size > MOST_BYTES:
            raise NotUsable(f"“{path.name}” is too big for a canvas")
        content = path.read_bytes()
    except (OSError, ValueError) as error:
        if isinstance(error, NotUsable):
            raise
        raise NotUsable(f"“{path.name}” cannot be read: {getattr(error, 'strerror', None) or error}") from error
    try:
        document = json.loads(content, parse_constant=refuse_constant)
        _check(document)
    except (ValueError, RecursionError) as error:
        raise NotUsable(f"“{path.name}” is not a HIF file: {error}") from error
    return document


# The names that a record of each section must have.
_NAMES = {"nodes": ("node",), "edges": ("edge",), "incidences": ("edge", "node")}


# Check everything that is used later, so that a damaged file changes nothing.
def _check(document: Any) -> None:
    if not isinstance(document, dict) or not isinstance(document.get("incidences"), list):
        raise ValueError("it has no list of incidences")
    for section in _NAMES:
        records = document.get(section, [])
        if not isinstance(records, list):
            raise ValueError(f"its {section} are no list")
        for number, record in enumerate(records, 1):
            check_record(section, record, f"number {number} of its {section}")


# Check one record. The words say where it stands.
def check_record(section: str, record: Any, where: str) -> None:
    if not isinstance(record, dict):
        raise ValueError(f"{where} is damaged")
    if any(isinstance(record.get(name), bool) or not isinstance(record.get(name), (str, int)) for name in _NAMES[section]):
        raise ValueError(f"{where} has no usable name")
    weight = record.get("weight", 1)
    if isinstance(weight, bool) or not isinstance(weight, (int, float)) or not math.isfinite(weight):
        raise ValueError(f"{where} has a weight that is no number")
    if not isinstance(record.get("attrs", {}), dict):
        raise ValueError(f"{where} has damaged attributes")
    if section == "incidences" and record.get("direction") not in (None, "head", "tail"):
        raise ValueError(f"{where} has an unknown direction")


# Find the name a person would use for something in a file.
def _name_in(record: dict[str, Any], raw: str | int) -> str:
    attrs = record.get("attrs", {})
    for key in ("name", "label"):
        if isinstance(attrs.get(key), (str, int, float)) and str(attrs[key]).strip():
            return " ".join(str(attrs[key]).split())
    return " ".join(str(raw).split()) or "no name"


# Collect the details of a record that this program does not use itself.
def _details(record: dict[str, Any], used: tuple[str, ...]) -> dict[str, Any]:
    attrs = {key: value for key, value in record.get("attrs", {}).items() if key not in used}
    return {**({"weight": record["weight"]} if "weight" in record else {}), **({"attrs": attrs} if attrs else {})}


# Find out what a document adds to a canvas. The name of the file keeps the numbers of different files apart.
def read_document(document: dict[str, Any], stem: str, scene: Scene) -> Found:
    metadata = document.get("metadata")
    own = isinstance(metadata, dict) and metadata.get("program") == PROGRAM
    here = {card.placement_id for card in scene.cards}
    # The same number can name a node and an edge, and 1 is not "1", so the kind and the quotes stay in the id.
    foreign = lambda kind, raw: f"{stem}:{kind}:{json.dumps(raw, ensure_ascii=False)}"

    # The first mention counts; what only the incidences know has no details.
    nodes: dict[tuple, dict] = {}
    edges: dict[tuple, dict] = {}
    # Python takes 1 and 1.0 for the same, but never 1 and "1", so the raw name is a safe key.
    for found, key in ((nodes, "node"), (edges, "edge")):
        for record in [*document.get(key + "s", []), *({key: one[key]} for one in document["incidences"])]:
            found.setdefault(record[key], record)
    if len(nodes) + len(edges) > MOST_THINGS:
        raise NotUsable(f"The file speaks of {len(nodes) + len(edges)} things. More than {MOST_THINGS} are too many for a canvas.")

    # Work out which card an edge is, or will be.
    def edge_id(raw: str | int) -> str:
        return str(raw) if own else foreign("edge", raw)

    # Work out which card a node is, or will be.
    def node_id(raw: str | int) -> str:
        if own and raw in edges:
            return edge_id(raw)
        # Only a real file may have the id of a file.
        if own and (str(raw) in here or not str(raw).startswith(FILE_ID_PREFIX)):
            return str(raw)
        return foreign("node", raw)

    result = Found(mentioned=len(nodes) + len(edges))
    for raw, record in nodes.items():
        name = node_id(raw)
        if name not in here and not (own and raw in edges):
            result.notes.append(note_from(name, raw, record, own))
    joins: dict[Any, list[dict]] = {raw: [] for raw in edges}
    for one in document["incidences"]:
        joins[one["edge"]].append(one)
    waiting = [
        relation_from(edge_id(raw), raw, record, joins[raw], node_id) for raw, record in edges.items() if edge_id(raw) not in here
    ]
    # A relation about a relation can come only after that one. What is left in the end is a circle or too short.
    ready_to_join = here | {card.placement_id for card in result.notes}
    while ready := [card for card in waiting if len(card.ends) > 1 and ready_to_join.issuperset(card.ends)]:
        result.relations += ready
        ready_to_join |= {card.placement_id for card in ready}
        waiting = [card for card in waiting if card.placement_id not in ready_to_join]
    result.left_out = len(waiting)
    # In the window of a group, "below everything" means below what is in the group.
    with scene.seen_as("canvas", scene.focus):
        shown = scene.layout()
    left = min((placed.x for placed in shown), default=50.0)
    place_below(result, (left, max((placed.y + placed.h + 60.0 for placed in shown), default=50.0)))
    return result


# Make a note for a node that is not on the canvas.
def note_from(name: str, raw: str | int, record: dict[str, Any], own: bool) -> SceneCard:
    label = _name_in(record, raw)
    text = record.get("attrs", {}).get("text")
    text = text if isinstance(text, str) and text.strip() else label
    # The first words of a note are its name, so the name must be in there.
    if not text.startswith(label.rstrip("…")):
        text = f"{label}\n{text}"
    details = _details(record, ("name", "text", "kind", "path") if own else ("name", "text"))
    return SceneCard(
        placement_id=name,
        x=0.0,
        y=0.0,
        w=NOTE_W,
        h=NOTE_H,
        label=label,
        kind="note",
        representation_id="virtual_note",
        note_text=text,
        extra={KEPT: details} if details else {},
    )


# Make a relation for an edge. Tails come first, because a relation starts at its subject.
def relation_from(name: str, raw: str | int, record: dict[str, Any], joins: list[dict], node_id) -> SceneCard:
    joins = sorted(joins, key=lambda one: one.get("direction") != "tail")
    directions = [one.get("direction") for one in joins]
    # One subject and otherwise objects is what a relation says anyway. Everything else has to be remembered.
    unusual = directions != ["tail", *["head"] * (len(joins) - 1)]
    ends: dict[str, dict] = {}
    for one in joins:
        detail = {**_details(one, ()), **({"direction": one.get("direction")} if unusual else {})}
        ends.setdefault(node_id(one["node"]), detail)
    details = _details(record, ("name",))
    if any(ends.values()):
        details["ends"] = {end: detail for end, detail in ends.items() if detail}
    label = _name_in(record, raw)
    w, h = relation_size(shown_words(label))
    return SceneCard(
        placement_id=name,
        x=0.0,
        y=0.0,
        w=w,
        h=h,
        label=label,
        kind="relation",
        representation_id="relation",
        ends=tuple(ends),
        extra={KEPT: details} if details else {},
    )


# Arrange new notes by their relations, to the right of and below a corner.
def place_below(found: Found, corner: tuple[float, float]) -> None:
    sizes = {card.placement_id: (card.w, card.h) for card in found.notes}
    ends = {}
    # Inner relations come first in the list, so each one finds the things and relations it can stand beside.
    for card in found.relations:
        beside = tuple(name for name in card.ends if name in sizes)
        # A relation between cards that are here already needs no place.
        if beside:
            ends[card.placement_id], sizes[card.placement_id] = beside, (card.w, card.h)
    places = arrange(ends, sizes)
    for card in found.notes:
        x, y = places[card.placement_id]
        card.x, card.y = corner[0] + x, corner[1] + y


# Forget who was head and who was tail, after the user turned a relation around.
def without_directions(extra: dict[str, Any]) -> dict[str, Any]:
    kept = extra.get(KEPT)
    if not isinstance(kept, dict) or not isinstance(kept.get("ends"), dict):
        return extra
    ends = {name: {key: value for key, value in one.items() if key != "direction"} for name, one in kept["ends"].items()}
    # New dictionaries, because remembered steps still hold the old ones.
    return {**extra, KEPT: {**kept, "ends": ends}}
