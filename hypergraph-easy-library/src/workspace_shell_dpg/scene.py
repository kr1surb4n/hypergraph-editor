# UI-free scene records for renderable cards, selection, and transient drag previews.

from __future__ import annotations

from dataclasses import dataclass, field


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


@dataclass
class Scene:
    # Hold the cards to render and any transient preview state for interactions.
    cards: list[SceneCard] = field(default_factory=list)
    _drag_preview: dict[str, tuple[float, float]] = field(default_factory=dict, init=False, repr=False)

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

    # Find and return a card by its placement id.
    def card_by_id(self, placement_id: str) -> SceneCard:
        for card in self.cards:
            if card.placement_id == placement_id:
                return card
        raise KeyError(placement_id)
