# A canvas is kept in two files: the library says what is joined, the canvas file says where that lies and how it looks.
# This puts the two together into one document and takes them apart again. Nothing is read or written here.

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

from hypergraph_library import Edge, Thing
from hypergraph_library.model import GROUP, RELATION
from workspace_shell_dpg.across import FAR
from workspace_shell_dpg.names import relation_size, shown_words
from workspace_shell_dpg.scene import ARRIVED, PLUG

# The version of a document that holds everything, and of a canvas file that has a library beside it.
WHOLE, APART = 4, 5

# Size of a group once it is folded up.
FOLDED_W = 180.0
FOLDED_H = 80.0

# What the library says about a relation and a group; the canvas file does not repeat it.
_RELATION_FACTS = {"label", "ends", "kind"}
_GROUP_FACTS = {"label", "members", "values", "kind"}


# Write down a thing on another canvas that a relation of this one joins.
def far_record(thing: Thing) -> dict[str, Any]:
    return {"placement_id": thing.id, "kind": thing.kind, "name": thing.name, "canvas": thing.canvas, "element": thing.element}


# Take what is joined out of a document. Give back the canvas file and what goes to the library.
# Relations that cannot be used stay in the canvas file as they came.
def take_apart(document: dict[str, Any], usable: Callable[[Any], bool]) -> tuple[dict[str, Any], list[Edge]]:
    looks, edges, unused = [], [], []
    # What lies on other canvases is for the library alone.
    document = {key: value for key, value in document.items() if key != "far"}
    for record in document["groups"]:
        name, members = record["placement_id"], tuple(record.get("members") or ())
        # What only shows the lines of a program is no word of this folder.
        edges.append(Edge(name, GROUP, record["label"], members, record.get("values"), copy=bool(record.get(PLUG))))
        looks.append({key: value for key, value in record.items() if key not in _GROUP_FACTS})
    for record in document["relations"]:
        if not usable(record):
            unused.append(record)
            continue
        edges.append(Edge(record["placement_id"], RELATION, str(record.get("label") or ""), tuple(record["ends"]), copy=bool(record.get(ARRIVED))))
        # The size of a word follows from the word.
        looks.append({key: value for key, value in record.items() if key not in (*_RELATION_FACTS, "w", "h")})
    if not edges:
        return document, []
    return {**document, "version": APART, "groups": [], "relations": unused, "edges": looks}, edges


# Put a canvas file and what the library says together into one document.
def put_together(document: dict[str, Any], edges: list[Edge], things: Iterable[Thing] = ()) -> dict[str, Any]:
    looks = document.get("edges") or []
    if not isinstance(looks, list):
        raise ValueError("the places of relations and groups are damaged")
    # An older canvas file still says everything itself. The library counts more, because it was written later.
    own_groups, own_relations = ([one for one in document.get(key) or []] if isinstance(document.get(key) or [], list) else [] for key in ("groups", "relations"))
    places = {str(one["placement_id"]): one for one in (*own_groups, *own_relations, *looks) if isinstance(one, dict) and "placement_id" in one}
    order = {name: number for number, name in enumerate(places)}
    known = {edge.id: edge for edge in edges}
    groups, relations = [], []
    # Whatever has no place yet comes last, and a place without its relation is forgotten.
    for edge in sorted(edges, key=lambda edge: order.get(edge.id, len(order))):
        place = {"x": 0.0, "y": 0.0, **places.get(edge.id, {}), "placement_id": edge.id, "label": edge.label}
        if edge.kind == GROUP:
            place.pop("values", None)
            values = {"values": edge.values} if edge.values else {}
            groups.append({"w": FOLDED_W, "h": FOLDED_H, "representation_id": "group", **place, "kind": "group", "members": list(edge.joins), **values})
        else:
            w, h = relation_size(shown_words(edge.label))
            relations.append({**place, "ends": list(edge.joins), "w": w, "h": h})
    groups += [one for one in own_groups if not isinstance(one, dict) or one.get("placement_id") not in known]
    relations += [one for one in own_relations if not isinstance(one, dict) or one.get("placement_id") not in known]
    whole = {key: value for key, value in document.items() if key != "edges"}
    return {**whole, "version": WHOLE, "groups": groups, "relations": relations, "far": [far_record(one) for one in things if one.id.startswith(FAR)]}
