# History seam that records undoable commands without faking filesystem or external undo.

from __future__ import annotations

from workspace_core.commands import Command, CommandScope

_UNDOABLE_SCOPES = {CommandScope.VIEW_LOCAL, CommandScope.SHARED_DATA}


class History:
    # Keep undoable command records and ignore commands that must not be treated as normal undo.
    def __init__(self):
        self._undo_stack: list[Command] = []
        self._entries: list[Command] = []

    # Record an applied command and keep it undoable only when its metadata allows it.
    def record(self, command: Command) -> None:
        self._entries.append(command)
        if command.reversible and command.scope in _UNDOABLE_SCOPES:
            self._undo_stack.append(command)

    # Report whether there is a command that can be undone.
    def can_undo(self) -> bool:
        return len(self._undo_stack) > 0

    @property
    # Return all recorded commands in order.
    def entries(self) -> list[Command]:
        return list(self._entries)
