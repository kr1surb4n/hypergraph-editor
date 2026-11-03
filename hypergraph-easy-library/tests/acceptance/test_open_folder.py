"""Acceptance tier: opening the real fixture folder as a canvas.

The tier is ordered and weakly isolated on purpose: the tests below run in
definition order against one session copy of the committed fixture, and
mutations saved earlier in the tier may persist for later tests. Run the tier
whole; never select, deselect or reorder its tests.
"""

import pytest

# The tier is ordered and runs whole: never select or reorder its tests.
pytestmark = pytest.mark.acceptance


# R18: the fixture opens as the node set the fixture must show.
def test_open_fixture_shows_its_nodes(fresh_canvas):
    kinds = {e.uri: e.kind for e in fresh_canvas.elements.values()}
    # The readme is a file node, the subfolder is one closed box.
    assert kinds["readme.md"] == "file"
    assert kinds["sub_a"] == "box"
    # The sidecar of the copy must never show up as a node.
    assert ".canvas" not in kinds


# R2: a dot-file arrives hidden, not dropped.
def test_hidden_file_is_present_and_hidden(fresh_canvas):
    # The dot-file is still an element, but marked hidden by the loader.
    assert fresh_canvas.element(".hidden").hidden is True


# R4: two loads of the same folder agree on every id.
def test_ids_are_stable_across_loads(live_folder):
    from hypergraph_easy.store import load

    first = {e.uri: e.id for e in load(live_folder).elements.values()}
    second = {e.uri: e.id for e in load(live_folder).elements.values()}
    # Reloading must not mint new ids for known paths.
    assert first == second


# R7: opening sub_a draws its children at the box origin (relative coords).
def test_opening_sub_a_shows_its_children(fresh_canvas):
    box = fresh_canvas.element("sub_a")
    # Put the box where the scenario says, then open it into the parent space.
    box.presentation.x, box.presentation.y = 300.0, 400.0
    fresh_canvas.open(box.id)
    uris = {e.uri for e in fresh_canvas.visible().values()}
    # Open box stays visible as container; children have relative coords.
    assert "sub_a" in uris
    assert {"file.md", "file.txt", "file.py", "sub_b"} <= uris
    child = next(e for e in fresh_canvas.visible().values() if e.uri == "file.md")
    # Children draw at RELATIVE origin (0,0) of the box they belong to.
    assert (child.presentation.x, child.presentation.y) == (0.0, 0.0)
