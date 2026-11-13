# UI-free scene records for renderable cards, selection, and transient drag/resize previews.

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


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


@dataclass
class Scene:
    # Hold the cards to render and any transient preview state for interactions.
    cards: list[SceneCard] = field(default_factory=list)
    _drag_preview: dict[str, tuple[float, float]] = field(default_factory=dict, init=False, repr=False)
    _resize_preview: dict[str, tuple[float, float]] = field(default_factory=dict, init=False, repr=False)

    # Record a temporary drag offset for a card without changing its committed position.
    def set_drag_preview(self, placement_id: str, dx: float, dy: float) -> None:
        self._drag_preview[placement_id] = (dx, dy)

    # Remove any temporary drag offset for a card.
    def clear_drag_preview(self, placement_id: str | None = None) -> None:
        if placement_id is None:
            self._drag_preview.clear()
        else:
            self._drag_preview.pop(placement_id, None)

    # Return the card's world position including any active drag preview offset.
    def effective_position(self, placement_id: str) -> tuple[float, float]:
        card = self.card_by_id(placement_id)
        dx, dy = self._drag_preview.get(placement_id, (0.0, 0.0))
        return (card.x + dx, card.y + dy)

    # Record a temporary size delta for a card without changing its committed size.
    def set_resize_preview(self, placement_id: str, dw: float, dh: float) -> None:
        self._resize_preview[placement_id] = (dw, dh)

    # Remove any temporary size delta for a card, or for every card when no id is given.
    def clear_resize_preview(self, placement_id: str | None = None) -> None:
        if placement_id is None:
            self._resize_preview.clear()
        else:
            self._resize_preview.pop(placement_id, None)

    # Return the card's world size including any active resize preview delta.
    def effective_size(self, placement_id: str) -> tuple[float, float]:
        card = self.card_by_id(placement_id)
        dw, dh = self._resize_preview.get(placement_id, (0.0, 0.0))
        return (card.w + dw, card.h + dh)

    # Find a card by its placement id, or return None when the placement is unknown.
    def find_card(self, placement_id: str) -> SceneCard | None:
        for card in self.cards:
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
