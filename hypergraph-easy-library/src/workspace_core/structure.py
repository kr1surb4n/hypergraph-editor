# Structure records that separate proxy placements, local-only groupings, and virtual notes.

from __future__ import annotations

from dataclasses import dataclass, field

from workspace_core.ids import ElementId, PlacementId, SourceRef


@dataclass
class ProxyPlacement:
    # Point a local placement at a source element without becoming that source.
    placement: PlacementId
    source: SourceRef


@dataclass
class LocalGrouping:
    # Group placements locally on a canvas without any source reference or file backing.
    group_id: ElementId
    member_placements: list[PlacementId] = field(default_factory=list)
    collapsed: bool = False


@dataclass
class VirtualNote:
    # Represent a note that lives on the canvas instead of in the filesystem.
    note_id: ElementId
    text: str = ""
