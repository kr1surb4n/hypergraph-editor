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