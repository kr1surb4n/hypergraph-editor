# Tests for setting portal projection state through the shell scene command.

from workspace_core.commands import Command, CommandScope
from workspace_core.dispatcher import Dispatcher
from workspace_core.history import History
from workspace_shell_dpg.adapter_dpg import SceneState
from workspace_shell_dpg.menu import set_portal_projection_command
from workspace_shell_dpg.scene import Scene, SceneCard


# Build a durable portal card with extra metadata fields for projection update tests.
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
            "target": {"path": "../maps", "kind": "folder_canvas"},
            "mode": "enter",
            "mutability": "read_only_linked",
            "view_state": {"custom_flag": True},
            "extensions": {"custom": True},
            "extra": "keep",
        },
        source_path=None,
    )


# Check that opening a projection without existing state uses the default camera.
def test_set_portal_projection_open_defaults_camera_when_missing():
    scene = Scene(cards=[_portal_card()])
    history = History()
    dispatcher = Dispatcher(SceneState(scene), history=history)

    result = dispatcher.dispatch(set_portal_projection_command("portal:p1", open=True))

    assert result.ok is True
    portal = scene.card_by_id("portal:p1").portal
    assert portal["view_state"]["projection"] == {"open": True, "pan_x": 0.0, "pan_y": 0.0, "zoom": 1.0}
    assert portal["view_state"]["custom_flag"] is True
    assert portal["target"] == {"path": "../maps", "kind": "folder_canvas"}
    assert portal["mode"] == "enter"
    assert portal["mutability"] == "read_only_linked"
    assert portal["extensions"] == {"custom": True}
    assert portal["extra"] == "keep"
    assert [entry.name for entry in history.entries] == ["set_portal_projection"]
    assert history.entries[0].scope == CommandScope.VIEW_LOCAL
    assert history.entries[0].reversible is True


# Check that closing a projection preserves the existing camera unless fields are provided.
def test_set_portal_projection_close_preserves_camera():
    card = _portal_card()
    card.portal["view_state"]["projection"] = {"open": True, "pan_x": 12.5, "pan_y": -3.0, "zoom": 2.0}
    scene = Scene(cards=[card])
    history = History()
    dispatcher = Dispatcher(SceneState(scene), history=history)

    result = dispatcher.dispatch(set_portal_projection_command("portal:p1", open=False))

    assert result.ok is True
    assert scene.card_by_id("portal:p1").portal["view_state"]["projection"] == {
        "open": False,
        "pan_x": 12.5,
        "pan_y": -3.0,
        "zoom": 2.0,
    }
    assert history.entries and history.entries[0].name == "set_portal_projection"


# Check that updating camera fields preserves open state and other portal fields.
def test_set_portal_projection_updates_camera_and_preserves_fields():
    card = _portal_card()
    card.portal["view_state"]["projection"] = {"open": True, "pan_x": 1.0, "pan_y": 2.0, "zoom": 1.0}
    scene = Scene(cards=[card])
    history = History()
    dispatcher = Dispatcher(SceneState(scene), history=history)

    result = dispatcher.dispatch(set_portal_projection_command("portal:p1", pan_x=30.0, zoom=1.5))

    assert result.ok is True
    portal = scene.card_by_id("portal:p1").portal
    assert portal["view_state"]["projection"] == {"open": True, "pan_x": 30.0, "pan_y": 2.0, "zoom": 1.5}
    assert portal["view_state"]["custom_flag"] is True
    assert portal["target"] == {"path": "../maps", "kind": "folder_canvas"}
    assert portal["mode"] == "enter"
    assert portal["mutability"] == "read_only_linked"
    assert portal["extensions"] == {"custom": True}
    assert portal["extra"] == "keep"


# Check that invalid projection updates are rejected without changing scene state.
def test_set_portal_projection_rejects_unknown_non_portal_and_malformed_payload():
    portal = _portal_card("portal:p1")
    note = SceneCard("note:n1", 0, 0, 180, 120, label="Note", kind="note", representation_id="virtual_note")
    scene = Scene(cards=[portal, note])
    history = History()
    dispatcher = Dispatcher(SceneState(scene), history=history)
    before_portal = {
        **portal.portal,
        "view_state": dict(portal.portal["view_state"]),
    }

    unknown = dispatcher.dispatch(set_portal_projection_command("portal:missing", open=True))
    non_portal = dispatcher.dispatch(set_portal_projection_command("note:n1", open=True))
    missing_id = dispatcher.dispatch(
        Command(
            name="set_portal_projection",
            scope=CommandScope.VIEW_LOCAL,
            reversible=True,
            payload={"open": True},
        )
    )
    no_fields = dispatcher.dispatch(
        Command(
            name="set_portal_projection",
            scope=CommandScope.VIEW_LOCAL,
            reversible=True,
            payload={"placement_id": "portal:p1"},
        )
    )

    assert unknown.ok is False
    assert non_portal.ok is False
    assert missing_id.ok is False
    assert no_fields.ok is False
    assert scene.card_by_id("portal:p1").portal == before_portal
    assert history.entries == []
