# Stable identity and reference types that keep source targets separate from placements.

from __future__ import annotations

from dataclasses import dataclass
from typing import NewType
import uuid


# Return a new random id string for creating stable identities.
def new_id() -> str:
    return uuid.uuid4().hex


@dataclass(frozen=True)
class CanvasId:
    # Store the raw canvas identifier value.
    value: str

    # Return the id value as plain text.
    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True)
class ElementId:
    # Store the raw element identifier value.
    value: str

    # Return the id value as plain text.
    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True)
class PlacementId:
    # Store the raw placement identifier value.
    value: str

    # Return the id value as plain text.
    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True)
class SourceRef:
    # Point at a source element inside a source canvas without becoming that placement.
    canvas: CanvasId
    element: ElementId
