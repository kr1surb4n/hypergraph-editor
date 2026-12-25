from pathlib import Path

from workspace_shell_dpg.folder_scene import build_folder_scene
from workspace_shell_dpg.scene import Scene, SceneCard


def test_build_folder_scene_lists_files_and_restores_saved_view(tmp_path: Path):
    (tmp_path / "a.txt").write_text("a", encoding="utf-8")
    (tmp_path / "docs").mkdir()
    saved = Scene(cards=[
        SceneCard("fs:a.txt", 300, 400, 160, 80, label="a.txt", kind="file", representation_id="fallback", source_path="a.txt"),
        SceneCard("n1", 5, 6, 160, 80, label="Note", kind="note", representation_id="virtual_note", note_text="hi"),
    ])
    scene = build_folder_scene(tmp_path, saved)
    ids = {c.placement_id for c in scene.cards}
    assert "fs:a.txt" in ids and "fs:docs" in ids and "n1" in ids
    a = scene.card_by_id("fs:a.txt")
    assert (a.x, a.y, a.representation_id) == (300, 400, "fallback")


def test_build_folder_scene_omits_missing_files_keeps_virtual_notes(tmp_path: Path):
    (tmp_path / "keep.txt").write_text("k", encoding="utf-8")
    saved = Scene(cards=[
        SceneCard("fs:gone.txt", 1, 2, 160, 80, label="gone.txt", kind="file", source_path="gone.txt"),
        SceneCard("n1", 5, 6, 160, 80, label="Note", kind="note", representation_id="virtual_note"),
    ])
    scene = build_folder_scene(tmp_path, saved)
    ids = {c.placement_id for c in scene.cards}
    assert "fs:gone.txt" not in ids and "n1" in ids and "fs:keep.txt" in ids


def test_build_folder_scene_sets_path_name_defaults_for_entries(tmp_path: Path):
    (tmp_path / "a.txt").write_text("a", encoding="utf-8")
    scene = build_folder_scene(tmp_path, Scene())
    card = scene.card_by_id("fs:a.txt")
    assert card.source_path == "a.txt" and card.kind == "file" and card.representation_id == "path_name"


# Hidden dotfiles are excluded from the merged scene unless explicitly requested.
def test_build_folder_scene_excludes_hidden_entries_by_default(tmp_path: Path):
    (tmp_path / ".hidden").write_text("h", encoding="utf-8")
    (tmp_path / "visible.txt").write_text("v", encoding="utf-8")

    scene = build_folder_scene(tmp_path, Scene())
    ids = {card.placement_id for card in scene.cards}

    assert "fs:visible.txt" in ids
    assert "fs:.hidden" not in ids


# Hidden entries can be included when the caller asks for them.
def test_build_folder_scene_includes_hidden_entries_when_requested(tmp_path: Path):
    (tmp_path / ".hidden").write_text("h", encoding="utf-8")

    scene = build_folder_scene(tmp_path, Scene(), include_hidden=True)
    ids = {card.placement_id for card in scene.cards}

    assert "fs:.hidden" in ids


# New entries receive deterministic grid positions and the default card size.
def test_build_folder_scene_auto_layouts_new_entries(tmp_path: Path):
    for name in ("a.txt", "b.txt", "c.txt", "d.txt"):
        (tmp_path / name).write_text("x", encoding="utf-8")

    scene = build_folder_scene(tmp_path, Scene())
    positions = [
        (scene.card_by_id(f"fs:{name}").x, scene.card_by_id(f"fs:{name}").y)
        for name in ("a.txt", "b.txt", "c.txt", "d.txt")
    ]

    assert positions == [(50.0, 50.0), (270.0, 50.0), (50.0, 150.0), (270.0, 150.0)]
    for name in ("a.txt", "b.txt", "c.txt", "d.txt"):
        card = scene.card_by_id(f"fs:{name}")
        assert (card.w, card.h) == (160.0, 80.0)


# Duplicate saved file-backed cards for one entry collapse to a single merged card.
def test_build_folder_scene_dedups_duplicate_saved_file_backed_cards(tmp_path: Path):
    (tmp_path / "a.txt").write_text("a", encoding="utf-8")
    saved = Scene(cards=[
        SceneCard("fs:a.txt", 10, 20, 160, 80, label="a.txt", kind="file", source_path="a.txt"),
        SceneCard("fs:a.txt-copy", 99, 99, 160, 80, label="dup", kind="file", source_path="a.txt"),
    ])

    scene = build_folder_scene(tmp_path, saved)

    matching = [card for card in scene.cards if card.placement_id == "fs:a.txt"]
    assert len(matching) == 1
    assert len(scene.cards) == 1


# Saved label, position, size, and representation overlay the matched entry directly.
def test_build_folder_scene_overlays_saved_view_state(tmp_path: Path):
    (tmp_path / "a.txt").write_text("a", encoding="utf-8")
    saved = Scene(cards=[
        SceneCard(
            "fs:a.txt",
            12,
            34,
            123,
            45,
            label="custom",
            kind="file",
            representation_id="fallback",
            source_path="a.txt",
            ephemeral=True,
        ),
    ])

    scene = build_folder_scene(tmp_path, saved)
    card = scene.card_by_id("fs:a.txt")

    assert (card.x, card.y) == (12, 34)
    assert card.label == "custom"
    assert (card.w, card.h) == (123, 45)
    assert card.representation_id == "fallback"
    # File-backed cards are durable, so a saved ephemeral flag must not survive the merge.
    assert card.ephemeral is False


# A literal zero saved size is preserved instead of falling back to the default size.
def test_build_folder_scene_restores_literal_zero_size(tmp_path: Path):
    (tmp_path / "a.txt").write_text("a", encoding="utf-8")
    saved = Scene(cards=[
        SceneCard("fs:a.txt", 1, 2, 0, 0, label="a.txt", kind="file", source_path="a.txt"),
    ])

    card = build_folder_scene(tmp_path, saved).card_by_id("fs:a.txt")

    assert (card.w, card.h) == (0, 0)


# A durable portal card is preserved across a folder merge without being duplicated.
def test_build_folder_scene_preserves_durable_portal_cards(tmp_path: Path):
    (tmp_path / "a.txt").write_text("a", encoding="utf-8")
    portal = {
        "target": {"id": "stub"},
        "mode": "open_in_place",
        "mutability": "read_only_linked",
        "view_state": {},
        "extensions": {},
    }
    saved = Scene(cards=[
        SceneCard("fs:a.txt", 1, 2, 160, 80, label="a.txt", kind="file", source_path="a.txt"),
        SceneCard("n1", 5, 6, 160, 80, label="Note", kind="note", representation_id="virtual_note", note_text="hi"),
        SceneCard(
            "portal:u1",
            30,
            40,
            200,
            140,
            label="Portal",
            kind="portal",
            portal=portal,
            source_path=None,
            ephemeral=False,
        ),
    ])

    scene = build_folder_scene(tmp_path, saved)

    portal_cards = [card for card in scene.cards if card.placement_id == "portal:u1"]
    assert len(portal_cards) == 1
    card = portal_cards[0]
    assert (card.x, card.y, card.w, card.h) == (30, 40, 200, 140)
    assert card.label == "Portal"
    assert card.kind == "portal"
    assert card.portal == portal
    assert "fs:a.txt" in {c.placement_id for c in scene.cards}
    assert "n1" in {c.placement_id for c in scene.cards}


# A portal card without a filesystem id or source path is kept as a non-file-backed card.
def test_build_folder_scene_does_not_treat_portal_as_file_backed(tmp_path: Path):
    (tmp_path / "a.txt").write_text("a", encoding="utf-8")
    portal = {
        "target": {"id": "stub"},
        "mode": "open_in_place",
        "mutability": "read_only_linked",
        "view_state": {},
        "extensions": {},
    }
    saved = Scene(cards=[
        SceneCard(
            "portal:u2",
            11,
            22,
            200,
            140,
            label="Portal",
            kind="portal",
            portal=portal,
            source_path=None,
            ephemeral=False,
        ),
    ])

    scene = build_folder_scene(tmp_path, saved)

    assert scene.card_by_id("portal:u2").portal == portal
    assert scene.card_by_id("portal:u2").kind == "portal"
