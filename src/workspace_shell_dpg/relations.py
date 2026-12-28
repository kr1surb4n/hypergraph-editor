# Named relations: what they say, and which ones from the folders above also hold here. No window code here.

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from workspace_shell_dpg.note_lines import plain_words
from workspace_shell_dpg.persistence import CanvasFile
from workspace_shell_dpg.scene import Scene, SceneCard
from workspace_shell_dpg.sources import FILE_ID_PREFIX, source_folder
from workspace_shell_dpg.values import filled
from workspace_shell_dpg.text_layout import text_width

# Letter size of the word on a relation, and the size of the label around it.
WORD_SIZE = 12.0
WORD_PAD = 8.0
WORD_H = 20.0

# The word is kept at least this big on screen, but never grows more than this many times.
READABLE_WORD = 9.5
MOST_GROWTH = 3.0

# More letters than this are not shown on an arrow, because they would cover the cards beside it.
MOST_LETTERS = 40

# Words offered for a new relation, taken from the plan of this project.
COMMON_WORDS = ("implements", "depends on", "derived from", "explains", "see also")

# A thing is known everywhere by the folder it lives in and its id there.
Address = tuple[Path, str]


@dataclass(frozen=True)
class Statement:
    # One relation as a sentence that is understood outside its own canvas.
    relation_id: str
    label: str
    folder: Path
    ends: tuple[Address, ...]
    names: tuple[str, ...]

    # Say the relation in words, and where it was written when that is elsewhere.
    def sentence(self, seen_from: Path | None = None) -> str:
        words = f"{self.names[0]} — {self.label} → {', '.join(self.names[1:])}"
        return words if seen_from in (None, self.folder) else f"{words}  (from {self.folder.name or self.folder})"


# Give the size of the label around a word.
def relation_size(text: str) -> tuple[float, float]:
    return (text_width(text, WORD_SIZE) + 2 * WORD_PAD, WORD_H)


# Give the box of a word as it is seen. Far away it shrinks less than the canvas, to stay readable.
def seen_box(box: tuple[float, float, float, float], zoom: float) -> tuple[float, float, float, float]:
    x, y, w, h = box
    needed = READABLE_WORD / (WORD_SIZE * zoom)
    # Where even the biggest word could not be read, it gets smaller again, so that it covers less.
    grow = max(1.0, needed if needed <= MOST_GROWTH else MOST_GROWTH**2 / needed)
    return (x - w * (grow - 1) / 2, y - h * (grow - 1) / 2, w * grow, h * grow)


# Say what stands on a relation. One from above also says where it was written.
def relation_text(card: SceneCard) -> str:
    words = shown_words(card.label)
    return words if card.written_in is None else f"{words} · from {Path(card.written_in).name or card.written_in}"


# Cut a long phrase to what is shown on an arrow.
def shown_words(label: str) -> str:
    return label if len(label) <= MOST_LETTERS else label[: MOST_LETTERS - 1].rstrip() + "…"


# Find where a card really lives. A link counts as its original.
def address_of(folder: Path, card: SceneCard) -> Address:
    if card.proxy is not None:
        return (source_folder(folder, card.proxy), str(card.proxy["element"]))
    return (Path(folder), card.placement_id)


# Give a card a short name for use in a sentence.
def short_name(card: SceneCard) -> str:
    # A note or a command is known by its first words, everything else by its name.
    first = (card.note_text or "").strip().split("\n")[0]
    if card.kind == "note":
        # The signs of Markdown are no part of a name.
        first = plain_words(first).strip() or first
    # A command that was given a name goes by that.
    wordy = card.kind == "note" or (card.kind == "command" and not card.label)
    name = first if wordy and first else card.label or card.source_path or card.placement_id
    return name if len(name) <= 40 else name[:39] + "…"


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
        ends = [address_of(folder, known[end]) if end in known else (Path(folder), end) for end in card.ends]
        names = [name_of_end(end, known) for end in card.ends]
        found.append(Statement(card.placement_id, card.label, Path(folder), tuple(ends), tuple(names)))
    return found


# List the folders above a folder, nearest first, and no further than the home folder.
def folders_above(folder: Path) -> list[Path]:
    home, found = Path.home().resolve(), []
    if folder == home:
        return found
    for parent in folder.parents:
        found.append(parent)
        if parent == home:
            break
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


# Turn the relations from above that have all their ends on this canvas into cards.
def inherited_relations(folder: Path, scene: Scene, above: list[Statement]) -> list[SceneCard]:
    if not above:
        return []
    here: dict[Address, str] = {}
    # The original counts before a link to it, when both are here.
    for card in sorted(scene.cards, key=lambda card: card.proxy is not None):
        here.setdefault(address_of(folder, card), card.placement_id)
    # Count what already joins the same cards, so that words do not cover each other.
    joining = [frozenset(card.ends) for card in scene.cards if card.ends is not None]
    found = []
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
        if len(ends) < 2 or any(end not in here for end in entry.ends):
            continue
        card = SceneCard(
            placement_id=inherited_id(entry),
            x=0.0,
            y=joining.count(frozenset(ends)) * (WORD_H + 4.0),
            w=0.0,
            h=0.0,
            label=entry.label,
            kind="relation",
            representation_id="relation",
            ephemeral=True,
            ends=ends,
            written_in=str(entry.folder),
        )
        card.w, card.h = relation_size(relation_text(card))
        joining.append(frozenset(ends))
        here[(entry.folder, entry.relation_id)] = card.placement_id
        found.append(card)
    return found
