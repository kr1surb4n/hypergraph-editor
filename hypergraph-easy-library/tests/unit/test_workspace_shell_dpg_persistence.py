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


# Check that a v3 sidecar round-trips canvas, normal cards, portal records, and proxies.
def test_v3_round_trip_canvas_portals_proxies_lossless(tmp_path: Path):
    canvas = {"canvas_id": "c1", "source": str(tmp_path), "title": "Demo"}
    scene = Scene(cards=[
        SceneCard("n1", 10, 20, 160, 80, label="Note", kind="note", representation_id="virtual_note", note_text="hi"),
        SceneCard(
            "port1",
            5,
            6,
            200,
            120,
            label="Portal",
            kind="portal",
            representation_id="portal_frame",
            portal={
                "target": "canvas:child",
                "mode": "enter",
                "mutability": "read_only_linked",
                "view_state": {"zoom": 2},
                "extensions": {},
            },
            source_path=None,
        ),
    ])
    proxies = [{
        "placement_id": "proxy1",
        "target": {"canvas_id": "c2", "element_id": "e1"},
        "label": "Ref",
        "mutability": "read_only_linked",
        "x": 30,
        "y": 40,
    }]
    data = ShellCanvasData(canvas=canvas, scene=scene, portals=[], proxies=proxies)
    save_shell_canvas(tmp_path, data)
    loaded = load_shell_canvas(tmp_path)
    assert loaded.canvas == canvas
    assert loaded.scene.find_card("n1") is not None
    assert loaded.scene.find_card("n1").note_text == "hi"
    portal_card = loaded.scene.find_card("port1")
    assert portal_card is not None and portal_card.kind == "portal"
    assert portal_card.x == 5 and portal_card.y == 6 and portal_card.w == 200 and portal_card.h == 120
    assert portal_card.portal["target"] == "canvas:child"
    assert portal_card.portal["mode"] == "enter"
    assert portal_card.portal["mutability"] == "read_only_linked"
    assert portal_card.portal["view_state"] == {"zoom": 2}
    assert len(loaded.portals) == 1
    assert loaded.portals[0]["placement_id"] == "port1"
    assert loaded.proxies == proxies
    document = json.loads((tmp_path / ".canvas" / "shell_canvas.json").read_text(encoding="utf-8"))
    assert document["version"] == 3
    assert [card["placement_id"] for card in document["cards"]] == ["n1"]
    assert len(document["portals"]) == 1 and document["portals"][0]["placement_id"] == "port1"


# Check that saving always writes a version 3 shell canvas document.
def test_save_always_writes_version_3(tmp_path: Path):
    save_shell_canvas(tmp_path, Scene())
    document = json.loads((tmp_path / ".canvas" / "shell_canvas.json").read_text(encoding="utf-8"))
    assert document["version"] == 3
    assert "canvas" in document
    assert "portals" in document
    assert "proxies" in document


# Check that saving writes durable portal scene cards into portals and keeps them out of cards.
def test_save_writes_portal_scene_cards_to_portals_and_excludes_from_cards(tmp_path: Path):
    scene = Scene(cards=[
        SceneCard("n1", 1, 2, 160, 80, label="Note", kind="note", representation_id="virtual_note", note_text="hi"),
        SceneCard(
            "portal:p1",
            10,
            20,
            200,
            140,
            label="Portal",
            kind="portal",
            representation_id="portal_frame",
            portal={
                "target": {"canvas_id": "stub"},
                "mode": "open_in_place",
                "mutability": "read_only_linked",
                "view_state": {},
                "extensions": {},
            },
            source_path=None,
        ),
    ])
    save_shell_canvas(tmp_path, scene)
    document = json.loads((tmp_path / ".canvas" / "shell_canvas.json").read_text(encoding="utf-8"))
    assert document["version"] == 3
    assert [card["placement_id"] for card in document["cards"]] == ["n1"]
    assert len(document["portals"]) == 1
    record = document["portals"][0]
    assert record["placement_id"] == "portal:p1"
    assert record["x"] == 10 and record["y"] == 20 and record["w"] == 200 and record["h"] == 140
    assert record["label"] == "Portal"
    assert record["kind"] == "portal"
    assert record["portal"]["target"] == {"canvas_id": "stub"}
    assert record["portal"]["mode"] == "open_in_place"
    assert record["portal"]["mutability"] == "read_only_linked"
    assert "proxies" in document


# Check that saving derives portal records from the current scene instead of stale shell data.
def test_save_derives_portals_from_scene_not_stale_shell_data(tmp_path: Path):
    scene = Scene(cards=[
        SceneCard(
            "portal:p1",
            99,
            88,
            210,
            150,
            label="Portal moved",
            kind="portal",
            representation_id="portal_frame",
            portal={"target": {"canvas_id": "new"}, "mode": "open_in_place", "mutability": "read_only_linked", "view_state": {}, "extensions": {}},
            source_path=None,
        ),
    ])
    stale = [{"placement_id": "portal:p1", "x": 1, "y": 2, "w": 200, "h": 140, "label": "Old", "kind": "portal", "portal": {"target": {"canvas_id": "old"}}}]
    save_shell_canvas(tmp_path, ShellCanvasData(scene=scene, portals=stale, proxies=[]))
    document = json.loads((tmp_path / ".canvas" / "shell_canvas.json").read_text(encoding="utf-8"))
    assert len(document["portals"]) == 1
    record = document["portals"][0]
    assert record["placement_id"] == "portal:p1"
    assert record["x"] == 99 and record["y"] == 88 and record["w"] == 210 and record["h"] == 150
    assert record["label"] == "Portal moved"
    assert record["portal"]["target"] == {"canvas_id": "new"}


# Check that saving with no portal scene cards writes portals as empty even when stale portal records are supplied.
def test_save_with_no_portal_scene_cards_ignores_stale_portals(tmp_path: Path):
    scene = Scene(cards=[
        SceneCard("n1", 1, 2, 160, 80, label="Note", kind="note", representation_id="virtual_note", note_text="hi"),
    ])
    stale = [{"placement_id": "portal:p1", "x": 1, "y": 2, "w": 200, "h": 140, "label": "Old", "kind": "portal", "portal": {"target": {"canvas_id": "old"}}}]
    save_shell_canvas(tmp_path, ShellCanvasData(scene=scene, portals=stale, proxies=[]))
    document = json.loads((tmp_path / ".canvas" / "shell_canvas.json").read_text(encoding="utf-8"))
    assert [card["placement_id"] for card in document["cards"]] == ["n1"]
    assert document["portals"] == []


# Check that loading materializes portal records into portal scene cards.
def test_load_materializes_portal_records_into_scene_cards(tmp_path: Path):
    sidecar = tmp_path / ".canvas"
    sidecar.mkdir()
    (sidecar / "shell_canvas.json").write_text(
        json.dumps({
            "version": 3,
            "canvas": {"canvas_id": "c1"},
            "cards": [],
            "portals": [{
                "placement_id": "portal:p1",
                "x": 10, "y": 20, "w": 200, "h": 140,
                "label": "Portal",
                "kind": "portal",
                "portal": {
                    "target": {"canvas_id": "stub"},
                    "mode": "open_in_place",
                    "mutability": "read_only_linked",
                    "view_state": {},
                    "extensions": {},
                },
            }],
            "proxies": [],
        }),
        encoding="utf-8",
    )
    loaded = load_shell_canvas(tmp_path)
    card = loaded.scene.find_card("portal:p1")
    assert card is not None
    assert card.kind == "portal"
    assert card.x == 10 and card.y == 20 and card.w == 200 and card.h == 140
    assert card.label == "Portal"
    assert card.ephemeral is False
    assert card.source_path is None
    assert card.portal["target"] == {"canvas_id": "stub"}
    assert card.portal["mode"] == "open_in_place"
    assert card.portal["mutability"] == "read_only_linked"


# Check that a v3 sidecar without portals still loads with an empty scene and empty lists.
def test_load_v3_without_portals_still_returns_empty_scene_and_lists(tmp_path: Path):
    sidecar = tmp_path / ".canvas"
    sidecar.mkdir()
    (sidecar / "shell_canvas.json").write_text(
        json.dumps({"version": 3, "canvas": {"canvas_id": "c1"}, "cards": [], "proxies": []}),
        encoding="utf-8",
    )
    loaded = load_shell_canvas(tmp_path)
    assert loaded.scene.cards == []
    assert loaded.portals == []
    assert loaded.proxies == []


# Check that portal scene cards round-trip through save and load with stable records.
def test_portal_scene_cards_round_trip_through_save_load(tmp_path: Path):
    scene = Scene(cards=[
        SceneCard(
            "portal:p1",
            10,
            20,
            200,
            140,
            label="Portal",
            kind="portal",
            representation_id="portal_frame",
            portal={
                "target": {"canvas_id": "stub"},
                "mode": "open_in_place",
                "mutability": "read_only_linked",
                "view_state": {},
                "extensions": {},
            },
            source_path=None,
        ),
    ])
    save_shell_canvas(tmp_path, scene)
    loaded = load_shell_canvas(tmp_path)
    card = loaded.scene.find_card("portal:p1")
    assert card is not None
    assert card.kind == "portal"
    assert card.x == 10 and card.y == 20 and card.w == 200 and card.h == 140
    assert card.portal["mode"] == "open_in_place"
    assert len(loaded.portals) == 1
    save_shell_canvas(tmp_path, loaded)
    reloaded = load_shell_canvas(tmp_path)
    card2 = reloaded.scene.find_card("portal:p1")
    assert card2 is not None
    assert card2.x == 10 and card2.y == 20
    assert card2.portal["target"] == {"canvas_id": "stub"}
    assert len(reloaded.portals) == 1
    assert reloaded.portals[0]["placement_id"] == "portal:p1"


# Check that a portal path target round-trips through save and load with its other metadata preserved.
def test_portal_path_target_round_trips_through_save_load(tmp_path: Path):
    scene = Scene(cards=[
        SceneCard(
            "portal:p2",
            12,
            14,
            210,
            130,
            label="Portal",
            kind="portal",
            representation_id="portal_frame",
            portal={
                "target": {"path": "../other", "kind": "folder_canvas"},
                "mode": "open_in_place",
                "mutability": "read_only_linked",
                "view_state": {"zoom": 1.5},
                "extensions": {"custom": True},
            },
            source_path=None,
        ),
    ])
    save_shell_canvas(tmp_path, scene)
    loaded = load_shell_canvas(tmp_path)
    card = loaded.scene.find_card("portal:p2")
    assert card is not None
    assert card.portal["target"] == {"path": "../other", "kind": "folder_canvas"}
    assert card.portal["mode"] == "open_in_place"
    assert card.portal["mutability"] == "read_only_linked"
    assert card.portal["view_state"] == {"zoom": 1.5}
    assert card.portal["extensions"] == {"custom": True}
    assert len(loaded.portals) == 1
    assert loaded.portals[0]["portal"]["target"] == {"path": "../other", "kind": "folder_canvas"}


# Check that a cleared portal target round-trips as the stub placeholder target.
def test_save_writes_cleared_stub_target(tmp_path: Path):
    scene = Scene(cards=[
        SceneCard(
            "portal:p3",
            1,
            2,
            200,
            140,
            label="Portal",
            kind="portal",
            representation_id="portal_frame",
            portal={
                "target": {"canvas_id": "stub", "kind": "placeholder"},
                "mode": "open_in_place",
                "mutability": "read_only_linked",
                "view_state": {},
                "extensions": {},
            },
            source_path=None,
        ),
    ])
    save_shell_canvas(tmp_path, scene)
    loaded = load_shell_canvas(tmp_path)
    card = loaded.scene.find_card("portal:p3")
    assert card is not None
    assert card.portal["target"] == {"canvas_id": "stub", "kind": "placeholder"}
    assert loaded.portals[0]["portal"]["target"] == {"canvas_id": "stub", "kind": "placeholder"}



# Check that portal projection view state round-trips through save and load without loss.
def test_portal_projection_view_state_round_trips_through_save_load(tmp_path: Path):
    scene = Scene(cards=[
        SceneCard(
            "portal:proj1",
            10,
            20,
            240,
            180,
            label="Portal",
            kind="portal",
            representation_id="portal_frame",
            portal={
                "target": {"path": "child", "kind": "folder_canvas"},
                "mode": "open_in_place",
                "mutability": "read_only_linked",
                "view_state": {
                    "projection": {"open": True, "pan_x": 12.5, "pan_y": -7.0, "zoom": 1.5},
                    "other": "keep",
                },
                "extensions": {},
            },
            source_path=None,
        ),
    ])
    save_shell_canvas(tmp_path, scene)
    loaded = load_shell_canvas(tmp_path)
    card = loaded.scene.find_card("portal:proj1")
    assert card is not None
    assert card.portal["view_state"]["projection"] == {"open": True, "pan_x": 12.5, "pan_y": -7.0, "zoom": 1.5}
    assert card.portal["view_state"]["other"] == "keep"
    assert len(loaded.portals) == 1
    assert loaded.portals[0]["portal"]["view_state"]["projection"] == {"open": True, "pan_x": 12.5, "pan_y": -7.0, "zoom": 1.5}


# Check that a portal projection view state round-trips through save and load without being lost.
def test_portal_projection_view_state_round_trips_through_save_load(tmp_path: Path):
    scene = Scene(cards=[
        SceneCard(
            "portal:proj",
            12,
            14,
            210,
            130,
            label="Portal",
            kind="portal",
            representation_id="portal_frame",
            portal={
                "target": {"path": "../other", "kind": "folder_canvas"},
                "mode": "open_in_place",
                "mutability": "read_only_linked",
                "view_state": {
                    "projection": {"open": True, "pan_x": 12.5, "pan_y": -3.0, "zoom": 1.5},
                    "other": "kept",
                },
                "extensions": {},
            },
            source_path=None,
        ),
    ])
    save_shell_canvas(tmp_path, scene)
    loaded = load_shell_canvas(tmp_path)
    card = loaded.scene.find_card("portal:proj")
    assert card is not None
    assert card.portal["view_state"]["projection"] == {
        "open": True,
        "pan_x": 12.5,
        "pan_y": -3.0,
        "zoom": 1.5,
    }
    assert card.portal["view_state"]["other"] == "kept"
    assert len(loaded.portals) == 1
    assert loaded.portals[0]["portal"]["view_state"]["projection"] == {
        "open": True,
        "pan_x": 12.5,
        "pan_y": -3.0,
        "zoom": 1.5,
    }
