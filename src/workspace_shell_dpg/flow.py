# Finds out which cards are connected by pipes and in which order they pass things on. No processes and no window code here.

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Callable, Iterable

from workspace_shell_dpg.relations import short_name
from workspace_shell_dpg.scene import Scene, SceneCard, has_arrived

# The word that makes a relation a pipe.
PIPE = "|"


class NotAFlow(ValueError):
    # Says in plain words why connected cards cannot run together.
    pass


@dataclass(frozen=True)
class Flow:
    # What runs together, senders before their readers, and who sends to whom. An arrow with a filter runs like a card.
    names: tuple[str, ...]
    readers: dict[str, tuple[str, ...]]


# Say whether a relation carries output from card to card. More words after the sign are a filter.
def is_pipe(card: SceneCard) -> bool:
    words = card.label.strip()
    # What a program named must not become a command that the next Run starts.
    if has_arrived(card):
        return False
    return card.ends is not None and words.startswith(PIPE) and not words.startswith(PIPE * 2)


# Give the command that stands on a pipe as a filter, or nothing for a plain one.
def filter_of(pipe: SceneCard) -> str:
    return pipe.label.strip().removeprefix(PIPE).strip()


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
# The given function says why a card cannot take part, told whether others send to it.
def flow_of(scene: Scene, name: str, problem: Callable[[SceneCard, bool], str | None]) -> Flow:
    found, pipes = connected(pipes_of(scene), name)
    known = scene.index()
    fed = {end for pipe in pipes for end in pipe.ends[1:]}
    for one in sorted(found):
        reason = problem(known[one], one in fed) if one in known else f"“{one}” is not here"
        if reason is not None:
            raise NotAFlow(reason)
    readers: dict[str, list[str]] = defaultdict(list)
    done: set[tuple[str, str, str]] = set()
    for pipe in pipes:
        (sender, *others), words = pipe.ends, filter_of(pipe)
        # A second arrow of the same kind between the same cards adds nothing.
        others = [one for one in others if (sender, words, one) not in done]
        done.update((sender, words, one) for one in others)
        if words and others:
            readers[sender].append(pipe.placement_id)
            readers[pipe.placement_id] = others
        else:
            readers[sender] += others
    found |= readers.keys()
    order = _in_order(found, readers)
    circle = _circle(found - set(order), readers)
    if circle:
        circle = [one for one in circle if known[one].ends is None]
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
