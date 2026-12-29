# Shows the cards of a canvas as rows: the list with its groups, and the table that can be sorted. No window code here.

from __future__ import annotations

import re
import time
from collections import Counter
from dataclasses import replace
from typing import TYPE_CHECKING, Any

from workspace_shell_dpg.class_cards import CLASS, class_id
from workspace_shell_dpg.file_types import type_of
from workspace_shell_dpg.note_lines import plain_words
from workspace_shell_dpg.properties import format_human_size
from workspace_shell_dpg.piece_cards import PIECES, name_of, places_of
from workspace_shell_dpg.relations import name_of_end, short_name
from workspace_shell_dpg.values import filled
from workspace_shell_dpg.scene import Placed, Scene, SceneCard, gone_in, portal_target_path

if TYPE_CHECKING:
    from workspace_shell_dpg.saved_views import SavedView

# The perspectives that are made of rows.
ROWS = ("list", "table")

# Height of a row and of the titles above them, on screen.
ROW_H = 26.0
HEADER_H = 28.0
# A row reaches over the whole window, however wide that is.
ROW_W = 100000.0

# The columns as (key, title, share of the width).
COLUMNS = {
    "list": (("name", "Name", 0.45), ("words", "What it says", 0.55)),
    "table": (
        ("name", "Name", 0.23),
        ("kind", "Kind", 0.11),
        ("words", "What it says", 0.24),
        ("group", "In group", 0.11),
        ("relations", "Relations", 0.10),
        ("size", "Size", 0.07),
        ("changed", "Changed", 0.14),
    ),
}

# The order of kinds in the list.
_KINDS = ("group", "portal", "folder", "file", "pieces", "class", "command", "note", "drawing")


# Say which columns are shown, as (key, title, share of the width). The name is always the first one.
def columns_of(perspective: str, view: SavedView | None = None) -> list[tuple[str, str, float]]:
    chosen = [column for column in COLUMNS["table"] if view is not None and column[0] in view.columns and column[0] != "name"]
    if not chosen:
        only_name = view is not None and view.columns == ("name",)
        return [("name", "Name", 1.0)] if only_name else list(COLUMNS[perspective])
    # Fewer columns share the whole width.
    whole = sum(share for _key, _title, share in (COLUMNS["table"][0], *chosen))
    return [(key, title, share / whole) for key, title, share in (COLUMNS["table"][0], *chosen)]


# Say where the columns are for a window of this width, as (key, title, left, width).
def spans(perspective: str, width: float, view: SavedView | None = None) -> list[tuple[str, str, float, float]]:
    found, left = [], 0.0
    for key, title, share in columns_of(perspective, view):
        found.append((key, title, left, share * width))
        left += share * width
    return found


# Say how high a row is. Bigger letters need higher rows.
def row_height(scene: Scene) -> float:
    return ROW_H * (scene.view.letters if scene.view is not None else 1.0)


# Make numbers inside names count as numbers, and capital letters like small ones.
def _natural(text: str) -> list:
    # Splitting this way always gives words and numbers in turns, so they can be compared.
    return [int(part) if place % 2 else part for place, part in enumerate(re.split(r"([0-9]+)", text.casefold()))]


class Cells:
    # Look up once what all rows need.
    def __init__(self, scene: Scene):
        self.scene = scene
        self.around = scene.groups_around()
        # Notes say what they say at their place, with the values of the groups around them.
        self.known = {name: filled(scene, card, self.around) for name, card in scene.index().items()}
        shown = scene.not_hidden()
        self.joins = Counter(name for card in shown.values() for name in card.ends or ())

    # Give what a card has in a column, or None when it has nothing there.
    def value(self, card: SceneCard, column: str) -> Any:
        card = self.known.get(card.placement_id, card)
        if column == "name":
            return card.label if card.ends is not None else short_name(card)
        if column == "kind":
            marks = [", linked"] * (card.proxy is not None) + [", Unix link"] * (card.leads_to is not None) + [", missing"] * card.missing + [", gone"] * gone_in(card)
            return (type_of(card.source_path or card.label).words if card.kind == "file" else card.kind or "card") + "".join(marks)
        if column == "words":
            return self._words(card) or None
        if column == "group":
            group = self.around.get(card.placement_id)
            return self.known.get(group.placement_id, group).label if group is not None else None
        if column == "relations":
            return self.joins[card.placement_id] or None
        size, changed = self.scene.facts.get(card.placement_id, (None, None))
        return size if column == "size" else changed

    # Say in one line what a card is about.
    def _words(self, card: SceneCard) -> str:
        if card.ends is not None:
            # The outer brackets are only needed inside other sentences.
            return name_of_end(card.placement_id, self.known)[1:-1]
        if card.kind in ("note", "command"):
            said = (card.note_text or "").strip()
            if card.kind == "note":
                said = " ".join(map(plain_words, said.split("\n")))
            words = " ".join(said.split())
            # A short note is said completely by its name.
            return words if words != short_name(card) else ""
        if class_id(card) is not None:
            return f"in {card.extra[CLASS]['file']}"
        if card.kind == PIECES:
            return ", ".join(f"{name_of(place)} in {place.file}" for place in places_of(card))
        if card.portal is not None:
            return portal_target_path(card) or ""
        if card.members is not None:
            return f"{len(card.members)} card{'s' if len(card.members) != 1 else ''}"
        if card.leads_to is not None:
            return f"→ {card.leads_to}"
        # A file is known by its name, so its path is news only when the card is called differently.
        return card.source_path if card.source_path and card.source_path != short_name(card) else ""

    # Write a value the way people read it.
    def text(self, card: SceneCard, column: str) -> str:
        value = self.value(card, column)
        if value is None:
            return ""
        if column == "size":
            return format_human_size(value)
        if column == "changed":
            return time.strftime("%Y-%m-%d %H:%M", time.localtime(value))
        return str(value)


# List the cards in the order of their rows, each with how deep it lies in groups.
def order(scene: Scene, cells: Cells | None = None) -> list[tuple[SceneCard, int]]:
    cells = cells or Cells(scene)
    cards = scene.not_hidden()
    by_name = sorted(cards.values(), key=lambda card: _natural(cells.value(card, "name")))
    return _outline(by_name, cards) if scene.perspective == "list" else _sorted(by_name, scene, cells)


# Sort the table by its column. Equal cells stay in the order of names, and empty ones come last.
def _sorted(cards: list[SceneCard], scene: Scene, cells: Cells) -> list[tuple[SceneCard, int]]:
    column, turned = scene.sorting
    values = {card.placement_id: cells.value(card, column) for card in cards}
    filled = [card for card in cards if values[card.placement_id] is not None]

    # Compare words by their meaning and numbers as they are.
    def key(card: SceneCard):
        value = values[card.placement_id]
        return _natural(value) if isinstance(value, str) else value

    filled.sort(key=key, reverse=turned)
    return [(card, 0) for card in [*filled, *(card for card in cards if values[card.placement_id] is None)]]


# Put the cards of every group below it, one step further in.
def _outline(cards: list[SceneCard], known: dict[str, SceneCard]) -> list[tuple[SceneCard, int]]:
    # Relations come last, then sorting by kind keeps the names in order.
    cards = sorted(cards, key=lambda card: _KINDS.index(card.kind) if card.kind in _KINDS else len(_KINDS) + (card.ends is not None))
    place = {card.placement_id: number for number, card in enumerate(cards)}
    held = {name for card in cards for name in card.members or ()}
    found, done = [], set()

    # Add cards and what they hold. Each is added once, so a damaged save cannot run in circles.
    def add(some, depth: int) -> None:
        for card in some:
            if card.placement_id not in done:
                done.add(card.placement_id)
                found.append((card, depth))
                add(sorted((known[name] for name in card.members or () if name in known), key=lambda one: place[one.placement_id]), depth + 1)

    add([card for card in cards if card.placement_id not in held], 0)
    # Whatever was not reached that way still gets its row.
    add(cards, 0)
    return found


# Lay the rows out below the titles.
def row_layout(scene: Scene) -> list[Placed]:
    found, high = [], row_height(scene)
    for number, (card, _depth) in enumerate(order(scene)):
        # A group is an ordinary row and not a frame around others.
        shown = replace(card, collapsed=True) if card.members is not None else card
        found.append(Placed(shown, 0.0, HEADER_H + number * high, ROW_W, high))
    return found
