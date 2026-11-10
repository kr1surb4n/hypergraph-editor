from workspace_core.commands import Command, CommandScope


# Check that a command carries its scope and reversibility metadata.
def test_command_declares_scope_and_reversibility():
    cmd = Command(name="move_placement", scope=CommandScope.VIEW_LOCAL, reversible=True, payload={"dx": 1})
    assert cmd.scope == CommandScope.VIEW_LOCAL
    assert cmd.reversible is True


# Check that a filesystem command can be marked as not reversible.
def test_filesystem_command_is_not_implicitly_reversible():
    cmd = Command(name="move_file", scope=CommandScope.FILESYSTEM, reversible=False, payload={})
    assert cmd.scope == CommandScope.FILESYSTEM
    assert cmd.reversible is False
