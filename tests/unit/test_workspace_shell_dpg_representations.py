from workspace_core.commands import Command, CommandScope
from workspace_core.dispatcher import Dispatcher
from workspace_core.history import History
from workspace_core.representations import (
    ActionDescriptor,
    RepresentationContext,
    RepresentationRegistry,
    RepresentationSpec,
    set_representation_command,
)
from workspace_shell_dpg.scene_state import SceneState
from workspace_shell_dpg.menu import build_context_menu
from workspace_shell_dpg.representation_defaults import default_registry
from workspace_shell_dpg.scene import Scene, SceneCard


# Find a top level entry of the menu by its label.
def _find_item(model, label):
    for item in model.items:
        if item.label == label:
            return item
    raise AssertionError(f"no menu entry labelled {label!r}")


# Find an entry inside the submenu of the named parent entry.
def _find_subitem(model, parent_label, label):
    parent = _find_item(model, parent_label)
    for item in parent.items:
        if item.label == label:
            return item
    raise AssertionError(f"no submenu entry labelled {label!r} under {parent_label!r}")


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


# Check that the context menu offers the representation switcher and the inspect action.
def test_context_menu_lists_represent_as_and_inspect_for_card():
    card = SceneCard("n1", 0, 0, 100, 50, label="Note", kind="note", representation_id="fallback")
    model = build_context_menu(target=card, registry=default_registry())
    labels = [item.label for item in model.items]
    assert "Represent as..." in labels
    assert "Inspect" in labels


# Check that the submenu lists every representation that applies to the target card.
def test_represent_as_submenu_lists_applicable_representations():
    card = SceneCard("n1", 0, 0, 100, 50, label="Note", kind="note")
    model = build_context_menu(target=card, registry=default_registry())

    submenu = _find_item(model, "Represent as...")

    assert [item.label for item in submenu.items] == ["Virtual note", "Card"]


# Check that picking a representation builds the view-local set_representation command for the card.
def test_represent_as_entry_builds_set_representation_command():
    card = SceneCard("n1", 0, 0, 100, 50, label="Note", kind="note")
    model = build_context_menu(target=card, registry=default_registry())

    item = _find_subitem(model, "Represent as...", "Virtual note")
    cmd = item.action.build_command()

    assert cmd.name == "set_representation"
    assert cmd.scope == CommandScope.VIEW_LOCAL
    assert cmd.reversible is True
    assert cmd.payload == {"placement_id": "n1", "representation_id": "virtual_note"}


# Check that the submenu marks the representation the card is currently drawn with.
def test_represent_as_submenu_marks_current_representation():
    card = SceneCard("n1", 0, 0, 100, 50, kind="note", representation_id="virtual_note")
    model = build_context_menu(target=card, registry=default_registry())

    submenu = _find_item(model, "Represent as...")

    assert [item.label for item in submenu.items if item.checked] == ["Virtual note"]


# Check that the inspect entry builds a read-only command that names the target card.
def test_inspect_entry_builds_read_only_inspect_command():
    card = SceneCard("n1", 0, 0, 100, 50, label="Note", kind="note")
    model = build_context_menu(target=card, registry=default_registry())

    item = _find_item(model, "Inspect")
    cmd = item.action.build_command()

    assert cmd.name == "inspect"
    assert cmd.scope == CommandScope.VIEW_LOCAL
    assert cmd.reversible is False
    assert cmd.payload == {"placement_id": "n1"}


# Check that choosing a representation from the menu switches the card through the dispatcher.
def test_represent_as_entry_switches_card_through_dispatcher():
    card = SceneCard("n1", 0, 0, 100, 50, label="Note", kind="note", representation_id="fallback")
    scene = Scene(cards=[card])
    dispatcher = Dispatcher(SceneState(scene), history=History())
    model = build_context_menu(target=card, registry=default_registry())

    item = _find_subitem(model, "Represent as...", "Virtual note")
    result = dispatcher.dispatch(item.action.build_command())

    assert result.ok is True
    assert scene.card_by_id("n1").representation_id == "virtual_note"


# Check that the actions of the current representation show up with their enabled state.
def test_context_menu_lists_representation_actions_with_enabled_state():
    def make_action(label, allowed_kinds):
        def build_command(**_kwargs):
            return Command(name="rename", scope=CommandScope.VIEW_LOCAL, reversible=False, payload={})

        return ActionDescriptor(
            id="rename",
            label=label,
            command_factory=build_command,
            enabled=lambda obj: getattr(obj, "kind", None) in allowed_kinds,
        )

    registry = RepresentationRegistry()
    registry.register(
        RepresentationSpec(
            id="only",
            label="Only",
            applicable=lambda obj: True,
            actions=(make_action("Rename", {"note"}),),
        )
    )
    note = SceneCard("n1", 0, 0, 100, 50, kind="note", representation_id="only")
    other = SceneCard("f1", 0, 0, 100, 50, kind="file", representation_id="only")

    note_model = build_context_menu(target=note, registry=registry)
    other_model = build_context_menu(target=other, registry=registry)

    assert _find_item(note_model, "Rename").enabled is True
    assert _find_item(other_model, "Rename").enabled is False


# Check that a representation context can be targeted instead of a raw card.
def test_context_menu_accepts_representation_context():
    card = SceneCard("n1", 0, 0, 100, 50, kind="note")
    context = RepresentationContext(obj=card, kind="note")

    model = build_context_menu(target=context, registry=default_registry())

    labels = [item.label for item in model.items]
    assert "Represent as..." in labels
    assert "Inspect" in labels


# Check that a note card resolves to the virtual note representation by default.
def test_default_registry_resolves_virtual_note_for_note_card():
    card = SceneCard("n1", 0, 0, 100, 50, label="Note", kind="note", ephemeral=False)
    registry = default_registry()

    assert registry.resolve_default(card).id == "virtual_note"
    assert [spec.id for spec in registry.applicable_for(card)] == ["virtual_note", "number", "bars", "curve", "fallback"]


# Check that file-backed file and folder cards resolve to the path/name representation by default.
def test_default_registry_resolves_path_name_for_file_backed_cards():
    registry = default_registry()
    file_card = SceneCard("fs:a.txt", 0, 0, 160, 80, label="a.txt", kind="file", source_path="a.txt")
    folder_card = SceneCard("fs:docs", 0, 0, 160, 80, label="docs", kind="folder", source_path="docs")
    assert registry.resolve_default(file_card).id == "path_name"
    assert registry.resolve_default(folder_card).id == "path_name"
    note = SceneCard("n1", 0, 0, 160, 80, label="Note", kind="note", representation_id="virtual_note")
    assert registry.resolve_default(note).id == "virtual_note"


# Check that a card of another kind falls back to the plain card representation.
def test_default_registry_resolves_fallback_for_other_kinds():
    card = SceneCard("f1", 0, 0, 100, 50, label="File", kind="file")

    assert default_registry().resolve_default(card).id == "fallback"


# Check that a throwaway helper is never treated as a durable virtual note.
def test_default_registry_keeps_ephemeral_helpers_on_the_fallback_representation():
    card = SceneCard("e1", 0, 0, 100, 50, label="Temp", kind="note", ephemeral=True)

    assert default_registry().resolve_default(card).id == "fallback"


# Check that the fallback representation is flagged as the last resort and fits any object.
def test_fallback_spec_is_flagged_and_applies_to_everything():
    registry = default_registry()

    fallback = registry.get("fallback")

    assert fallback.is_fallback is True
    assert fallback.applies_to(SceneCard("f1", 0, 0, 10, 10, kind="file")) is True


# Check that each call hands out an independent registry so callers may register freely.
def test_default_registry_returns_independent_registries():
    first = default_registry()
    first.register(RepresentationSpec(id="extra", label="Extra"))

    assert "extra" in [spec.id for spec in first.specs()]
    assert "extra" not in [spec.id for spec in default_registry().specs()]


# Check that a file-backed file card can be switched to the preview representation from the menu.
def test_represent_as_menu_offers_preview_for_file_backed_file_and_dispatches():
    card = SceneCard(
        "fs:a.txt",
        0,
        0,
        160,
        80,
        label="a.txt",
        kind="file",
        source_path="a.txt",
        representation_id="path_name",
    )
    scene = Scene(cards=[card])
    dispatcher = Dispatcher(SceneState(scene), history=History())
    model = build_context_menu(target=card, registry=default_registry())

    submenu = _find_item(model, "Represent as...")
    assert "Preview" in [item.label for item in submenu.items]

    item = _find_subitem(model, "Represent as...", "Preview")
    result = dispatcher.dispatch(item.action.build_command())

    assert result.ok is True
    assert scene.card_by_id("fs:a.txt").representation_id == "preview"


# Check that a file-backed folder card can be switched to the preview representation from the menu.
def test_represent_as_menu_offers_preview_for_file_backed_folder():
    card = SceneCard(
        "fs:docs",
        0,
        0,
        160,
        80,
        label="docs",
        kind="folder",
        source_path="docs",
        representation_id="path_name",
    )
    model = build_context_menu(target=card, registry=default_registry())

    submenu = _find_item(model, "Represent as...")
    assert "Preview" in [item.label for item in submenu.items]


# Check that plain and virtual notes without a source path do not offer the preview representation.
def test_represent_as_menu_does_not_offer_preview_for_notes_without_source_path():
    plain_note = SceneCard("n1", 0, 0, 100, 50, label="Note", kind="note")
    virtual_note = SceneCard(
        "n2", 0, 0, 100, 50, label="Note", kind="note", representation_id="virtual_note"
    )

    plain_labels = [item.label for item in _find_item(build_context_menu(plain_note, default_registry()), "Represent as...").items]
    virtual_labels = [item.label for item in _find_item(build_context_menu(virtual_note, default_registry()), "Represent as...").items]

    assert "Preview" not in plain_labels
    assert "Preview" not in virtual_labels


# Check that an image file card offers Image in Represent as and dispatches set_representation.
def test_represent_as_menu_offers_image_for_image_file_card():
    card = SceneCard(
        "fs:photo.png",
        0,
        0,
        160,
        80,
        label="photo.png",
        kind="file",
        source_path="photo.png",
        representation_id="path_name",
    )
    scene = Scene(cards=[card])
    dispatcher = Dispatcher(SceneState(scene), history=History())
    model = build_context_menu(target=card, registry=default_registry())

    submenu = _find_item(model, "Represent as...")
    assert "Image" in [item.label for item in submenu.items]

    item = _find_subitem(model, "Represent as...", "Image")
    result = dispatcher.dispatch(item.action.build_command())

    assert result.ok is True
    assert item.action.build_command().payload == {
        "placement_id": "fs:photo.png",
        "representation_id": "image",
    }
    assert scene.card_by_id("fs:photo.png").representation_id == "image"


# Check that an SVG file card offers Image in the Represent as menu.
def test_represent_as_menu_offers_image_for_svg_file_card():
    card = SceneCard(
        "fs:icon.svg",
        0,
        0,
        160,
        80,
        label="icon.svg",
        kind="file",
        source_path="icon.svg",
        representation_id="path_name",
    )
    model = build_context_menu(target=card, registry=default_registry())

    submenu = _find_item(model, "Represent as...")
    assert "Image" in [item.label for item in submenu.items]


# Check that folder cards and non-image file cards do not offer Image.
def test_represent_as_menu_does_not_offer_image_for_folder_or_non_image():
    folder_card = SceneCard(
        "fs:docs",
        0,
        0,
        160,
        80,
        label="docs",
        kind="folder",
        source_path="docs",
        representation_id="path_name",
    )
    text_card = SceneCard(
        "fs:notes.txt",
        0,
        0,
        160,
        80,
        label="notes.txt",
        kind="file",
        source_path="notes.txt",
        representation_id="path_name",
    )

    folder_labels = [item.label for item in _find_item(build_context_menu(folder_card, default_registry()), "Represent as...").items]
    text_labels = [item.label for item in _find_item(build_context_menu(text_card, default_registry()), "Represent as...").items]

    assert "Image" not in folder_labels
    assert "Image" not in text_labels


# Check that image file cards still resolve to the path/name representation by default.
def test_default_registry_resolves_file_cards_to_path_name_not_image():
    registry = default_registry()
    card = SceneCard(
        "fs:photo.png",
        0,
        0,
        160,
        80,
        label="photo.png",
        kind="file",
        source_path="photo.png",
    )

    assert registry.resolve_default(card).id == "path_name"


# Check that file-backed file and folder cards offer Properties representations in the menu.
def test_represent_as_menu_offers_properties_for_file_and_folder_cards():
    file_card = SceneCard(
        "fs:a.txt",
        0,
        0,
        160,
        80,
        label="a.txt",
        kind="file",
        source_path="a.txt",
        representation_id="path_name",
    )
    folder_card = SceneCard(
        "fs:docs",
        0,
        0,
        160,
        80,
        label="docs",
        kind="folder",
        source_path="docs",
        representation_id="path_name",
    )

    file_labels = [item.label for item in _find_item(build_context_menu(file_card, default_registry()), "Represent as...").items]
    folder_labels = [item.label for item in _find_item(build_context_menu(folder_card, default_registry()), "Represent as...").items]

    assert "Properties" in file_labels
    assert "Properties (raw)" in file_labels
    assert "Properties" in folder_labels
    assert "Properties (raw)" in folder_labels


# Check that selecting Properties representations dispatches set_representation and updates the scene card.
def test_represent_as_menu_dispatches_properties_and_properties_raw():
    # Dispatch the friendly Properties choice for a file-backed file card.
    file_card = SceneCard(
        "fs:a.txt",
        0,
        0,
        160,
        80,
        label="a.txt",
        kind="file",
        source_path="a.txt",
        representation_id="path_name",
    )
    file_scene = Scene(cards=[file_card])
    file_dispatcher = Dispatcher(SceneState(file_scene), history=History())
    file_model = build_context_menu(target=file_card, registry=default_registry())
    file_item = _find_subitem(file_model, "Represent as...", "Properties")
    file_result = file_dispatcher.dispatch(file_item.action.build_command())
    assert file_result.ok is True
    assert file_item.action.build_command().payload == {
        "placement_id": "fs:a.txt",
        "representation_id": "properties",
    }
    assert file_scene.card_by_id("fs:a.txt").representation_id == "properties"

    # Dispatch the raw Properties choice for a file-backed folder card.
    folder_card = SceneCard(
        "fs:docs",
        0,
        0,
        160,
        80,
        label="docs",
        kind="folder",
        source_path="docs",
        representation_id="path_name",
    )
    folder_scene = Scene(cards=[folder_card])
    folder_dispatcher = Dispatcher(SceneState(folder_scene), history=History())
    folder_model = build_context_menu(target=folder_card, registry=default_registry())
    folder_item = _find_subitem(folder_model, "Represent as...", "Properties (raw)")
    folder_result = folder_dispatcher.dispatch(folder_item.action.build_command())
    assert folder_result.ok is True
    assert folder_item.action.build_command().payload == {
        "placement_id": "fs:docs",
        "representation_id": "properties_raw",
    }
    assert folder_scene.card_by_id("fs:docs").representation_id == "properties_raw"


# Check that virtual notes without file-backed source do not offer Properties representations.
def test_represent_as_menu_does_not_offer_properties_for_virtual_notes():
    card = SceneCard(
        "n1",
        0,
        0,
        100,
        50,
        label="Note",
        kind="note",
        representation_id="virtual_note",
    )
    labels = [item.label for item in _find_item(build_context_menu(card, default_registry()), "Represent as...").items]

    assert "Properties" not in labels
    assert "Properties (raw)" not in labels


# Check that the default registry exposes Properties specs and keeps existing context defaults.
def test_default_registry_registers_properties_specs_and_keeps_defaults():
    registry = default_registry()
    file_card = SceneCard("fs:a.txt", 0, 0, 160, 80, label="a.txt", kind="file", source_path="a.txt")
    folder_card = SceneCard("fs:docs", 0, 0, 160, 80, label="docs", kind="folder", source_path="docs")
    note_card = SceneCard("n1", 0, 0, 100, 50, label="Note", kind="note")

    properties = registry.get("properties")
    properties_raw = registry.get("properties_raw")

    # Check that Properties specs have the expected labels, view kind, and applicability.
    assert properties.label == "Properties"
    assert properties_raw.label == "Properties (raw)"
    assert properties.view_kind == "properties"
    assert properties_raw.view_kind == "properties"
    assert properties.applies_to(file_card) is True
    assert properties.applies_to(folder_card) is True
    assert properties_raw.applies_to(file_card) is True
    assert properties_raw.applies_to(folder_card) is True
    assert properties.applies_to(note_card) is False
    assert properties_raw.applies_to(note_card) is False

    # Check that file and folder cards still resolve to path_name by default.
    assert registry.resolve_default(file_card).id == "path_name"
    assert registry.resolve_default(folder_card).id == "path_name"
