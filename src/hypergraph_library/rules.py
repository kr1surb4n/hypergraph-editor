# What must hold for relations and groups, whatever they join. Only names are needed here.

from __future__ import annotations

from collections.abc import Iterable, Mapping


# Name the relations that point at each other in a circle, and those built on them.
def in_circles(joins: Mapping[str, Iterable[str]]) -> set[str]:
    waiting = {name: set(ends) for name, ends in joins.items()}
    # Whatever joins only things or settled relations is settled itself; a circle never gets there.
    while settled := [name for name, ends in waiting.items() if not waiting.keys() & ends]:
        for name in settled:
            del waiting[name]
    return set(waiting)


# Repair groups: a thing is in one group only, no group is inside itself, and none is empty unless it may be.
def sound_groups(groups: Mapping[str, Iterable[str]], may_be_empty: set[str]) -> dict[str, tuple[str, ...]]:
    around: dict[str, str] = {}
    found = {}
    # Going by name makes everybody repair it in the same way.
    for group_id in sorted(groups):
        kept = []
        for name in dict.fromkeys(groups[group_id]):
            outer, circle = group_id, name == group_id
            # Walk outwards from this group; meeting the member there would close a circle.
            while outer in around and not circle:
                outer = around[outer]
                circle = outer == name
            if name not in around and not circle:
                around[name] = group_id
                kept.append(name)
        found[group_id] = tuple(kept)
    # Removing one group may empty the group around it.
    while empty := {name for name, members in found.items() if not members and name not in may_be_empty}:
        found = {name: tuple(one for one in members if one not in empty) for name, members in found.items() if name not in empty}
    return {name: found[name] for name in groups if name in found}
