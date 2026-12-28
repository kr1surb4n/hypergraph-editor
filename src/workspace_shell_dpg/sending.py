# Remembers what the user changed on cards that came from a program, and says it in lines that the program understands.
# A change waits in its group until the program says the same. No processes and no window code here.

from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any

from workspace_shell_dpg.flow import is_pipe_word, pipes_of
from workspace_shell_dpg.scene import ARRIVED, PLUG, Scene, SceneCard, gone_in, has_arrived

# Under this name a group remembers what the program said last about everything that the user changed since.
# Nothing in its place means that the program does not know the relation yet.
CHANGES = "changes"

# What a program decides about on a card: the word and the ends of a relation, or the words of a thing.
Contents = dict[str, Any]
# What a group knew before a step: its changes, and the contents of everything that came through it.
Before = dict[str, tuple[dict[str, Contents | None], dict[str, Contents]]]


# Give the id of the card for a name. The same number can name a thing and a relation, and 1 is not "1".
def arrived_id(plug: str, kind: str, name: str | int) -> str:
    return f"{plug}:{kind}:{json.dumps(name, ensure_ascii=False)}"


# Read from the id of a card whether it is a "node" or an "edge", and the name its program uses.
def _named(plug: str, card_id: str) -> tuple[str, str | int]:
    kind, _colon, name = card_id[len(plug) + 1 :].partition(":")
    return kind, json.loads(name)


# Give what a program decides about on a card.
def contents(card: SceneCard) -> Contents:
    return {"label": card.label, "ends": list(card.ends)} if card.ends is not None else {"text": card.note_text or ""}


# Put contents on a card.
def put_contents(card: SceneCard, wanted: Contents) -> None:
    if card.ends is None:
        card.note_text = wanted["text"]
    else:
        card.label, card.ends = wanted["label"], tuple(wanted["ends"])


# Give what waits in a group, with what the program said last.
def changes_in(group: SceneCard | None) -> dict[str, Contents | None]:
    plug = group.extra.get(PLUG) if group is not None else None
    changes = plug.get(CHANGES) if isinstance(plug, dict) else None
    return dict(changes) if isinstance(changes, dict) else {}


# Let a group remember what waits.
def remember(group: SceneCard, changes: dict[str, Contents | None]) -> None:
    # A new dictionary, because remembered steps still hold the old one.
    group.extra = {**group.extra, PLUG: {CHANGES: changes} if changes else True}


# Name what waits in a group.
def waiting_changes(group: SceneCard) -> list[str]:
    return list(changes_in(group))


# Name the groups through which changes can go back: something is sent to them, and they send on.
def ways_back(scene: Scene) -> set[str]:
    pipes = pipes_of(scene)
    fed, sending = {end for pipe in pipes for end in pipe.ends[1:]}, {pipe.ends[0] for pipe in pipes}
    known = scene.index()
    return {name for name in fed & sending if name in known and known[name].members is not None}


# Say whether a card came from a program that does not hear of changes. What is gone cannot be changed either.
def is_fixed(scene: Scene, card: SceneCard) -> bool:
    return has_arrived(card) and (gone_in(card) or card.extra[ARRIVED].get("from") not in ways_back(scene))


# Name the group through which all these cards came and through which a new relation between them can go back, or None.
def common_way(scene: Scene, cards: Iterable[SceneCard], label: str) -> str | None:
    sources = {card.extra[ARRIVED].get("from") if has_arrived(card) and not gone_in(card) else None for card in cards}
    source = sources.pop() if len(sources) == 1 else None
    return source if source is not None and not is_pipe_word(label) and source in ways_back(scene) else None


# ---- noticing ----


# Remember how everything is that came through a group.
def look(scene: Scene) -> Before:
    found: Before = {}
    for card in scene.cards:
        if card.members is not None and card.extra.get(PLUG):
            found.setdefault(card.placement_id, (changes_in(card), {}))
    if not found:
        return found
    for card in scene.cards:
        if has_arrived(card) and not gone_in(card) and card.extra[ARRIVED].get("from") in found:
            found[card.extra[ARRIVED]["from"]][1][card.placement_id] = contents(card)
    return found


# After a step of the user, note what now differs from what the program said. Say whether anything new waits.
def note_changes(before: Before, scene: Scene, sent: dict[str, dict[str, Contents | None]]) -> bool:
    if not before:
        return False
    after, known, ways, news = look(scene), scene.index(), ways_back(scene), False
    for plug, (old, was) in before.items():
        if plug not in ways or plug not in after:
            continue
        kept, now = after[plug]
        changes = {name: value for name, value in kept.items() if was.get(name) == now.get(name)}
        # A card that is taken away or comes back is a matter of this view only, with all that is said about it.
        moved = {name for name in was.keys() ^ now.keys() if "text" in (was.get(name) or now[name])}
        differing = [name for name in {**was, **now} if was.get(name) != now.get(name) and name not in moved]
        while here := [name for name in differing if _only_moved(was.get(name), now.get(name), moved)]:
            for name in here:
                differing.remove(name)
                if name in was and name in now:
                    # A relation that lost one of many ends has nothing else to say, unless its word was changed.
                    if old.get(name) is not None:
                        changes[name] = {**old[name], "ends": [end for end in old[name]["ends"] if end not in moved]}
                else:
                    moved.add(name)
        for name in differing:
            if name not in now and name in known:
                # It is still here but was made the user's own.
                continue
            said = old.get(name, was.get(name)) if name in old or name in was else None
            if said != now.get(name) or (said is None and name in sent.get(plug, {})):
                changes[name] = said
        news = news or bool(changes.keys() - old.keys())
        if changes != kept:
            remember(known[plug], changes)
    return news


# Say whether a relation differs only because cards were taken away or came back.
def _only_moved(was: Contents | None, now: Contents | None, moved: set[str]) -> bool:
    if was is None or now is None:
        return not moved.isdisjoint((was or now)["ends"])
    if "text" in now:
        return False
    left = lambda ends: [end for end in ends if end not in moved]
    return was["label"] == now["label"] and left(was["ends"]) == left(now["ends"])


# ---- sending ----


# Say what has to go out of a group now, as lines, and note in "sent" what was said.
def lines_out(scene: Scene, group: SceneCard, sent: dict[str, Contents | None]) -> bytes:
    changes, plug = changes_in(group), group.placement_id
    if not changes and not sent:
        return b""
    known, records = scene.index(), []
    for name in {**changes, **sent}:
        card = known.get(name)
        now = contents(card) if card is not None and has_arrived(card) else None
        if name not in changes:
            # It is again as the program said before. A card that is only not shown any more says nothing.
            told = sent.pop(name)
            if now is not None and now != told:
                records += _records(plug, name, told, now, known)
            continue
        told = sent.get(name, changes[name])
        if name not in sent or told != now:
            records += _records(plug, name, told, now, known)
            sent[name] = now
    return "".join(f"{json.dumps(one)}\n" for one in records).encode()


# Say one difference as records.
def _records(plug: str, card_id: str, told: Contents | None, now: Contents | None, known: dict[str, SceneCard]) -> list[dict[str, Any]]:
    kind, name = _named(plug, card_id)
    if told == now:
        return []
    if now is None:
        return [{"edge": name, "gone": True}]
    if kind == "node":
        return [{"node": name, "attrs": _words(now["text"])}]
    records = []
    if told is None:
        # Whoever hears of the relation for the first time may not know its things either.
        for end in now["ends"]:
            what, end_name = _named(plug, end)
            about = {"name": known[end].label, "kind": "relation"} if what == "edge" else _words(known[end].note_text or "")
            records.append({"node": end_name, "attrs": about})
    if told is None or told["label"] != now["label"]:
        records.append({"edge": name, "attrs": {"name": now["label"]}})
    if told is None or told["ends"] != now["ends"]:
        gone = [end for end in (told or now)["ends"] if end not in now["ends"]]
        records += [{"edge": name, "node": _named(plug, end)[1], "gone": True} for end in gone]
        records += [{"edge": name, "node": _named(plug, end)[1], "direction": "head" if place else "tail"} for place, end in enumerate(now["ends"])]
    return records


# Say the words of a thing: its first line is its name.
def _words(text: str) -> dict[str, str]:
    name = " ".join(text.strip().split("\n")[0].split())
    return {"name": name, **({"text": text} if text != name else {})}
