# Policy checks that decide whether a command is allowed before it is applied.

from __future__ import annotations

from dataclasses import dataclass

from workspace_core.commands import Command, CommandScope


@dataclass(frozen=True)
class PolicyDecision:
    # Record whether a command may run and, if not, why it was blocked.
    allowed: bool
    reason: str | None = None


# Decide whether a command can be applied to the given state.
def can_apply(command: Command, state) -> PolicyDecision:
    # Block shared data writes when the linked target is read-only.
    if command.scope == CommandScope.SHARED_DATA and not state.can_write_shared_data(command):
        return PolicyDecision(False, "Linked data is read-only")
    # Real files are locked unless the state knows a lock and says that it is open.
    if command.scope == CommandScope.FILESYSTEM:
        ask = getattr(state, "file_lock_reason", None)
        reason = ask(command) if ask is not None else "Files are locked"
        if reason is not None:
            return PolicyDecision(False, reason)
    return PolicyDecision(True)
