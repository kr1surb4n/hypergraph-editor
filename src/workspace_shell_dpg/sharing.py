# Brings the changes of several windows on one canvas together. It compares three versions: the one both sides knew,
# and what each side made of it. No window code here, and nothing is read or written.

from __future__ import annotations

from typing import Any

from workspace_shell_dpg.scene import PLUG, Scene

# Stands for a field that is not there, because None is a value like any other.
_NOTHING = object()

# Fields that mean something only together, so they are never mixed from two sides.
_TOGETHER = {"x": ("x", "y"), "y": ("x", "y"), "w": ("w", "h"), "h": ("w", "h")}

# Fields that hold what a person wrote. Two different versions of them are worth telling.
_WORDS = ("note_text", "label")

# Fields that every window finds out by itself. They do not show that somebody worked on a card.
_NOISE = ("file_id", "missing")


# Merge two versions of a canvas document that both come from a base. Where both changed the same, mine counts.
# Give back the result and the ids of the cards whose words were changed on both sides.
def merge_documents(base: dict, mine: dict, theirs: dict) -> tuple[dict, list[str]]:
    clashes: list[str] = []
    result = {}
    for key in dict.fromkeys([*mine, *theirs]):
        versions = [one.get(key, _NOTHING) for one in (base, mine, theirs)]
        if any(isinstance(one, list) for one in versions):
            result[key] = _merge_records(*([] if one is _NOTHING or one is None else one for one in versions), clashes)
        else:
            value = _choose(*versions)
            if value is not _NOTHING:
                result[key] = value
    return result, clashes


# Take the version that was changed; when both were, mine.
def _choose(base: Any, mine: Any, theirs: Any) -> Any:
    return theirs if mine == base else mine


# Split a section into records with a name and everything else, which is only carried along.
def _by_name(records: list) -> tuple[dict[str, dict], list]:
    named, others = {}, []
    for record in records:
        name = record.get("placement_id") if isinstance(record, dict) else None
        if isinstance(name, str) and name not in named:
            named[name] = record
        else:
            others.append(record)
    return named, others


# Merge one section of a document record by record.
def _merge_records(base: list, mine: list, theirs: list, clashes: list[str]) -> list:
    (old, old_rest), (own, own_rest), (new, new_rest) = _by_name(base), _by_name(mine), _by_name(theirs)
    kept = {}
    for name in {**own, **new}:
        record = _merge_presence(old.get(name), own.get(name), new.get(name), name, clashes)
        if record is not None:
            kept[name] = record
    # Whoever changed the order decides it; what only the other side has comes last.
    in_order = [name for name in own if name in old] == [name for name in old if name in own]
    order = dict.fromkeys([*new, *own] if in_order else [*own, *new])
    rest = [one for one in own_rest if one in new_rest or one not in old_rest]
    rest += [one for one in new_rest if one not in old_rest and one not in rest]
    return [*(kept[name] for name in order if name in kept), *rest]


# Decide about one record that may be missing on some sides.
def _merge_presence(base: dict | None, mine: dict | None, theirs: dict | None, name: str, clashes: list[str]) -> dict | None:
    if mine is None or theirs is None:
        left = mine if theirs is None else theirs
        # New here, or removed there while somebody went on working on it here.
        return left if base is None or _was_worked_on(base, left) else None
    merged = _merge_fields(base or {}, mine, theirs)
    if any(_clash(base or {}, mine, theirs, key) for key in _WORDS):
        clashes.append(name)
    return merged


# Say whether a record differs in something that people change.
def _was_worked_on(base: dict, record: dict) -> bool:
    return any(base.get(key) != record.get(key) for key in {**base, **record} if key not in _NOISE)


# Say whether both sides wrote something new and different.
def _clash(base: dict, mine: dict, theirs: dict, key: str) -> bool:
    own, new = mine.get(key), theirs.get(key)
    return own != new and base.get(key) not in (own, new)


# Merge two versions of a record field by field.
def _merge_fields(base: dict, mine: dict, theirs: dict) -> dict:
    result = {}
    for key in dict.fromkeys([*mine, *theirs]):
        old, own, new = (one.get(key, _NOTHING) for one in (base, mine, theirs))
        if key in _TOGETHER:
            pair = [[one.get(name, _NOTHING) for name in _TOGETHER[key]] for one in (base, mine, theirs)]
            value = new if pair[1] == pair[0] else own
        elif isinstance(own, dict) and isinstance(new, dict):
            value = _merge_fields(old if isinstance(old, dict) else {}, own, new)
        elif key == "members" and isinstance(own, list) and isinstance(new, list):
            value = merge_members(old if isinstance(old, list) else [], own, new)
        else:
            value = _choose(old, own, new)
        if value is not _NOTHING:
            result[key] = value
    return result


# Bring two versions of the cards in a group together: what either side added is in, what either side took out is not.
def merge_members(base, mine, theirs) -> list[str]:
    # When only one side changed the group, its version counts to the letter.
    if list(base) in (list(mine), list(theirs)):
        return list(theirs if list(mine) == list(base) else mine)
    known, here, there = set(base), set(mine), set(theirs)
    return [
        *(name for name in mine if name in there or name not in known),
        *(name for name in theirs if name not in known and name not in here),
    ]


# Repair what only two windows together can break: a card in two groups, groups in a circle, empty groups.
# A group that waits for lines may be empty.
def make_groups_sound(scene: Scene) -> None:
    groups = {card.placement_id: card for card in scene.cards if card.members is not None}
    around: dict[str, str] = {}
    # Going by name makes every window repair it in the same way.
    for group_id in sorted(groups):
        kept = []
        for name in dict.fromkeys(groups[group_id].members):
            outer, circle = group_id, name == group_id
            # Walk outwards from this group; meeting the member there would close a circle.
            while outer in around and not circle:
                outer = around[outer]
                circle = outer == name
            if name not in around and not circle:
                around[name] = group_id
                kept.append(name)
        if tuple(kept) != groups[group_id].members:
            groups[group_id].members = tuple(kept)
    # Removing one group may empty the group around it.
    while empty := {name for name, card in groups.items() if not card.members and not card.extra.get(PLUG)}:
        scene.cards[:] = [card for card in scene.cards if card.placement_id not in empty]
        groups = {name: card for name, card in groups.items() if name not in empty}
        for card in groups.values():
            if empty & set(card.members):
                card.members = tuple(name for name in card.members if name not in empty)
