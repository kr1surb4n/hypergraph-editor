# Gives everything in a hypergraph a place in space: what is joined pulls, everything else pushes. It needs no other package.

from __future__ import annotations

import json
import math
import random
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path

from hypergraph_library.whole import Whole

Place = tuple[float, float, float]

# So many things and relations together are arranged; more would take long and show nothing.
MOST = 3000
# How far things that are joined like to be apart.
LONG = 1.0
# How strongly everything pushes.
PUSH = 3.0
# With so many others each one compares itself at a time. Always other ones, so that in the end all count.
OTHERS = 10
# How much is worked out in all, and the fewest and most rounds.
WORK, LEAST_ROUNDS, MOST_ROUNDS = 450_000, 90, 400


# Say which relations and groups need a place of their own: a line between two things is enough for the others.
def knots(whole: Whole) -> set[str]:
    joined = {end for edge in whole.edges.values() for end in edge.ends if end in whole.edges}
    return {name for name, edge in whole.edges.items() if len(edge.ends) != 2 or edge.kind != "relation" or name in joined}


# Keep only those that are joined most, and what joins them.
def most_joined(whole: Whole, most: int = MOST) -> Whole:
    if len(whole.things) + len(whole.edges) <= most:
        return whole
    counts = Counter(end for edge in whole.edges.values() for end in edge.ends)
    # Half of the room belongs to the things. Going by name makes it the same every time.
    kept = set(sorted(whole.things, key=lambda name: (-counts[name], name))[: max(1, most // 2)])
    edges, room = {}, most - len(kept)
    waiting = dict(whole.edges)
    # A relation comes when all it joins is there; those on other relations come after them.
    while room > 0:
        ready = [name for name, edge in waiting.items() if all(end in kept or end in edges for end in edge.ends)][:room]
        if not ready:
            break
        for name in ready:
            edges[name] = waiting.pop(name)
        room -= len(ready)
    return Whole({name: whole.things[name] for name in whole.things if name in kept}, edges, whole.damaged)


# Give every thing, and every relation that needs one, its place. Known places are where it begins.
def arrange(whole: Whole, before: Mapping[str, Sequence[float]] | None = None) -> dict[str, Place]:
    before, own = before or {}, knots(whole)
    names = sorted({*whole.things, *own})
    if not names:
        return {}
    number = {name: place for place, name in enumerate(names)}
    # A relation with a knot pulls each end to it; the others pull their two ends to each other.
    springs = []
    for name, edge in whole.edges.items():
        ends = [number[end] for end in edge.ends if end in number]
        springs += [(number[name], end) for end in ends] if name in own else [(ends[0], ends[1])] if len(ends) == 2 else []
    chance, count = random.Random(0), len(names)
    size = LONG * count ** (1 / 3)
    points = _begin(names, before, springs, number, size, chance)
    known = sum(name in before for name in names) / count
    rounds, heat = max(LEAST_ROUNDS, min(MOST_ROUNDS, WORK // count)), size * 0.3
    # When most of it has its place already, only the new things look for theirs, and the others make a little room.
    ease = [0.02 if name in before and known > 0.5 else 1.0 for name in names]
    pulled = Counter(one for spring in springs for one in spring)
    for step in range(rounds):
        _one_round(points, springs, pulled, heat * (1 - step / rounds) ** 1.5 + 0.01, ease, chance)
    for _ in range(12):
        if not _push_apart(points, LONG * 0.6):
            break
    # The middle of everything is the middle of the space.
    middle = [sum(point[axis] for point in points) / count for axis in range(3)]
    if known > 0.5:
        middle = [0.0, 0.0, 0.0]
    return {name: tuple(round(value - shift, 4) for value, shift in zip(point, middle)) for name, point in zip(names, points)}


# Put everything somewhere to begin with: where it was, beside something it is joined with, or anywhere.
def _begin(names: list[str], before: Mapping[str, Sequence[float]], springs: list[tuple[int, int]], number: dict[str, int], size: float, chance: random.Random) -> list[list[float]]:
    points: list[list[float] | None] = [[float(one) for one in before[name]] if name in before else None for name in names]
    beside: dict[int, list[int]] = {}
    for one, other in springs:
        beside.setdefault(one, []).append(other)
        beside.setdefault(other, []).append(one)
    # Walk from what has a place to what is joined with it, so that nets are not tangled from the start.
    waiting = [place for place, point in enumerate(points) if point is not None]
    for start in range(len(names)):
        if points[start] is None and not waiting:
            points[start] = [chance.gauss(0, size / 2) for _ in range(3)]
            waiting = [start]
        while waiting:
            following = []
            for one in waiting:
                for other in beside.get(one, ()):
                    if points[other] is None:
                        points[other] = [value + chance.gauss(0, LONG) for value in points[one]]
                        following.append(other)
            waiting = following
        if points[start] is None:
            points[start] = [chance.gauss(0, size / 2) for _ in range(3)]
    return points


# Let everything pull and push once, and move each thing by at most the heat.
def _one_round(points: list[list[float]], springs: list[tuple[int, int]], pulled: Counter, heat: float, ease: list[float], chance: random.Random) -> None:
    count = len(points)
    moves = [[0.0, 0.0, 0.0] for _ in points]
    # Each looks at a few others and lets them stand for all.
    others = min(OTHERS, count - 1)
    if others:
        weight = PUSH * (count - 1) / others
        shifts = chance.sample(range(1, count), others)
        for shift in shifts:
            for one in range(count):
                x, y, z = points[one]
                other = points[one - shift]
                dx, dy, dz = x - other[0], y - other[1], z - other[2]
                near = dx * dx + dy * dy + dz * dz + 0.01
                # Far away it hardly counts, and very near it must not explode.
                force = weight / (near * math.sqrt(near)) if near > 0.25 else weight * 8
                move = moves[one]
                move[0] += dx * force
                move[1] += dy * force
                move[2] += dz * force
    for one, other in springs:
        a, b = points[one], points[other]
        dx, dy, dz = a[0] - b[0], a[1] - b[1], a[2] - b[2]
        long = math.sqrt(dx * dx + dy * dy + dz * dz)
        for at, sign in ((one, -1.0), (other, 1.0)):
            # What stands in very many relations must not be torn about by all of them.
            force = sign * long / LONG / math.sqrt(pulled[at])
            move = moves[at]
            move[0] += dx * force
            move[1] += dy * force
            move[2] += dz * force
    # A weak pull to the middle keeps nets together that nothing joins.
    inward = 0.4 / max(1.0, count ** (1 / 3))
    for point, move, own in zip(points, moves, ease):
        x, y, z = (move[axis] - point[axis] * inward for axis in range(3))
        long = math.sqrt(x * x + y * y + z * z)
        share = own * min(heat, long * 0.2) / long if long else 0.0
        point[0] += x * share
        point[1] += y * share
        point[2] += z * share


# Push things apart that are nearer than this. Say whether there were any.
def _push_apart(points: list[list[float]], least: float) -> bool:
    boxes: dict[tuple[int, int, int], list[int]] = {}
    for number, point in enumerate(points):
        boxes.setdefault((math.floor(point[0] / least), math.floor(point[1] / least), math.floor(point[2] / least)), []).append(number)
    around = [(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1)]
    moved = False
    for (x, y, z), inside in boxes.items():
        near = [one for dx, dy, dz in around for one in boxes.get((x + dx, y + dy, z + dz), ())]
        for one in inside:
            for other in near:
                if other <= one:
                    continue
                a, b = points[one], points[other]
                apart = math.dist(a, b)
                if apart >= least:
                    continue
                moved = True
                # Two at the very same point go apart along a way that depends on their numbers only.
                way = [(p - q) / apart for p, q in zip(a, b)] if apart > 1e-6 else [math.sin(one + 1), math.cos(other + 1), 0.5]
                push = (least - apart) / 2 + 0.01
                for axis in range(3):
                    a[axis] += way[axis] * push
                    b[axis] -= way[axis] * push
    return moved


# Read a hypergraph as text and say all places as text, for a program that does not want to wait.
def run() -> int:
    asked = json.load(sys.stdin)
    whole = Whole.from_record(asked["whole"])
    if asked.get("below"):
        whole = whole.with_below(Path(asked["below"]))
    shown = most_joined(whole)
    left_out = len(whole.things) + len(whole.edges) - len(shown.things) - len(shown.edges)
    json.dump({"whole": shown.as_record(), "places": arrange(shown, asked.get("before")), "left_out": left_out}, sys.stdout)
    return 0


# Run when it is started as a program.
if __name__ == "__main__":
    raise SystemExit(run())
