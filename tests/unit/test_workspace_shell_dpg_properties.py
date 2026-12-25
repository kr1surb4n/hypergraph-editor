import os
import time
from pathlib import Path

from workspace_shell_dpg.properties import properties_lines_for_card


# Check that friendly file properties show path, readable kind/type, human size, and local modified time.
def test_properties_friendly_for_file_includes_path_kind_type_size_modified(tmp_path: Path) -> None:
    # Create a text file with a known size and a fixed modification time.
    file_path = tmp_path / "notes.txt"
    file_path.write_bytes(b"a" * 1536)
    fixed_mtime = 1_700_000_000
    os.utime(file_path, (fixed_mtime, fixed_mtime))

    lines = properties_lines_for_card(tmp_path, "notes.txt", "file", "friendly")

    expected_modified = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(fixed_mtime))
    assert "Path: notes.txt" in lines
    assert any(line in ("Kind: File", "Kind: File (text/plain)") for line in lines)
    assert "Size: 1.5 KB" in lines
    assert f"Modified: {expected_modified}" in lines


# Check that raw file properties show path, raw kind/type, byte size, and numeric modified time.
def test_properties_raw_for_file_includes_raw_fields(tmp_path: Path) -> None:
    # Create a text file with a known size and a fixed modification time.
    file_path = tmp_path / "notes.txt"
    file_path.write_bytes(b"a" * 1536)
    fixed_mtime = 1_700_000_000.25
    os.utime(file_path, (fixed_mtime, fixed_mtime))

    lines = properties_lines_for_card(tmp_path, "notes.txt", "file", "raw")

    assert "Path: notes.txt" in lines
    assert "Kind: file" in lines
    assert "Type: text/plain" in lines
    assert "Size: 1536 bytes" in lines
    assert f"Modified: {file_path.stat().st_mtime}" in lines


# Check that friendly folder properties show path, folder kind, dash size, and local modified time.
def test_properties_friendly_for_folder_shows_dash_size(tmp_path: Path) -> None:
    # Create a folder with a fixed modification time.
    folder_path = tmp_path / "docs"
    folder_path.mkdir()
    fixed_mtime = 1_700_000_000
    os.utime(folder_path, (fixed_mtime, fixed_mtime))

    lines = properties_lines_for_card(tmp_path, "docs", "folder", "friendly")

    expected_modified = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(fixed_mtime))
    assert "Path: docs" in lines
    assert "Kind: Folder" in lines
    assert "Size: —" in lines
    assert f"Modified: {expected_modified}" in lines


# Check that raw folder properties show path, raw kind/type, dash size, and numeric modified time.
def test_properties_raw_for_folder_shows_directory_and_dash_size(tmp_path: Path) -> None:
    # Create a folder with a fixed modification time.
    folder_path = tmp_path / "docs"
    folder_path.mkdir()
    fixed_mtime = 1_700_000_000.25
    os.utime(folder_path, (fixed_mtime, fixed_mtime))

    lines = properties_lines_for_card(tmp_path, "docs", "folder", "raw")

    assert "Path: docs" in lines
    assert "Kind: folder" in lines
    assert "Type: directory" in lines
    assert "Size: —" in lines
    assert f"Modified: {folder_path.stat().st_mtime}" in lines


# Check that a missing source path returns a clear fallback without raising.
def test_properties_missing_source_path_returns_clear_fallback(tmp_path: Path) -> None:
    lines = properties_lines_for_card(tmp_path, None, "file", "friendly")
    empty_lines = properties_lines_for_card(tmp_path, "", "file", "friendly")

    assert "Cannot read properties" in "\n".join(lines)
    assert "Cannot read properties" in "\n".join(empty_lines)


# Check that a missing file returns a clear fallback in both modes without raising.
def test_properties_missing_file_returns_clear_fallback(tmp_path: Path) -> None:
    friendly_lines = properties_lines_for_card(tmp_path, "gone.txt", "file", "friendly")
    raw_lines = properties_lines_for_card(tmp_path, "gone.txt", "file", "raw")

    assert "Cannot read properties" in "\n".join(friendly_lines)
    assert "Cannot read properties" in "\n".join(raw_lines)


# Check that a stat failure returns a clear fallback without raising.
def test_properties_stat_failure_returns_clear_fallback(tmp_path: Path, monkeypatch) -> None:
    import pathlib

    # Create a file that exists but make stat fail to simulate an OS error.
    file_path = tmp_path / "notes.txt"
    file_path.write_text("hello", encoding="utf-8")

    # Replace stat to raise an error for any path during this test.
    def raise_os_error(self, *args, **kwargs):
        raise OSError("boom")

    monkeypatch.setattr(pathlib.Path, "stat", raise_os_error)

    lines = properties_lines_for_card(tmp_path, "notes.txt", "file", "friendly")

    assert "Cannot read properties" in "\n".join(lines)
