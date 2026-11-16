# Tests for pure portal navigation helpers.

from pathlib import Path

from workspace_shell_dpg.navigation import (
    breadcrumb_label,
    portal_target_path_value,
    resolve_portal_target_folder,
)


# Resolve a relative portal target path against the current canvas folder.
def test_resolve_portal_target_folder_joins_relative_path(tmp_path: Path):
    canvas = tmp_path / "canvases" / "root"
    canvas.mkdir(parents=True)

    resolved = resolve_portal_target_folder(canvas, "../maps")

    assert resolved == (canvas / "../maps").resolve()
    assert resolved.name == "maps"


# Read a path target string from portal metadata only when it is present and valid.
def test_portal_target_path_value_reads_string_path_only():
    assert portal_target_path_value({"target": {"path": "../maps", "kind": "folder_canvas"}}) == "../maps"
    assert portal_target_path_value({"target": {"canvas_id": "stub", "kind": "placeholder"}}) is None
    assert portal_target_path_value({"target": "x"}) is None
    assert portal_target_path_value({}) is None
    assert portal_target_path_value(None) is None


# Build compact breadcrumb labels from folder paths.
def test_breadcrumb_label_uses_folder_name(tmp_path: Path):
    folder = tmp_path / "projects" / "alpha"
    assert breadcrumb_label(folder) == "alpha"
    assert breadcrumb_label(Path("/")) == "/"
