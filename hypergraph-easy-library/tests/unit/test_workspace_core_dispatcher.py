from workspace_core.commands import Command, CommandScope
from workspace_core.dispatcher import Dispatcher
from workspace_core.state import WorkspaceState


# Check that writing shared data is blocked when the target is read-only.
def test_shared_data_write_is_blocked_when_read_only():
    state = WorkspaceState.with_read_only_proxy()
    dispatcher = Dispatcher(state)
    result = dispatcher.dispatch(Command(name="edit_source_data", scope=CommandScope.SHARED_DATA, reversible=True, payload={"text": "x"}))
    assert result.ok is False
    assert "read" in (result.reason or "").lower() or "writ" in (result.reason or "").lower()


# Check that resolving a missing proxy target stays safe and marked unresolved.
def test_missing_target_resolution_is_safe():
    state = WorkspaceState.with_missing_proxy_target()
    value = state.resolve_proxy_data(state.missing_proxy_placement)
    assert value.unresolved is True
