# What things and relations are called, and how big the words on relations are. No window code here.

from __future__ import annotations

from workspace_shell_dpg.note_lines import plain_words
from workspace_shell_dpg.scene import SceneCard
from workspace_shell_dpg.text_layout import text_width

# Letter size of the word on a relation, and the size of the label around it.
WORD_SIZE = 12.0
WORD_PAD = 8.0
WORD_H = 20.0

# More letters than this are not shown on an arrow, because they would cover the cards beside it.
MOST_LETTERS = 40


# Give the size of the label around a word.
def relation_size(text: str) -> tuple[float, float]:
    return (text_width(text, WORD_SIZE) + 2 * WORD_PAD, WORD_H)


# Cut a long phrase to what is shown on an arrow.
def shown_words(label: str) -> str:
    return label if len(label) <= MOST_LETTERS else label[: MOST_LETTERS - 1].rstrip() + "…"


# Give a card a short name for use in a sentence.
def short_name(card: SceneCard) -> str:
    # A note or a command is known by its first words, everything else by its name.
    first = (card.note_text or "").strip().split("\n")[0]
    if card.kind == "note":
        # The signs of Markdown are no part of a name.
        first = plain_words(first).strip() or first
    # A command that was given a name goes by that.
    wordy = card.kind in ("note", "drawing") or (card.kind == "command" and not card.label)
    name = first if wordy and first else card.label or card.source_path or card.placement_id
    return name if len(name) <= 40 else name[:39] + "…"
