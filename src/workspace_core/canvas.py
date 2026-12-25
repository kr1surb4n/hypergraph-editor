# Pure contracts for canvas documents, portal placements, and proxy references.

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

# Name the mode hint for opening a portal in place on the current canvas.
PORTAL_MODE_OPEN_IN_PLACE = "open_in_place"

# Name the mode hint for entering a portal as a separate canvas view.
PORTAL_MODE_ENTER = "enter"


@dataclass
class CanvasDocument:
    # Describe the source or home canvas that owns a set of placements.
    canvas_id: Any
    source: Any
    title: str = ""
    extensions: dict[str, Any] | None = None


@dataclass
class PortalPlacement:
    # Describe a portal projection that points at another canvas or source.
    placement_id: Any
    target: Any
    x: float = 0.0
    y: float = 0.0
    w: float = 0.0
    h: float = 0.0
    mode: str = PORTAL_MODE_OPEN_IN_PLACE
    view_state: dict[str, Any] | None = None
    mutability: str | None = "read_only_linked"
    extensions: dict[str, Any] | None = None


@dataclass
class ProxyReference:
    # Describe a placeholder reference to a source object without resolving it.
    placement_id: Any
    target: Any
    label: str | None = None
    x: float | None = None
    y: float | None = None
    w: float | None = None
    h: float | None = None
    mutability: str | None = "read_only_linked"
    extensions: dict[str, Any] | None = None
