"""Letter sizes: what the keys Ctrl + and Ctrl - change on the selected things."""

import json

import pytest

from workspace_shell_dpg.drawing import Words, draw_canvas
from workspace_shell_dpg.menu import (
    add_note_command,
    build_context_menu,
    group_command,
    letters_command,
    relate_command,
    set_portal_projection_command,
    set_representation_command as look_as,
)
from workspace_shell_dpg.persistence import load_shell_canvas
from workspace_shell_dpg.portal_projection import get_portal_projection


# Find the size in which these words are drawn.
def size(session, text):
    ops = draw_canvas(session, 3000, 2000)
    return next(op.size for op in ops if isinstance(op, Words) and text in op.text)


# A note with a few words.
@pytest.fixture
def note(session):
    session.run(add_note_command(0, 600, placement_id="n", note_text="hello"))
    return session


# One step is a quarter bigger or smaller, and 0 goes back to normal.
def test_bigger_smaller_normal(note):
    normal = size(note, "hello")
    note.run(letters_command(["n"], 1))
    assert size(note, "hello") == pytest.approx(normal * 1.25)
    note.run(letters_command(["n"], -1))
    note.run(letters_command(["n"], -1))
    assert size(note, "hello") == pytest.approx(normal / 1.25)
    note.run(letters_command(["n"], 0))
    assert size(note, "hello") == normal
    note.undo()
    assert size(note, "hello") == pytest.approx(normal / 1.25)


# Under a title only the contents change.
def test_the_title_stays(session):
    session.run(look_as("fs:a.txt", "preview"))
    title, contents = size(session, "a.txt"), size(session, "alpha")
    session.run(letters_command(["fs:a.txt"], 1))
    assert size(session, "a.txt") == title
    assert size(session, "alpha") == pytest.approx(contents * 1.25)


# Where the name is all there is, the name changes. It never gets higher than its card.
def test_a_card_that_is_only_a_name(session):
    before = size(session, "a.txt")
    session.run(letters_command(["fs:a.txt"], 1))
    assert size(session, "a.txt") == pytest.approx(before * 1.25)
    for _ in range(12):
        session.run(letters_command(["fs:a.txt"], 1))
    session.scene.card_by_id("fs:a.txt").w = 2000
    assert size(session, "a.txt") < session.scene.card_by_id("fs:a.txt").h


# Several things each go one step from where they are, and one undo takes all back.
def test_several_at_once(note):
    note.run(letters_command(["n"], 1))
    note.run(letters_command(["n", "fs:a.txt"], 1))
    assert [note.scene.card_by_id(name).letters for name in ("n", "fs:a.txt")] == pytest.approx([1.25**2, 1.25])
    note.undo()
    assert [note.scene.card_by_id(name).letters for name in ("n", "fs:a.txt")] == pytest.approx([1.25, 1.0])


# The name of a group changes, and still lies above what is in the group.
def test_a_group(session):
    session.run(group_command(["fs:a.txt", "fs:sub"], group_id="g", label="Both"))
    before, top = size(session, "Both"), session.scene.bounds("g")[1]
    for _ in range(3):
        session.run(letters_command(["g"], 1))
    session.camera.pan_y = 300
    assert size(session, "Both") == pytest.approx(before * 1.25**3)
    assert session.scene.bounds("g")[1] < top
    ops = draw_canvas(session, 3000, 2000)
    name = next(op for op in ops if isinstance(op, Words) and "Both" in op.text)
    assert name.y + name.size <= 300 + session.scene.bounds("fs:a.txt")[1]


# An open portal shows its inside bigger. A closed one has nothing to size and says so.
def test_a_portal(session, add_portal):
    add_portal(session, "sub")
    refused = session.run(letters_command(["p1"], 1))
    assert not refused.ok and "Open the portal" in refused.reason
    session.run(set_portal_projection_command("p1", open=True, pan_x=10, pan_y=20))
    session.run(letters_command(["p1"], 1))
    inside = get_portal_projection(session.scene.card_by_id("p1"))
    assert (inside["zoom"], inside["pan_x"], inside["pan_y"]) == pytest.approx((1.25, 12.5, 25))


# What cannot be sized gives the reason, also at both ends of the range.
def test_refusals(note):
    note.run(relate_command(["n", "fs:a.txt"], "explains"))
    arrow = next(card.placement_id for card in note.scene.cards if card.ends)
    assert "arrow" in note.run(letters_command([arrow], 1)).reason
    results = [note.run(letters_command(["n"], 1)) for _ in range(20)]
    assert "as big" in results[-1].reason
    results = [note.run(letters_command(["n"], -1)) for _ in range(40)]
    assert "as small" in results[-1].reason
    note.run(letters_command(["n"], 0))
    assert "normal" in note.run(letters_command(["n"], 0)).reason
    note.scene.perspective = "table"
    assert "canvas" in note.run(letters_command(["n"], 1)).reason


# The size is saved only when it is not normal; a damaged one counts as normal.
def test_saving(note, world):
    note.run(letters_command(["n"], 1))
    note.flush()
    path = world / ".canvas" / "shell_canvas.json"
    document = json.loads(path.read_text())
    records = {record["placement_id"]: record for record in document["cards"]}
    assert records["n"]["letters"] == pytest.approx(1.25)
    assert all("letters" not in record for name, record in records.items() if name != "n")
    assert load_shell_canvas(world).scene.card_by_id("n").letters == pytest.approx(1.25)
    for bad in ("big", True, -1, 0, 1e9, None):
        records["n"]["letters"] = bad
        path.write_text(json.dumps(document))
        assert load_shell_canvas(world).scene.card_by_id("n").letters == 1.0


# The menu offers the same as the keys, for everything that is selected.
def test_the_menu(note):
    card = note.scene.card_by_id("n")
    menu = build_context_menu(card, note.registry, selected=["n", "fs:a.txt"])
    item = next(item for item in menu.items if item.id == "letters")
    assert [entry.id for entry in item.items] == ["letters_bigger", "letters_smaller", "letters_normal"]
    assert item.items[0].action.build_command().payload["placement_ids"] == ["n", "fs:a.txt"]
    rows = build_context_menu(card, note.registry, perspective="table")
    assert "letters" not in [item.id for item in rows.items]
