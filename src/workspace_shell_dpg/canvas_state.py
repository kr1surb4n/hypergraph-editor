# Pure container for the shell canvas data loaded from or saved to a sidecar.

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from workspace_shell_dpg.scene import Scene


@dataclass
class ShellCanvasData:
    # Hold the canvas document or minimal canvas metadata for this sidecar.
    canvas: Any = None
    # Hold the renderable card scene loaded from durable card records.
    scene: Scene = field(default_factory=Scene)
    # Hold portal placement records that round-trip without being rendered.
    portals: list[dict[str, Any]] = field(default_factory=list)
    # Hold reference records this version cannot draw; they are written back untouched.
    proxies: list[dict[str, Any]] = field(default_factory=list)
    # Hold relation records this version cannot use; they are written back untouched too.
    relations: list[Any] = field(default_factory=list)
    # Hold top-level sections this version does not know; they are written back untouched.
    extra: dict[str, Any] = field(default_factory=dict)
