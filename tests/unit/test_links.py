"""Links: a thing from another canvas used here, read-only until allowed, and real copies of it."""

import json

import pytest

from workspace_shell_dpg.drawing import Words, draw_canvas
from workspace_shell_dpg.menu import (
    add_note_command,
    allow_editing_command,
    build_context_menu,
    move_command,
    remove_command,
    set_note_text_command,
    set_representation_command,
)
from workspace_shell_dpg.session import CanvasSession


# Read a saved canvas.
def saved(folder):
    return json.loads((folder / ".canvas" / "shell_canvas.json").read_text())


# The world, where the sub folder also holds a note called "idea".
@pytest.fixture
def linked(session, world):
    other = CanvasSession(world / "sub")
    other.run(add_note_command(300, 300, placement_id="idea", note_text="first idea"))
    other.flush()
    session.reload()
    return session


# Use one thing from the sub folder on the world canvas and give back its card.
def use(session, world, name):
    folder = (world / "sub").resolve()
    result = session.use_here(session.canvas_of(folder).card_by_id(name), folder, (700, 100))
    assert result.ok, result.reason
    return session.scene.cards[-1]


# Read the original note from the disk.
def original(world, name="idea"):
    return next(card for card in saved(world / "sub")["cards"] if card["placement_id"] == name)


# A linked file shows the real file's content and has its own look and place.
def test_linked_file_is_live(linked, world):
    card = use(linked, world, "fs:inner.txt")
    linked.run(set_representation_command(card.placement_id, "preview"))
    text = lambda: "\n".join(op.text for op in draw_canvas(linked, 3000, 2000) if isinstance(op, Words))
    assert "inner words" in text()
    (world / "sub" / "inner.txt").write_text("changed on disk now")
    assert "changed on disk now" in text()
    linked.run(move_command([card.placement_id], 10, 10))
    linked.flush()
    # The other canvas knows nothing about our arrangement.
    assert not any(c["placement_id"] == card.placement_id for c in saved(world / "sub")["cards"])


# A link survives closing and opening, and follows changes made to the original.
def test_link_survives_and_follows(linked, world):
    name = use(linked, world, "idea").placement_id
    linked.flush()
    other = CanvasSession(world / "sub")
    other.run(set_note_text_command("idea", "better idea"))
    other.flush()
    card = CanvasSession(world).scene.card_by_id(name)
    assert (card.note_text, card.kind, card.missing) == ("better idea", "note", False)
    assert saved(world)["proxies"][0]["target"] == {"canvas": "sub", "element": "idea"}


# A linked note cannot be changed until editing is allowed, whichever way it is tried.
def test_links_are_read_only_at_first(linked, world):
    card = use(linked, world, "idea")
    for is_link in (True, False):
        result = linked.run(set_note_text_command(card.placement_id, "vandalism", linked=is_link))
        assert not result.ok and "read-only" in linked.message
    assert card.note_text == original(world)["note_text"] == "first idea"


# Once allowed, an edit changes the original, and undo takes it back there too.
def test_allowed_edit_reaches_the_original(linked, world):
    card = use(linked, world, "idea")
    twin = use(linked, world, "idea")
    assert linked.run(allow_editing_command(card.placement_id, True)).ok
    assert linked.run(set_note_text_command(card.placement_id, "edited here", linked=True)).ok
    assert original(world)["note_text"] == "edited here"
    # Every link to the same note, and every look into its canvas, shows the new words.
    assert twin.note_text == "edited here"
    assert linked.canvas_of((world / "sub").resolve()).card_by_id("idea").note_text == "edited here"
    linked.undo()
    assert original(world)["note_text"] == "first idea" and twin.note_text == "first idea"
    linked.redo()
    assert original(world)["note_text"] == "edited here"


# Undo must not overwrite what somebody else wrote in the meantime.
def test_undo_respects_newer_words(linked, world):
    card = use(linked, world, "idea")
    linked.run(allow_editing_command(card.placement_id, True))
    linked.run(set_note_text_command(card.placement_id, "edited here", linked=True))
    other = CanvasSession(world / "sub")
    other.run(set_note_text_command("idea", "newer words"))
    other.flush()
    result = linked.undo()
    assert not result.ok and "changed" in result.reason
    assert original(world)["note_text"] == "newer words"


# Editing through a link keeps everything else in the other canvas.
def test_edit_keeps_the_rest_of_the_other_canvas(linked, world):
    path = world / "sub" / ".canvas" / "shell_canvas.json"
    document = saved(world / "sub")
    document["future"] = 1
    path.write_text(json.dumps(document))
    linked.reload()
    card = use(linked, world, "idea")
    linked.run(allow_editing_command(card.placement_id, True))
    assert linked.run(set_note_text_command(card.placement_id, "x", linked=True)).ok
    after = saved(world / "sub")
    assert after["future"] == 1
    assert [c["placement_id"] for c in after["cards"]] == [c["placement_id"] for c in document["cards"]]


# Files cannot be opened for editing yet, and the reason is given.
def test_linked_files_stay_read_only(linked, world):
    card = use(linked, world, "fs:inner.txt")
    result = linked.run(allow_editing_command(card.placement_id, True))
    assert not result.ok and "Files" in result.reason


# When the source disappears the link stays, shows what it last knew, and deletes nothing.
def test_broken_link_stays(linked, world):
    note = use(linked, world, "idea").placement_id
    file = use(linked, world, "fs:inner.txt").placement_id
    linked.flush()
    (world / "sub").rename(world / "moved")
    session = CanvasSession(world)
    card = session.scene.card_by_id(note)
    assert card.missing and card.note_text == "first idea"
    assert session.scene.card_by_id(file).missing
    text = "\n".join(op.text for op in draw_canvas(session, 3000, 2000) if isinstance(op, Words))
    assert "Source not found" in text
    # A save in between keeps the link, and it heals when the source is back.
    session.run(move_command([note], 1, 0))
    session.flush()
    (world / "moved").rename(world / "sub")
    healed = CanvasSession(world).scene.card_by_id(note)
    assert not healed.missing


# A thing that already lives here is not linked to itself.
def test_no_link_to_the_same_canvas(linked, world):
    result = linked.use_here(linked.scene.card_by_id("fs:a.txt"), linked.folder, (0, 0))
    assert not result.ok and "already" in linked.message


# Linking a link points at the original, so chains of links never form.
def test_link_to_a_link_points_at_the_original(linked, world):
    use(linked, world, "idea")
    linked.flush()
    (world / "third").mkdir()
    third = CanvasSession(world / "third")
    link = next(card for card in third.canvas_of(world.resolve()).cards if card.proxy)
    assert third.use_here(link, world.resolve(), (0, 0)).ok
    assert third.scene.cards[-1].proxy["canvas"] == "../sub"
    # Bringing it home finds the original already there.
    home = CanvasSession(world / "sub")
    assert not home.use_here(link, world.resolve(), (0, 0)).ok


# Two canvases with links to each other open without going round in circles.
def test_links_in_both_directions(linked, world):
    use(linked, world, "idea")
    linked.run(add_note_command(0, 900, placement_id="mine", note_text="from the world"))
    linked.flush()
    sub = CanvasSession(world / "sub")
    assert sub.use_here(sub.canvas_of(world.resolve()).card_by_id("mine"), world.resolve(), (0, 0)).ok
    sub.flush()
    again = CanvasSession(world)
    seen = again.canvas_of((world / "sub").resolve())
    assert [card.note_text for card in seen.cards if card.proxy] == ["from the world"]


# A real copy lives here, remembers its origin, and no longer follows it.
def test_real_copy_is_independent(linked, world):
    link = use(linked, world, "idea")
    assert linked.make_real_copy(link).ok
    copy = linked.scene.cards[-1]
    assert (copy.proxy, copy.note_text) == (None, "first idea")
    assert copy.origin == {"canvas": "sub", "element": "idea"}
    assert linked.run(set_note_text_command(copy.placement_id, "mine now")).ok
    assert original(world)["note_text"] == "first idea" and link.note_text == "first idea"


# A text file is copied as a note; what cannot be a note is refused with a reason.
def test_real_copy_of_files(linked, world):
    (world / "sub" / "raw.bin").write_bytes(b"\x00\x01\x02")
    (world / "sub" / "huge.txt").write_text("x" * 100_000)
    linked.reload()
    assert linked.make_real_copy(use(linked, world, "fs:inner.txt")).ok
    assert linked.scene.cards[-1].note_text == "inner words"
    for name, why in (("fs:raw.bin", "text"), ("fs:huge.txt", "big")):
        count = len(linked.scene.cards) + 1
        assert not linked.make_real_copy(use(linked, world, name)).ok
        assert why in linked.message and len(linked.scene.cards) == count


# A link can be removed; the original stays. Undo brings the link back.
def test_removing_a_link_leaves_the_original(linked, world):
    card = use(linked, world, "fs:inner.txt")
    assert linked.run(remove_command([card.placement_id])).ok
    assert (world / "sub" / "inner.txt").exists()
    linked.undo()
    assert linked.scene.card_by_id(card.placement_id).proxy["element"] == "fs:inner.txt"


# The menu of a link offers what fits its state.
def test_link_menu(linked, world):
    card = use(linked, world, "idea")
    labels = lambda **more: {item.label: item for item in build_context_menu(card, linked.registry, **more).items}
    assert {"Allow editing the original", "Make a real copy", "Go to the source", "Remove from canvas"} <= set(labels())
    assert not labels()["Edit note"].enabled
    linked.run(allow_editing_command(card.placement_id, True))
    assert labels()["Edit note"].enabled and "Make read-only" in labels()


# A portal's menu offers the thing that was pointed at inside it.
def test_portal_menu_offers_the_thing_inside(linked, world, add_portal):
    portal = add_portal(linked, "sub")
    inside = linked.canvas_of((world / "sub").resolve()).card_by_id("idea")
    menu = build_context_menu(portal, linked.registry, inside=inside)
    assert menu.sections[0].items[0].label == "Use on this canvas"
    assert menu.sections[0].items[0].action.build_command().name == "use_here"
