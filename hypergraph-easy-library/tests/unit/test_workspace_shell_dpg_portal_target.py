# Tests for setting a portal target through the shell scene command.

from workspace_core.commands import CommandScope
from workspace_core.dispatcher import Dispatcher
from workspace_core.history import History
from workspace_shell_dpg.adapter_dpg import SceneState
from workspace_shell_dpg.menu import set_portal_target_command
from workspace_shell_dpg.scene import Scene, SceneCard


# Build a durable portal card with extra metadata fields for target update tests.
def _portal_card(placement_id: str = "portal:p1") -> SceneCard:
    return SceneCard(
        placement_id,
        10,
        20,
        200,
        140,
        label="Portal",
        kind="portal",
        representation_id="portal_frame",
        portal={
            "target": {"canvas_id": "stub", "kind": "placeholder"},
            "mode": "enter",
            "mutability": "read_only_linked",
            "view_state": {"zoom": 2},
            "extensions": {"custom": True},
        },
        source_path=None,
    )


# Check that setting a portal target stores the trimmed path and preserves other portal metadata.
def test_set_portal_target_sets_path_and_preserves_other_portal_fields():
    scene = Scene(cards=[_portal_card()])
    history = History()
    dispatcher = Dispatcher(SceneState(scene), history=history)

    result = dispatcher.dispatch(set_portal_target_command("portal:p1", "  ../maps  "))

    assert result.ok is True
    portal = scene.card_by_id("portal:p1").portal
    assert portal["target"] == {"path": "../maps", "kind": "folder_canvas"}
    assert portal["mode"] == "enter"
    assert portal["mutability"] == "read_only_linked"
    assert portal["view_state"] == {"zoom": 2}
    assert portal["extensions"] == {"custom": True}
    assert [entry.name for entry in history.entries] == ["set_portal_target"]
    assert history.entries[0].scope == CommandScope.VIEW_LOCAL
    assert history.entries[0].reversible is True


# Check that setting an empty or whitespace portal target clears it back to the stub placeholder.
def test_set_portal_target_clears_to_stub_on_empty_path():
    scene = Scene(cards=[_portal_card()])
    scene.card_by_id("portal:p1").portal["target"] = {"path": "../maps", "kind": "folder_canvas"}
    history = History()
    dispatcher = Dispatcher(SceneState(scene), history=history)

    empty_result = dispatcher.dispatch(set_portal_target_command("portal:p1", ""))
    whitespace_result = dispatcher.dispatch(set_portal_target_command("portal:p1", "   "))

    assert empty_result.ok is True
    assert whitespace_result.ok is True
    assert scene.card_by_id("portal:p1").portal["target"] == {"canvas_id": "stub", "kind": "placeholder"}
    assert [entry.name for entry in history.entries] == ["set_portal_target", "set_portal_target"]


# Check that setting a portal target rejects an unknown card or malformed payload without changing state.
def test_set_portal_target_rejects_missing_or_unknown_card():
    scene = Scene(cards=[_portal_card()])
    history = History()
    dispatcher = Dispatcher(SceneState(scene), history=history)

    unknown = dispatcher.dispatch(set_portal_target_command("portal:missing", "../maps"))
    from workspace_core.commands import Command

    malformed = dispatcher.dispatch(
        Command(
            name="set_portal_target",
            scope=CommandScope.VIEW_LOCAL,
            reversible=True,
            payload={"placement_id": "portal:p1"},
        )
    )

    assert unknown.ok is False
    assert malformed.ok is False
    assert scene.card_by_id("portal:p1").portal["target"] == {"canvas_id": "stub", "kind": "placeholder"}
    assert history.entries == []
