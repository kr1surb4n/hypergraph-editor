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


# Check that dispatch applies a view-local move and records it in history.
def test_dispatch_applies_view_local_move_and_records_history():
    state = WorkspaceState.with_single_placement(x=0, y=0)
    history = []
    dispatcher = Dispatcher(state, history_sink=history.append)
    result = dispatcher.dispatch(Command(name="move_placement", scope=CommandScope.VIEW_LOCAL, reversible=True, payload={"dx": 5, "dy": 3}))
    assert result.ok is True
    assert state.placement_position() == (5, 3)
    assert history and history[-1].name == "move_placement"


# Check that an unhandled command is rejected instead of being reported as applied.
def test_dispatch_rejects_unhandled_command_without_recording_history():
    state = WorkspaceState.with_single_placement(x=0, y=0)
    history = []
    dispatcher = Dispatcher(state, history_sink=history.append)
    result = dispatcher.dispatch(Command(name="unknown_action", scope=CommandScope.VIEW_LOCAL, reversible=True, payload={}))
    assert result.ok is False
    assert "unhandled" in (result.reason or "").lower() or "unsupported" in (result.reason or "").lower()
    assert state.placement_position() == (0, 0)
    assert history == []
