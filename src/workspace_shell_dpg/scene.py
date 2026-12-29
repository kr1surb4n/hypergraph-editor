# UI-free scene records for renderable cards, selection, and transient drag/resize previews.

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any

from hypergraph_library import Kind, Thing
from workspace_shell_dpg.graph import arrange

if TYPE_CHECKING:
    from workspace_shell_dpg.saved_views import SavedView


# Space between an open group's frame and its members, and the height of the frame's title.
GROUP_PAD = 16.0
GROUP_TITLE_H = 26.0

# The height at which a name has its normal size. Everything not listed is like a file card.
_FILE_HEIGHT = 80.0
_NAME_HEIGHTS = {"note": 120.0, "command": 130.0, "pieces": 220.0, "portal": 300.0}
# A name on a card takes this much height at its normal size.
NAME_H = 26.0

# The looks that show words of their own below the name. Their letters change only when the user says so.
# Three of them show numbers from what a program said, and together with its words they are what a program can look like.
METER_LOOKS = ("number", "bars", "curve")
RUN_LOOKS = ("output", *METER_LOOKS)
# These show what is in a file: in the way that fits it, as plain text, or as bytes.
FILE_LOOKS = ("preview", "rendered", "own", "text", "bytes")
_WORDY_LOOKS = {"virtual_note", "pieces", "class", *FILE_LOOKS, "properties", "properties_raw", *RUN_LOOKS}

# One step bigger, and how small and how big letters can get.
LETTER_STEP = 1.25
LEAST_LETTERS, MOST_LETTERS = 0.5, 10.0
# The size of what is inside an open group at which its name has its normal size.
_GROUP_INSIDE = (420.0, 300.0)


# In the graph all things have the same size, because sizes belong to the canvas.
GRAPH_W, GRAPH_H = 180.0, 80.0

Box = tuple[float, float, float, float]


# Say how many times bigger than normal the name of an open group is. The tighter side decides, so it always fits.
def _frame_scale(box: tuple[float, float], w: float, h: float) -> float:
    return max(1.0, min(w / box[0], h / box[1]))


@dataclass
class SceneCard:
    # Store the committed world-space placement and display data for one card.
    placement_id: str
    x: float
    y: float
    w: float
    h: float
    label: str = ""
    kind: str = ""
    selected: bool = False
    # How high the card lies; inside a group this counts from the group's own level.
    z: int = 0
    # Remember which representation draws this card; "fallback" is the plain generic card look.
    representation_id: str = "fallback"
    # Mark helper objects that are never written to disk; durable virtual notes leave this False.
    ephemeral: bool = False
    # Keep the note body of a virtual note; this text is saved for durable notes only.
    note_text: str = ""
    # Remember the file-backed source path for cards that point into the opened folder; None for virtual notes and canvas-local cards.
    source_path: str | None = None
    # Store portal metadata for runtime placeholder portals; None for ordinary cards.
    portal: dict[str, Any] | None = None
    # Keep a card the user chose not to see.
    hidden: bool = False
    # Name the cards inside a group; None for everything that is not a group.
    members: tuple[str, ...] | None = None
    # Name the cards a relation joins, its subject first; None for everything that is not a relation.
    ends: tuple[str, ...] | None = None
    # Name the folder above in which this relation was written; None for relations written here.
    written_in: str | None = None
    # Of a relation that joins things of several canvases: its id in the library of that folder. It can be changed from each.
    across: str | None = None
    # The things it joins that are not here, each as (folder, id there, name to show). Such a relation is only a tag.
    away: tuple[tuple[str, str, str], ...] = ()
    # Say whether the subject of the relation is one of those.
    subject_away: bool = False
    # Of a tag: the place that each end here has in the whole relation.
    places: tuple[int, ...] = ()
    # What all arrows with this word have in common, or None. Looked up each time and never saved.
    arrow: Kind | None = field(default=None, compare=False)
    # Say whether a group is folded up into one card.
    collapsed: bool = False
    # Say where a linked card gets its data from; None for cards that live here.
    proxy: dict[str, Any] | None = None
    # Mark a card whose file or source cannot be found right now.
    missing: bool = False
    # For a Unix link: what is written in it. Read from the disk each time and never saved.
    leads_to: str | None = None
    # Remember which file on disk this card was, so a renamed file can be followed.
    file_id: str | None = None
    # Remember where a real copy came from.
    origin: dict[str, Any] | None = None
    # Remember where the user dragged the card in the graph; for a relation, how far from its natural place.
    graph: tuple[float, float] | None = None
    # For a group: the values it carries for what is inside.
    values: dict[str, str] | None = None
    # For a script: run it again after this many seconds, once somebody has started it.
    every: float | None = None
    # How many times bigger than normal the user made the letters.
    letters: float = 1.0
    # Carry saved fields this version does not know, so newer data survives.
    extra: dict[str, Any] = field(default_factory=dict)


# Under these names a card remembers that it was made from the lines of a program, and a group that it waits for lines.
ARRIVED, PLUG = "arrived", "plug"
# On the card of a thing that another program wrote. The card is only a view: without it the thing and its relations are still there.
WRITTEN = "written"


# Say whether a card was made from the lines of a program, which then decides about its words.
def has_arrived(card: SceneCard) -> bool:
    return isinstance(card.extra.get(ARRIVED), dict)


# Say whether the program of a card does not speak of it any more.
def gone_in(card: SceneCard) -> bool:
    return has_arrived(card) and card.extra[ARRIVED].get("gone") is True


# Say which page, sheet or table of its file a card shows.
def part_wanted(card: SceneCard) -> int:
    part = card.extra.get("part")
    return part if isinstance(part, int) and part > 0 else 1


# Say whether what a card shows scrolls.
def scrolls(card: SceneCard) -> bool:
    return card.extra.get("scrolls") is True and may_scroll(card)


# Say whether a card shows something that can scroll: words of a file, or a note.
def may_scroll(card: SceneCard) -> bool:
    return (card.kind == "file" and card.representation_id in FILE_LOOKS) or (card.kind == "folder" and card.representation_id == "own") or (card.kind == "note" and card.representation_id == "virtual_note")


# The look of a portal that is only a link to another canvas.
CANVAS_LINK = "canvas_link"


# Say whether a card is a link that leads to another canvas.
def is_canvas_link(card: Any) -> bool:
    return getattr(card, "kind", None) == "portal" and getattr(card, "representation_id", None) == CANVAS_LINK


# Say whether a card shows words of its own below its name.
def has_contents(card: SceneCard) -> bool:
    return card.members is None and card.portal is None and card.representation_id in _WORDY_LOOKS


# Say how many times bigger than normal the name of a card is. The height decides; the width only cuts the name.
def name_scale(card: SceneCard, w: float, h: float) -> float:
    if card.members is not None and not card.collapsed:
        # The frame is as high as its inside and its title together, and the title depends on the letters.
        return card.letters * _frame_scale((_GROUP_INSIDE[0], _GROUP_INSIDE[1] + GROUP_TITLE_H * card.letters), w, h)
    # A link is a small card like a file, though it is kept as a portal.
    link = is_canvas_link(card)
    grown = max(1.0, h / (_FILE_HEIGHT if link else _NAME_HEIGHTS.get(card.kind, _FILE_HEIGHT)))
    # Above contents the name grows more slowly, because a tall card is there for its contents.
    if has_contents(card) or (card.portal is not None and not link):
        return grown**0.5
    if card.representation_id == "image":
        grown = grown**0.5
    # Where the name is all there is to read, the user sizes the name. It never gets higher than the card.
    return min(grown * card.letters, max(1.0, h / NAME_H))


# Find where a line from the middle of a box to a point leaves the box, or None when the point is inside.
def edge_point(box: tuple[float, float, float, float], x: float, y: float) -> tuple[float, float] | None:
    left, top, w, h = box
    mid_x, mid_y = left + w / 2, top + h / 2
    # How many times the distance to the edge the point is away; the nearer edge decides.
    reach = max(abs(x - mid_x) / max(w / 2, 1e-9), abs(y - mid_y) / max(h / 2, 1e-9))
    return (mid_x + (x - mid_x) / reach, mid_y + (y - mid_y) / reach) if reach > 1 else None


# Keep the part of a line that lies in a rectangle, or None when no part does.
def clip_line(line: Box, clip: Box) -> Box | None:
    x1, y1, x2, y2 = line
    dx, dy = x2 - x1, y2 - y1
    # Walk along the line from 0 to 1 and move both ends in at each side of the rectangle.
    start, end = 0.0, 1.0
    for step, room in ((-dx, x1 - clip[0]), (dx, clip[2] - x1), (-dy, y1 - clip[1]), (dy, clip[3] - y1)):
        if step == 0:
            if room < 0:
                return None
        elif step < 0:
            start = max(start, room / step)
        else:
            end = min(end, room / step)
    return (x1 + start * dx, y1 + start * dy, x1 + end * dx, y1 + end * dy) if start < end else None


# Find the natural place for the word of a relation: in the middle of what it joins.
def between(boxes: list[tuple[float, float, float, float]]) -> tuple[float, float]:
    points = [(x + w / 2, y + h / 2) for x, y, w, h in boxes]
    if len(boxes) == 2:
        # Between two cards the gap counts, or a big card would swallow the word.
        edges = (edge_point(boxes[0], *points[1]), edge_point(boxes[1], *points[0]))
        if None not in edges:
            points = edges
    count = max(1, len(points))
    return (sum(x for x, _y in points) / count, sum(y for _x, y in points) / count)


@dataclass(frozen=True)
class Placed:
    # One visible card with the place it is drawn at right now.
    card: SceneCard
    x: float
    y: float
    w: float
    h: float


@dataclass
class Scene:
    # Hold the cards to render and any transient preview state for interactions.
    cards: list[SceneCard] = field(default_factory=list)
    # Keep saved cards whose file is gone, so their place comes back when the file does.
    parked: list[SceneCard] = field(default_factory=list)
    # Hold relations written in folders above. They are shown here but never saved or changed here.
    inherited: list[SceneCard] = field(default_factory=list)
    # What relations of this canvas join on other canvases: the entries of the library by their ids.
    far: dict[str, Thing] = field(default_factory=dict)
    # Remember in which order cards were chosen, because a relation starts at the first one.
    picked: list[str] = field(default_factory=list, repr=False)
    # Name the cards whose real files may be changed. Never saved, so every canvas opens locked.
    unlocked: set[str] = field(default_factory=set)
    # Say how the cards are shown: on the "canvas", as a "graph", a "list" or a "table". Never saved.
    perspective: str = "canvas"
    # The view that decides what is shown and how, or None for everything. It belongs to the window and is never saved here.
    view: SavedView | None = None
    # The note that is being written stays in sight, whatever its words are by now.
    writing_on: str | None = None
    # Name the group whose inside is all that is shown, or None for the whole canvas. Never saved.
    focus: str | None = None
    # What the disk says about files, as size and time of the last change. Only the table asks for it.
    facts: dict[str, tuple[int | None, float]] = field(default_factory=dict, repr=False, compare=False)
    # The column by which the table is sorted, and whether it is turned round. Never saved.
    sorting: tuple[str, bool] = ("name", False)
    # The last automatic arrangement of the graph, and what it was made for.
    _graph_memory: tuple[Any, dict[str, Box]] = field(default=((), {}), init=False, repr=False, compare=False)
    _drag_preview: dict[str, tuple[float, float]] = field(default_factory=dict, init=False, repr=False)
    _resize_preview: dict[str, tuple[float, float]] = field(default_factory=dict, init=False, repr=False)

    # Do something as if another perspective was shown, of the whole canvas or of one group. No view leaves anything out.
    @contextmanager
    def seen_as(self, perspective: str, focus: str | None = None) -> Iterator[None]:
        shown = (self.perspective, self.focus, self.view)
        self.perspective, self.focus, self.view = perspective, focus, None
        try:
            yield
        finally:
            self.perspective, self.focus, self.view = shown

    # Name the cards that fit the view, or None when it leaves nothing out.
    def in_view(self) -> set[str] | None:
        if self.view is None or not self.view.chooses:
            return None
        # Views are built on scenes, so they can only be asked for when they are needed.
        from workspace_shell_dpg.saved_views import fitting

        return fitting(self, self.view) | ({self.writing_on} if self.writing_on else set())

    # Name everything inside the group that is shown, with the relations in it, or None when all is shown.
    def in_focus(self) -> set[str] | None:
        if self.focus is None:
            return None
        inside = set(self.with_members([self.focus])) - {self.focus}
        waiting = [card for card in self.everything() if card.ends]
        # A relation is inside when all its ends are, and those can be relations too.
        while ready := [card for card in waiting if inside.issuperset(card.ends)]:
            inside |= {card.placement_id for card in ready}
            waiting = [card for card in waiting if card.placement_id not in inside]
        return inside

    # Record a temporary drag offset for a card without changing its committed position.
    def set_drag_preview(self, placement_id: str, dx: float, dy: float) -> None:
        self._drag_preview[placement_id] = (dx, dy)

    # Remove any temporary drag offset for a card.
    def clear_drag_preview(self, placement_id: str | None = None) -> None:
        if placement_id is None:
            self._drag_preview.clear()
        else:
            self._drag_preview.pop(placement_id, None)

    # Record a temporary size delta for a card without changing its committed size.
    def set_resize_preview(self, placement_id: str, dw: float, dh: float) -> None:
        self._resize_preview[placement_id] = (dw, dh)

    # Remove any temporary size delta for a card, or for every card when no id is given.
    def clear_resize_preview(self, placement_id: str | None = None) -> None:
        if placement_id is None:
            self._resize_preview.clear()
        else:
            self._resize_preview.pop(placement_id, None)

    # Return the card's world position including any active drag preview offset.
    def effective_position(self, placement_id: str) -> tuple[float, float]:
        return self.bounds(placement_id)[:2]

    # Return the card's world size including any active resize preview delta.
    def effective_size(self, placement_id: str) -> tuple[float, float]:
        return self.bounds(placement_id)[2:]

    # Return where a card is right now as x, y, width, height.
    def bounds(self, placement_id: str) -> tuple[float, float, float, float]:
        if self.perspective == "graph":
            card = self.card_by_id(placement_id)
            return self._graph_box(card, self.index(), self._arranged())
        return self._bounds(self.card_by_id(placement_id), self.index())

    # ---- the graph ----

    # Find everything that is not hidden: things, also in folded groups, and relations with all their ends.
    def not_hidden(self) -> dict[str, SceneCard]:
        around, inside, fits = self.groups_around(), self.in_focus(), self.in_view()
        shown = {}
        for card in self.cards:
            if (inside is not None and card.placement_id not in inside) or (fits is not None and card.placement_id not in fits):
                continue
            outer, steps = card, 0
            # A folded group does not matter here, but what lies in a hidden one is hidden.
            while outer is not None and not outer.hidden and steps < 100:
                outer, steps = around.get(outer.placement_id), steps + 1
                # What happens around the shown group does not matter inside it.
                outer = None if outer is not None and outer.placement_id == self.focus else outer
            if outer is None and card.ends is None:
                shown[card.placement_id] = card
        # A tag has only one of its sides here, so outside the canvas it says nothing.
        waiting = [card for card in self.everything() if card.ends and not card.hidden and not card.away and (fits is None or card.placement_id in fits)]
        # A relation about a relation has to wait until that one is known to be shown.
        while ready := [card for card in waiting if all(name in shown for name in card.ends)]:
            for card in ready:
                shown[card.placement_id] = card
            waiting = [card for card in waiting if card.placement_id not in shown]
        return shown

    # List the relations that can be shown in the graph and the things they join.
    def _in_graph(self) -> list[SceneCard]:
        shown = self.not_hidden()
        joined = {name for card in shown.values() if card.ends for name in (card.placement_id, *card.ends)}
        return [card for name, card in shown.items() if name in joined]

    # Arrange the graph, or remember how it was arranged when no relation changed since.
    def _arranged(self) -> dict[str, Box]:
        cards = self._in_graph()
        key = {card.placement_id: (card.ends, card.w, card.h) if card.ends else None for card in cards}
        if key != self._graph_memory[0]:
            sizes = {card.placement_id: (card.w, card.h) if card.ends else (GRAPH_W, GRAPH_H) for card in cards}
            places = arrange({card.placement_id: card.ends for card in cards if card.ends}, sizes)
            self._graph_memory = (key, {name: (*places[name], *sizes[name]) for name in sizes})
        return self._graph_memory[1]

    # Work out where a card is in the graph right now. Without the preview, a running drag is left out.
    def _graph_box(self, card: SceneCard, index: dict[str, SceneCard], natural: dict[str, Box], preview: bool = True) -> Box:
        x, y, w, h = natural.get(card.placement_id, (0.0, 0.0, GRAPH_W, GRAPH_H))
        dragged = self._drag_preview.get(card.placement_id) if preview else None
        if card.ends is not None:
            # The word goes along when its ends are moved, but a word under the pointer obeys only the pointer.
            ends = [name for name in card.ends if name in index and name in natural]
            boxes = [self._graph_box(index[name], index, natural, preview and dragged is None) for name in ends]
            x += sum(box[0] - natural[name][0] for name, box in zip(ends, boxes)) / max(1, len(ends))
            y += sum(box[1] - natural[name][1] for name, box in zip(ends, boxes)) / max(1, len(ends))
            if card.graph is not None:
                x, y = x + card.graph[0], y + card.graph[1]
        elif card.graph is not None:
            x, y = card.graph
        dx, dy = dragged or (0.0, 0.0)
        return (x + dx, y + dy, w, h)

    # List what the graph shows: the things first, then the words, those built on others last.
    def _graph_layout(self) -> list[Placed]:
        index, natural, found = self.index(), self._arranged(), []
        for card in self.everything():
            if card.placement_id not in natural:
                continue
            shown = card
            # Groups and portals are only names here.
            if card.members is not None:
                shown = replace(card, collapsed=True)
            elif card.portal is not None:
                shown = replace(card, portal={**card.portal, "view_state": {}})
            found.append(Placed(shown, *self._graph_box(card, index, natural)))
        return sorted(found, key=lambda placed: self.depth(placed.card.placement_id, index))

    # ---- the canvas ----

    # Work out one card's place, letting an open group wrap around its visible members.
    # Without the preview, a running drag is left out.
    def _bounds(self, card: SceneCard, index: dict[str, SceneCard], preview: bool = True) -> tuple[float, float, float, float]:
        if card.ends is not None:
            return self._relation_bounds(card, index, preview)
        if card.members is not None and not card.collapsed:
            boxes = [self._bounds(index[name], index, preview) for name in card.members if name in index and not index[name].hidden]
            if boxes:
                left = min(x for x, _y, _w, _h in boxes) - GROUP_PAD
                top = min(y for _x, y, _w, _h in boxes) - GROUP_PAD
                right = max(x + w for x, _y, w, _h in boxes) + GROUP_PAD
                bottom = max(y + h for _x, y, _w, h in boxes) + GROUP_PAD
                # A bigger group has a bigger name, and so have bigger letters; both need a higher title.
                title = GROUP_TITLE_H * card.letters * _frame_scale(_GROUP_INSIDE, right - left, bottom - top)
                return (left, top - title, right - left, bottom - top + title)
        dx, dy = self._drag_preview.get(card.placement_id, (0.0, 0.0)) if preview else (0.0, 0.0)
        dw, dh = self._resize_preview.get(card.placement_id, (0.0, 0.0)) if preview else (0.0, 0.0)
        return (card.x + dx, card.y + dy, card.w + dw, card.h + dh)

    # Work out where the word of a relation is. Its own x and y say how far it was dragged from the middle.
    def _relation_bounds(self, card: SceneCard, index: dict[str, SceneCard], preview: bool) -> tuple[float, float, float, float]:
        dragged = self._drag_preview.get(card.placement_id) if preview else None
        # A word under the pointer moves with the pointer, whatever its cards do meanwhile.
        boxes = [
            self._bounds(index[name], index, preview and dragged is None)
            for name in card.ends
            if name in index
        ]
        x, y = between(boxes)
        dx, dy = dragged or (0.0, 0.0)
        return (x + card.x + dx - card.w / 2, y + card.y + dy - card.h / 2, card.w, card.h)

    # Map every placement id to its card, for quick lookups.
    def index(self) -> dict[str, SceneCard]:
        return {card.placement_id: card for card in self.everything()}

    # List the cards of this canvas together with the relations shown from above.
    def everything(self) -> list[SceneCard]:
        return [*self.cards, *self.inherited]

    # Say how deep a relation is built on other relations: 0 for a card, 1 when it joins only cards.
    def depth(self, placement_id: str, index: dict[str, SceneCard] | None = None) -> int:
        index = self.index() if index is None else index
        card = index.get(placement_id)
        return 0 if card is None or card.ends is None else 1 + max((self.depth(name, index) for name in card.ends), default=0)

    # Map the name of every grouped card to the group around it.
    def groups_around(self) -> dict[str, SceneCard]:
        return {name: card for card in self.cards if card.members is not None for name in card.members}

    # Add up a card's own level and the levels of the groups around it.
    def level(self, placement_id: str) -> int:
        around, card, total = self.groups_around(), self.find_card(placement_id), 0
        # A relation lies with the highest thing it joins.
        if card is not None and card.ends is not None:
            return max((self.level(name) for name in card.ends if name != placement_id), default=0)
        # The limit stops a damaged save in which groups hold each other.
        for _step in range(100):
            if card is None:
                break
            total += card.z
            card = around.get(card.placement_id)
        return total

    # List what is visible, bottom first: by level, and on one level outer groups, inner groups, then cards.
    # Drawing and clicking both use this list, so what you see is what you hit.
    def layout(self) -> list[Placed]:
        if self.perspective == "graph":
            return self._graph_layout()
        if self.perspective != "canvas":
            # Rows are built on scenes, so they can only be asked for when they are needed.
            from workspace_shell_dpg.rows import row_layout

            return row_layout(self)
        index = self.index()
        inside, fits = self.in_focus(), self.in_view()
        # Inside a shown group it does not matter whether that group or one around it is folded or hidden.
        group_of = {name: group for name, group in self.groups_around().items() if group.placement_id != self.focus}
        # Each entry is a level, a place within that level, and the card.
        visible: dict[str, tuple[int, int, SceneCard]] = {}
        for card in self.cards:
            if card.hidden or card.ends is not None or (inside is not None and card.placement_id not in inside):
                continue
            if fits is not None and card.placement_id not in fits:
                continue
            # Walk outwards through the groups; one folded or hidden group hides the card.
            depth, outer, shown, level = 0, group_of.get(card.placement_id), True, card.z
            while outer is not None and depth < 100:
                # A folded group that the view leaves out does not keep its cards to itself.
                if outer.hidden or (outer.collapsed and (fits is None or outer.placement_id in fits)):
                    shown = False
                    break
                level += outer.z
                depth, outer = depth + 1, group_of.get(outer.placement_id)
            if shown:
                # Folded groups are ordinary cards; open ones go behind, the outermost first.
                is_frame = card.members is not None and not card.collapsed
                visible[card.placement_id] = (level, depth - 1000 if is_frame else 0, card)
        # A frame never lies above its own members, or no click could reach them. Inner frames settle first.
        for level, place, card in sorted(visible.values(), key=lambda entry: -entry[1]):
            if place < 0:
                lowest = min([level, *(visible[name][0] for name in card.members if name in visible)])
                visible[card.placement_id] = (lowest, place, card)
        # A relation shows only when everything it joins does, just above the highest of its ends.
        waiting = [card for card in self.everything() if card.ends and not card.hidden and (fits is None or card.placement_id in fits)]
        # One that points at a relation has to wait until that one is placed.
        while waiting:
            ready = [card for card in waiting if all(name in visible for name in card.ends)]
            if not ready:
                break
            for card in ready:
                ends = [visible[name] for name in card.ends]
                visible[card.placement_id] = (max(end[0] for end in ends), 1 + max(0, *(end[1] for end in ends)), card)
            waiting = [card for card in waiting if card.placement_id not in visible]
        # Sorting keeps the original order for cards that are otherwise equal.
        order = sorted(visible.values(), key=lambda entry: entry[:2])
        return [Placed(card, *self._bounds(card, index)) for _level, _place, card in order]

    # Find room for a new card, starting at a place and stepping right past whatever is in the way.
    def free_spot(self, x: float, y: float, w: float, h: float, gap: float = 40.0) -> tuple[float, float]:
        # New cards always need their room on the canvas.
        with self.seen_as("canvas"):
            placed = self.layout()
        while True:
            blocking = [p for p in placed if p.x < x + w and x < p.x + p.w and p.y < y + h and y < p.y + p.h]
            if not blocking:
                return (x, y)
            x = max(p.x + p.w for p in blocking) + gap

    # List the given cards together with everything inside the groups among them, each once.
    def with_members(self, placement_ids) -> list[str]:
        index = self.index()
        found: dict[str, None] = {}

        # Add one card and then whatever it holds.
        def add(name: str) -> None:
            if name in found or name not in index:
                return
            found[name] = None
            for member in index[name].members or ():
                add(member)

        for name in placement_ids:
            add(name)
        return list(found)

    # List the ids of the selected cards in the order they were chosen.
    def selected_ids(self) -> list[str]:
        order = {name: place for place, name in enumerate(self.picked)}
        chosen = [card.placement_id for card in self.everything() if card.selected]
        return sorted(chosen, key=lambda name: order.get(name, len(order)))

    # Find a card by its placement id, or return None when the placement is unknown.
    def find_card(self, placement_id: str) -> SceneCard | None:
        for card in self.everything():
            if card.placement_id == placement_id:
                return card
        return None

    # Find and return a card by its placement id.
    def card_by_id(self, placement_id: str) -> SceneCard:
        card = self.find_card(placement_id)
        if card is None:
            raise KeyError(placement_id)
        return card

    # List the cards that may be saved to disk, leaving out ephemeral helper objects.
    def durable_cards(self) -> list[SceneCard]:
        return [card for card in self.cards if not card.ephemeral]


# Describe the default stub target for a portal placeholder with no destination chosen yet.
STUB_PORTAL_TARGET: dict[str, str] = {"canvas_id": "stub", "kind": "placeholder"}


# Read the portal metadata mapping from a card or portal dictionary defensively.
def _portal_metadata(card_or_portal: SceneCard | dict[str, Any] | None) -> dict[str, Any]:
    # Accept a card and read its portal field, or accept a portal mapping directly.
    if isinstance(card_or_portal, SceneCard):
        portal = card_or_portal.portal
    else:
        portal = card_or_portal
    # Fall back to an empty mapping so callers can read hints without crashing on bad data.
    if not isinstance(portal, dict):
        return {}
    return portal


# Return the configured portal target path when the target is a folder-canvas path mapping.
def portal_target_path(card_or_portal: SceneCard | dict[str, Any] | None) -> str | None:
    # Read target metadata defensively so stub, missing, or malformed targets yield no path.
    portal = _portal_metadata(card_or_portal)
    target = portal.get("target")
    # A set path target stores the relative path string under the "path" key.
    if isinstance(target, dict):
        path = target.get("path")
        if isinstance(path, str):
            return path
    return None


# Build a readable target label showing the path when set or a clear no-target indication.
def portal_target_display_text(card: SceneCard) -> str:
    # Prefer the explicit path target text and fall back to a clear unset indicator.
    path = portal_target_path(card)
    if path is not None:
        return path
    return "No target"


# Build display lines for a portal placeholder showing its label and read-only target/mode hints.
def portal_hint_lines(card: SceneCard) -> list[str]:
    # Read portal metadata defensively so stub or unknown shapes still produce readable hints.
    portal = _portal_metadata(card)
    label = card.label or "Portal"
    # Show the readable target path or a clear no-target indication instead of raw dict noise.
    target_text = portal_target_display_text(card)
    mode = portal.get("mode", "open_in_place")
    return [label, f"target: {target_text}", f"mode: {mode}"]
