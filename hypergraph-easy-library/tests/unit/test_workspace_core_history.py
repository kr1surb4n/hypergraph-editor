from workspace_core.commands import Command, CommandScope
from workspace_core.history import History


# Check that a reversible view-local command is recorded as undoable.
def test_history_records_reversible_view_local_command():
    h = History()
    h.record(Command(name="move", scope=CommandScope.VIEW_LOCAL, reversible=True, payload={}))
    assert h.can_undo() is True


# Check that a filesystem command is not treated as a normal undoable entry.
def test_history_does_not_treat_filesystem_command_as_normal_undo():
    h = History()
    h.record(Command(name="move_file", scope=CommandScope.FILESYSTEM, reversible=False, payload={}))
    assert h.can_undo() is False
