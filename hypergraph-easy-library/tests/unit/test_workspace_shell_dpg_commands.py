# Tests for the add-note, set-text, and resize commands handled by the shell scene state.

from workspace_core.commands import Command, CommandScope
from workspace_core.dispatcher import Dispatcher
from workspace_core.history import History
from workspace_shell_dpg.adapter_dpg import SceneState
from workspace_shell_dpg.scene import Scene, SceneCard


# Build a view-local reversible command with the given name and payload.
def _command(name, payload):
    return Command(name=name, scope=CommandScope.VIEW_LOCAL, reversible=True, payload=payload)


# Build the full note payload the adapter is expected to dispatch for a new durable note.
def _add_note_payload(placement_id="note:abc123"):
    return {
        "placement_id": placement_id,
        "x": 50,
        "y": 60,
        "w": 180,
        "h": 120,
        "label": "New note",
        "kind": "note",
        "representation_id": "virtual_note",
        "note_text": "New note",
        "ephemeral": False,
        "source_path": None,
    }


# Check that add_note appends a durable virtual note and records it in history.
def test_add_note_command_creates_durable_virtual_note_via_dispatcher():
    scene = Scene(cards=[])
    history = History()
    dispatcher = Dispatcher(SceneState(scene), history=history)

    result = dispatcher.dispatch(_command("add_note", _add_note_payload()))

    assert result.ok is True
    card = scene.card_by_id("note:abc123")
    assert card.kind == "note"
    assert card.representation_id == "virtual_note"
    assert card.note_text == "New note"
    assert card.ephemeral is False
    assert card.source_path is None
    assert (card.x, card.y, card.w, card.h) == (50.0, 60.0, 180.0, 120.0)
    assert [entry.name for entry in history.entries] == ["add_note"]


# Check that add_note refuses a duplicate placement id without changing the scene or history.
def test_add_note_command_rejects_duplicate_placement_id():
    scene = Scene(cards=[SceneCard("note:abc123", 0, 0, 160, 80, kind="note", note_text="old")])
    history = History()
    dispatcher = Dispatcher(SceneState(scene), history=history)

    result = dispatcher.dispatch(_command("add_note", _add_note_payload()))

    assert result.ok is False
    assert len(scene.cards) == 1
    assert scene.card_by_id("note:abc123").note_text == "old"
    assert history.entries == []


# Check that add_note refuses a payload without a placement id.
def test_add_note_command_rejects_missing_placement_id():
    scene = Scene(cards=[])
    history = History()
    dispatcher = Dispatcher(SceneState(scene), history=history)
    payload = _add_note_payload()
    del payload["placement_id"]

    result = dispatcher.dispatch(_command("add_note", payload))

    assert result.ok is False
    assert scene.cards == []
    assert history.entries == []


# Check that add_note rejects non-numeric geometry cleanly instead of raising.
def test_add_note_command_rejects_malformed_geometry():
    scene = Scene(cards=[])
    history = History()
    dispatcher = Dispatcher(SceneState(scene), history=history)
    payload = _add_note_payload()
    payload["x"] = "not-a-number"

    result = dispatcher.dispatch(_command("add_note", payload))

    assert result.ok is False
    assert scene.cards == []
    assert history.entries == []


# Check that add_note grows an undersized note up to the minimum card size.
def test_add_note_command_enforces_minimum_size():
    scene = Scene(cards=[])
    dispatcher = Dispatcher(SceneState(scene), history=History())
    payload = _add_note_payload()
    payload["w"] = 10
    payload["h"] = 10

    result = dispatcher.dispatch(_command("add_note", payload))

    assert result.ok is True
    card = scene.card_by_id("note:abc123")
    assert card.w >= 120.0
    assert card.h >= 80.0


# Check that set_note_text updates an existing note and records the command in history.
def test_set_note_text_command_updates_note_text():
    scene = Scene(cards=[SceneCard("n1", 0, 0, 160, 80, kind="note", note_text="old")])
    history = History()
    dispatcher = Dispatcher(SceneState(scene), history=history)

    result = dispatcher.dispatch(_command("set_note_text", {"placement_id": "n1", "note_text": "new"}))

    assert result.ok is True
    assert scene.card_by_id("n1").note_text == "new"
    assert [entry.name for entry in history.entries] == ["set_note_text"]


# Check that set_note_text refuses an unknown placement and leaves history untouched.
def test_set_note_text_command_rejects_unknown_placement():
    scene = Scene(cards=[SceneCard("n1", 0, 0, 160, 80, kind="note", note_text="old")])
    history = History()
    dispatcher = Dispatcher(SceneState(scene), history=history)

    result = dispatcher.dispatch(_command("set_note_text", {"placement_id": "missing", "note_text": "x"}))

    assert result.ok is False
    assert scene.card_by_id("n1").note_text == "old"
    assert history.entries == []


# Check that set_note_text refuses an incomplete payload, including a missing note body.
def test_set_note_text_command_rejects_incomplete_payload():
    scene = Scene(cards=[SceneCard("n1", 0, 0, 160, 80, kind="note", note_text="old")])
    history = History()
    dispatcher = Dispatcher(SceneState(scene), history=history)

    missing_text = dispatcher.dispatch(_command("set_note_text", {"placement_id": "n1"}))
    missing_id = dispatcher.dispatch(_command("set_note_text", {"note_text": "x"}))

    assert missing_text.ok is False
    assert missing_id.ok is False
    assert scene.card_by_id("n1").note_text == "old"
    assert history.entries == []


# Check that resize_placement updates an existing card and records the command in history.
def test_resize_placement_command_updates_size():
    scene = Scene(cards=[SceneCard("n1", 0, 0, 160, 80, kind="note")])
    history = History()
    dispatcher = Dispatcher(SceneState(scene), history=history)

    result = dispatcher.dispatch(_command("resize_placement", {"placement_id": "n1", "w": 200, "h": 150}))

    assert result.ok is True
    assert scene.card_by_id("n1").w == 200
    assert scene.card_by_id("n1").h == 150
    assert [entry.name for entry in history.entries] == ["resize_placement"]


# Check that resize_placement clamps an undersized request to the minimum card size.
def test_resize_placement_command_enforces_minimum():
    scene = Scene(cards=[SceneCard("n1", 0, 0, 160, 80, kind="note")])
    dispatcher = Dispatcher(SceneState(scene), history=History())

    result = dispatcher.dispatch(_command("resize_placement", {"placement_id": "n1", "w": 10, "h": 10}))

    assert result.ok is True
    assert scene.card_by_id("n1").w == 120.0
    assert scene.card_by_id("n1").h == 80.0


# Check that resize_placement refuses an unknown placement and leaves history untouched.
def test_resize_placement_command_rejects_unknown_placement():
    scene = Scene(cards=[SceneCard("n1", 0, 0, 160, 80, kind="note")])
    history = History()
    dispatcher = Dispatcher(SceneState(scene), history=history)

    result = dispatcher.dispatch(_command("resize_placement", {"placement_id": "missing", "w": 200, "h": 150}))

    assert result.ok is False
    assert (scene.card_by_id("n1").w, scene.card_by_id("n1").h) == (160.0, 80.0)
    assert history.entries == []


# Check that resize_placement rejects malformed sizes cleanly instead of raising.
def test_resize_placement_command_rejects_malformed_size():
    scene = Scene(cards=[SceneCard("n1", 0, 0, 160, 80, kind="note")])
    history = History()
    dispatcher = Dispatcher(SceneState(scene), history=history)

    result = dispatcher.dispatch(_command("resize_placement", {"placement_id": "n1", "w": "wide", "h": 100}))

    assert result.ok is False
    assert (scene.card_by_id("n1").w, scene.card_by_id("n1").h) == (160.0, 80.0)
    assert history.entries == []


# Check that a note missing from the canvas is rejected without touching history.
def test_note_commands_reject_unknown_or_incomplete_targets():
    scene = Scene(cards=[SceneCard("n1", 0, 0, 160, 80, kind="note", note_text="old")])
    history = History()
    dispatcher = Dispatcher(SceneState(scene), history=history)

    text_result = dispatcher.dispatch(_command("set_note_text", {"placement_id": "missing", "note_text": "x"}))
    resize_result = dispatcher.dispatch(_command("resize_placement", {"placement_id": "missing", "w": 1, "h": 1}))

    assert text_result.ok is False
    assert resize_result.ok is False
    assert scene.card_by_id("n1").note_text == "old"
    assert history.entries == []
