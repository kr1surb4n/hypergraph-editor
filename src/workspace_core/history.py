# History that remembers what each command changed, so steps can be undone and redone.

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from workspace_core.commands import Command, CommandScope

# Outside effects can never be taken back. A file change can, when its command says so.
_UNDOABLE_SCOPES = {CommandScope.VIEW_LOCAL, CommandScope.SHARED_DATA, CommandScope.FILESYSTEM}

# How many steps back a session remembers.
MAX_STEPS = 200


@dataclass
class HistoryStep:
    # Keep a command together with the change it made to the state.
    command: Command
    change: Any = None


class History:
    # Start with nothing to undo and nothing to redo.
    def __init__(self):
        self._entries: list[Command] = []
        self._undo_steps: list[HistoryStep] = []
        self._redo_steps: list[HistoryStep] = []
        # After an undo the last gesture is over, so the next one must start its own step.
        self._gesture_open = False

    # Remember an applied command, joining it to the last step when both belong to one gesture.
    def record(self, command: Command, change: Any = None, merge: Callable[[Any, Any], Any] | None = None) -> None:
        self._entries.append(command)
        if not command.reversible or command.scope not in _UNDOABLE_SCOPES:
            return
        # A new change starts a new future.
        self._redo_steps.clear()
        last = self._undo_steps[-1] if self._undo_steps else None
        same_gesture = (
            merge is not None
            and self._gesture_open
            and last is not None
            and command.coalesce_key is not None
            and last.command.coalesce_key == command.coalesce_key
        )
        if same_gesture:
            last.change = merge(last.change, change)
        else:
            self._undo_steps.append(HistoryStep(command, change))
            # Forget the oldest steps so a long session does not grow forever.
            del self._undo_steps[:-MAX_STEPS]
        self._gesture_open = True

    # Rewrite every remembered change, for when things got other names outside of the history.
    def translate(self, rewrite: Callable[[Any], Any]) -> None:
        for step in [*self._undo_steps, *self._redo_steps]:
            step.change = rewrite(step.change)

    # Report whether there is a step that can be undone.
    def can_undo(self) -> bool:
        return bool(self._undo_steps)

    # Report whether there is an undone step that can come back.
    def can_redo(self) -> bool:
        return bool(self._redo_steps)

    # Look at the step an undo would take back.
    def next_undo(self) -> HistoryStep | None:
        return self._undo_steps[-1] if self._undo_steps else None

    # Look at the step a redo would bring back.
    def next_redo(self) -> HistoryStep | None:
        return self._redo_steps[-1] if self._redo_steps else None

    # Move the last step over to the redo side after it was undone.
    def mark_undone(self) -> None:
        self._redo_steps.append(self._undo_steps.pop())
        self._gesture_open = False

    # Move the last undone step back after it was redone.
    def mark_redone(self) -> None:
        self._undo_steps.append(self._redo_steps.pop())
        self._gesture_open = False

    # Return all recorded commands in order.
    @property
    def entries(self) -> list[Command]:
        return list(self._entries)
