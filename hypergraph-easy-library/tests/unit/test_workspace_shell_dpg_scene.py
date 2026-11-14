import pytest

from workspace_shell_dpg.scene import Scene, SceneCard


# Check that a scene keeps committed card bounds unchanged while applying a drag preview offset.
def test_scene_holds_cards_and_preview_does_not_mutate_committed_bounds():
    card = SceneCard(placement_id="p1", x=10, y=20, w=100, h=50, label="note", kind="note")
    scene = Scene(cards=[card])

    scene.set_drag_preview("p1", dx=5, dy=7)

    assert card.x == 10 and card.y == 20
    assert scene.effective_position("p1") == (15, 27)
    assert scene.cards[0] is card


# Check that a card remembers the representation that draws it and is durable by default.
def test_scene_card_tracks_representation_and_ephemeral_flag():
    card = SceneCard(placement_id="n1", x=0, y=0, w=100, h=50, label="Note", kind="note", representation_id="virtual_note")
    assert card.representation_id == "virtual_note"
    assert card.ephemeral is False


# Check that a card without explicit choices falls back to the plain card representation and empty note text.
def test_scene_card_defaults_to_fallback_representation_and_empty_note_text():
    card = SceneCard(placement_id="p1", x=0, y=0, w=100, h=50)
    assert card.representation_id == "fallback"
    assert card.ephemeral is False
    assert card.note_text == ""


# Check that a card can carry the note body that a durable virtual note saves.
def test_scene_card_keeps_note_text_for_virtual_notes():
    card = SceneCard(
        placement_id="n1",
        x=0,
        y=0,
        w=100,
        h=50,
        label="Note",
        kind="note",
        representation_id="virtual_note",
        note_text="remember this",
    )
    assert card.note_text == "remember this"


# Check that only durable cards are offered for saving and ephemeral helpers are left out.
def test_scene_durable_cards_excludes_ephemeral_objects():
    durable = SceneCard(placement_id="n1", x=1, y=2, w=100, h=50, kind="note", representation_id="virtual_note")
    temporary = SceneCard(placement_id="e1", x=3, y=4, w=100, h=50, kind="note", representation_id="virtual_note", ephemeral=True)
    scene = Scene(cards=[durable, temporary])

    saved = scene.durable_cards()

    assert [card.placement_id for card in saved] == ["n1"]


# Check that a file-backed card remembers the source path it points at inside the opened folder.
def test_scene_card_tracks_source_path_for_file_backed_cards():
    card = SceneCard("fs:notes.txt", x=0, y=0, w=100, h=50, label="notes.txt", kind="file", source_path="notes.txt")
    assert card.source_path == "notes.txt"


# Check that a card without a source path stays a canvas-local or virtual note card.
def test_scene_card_defaults_source_path_to_none():
    card = SceneCard("n1", x=0, y=0, w=100, h=50, kind="note")
    assert card.source_path is None


# Check that a resize preview changes the effective size without touching the committed card size.
def test_scene_resize_preview_does_not_mutate_committed_size():
    card = SceneCard(placement_id="n1", x=10, y=20, w=160, h=80, kind="note")
    scene = Scene(cards=[card])

    scene.set_resize_preview("n1", dw=40, dh=30)

    assert (card.w, card.h) == (160, 80)
    assert scene.effective_size("n1") == (200, 110)

    scene.clear_resize_preview("n1")
    assert scene.effective_size("n1") == (160, 80)


# Check that a card without an active resize preview reports its committed size.
def test_scene_effective_size_uses_committed_size_without_preview():
    card = SceneCard(placement_id="n1", x=0, y=0, w=160, h=80, kind="note")
    scene = Scene(cards=[card])

    assert scene.effective_size("n1") == (160, 80)


# Check that clearing every resize preview restores all cards to their committed sizes.
def test_scene_clear_resize_preview_without_id_clears_all_previews():
    first = SceneCard(placement_id="n1", x=0, y=0, w=160, h=80, kind="note")
    second = SceneCard(placement_id="n2", x=200, y=0, w=160, h=80, kind="note")
    scene = Scene(cards=[first, second])

    scene.set_resize_preview("n1", dw=10, dh=10)
    scene.set_resize_preview("n2", dw=20, dh=20)

    scene.clear_resize_preview()

    assert scene.effective_size("n1") == (160, 80)
    assert scene.effective_size("n2") == (160, 80)


# Check that drag and resize previews can be active at the same time without interfering.
def test_scene_drag_and_resize_previews_are_independent():
    card = SceneCard(placement_id="n1", x=10, y=20, w=160, h=80, kind="note")
    scene = Scene(cards=[card])

    scene.set_drag_preview("n1", dx=5, dy=6)
    scene.set_resize_preview("n1", dw=40, dh=30)

    assert scene.effective_position("n1") == (15, 26)
    assert scene.effective_size("n1") == (200, 110)
    assert (card.x, card.y, card.w, card.h) == (10, 20, 160, 80)


# Check that asking for the effective size of a missing placement reports the problem clearly.
def test_scene_effective_size_raises_for_unknown_placement():
    scene = Scene(cards=[])

    with pytest.raises(KeyError):
        scene.effective_size("missing")


# Check that a missing placement can be looked up without raising an error.
def test_scene_find_card_returns_none_for_unknown_placement():
    scene = Scene(cards=[SceneCard(placement_id="p1", x=0, y=0, w=10, h=10)])

    assert scene.find_card("p1") is not None
    assert scene.find_card("missing") is None


# Check that looking up a missing placement by id still reports the problem clearly.
def test_scene_card_by_id_raises_for_unknown_placement():
    scene = Scene(cards=[])

    with pytest.raises(KeyError):
        scene.card_by_id("missing")


# Check that a new card has no portal metadata unless the caller provides it.
def test_scene_card_defaults_portal_metadata_to_none():
    card = SceneCard(placement_id="p1", x=0, y=0, w=100, h=50)
    assert card.portal is None


# Check that a portal card keeps the portal metadata dictionary that describes it.
def test_scene_card_keeps_portal_metadata_dict():
    portal = {
        "target": {"canvas_id": "stub"},
        "mode": "open_in_place",
        "mutability": "read_only_linked",
        "view_state": {},
        "extensions": {},
    }
    card = SceneCard(
        "portal:p1",
        10,
        20,
        200,
        140,
        label="Portal",
        kind="portal",
        portal=portal,
        source_path=None,
    )

    assert card.portal == portal
    assert card.kind == "portal"
    assert card.source_path is None
    assert card.ephemeral is False


# Build hint lines for a portal card that show the label, target, and mode.
def test_portal_hint_lines_include_label_target_and_mode():
    from workspace_shell_dpg.scene import portal_hint_lines

    card = SceneCard(
        "portal:p1",
        0,
        0,
        200,
        140,
        label="Portal",
        kind="portal",
        portal={"target": {"canvas_id": "stub"}, "mode": "open_in_place", "mutability": "read_only_linked"},
    )

    lines = portal_hint_lines(card)

    assert lines[0] == "Portal"
    assert "target: No target" in lines
    assert "mode: open_in_place" in lines


# Show a path target clearly in portal hints when the target points to a folder canvas path.
def test_portal_hint_lines_show_path_target_when_set():
    from workspace_shell_dpg.scene import portal_hint_lines

    card = SceneCard(
        "portal:p2",
        0,
        0,
        200,
        140,
        label="Portal",
        kind="portal",
        portal={"target": {"path": "../maps", "kind": "folder_canvas"}, "mode": "open_in_place"},
    )

    lines = portal_hint_lines(card)

    assert lines[0] == "Portal"
    assert "target: ../maps" in lines
    assert "mode: open_in_place" in lines


# Show a clear no-target indication for stub, missing, or malformed portal targets.
def test_portal_hint_lines_show_no_target_for_stub_or_missing():
    from workspace_shell_dpg.scene import portal_hint_lines

    stub_card = SceneCard(
        "portal:p3",
        0,
        0,
        200,
        140,
        label="Portal",
        kind="portal",
        portal={"target": {"canvas_id": "stub", "kind": "placeholder"}, "mode": "enter"},
    )
    missing_card = SceneCard(
        "portal:p4",
        0,
        0,
        200,
        140,
        label="Portal",
        kind="portal",
        portal={"mode": "open_in_place"},
    )

    stub_lines = portal_hint_lines(stub_card)
    missing_lines = portal_hint_lines(missing_card)

    assert "target: No target" in stub_lines
    assert "mode: enter" in stub_lines
    assert "target: No target" in missing_lines
    assert "mode: open_in_place" in missing_lines


# Treat only portal-kind cards as portals for rendering and hint logic.
def test_portal_detection_treats_only_portal_kind_cards_as_portals():
    from workspace_shell_dpg.persistence import is_portal_card

    portal = SceneCard("portal:p1", 0, 0, 200, 140, label="Portal", kind="portal", portal={"target": "x", "mode": "open_in_place"})
    note = SceneCard("n1", 0, 0, 160, 80, label="Note", kind="note")

    assert is_portal_card(portal) is True
    assert is_portal_card(note) is False
