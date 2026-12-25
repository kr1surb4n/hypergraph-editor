from workspace_core.commands import CommandScope
from workspace_core.dispatcher import Dispatcher
from workspace_core.history import History
from workspace_shell_dpg.adapter_dpg import SceneState
from workspace_shell_dpg.menu import build_canvas_menu, build_context_menu
from workspace_shell_dpg.representation_defaults import default_registry
from workspace_shell_dpg.scene import Scene, SceneCard


# Find a top level entry of a menu by its label.
def _find_item(model, label):
    for item in model.items:
        if item.label == label:
            return item
    raise AssertionError(f"no menu entry labelled {label!r}")


# Check that right-clicking empty canvas offers the add-note action.
def test_canvas_menu_includes_add_note_action():
    model = build_canvas_menu(world_x=100.0, world_y=200.0)

    labels = [item.label for item in model.items]

    assert "Add note" in labels


# Check that the add-note action builds a view-local, reversible create command at the click position.
def test_canvas_menu_add_note_builds_add_note_command():
    model = build_canvas_menu(world_x=100.0, world_y=200.0)

    cmd = _find_item(model, "Add note").action.build_command()

    assert cmd.name == "add_note"
    assert cmd.scope == CommandScope.VIEW_LOCAL
    assert cmd.reversible is True
    assert cmd.payload["x"] == 100.0
    assert cmd.payload["y"] == 200.0


# Check that a new note gets a durable virtual-note payload with the placeholder and a usable minimum size.
def test_canvas_menu_add_note_payload_describes_new_virtual_note():
    model = build_canvas_menu(world_x=10.0, world_y=20.0)

    payload = _find_item(model, "Add note").action.build_command().payload

    assert payload["placement_id"].startswith("note:")
    assert payload["label"] == "New note"
    assert payload["kind"] == "note"
    assert payload["representation_id"] == "virtual_note"
    assert payload["note_text"] == "New note"
    assert payload["ephemeral"] is False
    assert payload["source_path"] is None
    assert payload["w"] >= 120.0
    assert payload["h"] >= 80.0


# Check that every built add-note command gets its own unique id so notes never collide.
def test_canvas_menu_add_note_commands_get_unique_ids():
    model = build_canvas_menu(world_x=0.0, world_y=0.0)
    action = _find_item(model, "Add note").action

    first = action.build_command().payload["placement_id"]
    second = action.build_command().payload["placement_id"]

    assert first != second


# Check that a caller can supply the id factory so the id stays controllable in tests and tooling.
def test_canvas_menu_add_note_accepts_id_factory():
    model = build_canvas_menu(world_x=0.0, world_y=0.0, placement_id_factory=lambda: "note:fixed")

    payload = _find_item(model, "Add note").action.build_command().payload

    assert payload["placement_id"] == "note:fixed"


# Check that the add-note command really creates a durable note card through the dispatcher.
def test_canvas_menu_add_note_command_creates_a_note_through_dispatcher():
    scene = Scene(cards=[])
    history = History()
    dispatcher = Dispatcher(SceneState(scene), history=history)
    model = build_canvas_menu(world_x=150.0, world_y=250.0)

    result = dispatcher.dispatch(_find_item(model, "Add note").action.build_command())

    assert result.ok is True
    card = scene.cards[0]
    assert card.kind == "note"
    assert card.representation_id == "virtual_note"
    assert card.ephemeral is False
    assert (card.x, card.y) == (150.0, 250.0)
    assert card.note_text == "New note"
    # Creating a note is a reversible view-local change, so it lands in history.
    assert [entry.name for entry in history.entries] == ["add_note"]


# Check that a virtual note card offers the edit-note action in its context menu.
def test_card_menu_includes_edit_note_for_virtual_note():
    card = SceneCard("n1", 0, 0, 160, 80, label="Note", kind="note", representation_id="virtual_note")

    model = build_context_menu(target=card, registry=default_registry())

    assert "Edit note" in [item.label for item in model.items]


# Check that edit-note is offered even when the card carries the note representation directly.
def test_card_menu_includes_edit_note_for_note_representation():
    card = SceneCard("n1", 0, 0, 160, 80, label="Thing", kind="other", representation_id="virtual_note")

    model = build_context_menu(target=card, registry=default_registry())

    assert "Edit note" in [item.label for item in model.items]


# Check that file-backed cards do not get the note-only edit entry.
def test_card_menu_omits_edit_note_for_file_card():
    card = SceneCard("fs:a.txt", 0, 0, 160, 80, label="a.txt", kind="file", source_path="a.txt")

    model = build_context_menu(target=card, registry=default_registry())

    assert "Edit note" not in [item.label for item in model.items]


# Check that the edit-note entry builds a view-local intent that names the card to edit.
def test_card_menu_edit_note_builds_view_local_intent_command():
    card = SceneCard("n1", 0, 0, 160, 80, label="Note", kind="note", representation_id="virtual_note")
    model = build_context_menu(target=card, registry=default_registry())

    cmd = _find_item(model, "Edit note").action.build_command()

    assert cmd.name == "edit_note"
    assert cmd.scope == CommandScope.VIEW_LOCAL
    # The intent only asks the shell to open the editor, so it never changes saved state itself.
    assert cmd.reversible is False
    assert cmd.payload == {"placement_id": "n1"}


# Check that right-clicking empty canvas offers the add-portal-placeholder action.
def test_canvas_menu_includes_add_portal_placeholder_action():
    model = build_canvas_menu(world_x=100.0, world_y=200.0)

    labels = [item.label for item in model.items]

    assert "Add portal placeholder" in labels


# Check that the add-portal action builds a view-local, reversible create command at the click position.
def test_canvas_menu_add_portal_builds_view_local_reversible_command():
    model = build_canvas_menu(world_x=100.0, world_y=200.0)

    cmd = _find_item(model, "Add portal placeholder").action.build_command()

    assert cmd.name == "add_portal"
    assert cmd.scope == CommandScope.VIEW_LOCAL
    assert cmd.reversible is True
    assert cmd.payload["x"] == 100.0
    assert cmd.payload["y"] == 200.0
    assert cmd.payload["w"] == 200.0
    assert cmd.payload["h"] == 140.0
    assert cmd.payload["label"] == "Portal"
    assert cmd.payload["kind"] == "portal"
    assert cmd.payload["ephemeral"] is False
    assert cmd.payload["source_path"] is None
    assert cmd.payload["placement_id"].startswith("portal:")
    assert cmd.payload["representation_id"] == "portal_frame"


# Check that the add-portal payload carries the default portal metadata and a stub target.
def test_canvas_menu_add_portal_payload_contains_portal_metadata_defaults():
    model = build_canvas_menu(world_x=10.0, world_y=20.0)

    payload = _find_item(model, "Add portal placeholder").action.build_command().payload
    portal = payload["portal"]

    assert portal["mode"] == "open_in_place"
    assert portal["mutability"] == "read_only_linked"
    assert portal["view_state"] == {}
    assert portal["extensions"] == {}
    assert portal["target"] == {"canvas_id": "stub", "kind": "placeholder"}


# Check that every built add-portal command gets its own unique id so portals never collide.
def test_canvas_menu_add_portal_commands_get_unique_ids():
    model = build_canvas_menu(world_x=0.0, world_y=0.0)
    action = _find_item(model, "Add portal placeholder").action

    first = action.build_command().payload["placement_id"]
    second = action.build_command().payload["placement_id"]

    assert first != second


# Check that a caller can supply the portal id factory so the id stays controllable in tests and tooling.
def test_canvas_menu_add_portal_accepts_id_factory():
    model = build_canvas_menu(
        world_x=0.0,
        world_y=0.0,
        portal_placement_id_factory=lambda: "portal:fixed",
    )

    payload = _find_item(model, "Add portal placeholder").action.build_command().payload

    assert payload["placement_id"] == "portal:fixed"


# Build a portal card with optional projection state for menu tests.
def _portal_card(projection=None):
    portal = {
        "target": {"path": "../maps", "kind": "folder_canvas"},
        "mode": "open_in_place",
        "mutability": "read_only_linked",
        "view_state": {},
    }
    if projection is not None:
        portal["view_state"]["projection"] = projection
    return SceneCard(
        "portal:p1",
        0,
        0,
        200,
        140,
        label="Portal",
        kind="portal",
        representation_id="portal_frame",
        portal=portal,
    )


# Check that a closed portal offers the action to open its projection in place.
def test_portal_menu_offers_open_in_place_when_projection_closed():
    card = _portal_card(projection={"open": False, "pan_x": 1.0, "pan_y": 2.0, "zoom": 1.5})

    model = build_context_menu(target=card, registry=default_registry())
    cmd = _find_item(model, "Open in place").action.build_command()

    assert cmd.name == "set_portal_projection"
    assert cmd.scope == CommandScope.VIEW_LOCAL
    assert cmd.reversible is True
    assert cmd.payload == {"placement_id": "portal:p1", "open": True}
    assert "Close projection" not in [item.label for item in model.items]


# Check that an open portal offers the action to close its projection.
def test_portal_menu_offers_close_projection_when_projection_open():
    card = _portal_card(projection={"open": True, "pan_x": 0.0, "pan_y": 0.0, "zoom": 1.0})

    model = build_context_menu(target=card, registry=default_registry())
    cmd = _find_item(model, "Close projection").action.build_command()

    assert cmd.name == "set_portal_projection"
    assert cmd.scope == CommandScope.VIEW_LOCAL
    assert cmd.reversible is True
    assert cmd.payload == {"placement_id": "portal:p1", "open": False}
    assert "Open in place" not in [item.label for item in model.items]


# Check that the portal projection toggle appears in a sensible order with other portal actions.
def test_portal_menu_orders_projection_toggle_with_portal_actions():
    card = _portal_card()

    labels = [item.label for item in build_context_menu(target=card, registry=default_registry()).items]

    assert labels.index("Enter") < labels.index("Open in place") < labels.index("Set target…") < labels.index("Inspect")
