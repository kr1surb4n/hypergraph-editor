"""What a folder shows on the canvas: no sidecar, links with where they lead, hidden files marked, no crash."""

from workspace_shell_dpg.listing import Entry, list_entries


# the listing skips the .canvas sidecar, marks hidden entries, and lists a link without going through it.
def test_listing_skips_sidecar_and_lists_links(tmp_path):
    (tmp_path / ".canvas").mkdir()
    (tmp_path / "a.txt").write_text("x")
    (tmp_path / ".hidden").write_text("x")
    (tmp_path / "loop").symlink_to(tmp_path)
    rels = [e.rel_path for e in list_entries(tmp_path)]
    assert rels == [".hidden", "a.txt", "loop"]
    assert next(e for e in list_entries(tmp_path) if e.rel_path == "loop") == Entry("loop", True, leads_to=str(tmp_path))
    assert next(e for e in list_entries(tmp_path) if e.rel_path == ".hidden").hidden


# a .canvas that is only a file is still listed, since the skip is about directories.
def test_canvas_sidecar_is_skipped_only_as_a_directory(tmp_path):
    (tmp_path / ".canvas").write_text("not a dir")
    assert list_entries(tmp_path) == [Entry(rel_path=".canvas", is_dir=False, hidden=True)]


# an unreadable subfolder lists nothing and does not crash.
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


# an empty folder also lists nothing.
def test_empty_folder_lists_nothing(tmp_path):
    assert list_entries(tmp_path) == []
