import json
from pathlib import Path

from workspace_shell_dpg.canvas_state import ShellCanvasData
from workspace_shell_dpg.folder_scene import build_folder_scene
from workspace_shell_dpg.persistence import load_shell_canvas, save_shell_canvas
from workspace_shell_dpg.scene import Scene, SceneCard


# Save one virtual note card into a fresh canvas sidecar folder.
def _save_note(folder: Path, placement_id: str, x: float, y: float, representation_id: str = "virtual_note", note_text: str = "remember the milk") -> None:
    scene = Scene(cards=[SceneCard(placement_id, x, y, 160, 80, label="Note", kind="note", representation_id=representation_id, note_text=note_text)])
    save_shell_canvas(folder, scene)


# Build the startup scene by merging the folder listing with the saved shell canvas scene.
def _initial_scene(folder: Path) -> Scene:
    # Load saved canvas data and merge only its card scene with the current folder listing.
    return build_folder_scene(folder, load_shell_canvas(folder).scene)


# The startup scene is empty when the folder has no entries and no persisted canvas.
def test_initial_scene_empty_for_empty_folder_without_canvas(tmp_path: Path):
    scene = _initial_scene(tmp_path)

    assert [card.placement_id for card in scene.cards] == []


# A persisted virtual note is restored into the startup scene.
def test_initial_scene_restores_persisted_virtual_note(tmp_path: Path):
    _save_note(tmp_path, "p1", 55.0, 66.0, representation_id="virtual_note", note_text="persisted note")

    scene = _initial_scene(tmp_path)
    card = scene.find_card("p1")

    assert card is not None
    assert card.x == 55.0 and card.y == 66.0
    assert card.representation_id == "virtual_note"
    assert card.note_text == "persisted note"


# Persisted virtual notes that the folder listing does not know are preserved.
def test_initial_scene_preserves_persisted_cards_not_in_listing(tmp_path: Path):
    _save_note(tmp_path, "n1", 12.0, 34.0, representation_id="virtual_note", note_text="persisted note")

    scene = _initial_scene(tmp_path)

    card = scene.find_card("n1")

    assert card is not None
    assert card.x == 12.0 and card.y == 34.0
    assert card.representation_id == "virtual_note"


# A persisted sidecar that holds no cards leaves the startup scene empty for an empty folder.
def test_initial_scene_empty_for_empty_folder_with_empty_canvas(tmp_path: Path):
    save_shell_canvas(tmp_path, Scene())

    scene = _initial_scene(tmp_path)

    assert [card.placement_id for card in scene.cards] == []


def test_virtual_note_round_trips_through_canvas_sidecar(tmp_path: Path):
    scene = Scene(cards=[
        SceneCard("n1", 10, 20, 160, 80, label="Note", kind="note", representation_id="virtual_note", ephemeral=False),
    ])
    save_shell_canvas(tmp_path, scene)
    loaded = load_shell_canvas(tmp_path)
    assert len(loaded.scene.cards) == 1
    c = loaded.scene.cards[0]
    assert c.placement_id == "n1" and c.representation_id == "virtual_note" and c.ephemeral is False


def test_ephemeral_objects_are_not_persisted(tmp_path: Path):
    scene = Scene(cards=[
        SceneCard("e1", 0, 0, 100, 50, label="Temp", kind="note", representation_id="virtual_note", ephemeral=True),
        SceneCard("n1", 1, 2, 100, 50, label="Durable", kind="note", representation_id="virtual_note", ephemeral=False),
    ])
    save_shell_canvas(tmp_path, scene)
    loaded = load_shell_canvas(tmp_path)
    ids = [c.placement_id for c in loaded.scene.cards]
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
    assert len(loaded.scene.cards) == 1
    card = loaded.scene.cards[0]
    assert card.placement_id == "n1"
    assert card.x == 10 and card.y == 20 and card.w == 160 and card.h == 80
    assert card.note_text == "remember the milk"
    assert card.representation_id == "virtual_note"
    assert card.ephemeral is False


def test_load_shell_canvas_returns_empty_scene_when_no_sidecar_exists(tmp_path: Path):
    loaded = load_shell_canvas(tmp_path)
    assert len(loaded.scene.cards) == 0


# Check that a file-backed card keeps its source path through a save and load round trip.
def test_file_backed_card_round_trips_source_path(tmp_path: Path):
    scene = Scene(cards=[
        SceneCard("fs:notes.txt", 10, 20, 160, 80, label="notes.txt", kind="file", representation_id="path_name", source_path="notes.txt"),
    ])
    save_shell_canvas(tmp_path, scene)
    loaded = load_shell_canvas(tmp_path)
    c = loaded.scene.cards[0]
    assert c.placement_id == "fs:notes.txt" and c.source_path == "notes.txt" and c.kind == "file"


# Check that an older version 1 virtual note sidecar still loads with no source path.
def test_loads_version_1_virtual_note_without_source_path(tmp_path: Path):
    sidecar = tmp_path / ".canvas"
    sidecar.mkdir()
    (sidecar / "shell_canvas.json").write_text(
        '{"cards":[{"h":80,"kind":"note","label":"Note","note_text":"hi","placement_id":"n1","representation_id":"virtual_note","w":160,"x":1,"y":2}],"version":1}\n',
        encoding="utf-8",
    )
    loaded = load_shell_canvas(tmp_path)
    assert loaded.scene.cards[0].source_path is None and loaded.scene.cards[0].note_text == "hi"


# Check that a saved shell canvas document writes the current version number.
def test_saved_canvas_document_writes_current_version(tmp_path: Path):
    save_shell_canvas(tmp_path, Scene())
    document = json.loads((tmp_path / ".canvas" / "shell_canvas.json").read_text(encoding="utf-8"))
    assert document["version"] == 3


# Check that a note created, edited, and resized through commands persists with its final fields.
def test_note_add_edit_resize_persist_round_trip(tmp_path: Path):
    from workspace_core.commands import Command, CommandScope
    from workspace_core.dispatcher import Dispatcher
    from workspace_core.history import History
    from workspace_shell_dpg.adapter_dpg import SceneState

    scene = Scene(cards=[])
    dispatcher = Dispatcher(SceneState(scene), history=History())
    dispatcher.dispatch(Command(name="add_note", scope=CommandScope.VIEW_LOCAL, reversible=True, payload={
        "placement_id": "note:u1", "x": 10, "y": 20, "w": 180, "h": 120,
        "label": "New note", "kind": "note", "representation_id": "virtual_note",
        "note_text": "hello", "ephemeral": False, "source_path": None,
    }))
    dispatcher.dispatch(Command(name="set_note_text", scope=CommandScope.VIEW_LOCAL, reversible=True, payload={"placement_id": "note:u1", "note_text": "updated"}))
    dispatcher.dispatch(Command(name="resize_placement", scope=CommandScope.VIEW_LOCAL, reversible=True, payload={"placement_id": "note:u1", "w": 220, "h": 140}))
    save_shell_canvas(tmp_path, scene)
    loaded = load_shell_canvas(tmp_path)
    card = loaded.scene.card_by_id("note:u1")
    assert card.note_text == "updated" and card.w == 220 and card.h == 140 and card.ephemeral is False


# Check that a version 1 sidecar normalizes to a minimal canvas and empty portal and proxy lists.
def test_loads_version_1_normalizes_to_canvas_and_empty_portals_proxies(tmp_path: Path):
    sidecar = tmp_path / ".canvas"
    sidecar.mkdir()
    (sidecar / "shell_canvas.json").write_text(
        '{"cards":[{"h":80,"kind":"note","label":"Note","note_text":"hi","placement_id":"n1","representation_id":"virtual_note","w":160,"x":1,"y":2}],"version":1}\n',
        encoding="utf-8",
    )
    loaded = load_shell_canvas(tmp_path)
    assert loaded.scene.cards[0].note_text == "hi"
    assert loaded.canvas is not None
    assert loaded.portals == []
    assert loaded.proxies == []


# Check that a version 2 sidecar normalizes to a minimal canvas and empty portal and proxy lists.
def test_loads_version_2_normalizes_to_canvas_and_empty_portals_proxies(tmp_path: Path):
    sidecar = tmp_path / ".canvas"
    sidecar.mkdir()
    (sidecar / "shell_canvas.json").write_text(
        '{"cards":[{"h":80,"kind":"note","label":"Note","note_text":"hi","placement_id":"n1","representation_id":"virtual_note","w":160,"x":1,"y":2}],"version":2}\n',
        encoding="utf-8",
    )
    loaded = load_shell_canvas(tmp_path)
    assert loaded.scene.cards[0].note_text == "hi"
    assert loaded.canvas is not None
    assert loaded.portals == []
    assert loaded.proxies == []


# Check that a v3 sidecar round-trips canvas, cards, portals, and proxies without losing fields.
def test_v3_round_trip_canvas_portals_proxies_lossless(tmp_path: Path):
    canvas = {"canvas_id": "c1", "source": str(tmp_path), "title": "Demo"}
    scene = Scene(cards=[
        SceneCard("n1", 10, 20, 160, 80, label="Note", kind="note", representation_id="virtual_note", note_text="hi"),
    ])
    portals = [{
        "placement_id": "port1",
        "target": "canvas:child",
        "x": 5,
        "y": 6,
        "w": 200,
        "h": 120,
        "mode": "enter",
        "mutability": "read_only_linked",
        "view_state": {"zoom": 2},
    }]
    proxies = [{
        "placement_id": "proxy1",
        "target": {"canvas_id": "c2", "element_id": "e1"},
        "label": "Ref",
        "mutability": "read_only_linked",
        "x": 30,
        "y": 40,
    }]
    data = ShellCanvasData(canvas=canvas, scene=scene, portals=portals, proxies=proxies)
    save_shell_canvas(tmp_path, data)
    loaded = load_shell_canvas(tmp_path)
    assert loaded.canvas == canvas
    assert len(loaded.scene.cards) == 1
    assert loaded.scene.cards[0].placement_id == "n1"
    assert loaded.scene.cards[0].note_text == "hi"
    assert loaded.portals == portals
    assert loaded.proxies == proxies
    document = json.loads((tmp_path / ".canvas" / "shell_canvas.json").read_text(encoding="utf-8"))
    assert document["version"] == 3


# Check that saving always writes a version 3 shell canvas document.
def test_save_always_writes_version_3(tmp_path: Path):
    save_shell_canvas(tmp_path, Scene())
    document = json.loads((tmp_path / ".canvas" / "shell_canvas.json").read_text(encoding="utf-8"))
    assert document["version"] == 3
    assert "canvas" in document
    assert "portals" in document
    assert "proxies" in document

