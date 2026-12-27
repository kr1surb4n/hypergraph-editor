# Arranges relations as a graph that reads from left to right. It knows only names and sizes, nothing of cards or windows.

from __future__ import annotations

from collections import defaultdict

# Space between two columns, between things in one column, and between nets that have nothing in common.
COLUMN_GAP = 60.0
ROW_GAP = 24.0
NET_GAP = 60.0

# Room kept free where a long arrow passes a column.
PASSAGE = 8.0

# A net that would need more passages than this is a tangle in which they help nobody and only cost time.
MOST_PASSAGES = 3000

# How often the order in the columns is improved.
SWEEPS = 8

Size = tuple[float, float]


# Give every thing and every word a place (its top left corner). Ends name what a relation joins, its subject first.
def arrange(ends: dict[str, tuple[str, ...]], sizes: dict[str, Size]) -> dict[str, tuple[float, float]]:
    nets = [_arrange_net(net, ends, sizes) for net in _nets(ends, sizes)]
    # Bigger nets come first; equal ones keep their order by name.
    nets.sort(key=lambda net: -len(net[0]))
    # Fill rows like words on a page that is somewhat wider than high.
    area = sum((wide + NET_GAP) * (tall + NET_GAP) for _places, wide, tall in nets)
    page = max([(area * 1.6) ** 0.5, *(wide for _places, wide, _tall in nets)])
    found: dict[str, tuple[float, float]] = {}
    left = top = row = 0.0
    for places, wide, tall in nets:
        if left and left + wide > page:
            left, top, row = 0.0, top + row + NET_GAP, 0.0
        found |= {name: (x + left, y + top) for name, (x, y) in places.items()}
        left, row = left + wide + NET_GAP, max(row, tall)
    return found


# Split everything into nets that have nothing to do with each other.
def _nets(ends: dict[str, tuple[str, ...]], sizes: dict[str, Size]) -> list[list[str]]:
    beside = defaultdict(set)
    for word, names in ends.items():
        for name in names:
            beside[word].add(name)
            beside[name].add(word)
    nets, seen = [], set()
    # Going by name makes the picture independent of the order in which things were made.
    for start in sorted(sizes):
        if start in seen:
            continue
        seen.add(start)
        net, waiting = [], [start]
        while waiting:
            name = waiting.pop()
            net.append(name)
            fresh = beside[name] - seen
            seen |= fresh
            waiting += fresh
        nets.append(sorted(net))
    return nets


# Say how many relations a relation is built on, one on top of the other.
def _depths(words: list[str], ends: dict[str, tuple[str, ...]]) -> dict[str, int]:
    depths: dict[str, int] = {}
    waiting = list(words)
    while waiting:
        ready = [word for word in waiting if all(name in depths or name not in ends for name in ends[word])]
        for word in ready:
            depths[word] = 1 + max((depths.get(name, 0) for name in ends[word]), default=0)
        waiting = [word for word in waiting if word not in depths]
        # The caller keeps circles out; this only makes sure that a mistake there cannot hang the window.
        if not ready:
            depths |= dict.fromkeys(waiting, 0)
            break
    return depths


# Give every member of a net a column, so that arrows run from left to right.
def _columns(net: list[str], ends: dict[str, tuple[str, ...]]) -> tuple[dict[str, int], list[tuple[str, str]]]:
    after: dict[str, set[str]] = defaultdict(set)
    before: dict[str, set[str]] = defaultdict(set)
    column = dict.fromkeys(net, 0)

    # Say whether arrows lead from one member to another. Columns grow along arrows, so most of the net is skipped.
    def leads(start: str, goal: str) -> bool:
        waiting, seen = [start], {start}
        while waiting:
            name = waiting.pop()
            if name == goal:
                return True
            fresh = {one for one in after[name] if one not in seen and column[one] <= column[goal]}
            seen |= fresh
            waiting += fresh
        return False

    # Add an arrow and push everything behind it to the right as far as needed.
    def join(left: str, right: str) -> None:
        after[left].add(right)
        before[right].add(left)
        waiting = [left]
        while waiting:
            name = waiting.pop()
            for one in after[name]:
                if column[one] <= column[name]:
                    column[one] = column[name] + 1
                    waiting.append(one)

    words = [name for name in net if name in ends]
    depths = _depths(words, ends)
    # Inner relations first, so that nothing hangs on a word before it gets its own ends.
    for word in sorted(words, key=lambda name: (depths[name], name)):
        subject, *others = ends[word]
        # In a circle something has to run backwards: what already lies before the subject stays on the left.
        earlier = [name for name in others if leads(name, subject)]
        later = [name for name in others if name not in earlier]
        lefts, rights = ([subject, *earlier], later) if later or not earlier else (earlier, [subject])
        for name in lefts:
            join(name, word)
        for name in rights:
            join(word, name)
    # Whatever nothing points at moves right, next to the first thing it leads to.
    for name in net:
        if not before[name] and after[name]:
            column[name] = min(column[one] for one in after[name]) - 1
    return column, [(left, right) for left in net for right in sorted(after[left])]


# Arrange one net. Give back the places, and how wide and tall the net is.
def _arrange_net(
    net: list[str], ends: dict[str, tuple[str, ...]], sizes: dict[str, Size]
) -> tuple[dict[str, tuple[float, float]], float, float]:
    column, arrows = _columns(net, ends)
    columns: dict[int, list] = defaultdict(list)
    for name in net:
        columns[column[name]].append(name)
    lefts: dict = defaultdict(list)
    rights: dict = defaultdict(list)
    height: dict = {name: sizes[name][1] for name in net}
    # An arrow over several columns keeps a free passage in each, so it crosses fewer cards.
    tangled = sum(column[goal] - column[start] - 1 for start, goal in arrows) > MOST_PASSAGES
    for start, goal in arrows:
        last = start
        for number in range(column[start] + 1, column[goal]) if not tangled else ():
            passage = (start, goal, number)
            height[passage] = PASSAGE
            columns[number].append(passage)
            rights[last].append(passage)
            lefts[passage].append(last)
            last = passage
        rights[last].append(goal)
        lefts[goal].append(last)

    order = sorted(columns)
    middle: dict = {}
    # Begin with everything stacked in its column.
    for number in order:
        _stack(columns[number], dict.fromkeys(columns[number], 0.0), height, middle)
    # Then pull everything towards its neighbours, going right and left in turn.
    for sweep in range(SWEEPS):
        forward = sweep % 2 == 0
        for number in order if forward else reversed(order):
            wanted = {}
            for name in columns[number]:
                near = (lefts[name] if forward else rights[name]) or lefts[name] or rights[name]
                wanted[name] = sum(middle[one] for one in near) / len(near) if near else middle[name]
            # Sorting keeps the order of equals, so the result is always the same.
            columns[number].sort(key=wanted.__getitem__)
            _stack(columns[number], wanted, height, middle)
    # At the end both sides count, without changing the order any more.
    for number in order:
        wanted = {}
        for name in columns[number]:
            near = [*lefts[name], *rights[name]]
            wanted[name] = sum(middle[one] for one in near) / len(near) if near else middle[name]
        _stack(columns[number], wanted, height, middle)

    top = min(middle[name] - height[name] / 2 for name in net)
    bottom = max(middle[name] + height[name] / 2 for name in net)
    places, left = {}, 0.0
    for number in order:
        names = [name for name in columns[number] if name in column]
        wide = max((sizes[name][0] for name in names), default=0.0)
        for name in names:
            places[name] = (left + (wide - sizes[name][0]) / 2, middle[name] - height[name] / 2 - top)
        left += wide + COLUMN_GAP
    return places, left - COLUMN_GAP, bottom - top


# Put the members of one column as near as possible to where they want to be, in their order and without overlap.
def _stack(names: list, wanted: dict, height: dict, middle: dict) -> None:
    # Without the room that lies between them, "in order" means "never smaller than the one before".
    offsets, room, last = [], 0.0, None
    for name in names:
        room += (height[last] + height[name]) / 2 + ROW_GAP if last is not None else 0.0
        offsets.append(room)
        last = name
    # Members that would overlap join a block, which goes to the average of their wishes.
    blocks: list[list[float]] = []
    for name, offset in zip(names, offsets):
        blocks.append([wanted[name] - offset, 1])
        while len(blocks) > 1 and blocks[-2][0] > blocks[-1][0]:
            value, count = blocks.pop()
            earlier = blocks[-1]
            earlier[0] = (earlier[0] * earlier[1] + value * count) / (earlier[1] + count)
            earlier[1] += count
    places = [value for value, count in blocks for _one in range(count)]
    for name, offset, place in zip(names, offsets, places):
        middle[name] = place + offset
