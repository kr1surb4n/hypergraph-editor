# Finds out which cards are connected by pipes and in which order they pass things on. No processes and no window code here.

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Callable, Iterable

from workspace_shell_dpg.relations import short_name
from workspace_shell_dpg.scene import Scene, SceneCard

# The word that makes a relation a pipe.
PIPE = "|"


class NotAFlow(ValueError):
    # Says in plain words why connected cards cannot run together.
    pass


@dataclass(frozen=True)
class Flow:
    # The cards that run together, senders before their readers, and who sends to whom.
    names: tuple[str, ...]
    readers: dict[str, tuple[str, ...]]


# Say whether a relation carries output from card to card. More words after the sign are a filter.
def is_pipe(card: SceneCard) -> bool:
    words = card.label.strip()
    return card.ends is not None and words.startswith(PIPE) and not words.startswith(PIPE * 2)


# List the pipes that are shown on a canvas, also those written in the folders above.
def pipes_of(scene: Scene) -> list[SceneCard]:
    return [card for card in scene.everything() if is_pipe(card)]


# Find everything that is connected to a card, in either direction, and the pipes between.
def connected(pipes: Iterable[SceneCard], name: str) -> tuple[set[str], list[SceneCard]]:
    found, used, waiting = {name}, [], list(pipes)
    # Look again as long as something was added, because a pipe may touch what was found later.
    while touching := [pipe for pipe in waiting if not found.isdisjoint(pipe.ends)]:
        used += touching
        found.update(end for pipe in touching for end in pipe.ends)
        waiting = [pipe for pipe in waiting if pipe not in touching]
    return found, used


# Work out the flow a card belongs to. A card without pipes is a flow of its own.
def flow_of(scene: Scene, name: str, can_run: Callable[[SceneCard], bool]) -> Flow:
    found, pipes = connected(pipes_of(scene), name)
    known = {card.placement_id: card for card in scene.everything()}
    for pipe in pipes:
        if pipe.label.strip() != PIPE:
            raise NotAFlow(f"The arrow “{pipe.label.strip()}” has a filter, and these do not work yet. Put the filter on a card in between.")
    for one in sorted(found):
        if one not in known or not can_run(known[one]):
            title = short_name(known[one]) if one in known else one
            raise NotAFlow(f"“{title}” cannot be part of a pipe yet. Only scripts and commands of this canvas can.")
    readers: dict[str, list[str]] = defaultdict(list)
    for pipe in pipes:
        sender, *others = pipe.ends
        # A second arrow between the same cards adds nothing.
        readers[sender] += [one for one in others if one not in readers[sender]]
    order = _in_order(found, readers)
    circle = _circle(found - set(order), readers)
    if circle:
        names = " → ".join(f"“{short_name(known[one])}”" for one in (*circle, circle[0]))
        raise NotAFlow(f"These cards send in a circle: {names}. Remove one arrow.")
    return Flow(tuple(order), {sender: tuple(others) for sender, others in readers.items()})


# Put senders before their readers. What is in a circle, or behind one, is left out.
def _in_order(names: set[str], readers: dict[str, list[str]]) -> list[str]:
    waits = {name: sum(name in others for others in readers.values()) for name in names}
    ready, order = sorted(name for name in names if not waits[name]), []
    while ready:
        name = ready.pop(0)
        order.append(name)
        for reader in readers.get(name, ()):
            waits[reader] -= 1
            if not waits[reader]:
                ready.append(reader)
    return order


# Find one circle among cards that all have a sender among them.
def _circle(names: set[str], readers: dict[str, list[str]]) -> list[str]:
    if not names:
        return []
    # Walk against the arrows until a card comes up twice; what lies between is the circle.
    walked = [min(names)]
    while True:
        before = min(name for name in names if walked[-1] in readers.get(name, ()))
        if before in walked:
            return walked[walked.index(before) :][::-1]
        walked.append(before)
