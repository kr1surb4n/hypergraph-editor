# Central command dispatcher that checks policy, applies state changes, and records history.

from __future__ import annotations

from workspace_core.commands import Command, CommandContext, CommandResult
from workspace_core.policies import can_apply


class Dispatcher:
    # Create a dispatcher that routes mutations through one state and optional history recording.
    def __init__(self, state, history_sink=None, history=None):
        self.state = state
        self.history = history
        self.history_sink = history_sink

    # Say whether this state can remember and take back its changes.
    def _state_supports_undo(self) -> bool:
        return hasattr(self.state, "capture")

    # Validate policy, apply the command, record it, and return the result.
    def dispatch(self, command: Command, context: CommandContext | None = None) -> CommandResult:
        decision = can_apply(command, self.state)
        if not decision.allowed:
            return CommandResult(ok=False, reason=decision.reason)

        undoable_state = self._state_supports_undo()
        captured = self.state.capture() if undoable_state else None
        try:
            applied = self.state._apply_command(command)
        except Exception as error:
            # Without a way back the caller must see the crash; otherwise clean up and explain.
            if not undoable_state:
                raise
            applied = CommandResult(ok=False, reason=f"{command.name} failed: {error}")

        # A state may answer with a plain yes/no or with a full result that carries a reason.
        if isinstance(applied, CommandResult):
            result = applied
        else:
            result = CommandResult(ok=bool(applied), reason=None if applied else "Unhandled command")
        if not result.ok:
            # Put everything back so a command that stopped halfway leaves no trace.
            if undoable_state:
                self.state.restore(captured)
            return result

        change = self.state.change_since(captured) if undoable_state else None
        if self.history_sink is not None:
            self.history_sink(command)
        elif self.history is not None:
            self.history.record(command, change, getattr(self.state, "merge_changes", None))
        return result

    # Take back the last undoable step.
    def undo(self) -> CommandResult:
        step = self.history.next_undo() if self.history is not None else None
        if step is None:
            return CommandResult(ok=False, reason="Nothing to undo")
        result = self.state.undo_change(step.change)
        # Keep the step when the state could not take it back safely.
        if result.ok:
            self.history.mark_undone()
        return result

    # Bring back the last undone step.
    def redo(self) -> CommandResult:
        step = self.history.next_redo() if self.history is not None else None
        if step is None:
            return CommandResult(ok=False, reason="Nothing to redo")
        result = self.state.redo_change(step.change)
        if result.ok:
            self.history.mark_redone()
        return result
