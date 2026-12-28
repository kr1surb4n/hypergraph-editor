# Turns the lines that a program says into cards and relations, and keeps those up to date. No processes and no window code here.
# A line is a plain name, a relation with tabs between its parts, or a record of the Hypergraph Interchange Format.

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from workspace_shell_dpg.hif import (
    KEPT,
    MOST_THINGS,
    Found,
    check_record,
    export_document,
    note_from,
    place_below,
    refuse_constant,
    relation_from,
)
from workspace_shell_dpg.runner import readable
from workspace_shell_dpg.scene import ARRIVED, Scene, SceneCard, gone_in, has_arrived

__all__ = ["Arrivals", "Told", "gone_in", "has_arrived", "lines_of", "MOST_THINGS"]

# A line longer than this is not understood.
LONGEST = 1_000_000

# Relations about relations about relations… deeper than this are left out.
DEEPEST = 20

# Room between cards that come one by one, and how wide a row of them gets.
GAP, ROW = 40.0, 860.0


@dataclass(frozen=True)
class Told:
    # What one look at the lines did to the canvas.
    changed: bool = False
    things: int = 0
    relations: int = 0
    gone: int = 0
    left_out: int = 0


@dataclass
class Arrivals:
    # What a program said in one run. The plug is the group or the portal at which it arrives.
    plug: str
    # Records by the names that the program uses. None stands for something that was only mentioned.
    nodes: dict[str | int, dict | None] = field(default_factory=dict)
    edges: dict[str | int, dict | None] = field(default_factory=dict)
    joins: dict[str | int, dict[str | int, dict]] = field(default_factory=dict)
    # Lines that could not be understood, and things for which there was no room.
    damaged: int = 0
    too_many: set = field(default_factory=set)
    _rest: bytes = b""
    # Relations that others join, so that a node with this name means the relation.
    _as_things: set = field(default_factory=set)
    # What was spoken of since the last look, and what was said to be gone.
    _news: tuple[set, set] = field(default_factory=lambda: (set(), set()))
    _gone: tuple[set, set] = field(default_factory=lambda: (set(), set()))
    _left: dict[str | int, set] = field(default_factory=dict)

    # ---- reading ----

    # Say whether anything was said since the last look.
    @property
    def waiting(self) -> bool:
        return any((*self._news, *self._gone))

    # Take in what a program said. The last line may still be unfinished.
    def feed(self, data: bytes, last: bool = False) -> None:
        ready, line_break, self._rest = (self._rest + data).rpartition(b"\n")
        if last:
            ready, self._rest = ready + line_break + self._rest, b""
        elif len(self._rest) > LONGEST:
            # The end of this line will come as a line of its own; that is better than filling the memory.
            self._rest = b""
            self.damaged += 1
        for line in readable(ready).split("\n") if ready else ():
            if line.strip():
                self._read(line.strip())

    # Read one line, or count it when it says nothing that can be understood.
    def _read(self, line: str) -> None:
        # Half of a letter that needs two parts could not be saved.
        line = line.encode("utf-8", errors="replace").decode()
        if len(line) > LONGEST:
            self.damaged += 1
        elif not line.startswith("{"):
            self._read_plain(line)
        else:
            try:
                document = json.loads(line, parse_constant=refuse_constant)
                # The same for letters that were written as codes.
                json.dumps(document, ensure_ascii=False).encode()
                self._read_records(document)
            except (ValueError, RecursionError):
                self.damaged += 1

    # Read a line without any marks: a thing, or a relation when there are at least three parts between tabs.
    def _read_plain(self, line: str) -> None:
        parts = [" ".join(part.split()) for part in line.split("\t")]
        parts = [part for part in parts if part]
        if len(parts) < 3:
            self._thing({"node": " ".join(parts)})
            return
        subject, word, *others = parts
        name = "\t".join(parts)
        self._relation({"edge": name, "attrs": {"name": word}})
        for place, one in enumerate(dict.fromkeys((subject, *others))):
            self._join({"edge": name, "node": one, "direction": "head" if place else "tail"})

    # Read one record, or a whole document in one line.
    def _read_records(self, record: dict[str, Any]) -> None:
        if isinstance(record.get("incidences"), list):
            groups = [record.get(section, []) for section in ("nodes", "edges", "incidences")]
            if not all(isinstance(group, list) and all(isinstance(one, dict) for one in group) for group in groups):
                raise ValueError("a damaged document")
            found = [one for group in groups for one in group]
        else:
            found = [record]
        reads = []
        # Check all of them first, so that half a document is never taken in.
        for one in found:
            section, read = (
                ("incidences", self._join) if "edge" in one and "node" in one
                else ("nodes", self._thing) if "node" in one
                else ("edges", self._relation)
            )
            check_record(section, one, "this line")
            reads.append((read, one))
        for read, one in reads:
            read(one)

    # Say whether there is room for something, and make its place.
    def _room(self, known: dict, name: str | int) -> bool:
        if name in known:
            return True
        if len(self.nodes) + len(self.edges) >= MOST_THINGS:
            # They are counted only up to a point, because a program can go on forever.
            if len(self.too_many) < MOST_THINGS:
                self.too_many.add((known is self.nodes, name))
            return False
        known[name] = None
        return True

    # Take in a thing.
    def _thing(self, record: dict[str, Any]) -> None:
        name = record["node"]
        if record.get("gone") is True:
            self.nodes.pop(name, None)
            self._news[0].discard(name)
            self._gone[0].add(name)
        elif self._room(self.nodes, name):
            self.nodes[name] = record
            self._news[0].add(name)
            self._gone[0].discard(name)
            # This is how a canvas says that a relation is an end of another one.
            if record.get("attrs", {}).get("kind") == "relation":
                self._as_things.add(name)

    # Take in what is said about a relation as a whole.
    def _relation(self, record: dict[str, Any]) -> None:
        name = record["edge"]
        if record.get("gone") is True:
            self.edges.pop(name, None)
            self.joins.pop(name, None)
            self._left.pop(name, None)
            self._news[1].discard(name)
            self._gone[1].add(name)
        elif self._room(self.edges, name):
            self.edges[name] = record
            self._news[1].add(name)
            self._gone[1].discard(name)

    # Take in that a thing is an end of a relation, or is not any more.
    def _join(self, record: dict[str, Any]) -> None:
        edge, node = record["edge"], record["node"]
        if record.get("gone") is True:
            self.joins.get(edge, {}).pop(node, None)
            self._left.setdefault(edge, set()).add(node)
            self._news[1].add(edge)
        elif self._room(self.edges, edge) and self._room(self.nodes, node):
            self.joins.setdefault(edge, {})[node] = record
            self._left.get(edge, set()).discard(node)
            self._news[0].add(node)
            self._news[1].add(edge)
            self._gone[0].discard(node)
            self._gone[1].discard(edge)

    # ---- changing the canvas ----

    # Give the id of the card for a name. The same number can name a thing and a relation, and 1 is not "1".
    def _id(self, kind: str, name: str | int) -> str:
        return f"{self.plug}:{kind}:{json.dumps(name, ensure_ascii=False)}"

    # Give the id of what a node stands for.
    def _node_id(self, name: str | int) -> str:
        return self._id("edge" if name in self._as_things else "node", name)

    # Mark a card that was made from a record, with the name that its program uses.
    def _mark(self, card: SceneCard, name: str | int) -> SceneCard:
        card.extra = {**card.extra, ARRIVED: {"from": self.plug, "name": name}}
        return card

    # Bring the canvas up to date. At a good end, what was not spoken of is marked as gone.
    def pour_into(self, scene: Scene, complete: bool = False) -> Told:
        known = {card.placement_id: card for card in scene.cards}
        spoken_things, spoken_relations = self._news
        if complete:
            spoken_relations = spoken_relations | self.edges.keys()
        # A relation brings its things along, also those that the user took away since.
        spoken_things = spoken_things | {node for edge in spoken_relations for node in self.joins.get(edge, ())}
        changed, notes = False, []
        for name in self._in_order(self.nodes, spoken_things):
            if name in self._as_things:
                continue
            fresh = self._mark(note_from(self._id("node", name), name, self.nodes[name] or {"node": name}, False), name)
            card = known.get(fresh.placement_id)
            if card is None:
                notes.append(fresh)
            else:
                changed = self._renew(card, fresh, only_mentioned=self.nodes[name] is None) or changed
        found = Found(notes=notes)
        left_out, relations_changed = self._join_all(known, found, spoken_relations, complete)
        gone = self._mark_gone(known, complete)
        if found.notes or found.relations:
            self._place(scene, found)
            scene.cards += [*found.notes, *found.relations]
            group = known.get(self.plug)
            if group is not None and group.members is not None and found.notes:
                group.members = (*group.members, *(card.placement_id for card in found.notes))
        self._news, self._gone = (set(), set()), (set(), set())
        return Told(
            changed=changed or relations_changed or gone or bool(found.notes or found.relations),
            things=len(self.nodes.keys() - self._as_things),
            relations=len(self.edges) - left_out,
            gone=sum(self._is_mine(card) and gone_in(card) for card in scene.cards),
            left_out=left_out,
        )

    # List names in the order in which the program said them first.
    @staticmethod
    def _in_order(records: dict, wanted: set) -> list:
        return [name for name in records if name in wanted]

    # Say whether a card came through this plug and was not taken over by the user.
    def _is_mine(self, card: SceneCard) -> bool:
        return has_arrived(card) and card.extra[ARRIVED].get("from") == self.plug

    # Give a card the words of a new record. Place, size and looks stay as the user made them. Say whether anything changed.
    def _renew(self, card: SceneCard, fresh: SceneCard, only_mentioned: bool = False) -> bool:
        if not self._is_mine(card):
            return False
        extra = {key: value for key, value in card.extra.items() if key not in (KEPT, ARRIVED)} | fresh.extra
        if only_mentioned:
            # Being an end of a relation says nothing about its words.
            fresh.label, fresh.note_text = card.label, card.note_text
            extra = {**card.extra, ARRIVED: fresh.extra[ARRIVED]}
        before = (card.label, card.note_text, card.ends, card.extra)
        if before == (fresh.label, fresh.note_text, fresh.ends, extra):
            return False
        # New values instead of changed ones, because remembered steps still hold the old ones.
        card.label, card.note_text, card.ends, card.extra = fresh.label, fresh.note_text, fresh.ends, extra
        if card.ends is not None:
            card.w, card.h = fresh.w, fresh.h
        return True

    # Make and renew relations. Give the number of those that cannot be shown, and whether an old one changed.
    def _join_all(self, known: dict[str, SceneCard], found: Found, spoken: set, complete: bool) -> tuple[int, bool]:
        fresh: dict[str, SceneCard] = {}
        for name in self._in_order(self.edges, spoken):
            card_id = self._id("edge", name)
            joins, old = self.joins.get(name, {}), known.get(card_id)
            card = self._mark(relation_from(card_id, name, self.edges[name] or {"edge": name}, list(joins.values()), self._node_id), name)
            if old is not None and old.ends is not None:
                if self.edges[name] is None:
                    # Only its ends were spoken of, so its word stays.
                    card.label, card.w, card.h = old.label, old.w, old.h
                    card.extra = {**card.extra, KEPT: {**old.extra.get(KEPT, {}), "ends": card.extra.get(KEPT, {}).get("ends", {})}}
                if not complete:
                    # The rest may still come, so nothing is taken away before the end.
                    left = {self._node_id(node) for node in self._left.get(name, ())}
                    ends = [end for end in old.ends if end not in left]
                    more = [end for end in card.ends if end not in ends]
                    card.ends = (*ends, *more) if not more else tuple(dict.fromkeys((*card.ends, *ends)))
            fresh[card_id] = card
        # Everything a relation joins must be there first. What is left in the end is in a circle, too deep or too short.
        ready = {name for name, card in known.items() if card.ends is None} | {card.placement_id for card in found.notes}
        waiting = {name: card for name, card in known.items() if card.ends is not None and name not in fresh} | fresh
        waiting = {name: card for name, card in waiting.items() if len(card.ends) > 1}
        changed = False
        for _round in range(DEEPEST):
            now = {name: card for name, card in waiting.items() if ready.issuperset(card.ends)}
            if not now:
                break
            for name, card in now.items():
                del waiting[name]
                if name not in fresh:
                    continue
                if name in known:
                    changed = self._renew(known[name], card) or changed
                else:
                    found.relations.append(card)
            ready |= now.keys()
        shown = known.keys() | {card.placement_id for card in found.relations}
        return sum(self._id("edge", name) not in shown for name in self.edges), changed

    # Mark what is gone. Say whether there was anything new.
    def _mark_gone(self, known: dict[str, SceneCard], complete: bool) -> bool:
        gone = {self._id("node", name) for name in self._gone[0]} | {self._id("edge", name) for name in self._gone[1]}
        if complete:
            here = {self._id("node", name) for name in self.nodes.keys() - self._as_things}
            # A relation with fewer than two ends is none any more.
            here |= {self._id("edge", name) for name in self.edges if len(self.joins.get(name, ())) > 1}
            gone |= {name for name, card in known.items() if self._is_mine(card)} - here
        changed = False
        for name in gone & known.keys():
            card = known[name]
            if self._is_mine(card) and not gone_in(card):
                card.extra = {**card.extra, ARRIVED: {**card.extra[ARRIVED], "gone": True}}
                changed = True
        return changed

    # Find places for new cards inside the group, or on the canvas behind a portal.
    def _place(self, scene: Scene, found: Found) -> None:
        group = scene.find_card(self.plug)
        inside = group is not None and group.members is not None
        with scene.seen_as("canvas", self.plug if inside else None):
            shown = scene.layout()
            if not shown and inside:
                # The first cards appear where the empty frame is.
                corner = (group.x, group.y)
            else:
                corner = (min((one.x for one in shown), default=50.0), max((one.y + one.h + GAP for one in shown), default=50.0))
            if found.relations and found.notes:
                place_below(found, corner)
                return
        taken = [(one.x, one.y, one.w, one.h) for one in shown if one.card.ends is None]
        # Go on in the lowest row, as long as it is not too long.
        top = max((y for _x, y, _w, _h in taken), default=corner[1])
        for card in found.notes:
            x = max((one[0] + one[2] + GAP for one in taken if one[1] + one[3] > top), default=corner[0])
            if x + card.w > corner[0] + ROW and taken:
                x, top = corner[0], max(one[1] + one[3] for one in taken) + GAP
            card.x, card.y = x, top
            taken.append((x, top, card.w, card.h))


# ---- sending ----


# Say what a group or a canvas holds as lines that another plug understands.
def lines_of(folder: Path, scene: Scene, group: str | None = None) -> bytes:
    with scene.seen_as(scene.perspective, group):
        document = export_document(folder, scene)
    marks = {card.placement_id: card.extra[ARRIVED] for card in scene.cards if has_arrived(card)}
    # What came through this group goes out under the name its program gave it. Two sources could use the same names.
    names = {name: mark["name"] for name, mark in marks.items() if group is not None and mark.get("from") == group and "name" in mark}
    lines = []
    for section in ("nodes", "edges", "incidences"):
        for record in document[section]:
            record = {key: names.get(value, value) if key in ("node", "edge") else value for key, value in record.items()}
            lines.append(json.dumps(record))
    return "".join(f"{line}\n" for line in lines).encode()
