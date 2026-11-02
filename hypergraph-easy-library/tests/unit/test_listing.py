"""Unit tier: folder listing. Covers R1 (skip sidecar and symlinks), R2 (hidden entries) and R3 (unreadable or empty folders list nothing)."""

from hypergraph_easy.listing import Entry, list_entries


# R1: the listing skips the .canvas sidecar and symlinks, and marks hidden entries.
def test_listing_skips_sidecar_and_symlinks(tmp_path):
    (tmp_path / ".canvas").mkdir()
    (tmp_path / "a.txt").write_text("x")
    (tmp_path / ".hidden").write_text("x")
    (tmp_path / "loop").symlink_to(tmp_path)
    rels = [e.rel_path for e in list_entries(tmp_path)]
    assert rels == [".hidden", "a.txt"]
    assert next(e for e in list_entries(tmp_path) if e.rel_path == ".hidden").hidden


# R1: a .canvas that is only a file is still listed, since the skip is about directories.
def test_canvas_sidecar_is_skipped_only_as_a_directory(tmp_path):
    (tmp_path / ".canvas").write_text("not a dir")
    assert list_entries(tmp_path) == [Entry(rel_path=".canvas", is_dir=False, hidden=True)]


# R3: an unreadable subfolder lists nothing and does not crash.
def test_unreadable_subfolder_lists_nothing(tmp_path):
    bad = tmp_path / "locked"
    bad.mkdir()
    (bad / "inside.txt").write_text("x")
    bad.chmod(0o000)
    try:
        assert "locked" in [e.rel_path for e in list_entries(tmp_path)]
        assert list_entries(bad) == []
    finally:
        bad.chmod(0o755)


# R3: an empty folder also lists nothing.
def test_empty_folder_lists_nothing(tmp_path):
    assert list_entries(tmp_path) == []
