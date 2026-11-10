# A new, isolated workspace core that coexists with the legacy app and has no UI imports.

from workspace_core.attributes import (
    DataAttrs,
    ExtensionAttrs,
    MutabilityAttrs,
    PresentationAttrs,
    ProvenanceAttrs,
    ViewAttrs,
)
from workspace_core.commands import Command, CommandContext, CommandResult, CommandScope
from workspace_core.dispatcher import Dispatcher
from workspace_core.history import History
from workspace_core.ids import CanvasId, ElementId, PlacementId, SourceRef, new_id
from workspace_core.state import ProxyResolution, WorkspaceState
from workspace_core.structure import LocalGrouping, ProxyPlacement, VirtualNote

__all__ = [
    "CanvasId",
    "Command",
    "CommandContext",
    "CommandResult",
    "CommandScope",
    "DataAttrs",
    "Dispatcher",
    "ElementId",
    "ExtensionAttrs",
    "History",
    "LocalGrouping",
    "MutabilityAttrs",
    "PlacementId",
    "PresentationAttrs",
    "ProxyPlacement",
    "ProxyResolution",
    "ProvenanceAttrs",
    "SourceRef",
    "ViewAttrs",
    "VirtualNote",
    "WorkspaceState",
    "new_id",
]
