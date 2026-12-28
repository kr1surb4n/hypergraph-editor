# Named relations: what they say, and which ones from the folders above also hold here. No window code here.

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from hypergraph_library import Address, Statement
from hypergraph_library.library import folders_above
from workspace_shell_dpg.class_cards import OF_CODE
from workspace_shell_dpg.flow import is_pipe, is_pipe_word, pipe_words
from workspace_shell_dpg.names import WORD_H, WORD_PAD, WORD_SIZE, relation_size, short_name, shown_words
from workspace_shell_dpg.persistence import CanvasFile
from workspace_shell_dpg.scene import Box, Scene, SceneCard, between, clip_line
from workspace_shell_dpg.sources import FILE_ID_PREFIX, source_folder
from workspace_shell_dpg.values import filled

# The word is kept at least this big on screen, but never grows more than this many times.
READABLE_WORD = 9.5
MOST_GROWTH = 3.0

# How far a tag is from its card at least, and how far it is looked for a free place.
FIRST_GAP, MOST_GAP = 24, 240
# How far to the side it may lie above and below, and how far around it other things matter.
SHIFTS = (0, 60, -60, 120, -120, 180, -180, 240, -240)
REACH = 700.0

# Words offered for a new relation, taken from the plan of this project.
COMMON_WORDS = ("implements", "depends on", "derived from", "explains", "see also")

# Give the box of a word as it is seen. Far away it shrinks less than the canvas, to stay readable.
def seen_box(box: tuple[float, float, float, float], zoom: float) -> tuple[float, float, float, float]:
    x, y, w, h = box
    needed = READABLE_WORD / (WORD_SIZE * zoom)
    # Where even the biggest word could not be read, it gets smaller again, so that it covers less.
    grow = max(1.0, needed if needed <= MOST_GROWTH else MOST_GROWTH**2 / needed)
    return (x - w * (grow - 1) / 2, y - h * (grow - 1) / 2, w * grow, h * grow)


# Say what stands on a relation. One from above also says where it was written, and a tag says what is elsewhere.
def relation_text(card: SceneCard) -> str:
    words = shown_words(card.label)
    if card.away:
        more = f" +{len(card.away) - 1}" if len(card.away) > 1 else ""
        return f"{'←' if card.subject_away else '→'} {words} · {card.away[0][2]}{more}"
    # What will run must be seen, also when it comes with the kind.
    if is_pipe(card) and not is_pipe_word(card.label):
        words = shown_words(f"{words} {pipe_words(card)}")
    # An arrow that the code asks for needs no origin: it lies between the classes that say it.
    return words if card.written_in is None or OF_CODE in card.extra else f"{words} · from {Path(card.written_in).name or card.written_in}"


# Find where a card really lives. A link counts as its original.
def address_of(folder: Path, card: SceneCard) -> Address:
    if card.proxy is not None:
        return (source_folder(folder, card.proxy), str(card.proxy["element"]))
    return (Path(folder), card.placement_id)


# Name something that a relation may join. A relation is named by its whole sentence.
def name_of_end(end: str, known: dict[str, SceneCard]) -> str:
    card = known.get(end)
    if card is None:
        return f"{end.removeprefix(FILE_ID_PREFIX)} (not found)"
    if card.ends is None:
        return short_name(card)
    first, *others = [name_of_end(one, known) for one in card.ends]
    return f"({first} — {card.label} → {', '.join(others)})"


# Read the relations of one canvas as sentences.
def statements_in(folder: Path, scene: Scene) -> list[Statement]:
    around = scene.groups_around()
    known = {card.placement_id: filled(scene, card, around) for card in scene.cards}
    found = []
    for card in scene.cards:
        if card.ends is None:
            continue
        ends, names = [], []
        for end in card.ends:
            far = scene.far.get(end)
            # What lies on another canvas has no card here; the library knows it.
            ends.append(((Path(folder) / far.canvas).resolve(), far.element) if far else address_of(folder, known[end]) if end in known else (Path(folder), end))
            names.append(far.name if far else name_of_end(end, known))
        found.append(Statement(card.placement_id, card.label, Path(folder), tuple(ends), tuple(names), goes_across(card, scene)))
    return found


# Read the relations written in all folders above. An open canvas can be given to be used instead of its file.
def statements_above(folder: Path, open_canvases: dict[Path, Scene] | None = None) -> list[Statement]:
    found = []
    for parent in folders_above(Path(folder)):
        scene = (open_canvases or {}).get(parent)
        # A canvas that cannot be read simply has nothing to say here.
        found += statements_in(parent, CanvasFile(parent).load().scene if scene is None else scene)
    return found


# Name a relation from above in a way that no card here can have.
def inherited_id(entry: Statement) -> str:
    return f"above:{entry.folder}:{entry.relation_id}"


# Say whether a relation joins things of several canvases, so that no single canvas is its home.
def goes_across(card: SceneCard, scene: Scene) -> bool:
    return card.ends is not None and any(end in scene.far for end in card.ends)


# List the relations of a canvas that join something on another one.
def statements_across(folder: Path, scene: Scene) -> list[Statement]:
    if not scene.far:
        return []
    across = {card.placement_id for card in scene.cards if goes_across(card, scene)}
    return [entry for entry in statements_in(folder, scene) if entry.relation_id in across]


# Turn the relations from above, and those that go to other canvases, into cards.
# With all ends here it is an ordinary arrow; with some of them elsewhere it is a tag that says where.
def inherited_relations(folder: Path, scene: Scene, above: list[Statement]) -> list[SceneCard]:
    above = [*above, *statements_across(folder, scene)]
    if not above:
        return []
    here: dict[Address, str] = {}
    # The original counts before a link to it, when both are here.
    for card in sorted(scene.cards, key=lambda card: card.proxy is not None):
        if not goes_across(card, scene):
            here.setdefault(address_of(folder, card), card.placement_id)
    # Count what already joins the same cards, so that words do not cover each other.
    joining = [frozenset(card.ends) for card in scene.cards if card.ends is not None]
    found, tags = [], []
    # Relations that are ends of others come first, so that those find them here.
    known = {(entry.folder, entry.relation_id) for entry in above}
    waiting, ordered = list(above), []
    while waiting:
        ready = [entry for entry in waiting if not known & set(entry.ends)] or waiting
        ordered += ready
        known -= {(entry.folder, entry.relation_id) for entry in ready}
        waiting = [entry for entry in waiting if entry not in ready]
    for entry in ordered:
        ends = tuple(dict.fromkeys(here[end] for end in entry.ends if end in here))
        away = [(place, end) for place, end in enumerate(entry.ends) if end not in here]
        # What belongs here but is gone hides the relation, as on its own canvas. A pipe never leaves its canvas.
        lost = any(end[0] == folder for _place, end in away) or (away and is_pipe_word(entry.label))
        if lost or not ends or (len(ends) < 2 and not away):
            continue
        card = SceneCard(
            placement_id=inherited_id(entry),
            x=0.0,
            y=0.0 if away else joining.count(frozenset(ends)) * (WORD_H + 4.0),
            w=0.0,
            h=0.0,
            label=entry.label,
            kind="relation",
            representation_id="relation",
            ephemeral=True,
            ends=ends,
            written_in=str(entry.folder),
            across=entry.relation_id if entry.across else None,
            away=tuple((str(end[0]), end[1], f"{end[0].name}/{entry.names[place]}") for place, end in away),
            subject_away=any(place == 0 for place, _end in away),
            places=tuple(place for place, end in enumerate(entry.ends) if end in here) if away else (),
        )
        card.w, card.h = relation_size(relation_text(card))
        if away:
            tags.append(card)
            continue
        joining.append(frozenset(ends))
        here[(entry.folder, entry.relation_id)] = card.placement_id
        found.append(card)
    if tags:
        _find_room(scene, found, tags)
    return found + tags


# Put every tag near what it belongs to, where it covers nothing. Its place counts from the middle of its cards.
def _find_room(scene: Scene, arrows: list[SceneCard], tags: list[SceneCard]) -> None:
    before, scene.inherited = scene.inherited, arrows
    try:
        with scene.seen_as("canvas"):
            placed = scene.layout()
    finally:
        scene.inherited = before
    boxes = {one.card.placement_id: (one.x, one.y, one.w, one.h) for one in placed}
    # An open group is only a frame, so a tag may lie on it.
    taken = [(one.x, one.y, one.w, one.h) for one in placed if one.card.members is None or one.card.collapsed]
    for tag in tags:
        around = [boxes[end] for end in tag.ends if end in boxes]
        if not around:
            continue
        left, top = min(box[0] for box in around), min(box[1] for box in around)
        wide, high = max(box[0] + box[2] for box in around) - left, max(box[1] + box[3] for box in around) - top
        # What is far away can neither be covered nor crossed.
        near = tuple(
            one for one in taken
            if one[0] < left + wide + REACH and left - REACH < one[0] + one[2] and one[1] < top + high + REACH and top - REACH < one[1] + one[3]
        )
        x, y = _free_beside((left, top, wide, high), tag.w, tag.h, near)
        taken.append((x, y, tag.w, tag.h))
        centre_x, centre_y = between(around)
        tag.x, tag.y = x + tag.w / 2 - centre_x, y + tag.h / 2 - centre_y


# Find the nearest place beside a box that is free. Best is one that a new window shows and whose line crosses nothing.
# Most tags stay where they were after a step, so the last answers are remembered.
@lru_cache(maxsize=2048)
def _free_beside(box: Box, tag_w: float, tag_h: float, taken: tuple[Box, ...]) -> tuple[float, float]:
    left, top, wide, high = box
    centre, level, middle = (left + wide / 2, top + high / 2), top + (high - tag_h) / 2, left + (wide - tag_w) / 2
    near = [one for one in taken if one != box]
    second: tuple[float, float] | None = None
    third: tuple[float, float] | None = None
    for gap in range(FIRST_GAP, MOST_GAP, 12):
        rows = [(middle + shift, y) for shift in SHIFTS for y in (top + high + gap, top - gap - tag_h)]
        for x, y in [(left + wide + gap, level), *rows, (left - gap - tag_w, level)]:
            if any(x < a + w and a < x + tag_w and y < b + h and b < y + tag_h for a, b, w, h in near):
                continue
            third = third or (x, y)
            line = (*centre, x + tag_w / 2, y + tag_h / 2)
            if any(clip_line(line, (a, b, a + w, b + h)) for a, b, w, h in near):
                continue
            # A canvas that was just opened begins at zero, but what lies outside of it has its tags there too.
            if (x >= 0 or left < 0) and (y >= 0 or top < 0):
                return (x, y)
            second = second or (x, y)
    return second or third or (left + wide + FIRST_GAP, level)
