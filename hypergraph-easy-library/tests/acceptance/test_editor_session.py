"""Acceptance tier: the editor session on one live copy of the fixture.

Ordered by design. Scenario 2 asserts what scenario 1 saved; run the whole
file. Every test starts from a fresh ``load`` of the same session copy
(``live_folder``) and persists through ``editor.actions.save_canvas``, so what
an earlier scenario saved is exactly what a later scenario sees. Never select,
deselect or reorder these tests — running one alone breaks the chain on
purpose (see the isolation probe in the task 9 report).
"""

import pytest

from hypergraph_easy.store import load

from editor.actions import (
    add_note,
    close_box,
    drag,
    make_box,
    open_box,
    save_canvas,
)

# The tier is ordered and runs whole: never select or reorder its tests.
pytestmark = pytest.mark.acceptance


# R21: scenario 1 — drag readme, save; the next scenario reloads the same folder.
def test_1_drag_and_save(live_folder):
    c = load(live_folder)
    # The sidecar leaves world elements at 0, so the drag lands exactly here.
    drag(c, c.element("readme.md").id, 120.0, 80.0)
    save_canvas(c)


# R21: scenario 2 — the saved position is still there on a fresh load.
def test_2_drag_persisted(live_folder):
    # This line is what scenario 1 must have made true by saving.
    assert load(live_folder).element("readme.md").presentation.x == 120.0


# R23: a note at the cursor survives a save.
def test_3_note_persists(live_folder):
    c = load(live_folder)
    note = add_note(c, "fixture note", 500.0, 500.0)
    save_canvas(c)
    # The note exists only in the sidecar, so reload must bring its text back.
    again = load(live_folder)
    assert again.element(note.id).data["text"] == "fixture note"


# R22: a box around two fixture nodes survives a save.
def test_4_box_persists(live_folder):
    c = load(live_folder)
    ids = [c.element("readme.md").id, c.element("run.sh").id]
    box_id = make_box(c, ids, "group", 50.0, 50.0)
    save_canvas(c)
    # The group names its members; reload must keep the same two ids.
    assert load(live_folder).elements[box_id].members == ids


# R24: opening then closing sub_a leaves it closed after reload.
def test_5_open_close_persists(live_folder):
    c = load(live_folder)
    open_box(c, c.element("sub_a").id)
    close_box(c, c.element("sub_a").id)
    save_canvas(c)
    # Open then close is a round trip; the stored state is closed again.
    assert load(live_folder).element("sub_a").box["representation"] == "closed"
