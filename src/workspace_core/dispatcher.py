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
        if history is not None and history_sink is None and hasattr(history, "record"):
            self.history_sink = history.record

    # Validate policy, apply the command, record it, and return the result.
    def dispatch(self, command: Command, context: CommandContext | None = None) -> CommandResult:
        decision = can_apply(command, self.state)
        if not decision.allowed:
            return CommandResult(ok=False, reason=decision.reason)

        applied = self.state._apply_command(command)
        if not applied:
            return CommandResult(ok=False, reason="Unhandled command")

        if self.history_sink is not None:
            self.history_sink(command)
        return CommandResult(ok=True)
