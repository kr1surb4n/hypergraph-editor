# Command contracts that declare scope, reversibility, and payloads for the dispatcher.

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class CommandScope(str, Enum):
    # Mark whether a command affects local view state, shared data, the filesystem, or an external side effect.
    VIEW_LOCAL = "view-local"
    SHARED_DATA = "shared-data"
    FILESYSTEM = "filesystem"
    EXTERNAL_SIDE_EFFECT = "external-side-effect"


@dataclass
class Command:
    # Describe one requested change with its scope and reversibility.
    name: str
    scope: CommandScope
    reversible: bool
    payload: Any = None
    actor: str | None = None
    clock: Any = None
    # Commands in a row with the same key are one gesture and undo together.
    coalesce_key: str | None = None


@dataclass
class CommandResult:
    # Report whether a dispatched command succeeded and why it did or did not.
    ok: bool
    reason: str | None = None
    data: Any = None


@dataclass
class CommandContext:
    # Carry optional context for command dispatch and policy checks.
    actor: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
