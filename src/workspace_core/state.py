# Minimal workspace state container with dispatcher-facing apply and resolve helpers.

from __future__ import annotations

from dataclasses import dataclass, field

from workspace_core.commands import Command
from workspace_core.ids import CanvasId, ElementId, PlacementId, SourceRef
from workspace_core.structure import ProxyPlacement


@dataclass(frozen=True)
class ProxyResolution:
    # Describe the result of resolving proxy data, including missing targets.
    unresolved: bool
    value: object = None


@dataclass
class WorkspaceState:
    # Hold the smallest state needed for policy checks, dispatch, and safe resolution.
    _shared_data_writable: bool = True
    _missing_proxy: ProxyPlacement | None = None
    _placement_x: float = 0.0
    _placement_y: float = 0.0

    @classmethod
    # Create a state that contains a proxy whose linked data cannot be written.
    def with_read_only_proxy(cls) -> "WorkspaceState":
        return cls(_shared_data_writable=False)

    @classmethod
    # Create a state that contains a proxy whose target cannot be resolved.
    def with_missing_proxy_target(cls) -> "WorkspaceState":
        missing = ProxyPlacement(
            placement=PlacementId("missing-placement"),
            source=SourceRef(canvas=CanvasId("missing-canvas"), element=ElementId("missing-element")),
        )
        return cls(_missing_proxy=missing)

    @classmethod
    # Create a state with one movable placement at the given coordinates.
    def with_single_placement(cls, x: float = 0.0, y: float = 0.0) -> "WorkspaceState":
        return cls(_placement_x=x, _placement_y=y)

    @property
    # Expose the placement id used by the missing-proxy test state.
    def missing_proxy_placement(self) -> PlacementId:
        if self._missing_proxy is None:
            raise ValueError("state has no missing proxy placement")
        return self._missing_proxy.placement

    # Report whether shared data can be written for this command and state.
    def can_write_shared_data(self, command: Command) -> bool:
        return self._shared_data_writable

    # Resolve proxy data safely without deleting missing references.
    def resolve_proxy_data(self, placement: PlacementId) -> ProxyResolution:
        if self._missing_proxy is not None and self._missing_proxy.placement == placement:
            return ProxyResolution(unresolved=True)
        return ProxyResolution(unresolved=False, value=None)

    # Return the current placement position for view-local move commands.
    def placement_position(self) -> tuple[float, float]:
        return (self._placement_x, self._placement_y)

    # Apply a view-local move to the state's placement position (dispatcher-facing).
    def _apply_move_placement(self, payload: object) -> None:
        data = payload or {}
        self._placement_x += float(data.get("dx", 0))
        self._placement_y += float(data.get("dy", 0))

    # Apply a command's state change after policy approval (dispatcher-facing).
    def _apply_command(self, command: Command) -> bool:
        if command.name == "move_placement":
            self._apply_move_placement(command.payload)
            return True
        return False
