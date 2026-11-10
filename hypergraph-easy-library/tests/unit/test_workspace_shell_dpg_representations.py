from workspace_core.commands import Command, CommandScope
from workspace_core.dispatcher import Dispatcher
from workspace_core.history import History
from workspace_core.representations import set_representation_command
from workspace_shell_dpg.adapter_dpg import SceneState
from workspace_shell_dpg.scene import Scene, SceneCard


# Check that the set_representation command changes the card through the dispatcher.
def test_set_representation_command_updates_card_via_dispatcher():
    scene = Scene(cards=[SceneCard("p1", 0, 0, 100, 50, label="A", kind="note", representation_id="fallback")])
    dispatcher = Dispatcher(SceneState(scene), history=History())
    cmd = Command(name="set_representation", scope=CommandScope.VIEW_LOCAL, reversible=True, payload={"placement_id": "p1", "representation_id": "virtual_note"})
    result = dispatcher.dispatch(cmd)
    assert result.ok is True
    assert scene.card_by_id("p1").representation_id == "virtual_note"


# Check that the command built by the core factory changes the card the same way.
def test_core_set_representation_factory_updates_card_via_dispatcher():
    scene = Scene(cards=[SceneCard("n1", 0, 0, 100, 50, label="A", kind="note", representation_id="fallback")])
    dispatcher = Dispatcher(SceneState(scene), history=History())

    result = dispatcher.dispatch(set_representation_command("n1", "virtual_note"))

    assert result.ok is True
    assert scene.card_by_id("n1").representation_id == "virtual_note"


# Check that a committed representation change is recorded so it can be undone later.
def test_set_representation_command_is_recorded_in_history():
    scene = Scene(cards=[SceneCard("p1", 0, 0, 100, 50, kind="note", representation_id="fallback")])
    history = History()
    dispatcher = Dispatcher(SceneState(scene), history=history)

    dispatcher.dispatch(set_representation_command("p1", "virtual_note"))

    assert [entry.name for entry in history.entries] == ["set_representation"]
    assert history.can_undo() is True


# Check that an unknown placement leaves the scene untouched instead of half applying.
def test_set_representation_command_for_unknown_placement_leaves_scene_unchanged():
    scene = Scene(cards=[SceneCard("p1", 0, 0, 100, 50, kind="note", representation_id="fallback")])
    dispatcher = Dispatcher(SceneState(scene), history=History())

    result = dispatcher.dispatch(set_representation_command("missing", "virtual_note"))

    assert result.ok is False
    assert scene.card_by_id("p1").representation_id == "fallback"


# Check that a command without a complete payload leaves the scene untouched.
def test_set_representation_command_with_missing_payload_leaves_scene_unchanged():
    scene = Scene(cards=[SceneCard("p1", 0, 0, 100, 50, kind="note", representation_id="fallback")])
    dispatcher = Dispatcher(SceneState(scene), history=History())

    result = dispatcher.dispatch(
        Command(name="set_representation", scope=CommandScope.VIEW_LOCAL, reversible=True, payload={"placement_id": "p1"})
    )

    assert result.ok is False
    assert scene.card_by_id("p1").representation_id == "fallback"


# Check that the state reports commands it does not know as not handled.
def test_unknown_command_is_not_handled():
    scene = Scene(cards=[SceneCard("p1", 0, 0, 100, 50, kind="note", representation_id="fallback")])
    dispatcher = Dispatcher(SceneState(scene), history=History())

    result = dispatcher.dispatch(
        Command(name="rename_card", scope=CommandScope.VIEW_LOCAL, reversible=True, payload={"placement_id": "p1"})
    )

    assert result.ok is False
    assert scene.card_by_id("p1").representation_id == "fallback"
