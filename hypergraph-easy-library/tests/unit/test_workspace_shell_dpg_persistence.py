from pathlib import Path

from workspace_shell_dpg.adapter_dpg import initial_scene
from workspace_shell_dpg.persistence import load_shell_canvas, save_shell_canvas
from workspace_shell_dpg.scene import Scene, SceneCard


# Save one virtual note card into a fresh canvas sidecar folder.
def _save_note(folder: Path, placement_id: str, x: float, y: float, representation_id: str = "virtual_note", note_text: str = "remember the milk") -> None:
    scene = Scene(cards=[SceneCard(placement_id, x, y, 160, 80, label="Note", kind="note", representation_id=representation_id, note_text=note_text)])
    save_shell_canvas(folder, scene)


# The startup scene keeps the demo cards when no persisted canvas exists.
def test_initial_scene_keeps_demo_cards_without_persisted_canvas(tmp_path: Path):
    scene = initial_scene(tmp_path)

    assert [card.placement_id for card in scene.cards] == ["p1", "p2", "p3"]


# A persisted card replaces the demo card that shares its placement id.
def test_initial_scene_overlays_persisted_card_onto_demo_card(tmp_path: Path):
    _save_note(tmp_path, "p1", 55.0, 66.0, representation_id="virtual_note", note_text="persisted note")

    scene = initial_scene(tmp_path)
    card = scene.find_card("p1")

    assert card is not None
    assert card.x == 55.0 and card.y == 66.0
    assert card.representation_id == "virtual_note"
    assert card.note_text == "persisted note"
    # Demo cards that no persisted card claimed keep their demo values.
    assert scene.find_card("p2").label == "Card B"


# Persisted cards that the demo scene does not know are appended to the demo scene.
def test_initial_scene_appends_persisted_cards_the_demo_scene_does_not_have(tmp_path: Path):
    _save_note(tmp_path, "n1", 12.0, 34.0, representation_id="virtual_note", note_text="persisted note")

    scene = initial_scene(tmp_path)

    card = scene.find_card("n1")

    assert card is not None
    assert card.x == 12.0 and card.y == 34.0
    assert card.representation_id == "virtual_note"


# A persisted sidecar that holds no cards leaves the demo scene untouched.
def test_initial_scene_keeps_demo_scene_when_persisted_canvas_has_no_cards(tmp_path: Path):
    save_shell_canvas(tmp_path, Scene())

    scene = initial_scene(tmp_path)

    assert [card.placement_id for card in scene.cards] == ["p1", "p2", "p3"]


def test_virtual_note_round_trips_through_canvas_sidecar(tmp_path: Path):
    scene = Scene(cards=[
        SceneCard("n1", 10, 20, 160, 80, label="Note", kind="note", representation_id="virtual_note", ephemeral=False),
    ])
    save_shell_canvas(tmp_path, scene)
    loaded = load_shell_canvas(tmp_path)
    assert len(loaded.cards) == 1
    c = loaded.cards[0]
    assert c.placement_id == "n1" and c.representation_id == "virtual_note" and c.ephemeral is False


def test_ephemeral_objects_are_not_persisted(tmp_path: Path):
    scene = Scene(cards=[
        SceneCard("e1", 0, 0, 100, 50, label="Temp", kind="note", representation_id="virtual_note", ephemeral=True),
        SceneCard("n1", 1, 2, 100, 50, label="Durable", kind="note", representation_id="virtual_note", ephemeral=False),
    ])
    save_shell_canvas(tmp_path, scene)
    loaded = load_shell_canvas(tmp_path)
    ids = [c.placement_id for c in loaded.cards]
    assert "e1" not in ids and "n1" in ids


def test_durable_virtual_note_keeps_note_text_and_placement(tmp_path: Path):
    scene = Scene(cards=[
        SceneCard(
            "n1",
            10,
            20,
            160,
            80,
            label="Note",
            kind="note",
            representation_id="virtual_note",
            ephemeral=False,
            note_text="remember the milk",
        ),
    ])
    save_shell_canvas(tmp_path, scene)
    loaded = load_shell_canvas(tmp_path)
    assert len(loaded.cards) == 1
    card = loaded.cards[0]
    assert card.placement_id == "n1"
    assert card.x == 10 and card.y == 20 and card.w == 160 and card.h == 80
    assert card.note_text == "remember the milk"
    assert card.representation_id == "virtual_note"
    assert card.ephemeral is False


def test_load_shell_canvas_returns_empty_scene_when_no_sidecar_exists(tmp_path: Path):
    loaded = load_shell_canvas(tmp_path)
    assert len(loaded.cards) == 0
