from pathlib import Path

from workspace_shell_dpg.persistence import load_shell_canvas, save_shell_canvas
from workspace_shell_dpg.scene import Scene, SceneCard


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
