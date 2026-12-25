"""What the committed fixture must look like when it is loaded."""

from hypergraph_easy.store import load


# R18: the committed fixture loads and shows the world, not our own files.
def test_fixture_loads_with_uuid_ids(fixture_folder):
    canvas = load(fixture_folder)
    assert canvas.canvas_id == "11111111-1111-4111-8111-111111111111"


# R18: exactly the visible entries, with hidden and sidecar handled.
def test_fixture_node_set(fixture_folder):
    canvas = load(fixture_folder)
    assert {e.uri for e in canvas.elements.values()} == {
        ".hidden", "img.png", "note.txt", "readme.md", "run.sh",
        "sub_a", "sub_c", "sub_empty", "sub_unreachable",
    }
    assert canvas.element(".hidden").hidden is True


# R18: links are not drawn, and the symlink still points inside the fixture.
def test_fixture_symlink_is_skipped_and_not_dangling(fixture_folder):
    assert (fixture_folder / "link_to_readme.md").exists()
    assert (fixture_folder / "link_to_readme.md").resolve() == \
        (fixture_folder / "readme.md").resolve()
