"""Unix links: shown with where they lead, followed, made, and never confused with what they lead to."""

import os

import pytest

from workspace_shell_dpg.drawing import Words, draw_canvas
from workspace_shell_dpg.interaction import CanvasInput
from workspace_shell_dpg.menu import (
    build_canvas_menu,
    build_context_menu,
    group_command,
    link_here_command,
    link_to_card_command,
    make_folder_command,
    move_command,
    move_file_command,
    rename_file_command,
    trash_file_command,
)
from workspace_shell_dpg.rows import Cells
from workspace_shell_dpg.session import CanvasSession


# Open the world with links in it, given as name and what they lead to.
@pytest.fixture
def linked(world, session):
    def make(**links):
        for name, target in links.items():
            (world / name).symlink_to(target)
        session.reload()
        return session

    return make


# Give all words on the canvas.
def words(session):
    return [op.text for op in draw_canvas(session, 3000, 2000) if isinstance(op, Words)]


# ---- seeing ----


# A link is a file or a folder like what it leads to, and says where that is.
def test_shown_with_where_they_lead(linked):
    session = linked(paper="sub/inner.txt", place="sub")
    paper, place = session.scene.card_by_id("fs:paper"), session.scene.card_by_id("fs:place")
    assert (paper.kind, paper.leads_to, place.kind, place.leads_to) == ("file", "sub/inner.txt", "folder", "sub")
    assert session.scene.card_by_id("fs:a.txt").leads_to is None
    assert {"→ sub/inner.txt", "→ sub"} <= set(words(session))


# Contents are shown through the link, below the line that says where they come from.
def test_contents_are_shown(linked):
    session = linked(paper="sub/inner.txt")
    session.scene.card_by_id("fs:paper").representation_id = "preview"
    assert {"→ sub/inner.txt", "inner words"} <= set(words(session))


# Nothing there, or links that go round in circles, are said on the card.
def test_links_that_lead_nowhere(linked):
    session = linked(lost="nowhere", round="round")
    assert all(session.scene.card_by_id(name).missing for name in ("fs:lost", "fs:round"))
    # The sentence may take more than one line.
    assert "Cannot be reached: nowhere" in " ".join(words(session))


# A pipe would stop the window when it is read, so a link to one is left out, like the pipe.
def test_links_to_pipes_are_left_out(linked, world):
    os.mkfifo(world / "pipe")
    session = linked(tap="pipe")
    assert session.scene.find_card("fs:tap") is None


# Where a link leads is read from the disk and not saved.
def test_not_saved(linked, world):
    session = linked(paper="sub/inner.txt")
    assert session.run(move_command(["fs:paper"], 5, 5)).ok
    session.flush()
    assert "leads_to" not in (world / ".canvas" / "shell_canvas.json").read_text()
    assert CanvasSession(world).scene.card_by_id("fs:paper").leads_to == "sub/inner.txt"


# A list says it too.
def test_in_a_list(linked):
    session = linked(paper="sub/inner.txt")
    cells, card = Cells(session.scene), session.scene.card_by_id("fs:paper")
    assert (cells.value(card, "kind"), cells.value(card, "words")) == ("file, Unix link", "→ sub/inner.txt")


# What happens behind a link is noticed: new words, and when it is gone or back.
def test_changes_are_noticed(linked, world):
    session = linked(paper="sub/inner.txt")
    card = session.scene.card_by_id("fs:paper")
    card.representation_id = "preview"

    # Let enough time pass for a change to be believed.
    def later():
        for _ in range(3):
            session.clock.now += 5
            session.watch()

    later()
    assert "inner words" in words(session)
    (world / "sub" / "inner.txt").write_text("quite different words")
    later()
    assert "quite different words" in words(session)
    (world / "sub" / "inner.txt").unlink()
    later()
    assert session.scene.card_by_id("fs:paper").missing
    (world / "sub" / "inner.txt").write_text("back")
    later()
    assert not session.scene.card_by_id("fs:paper").missing and "back" in words(session)


# ---- following ----


# A double-click enters a folder, and shows the original of a file.
def test_a_double_click_follows(linked, world):
    session = linked(place="sub", paper="sub/inner.txt")
    pointer = CanvasInput(session)
    # Double-click the middle of a card.
    def double(name):
        x, y, w, h = session.scene.bounds(name)
        return pointer.double_click(*session.camera.world_to_screen(x + w / 2, y + h / 2))

    request = double("fs:paper")
    assert (request.kind, request.card.placement_id) == ("follow_link", "fs:paper")
    double("fs:place")
    assert session.folder == world / "sub"


# Following goes to the canvas where the original lies, and chooses it.
@pytest.mark.parametrize("target, folder, chosen", [("sub/inner.txt", "sub", "fs:inner.txt"), ("a.txt", ".", "fs:a.txt"), ("sub/../sub", ".", "fs:sub")])
def test_go_to_where_it_leads(linked, world, target, folder, chosen):
    session = linked(there=target)
    assert session.follow_link(session.scene.card_by_id("fs:there"), 800, 600)
    assert (session.folder, session.scene.selected_ids()) == ((world / folder).resolve(), [chosen])


# A circle ends at a place that is on the trail already.
def test_circles_end(linked, world):
    session = linked(here=".")
    (world / "sub" / "up").symlink_to("..")
    session.enter_card(session.scene.card_by_id("fs:here"))
    assert (session.folder, len(session.trail)) == (world, 1) and "already" in session.message
    for _ in range(3):
        session.enter(world / "sub")
        session.enter_card(session.scene.card_by_id("fs:up"))
    assert (session.folder, len(session.trail)) == (world, 1)


# What cannot be reached or is hidden there is said.
def test_following_says_why_not(linked, world):
    (world / "sub" / ".secret").write_text("x")
    session = linked(lost="nowhere", secret="sub/.secret")
    assert not session.follow_link(session.scene.card_by_id("fs:lost"), 800, 600)
    assert "Cannot be reached" in session.message and session.folder == world
    session.follow_link(session.scene.card_by_id("fs:secret"), 800, 600)
    assert ".secret" in session.message


# ---- making ----


# A link to a card, made here: a new card beside it, nothing unlocked, and undo takes it back.
def test_make_one_from_a_card(session, world):
    assert session.run(link_to_card_command("fs:a.txt", "again")).ok, session.message
    card = session.scene.card_by_id("fs:again")
    assert (os.readlink(world / "again"), card.leads_to, card.kind) == ("a.txt", "a.txt", "file")
    assert session.undo().ok
    assert not os.path.lexists(world / "again") and session.scene.find_card("fs:again") is None
    assert (world / "a.txt").read_text() == "alpha"
    assert session.redo().ok and (world / "again").read_text() == "alpha"


# In another folder the link keeps the name and finds its way back.
def test_make_one_in_another_folder(session, world):
    assert session.run(link_to_card_command("fs:a.txt", "sub")).ok
    assert os.readlink(world / "sub" / "a.txt") == "../a.txt"
    assert (world / "sub" / "a.txt").read_text() == "alpha"


# A link to a typed place appears where the menu was opened.
def test_make_one_here(session, world):
    assert session.run(link_here_command(700, 500, "sub/inner.txt")).ok, session.message
    card = session.scene.card_by_id("fs:inner.txt")
    assert (card.x, card.y, card.leads_to) == (700, 500, "sub/inner.txt")
    # A complete path stays complete.
    outside = world.parent / "outside"
    outside.mkdir()
    assert session.run(link_here_command(0, 900, str(outside))).ok
    assert os.readlink(world / "outside") == str(outside)
    # A taken name gets a free one beside it.
    assert session.run(link_here_command(0, 1200, "a.txt")).ok
    assert os.readlink(world / "a link.txt") == "a.txt"


# Bad wishes are refused with a reason, and nothing is written.
def test_refusals(session, world):
    before = sorted(os.listdir(world))
    for command in (
        link_here_command(0, 0, "nowhere"),
        link_here_command(0, 0, " "),
        link_to_card_command("fs:a.txt", "sub/missing/x"),
        link_to_card_command("fs:a.txt", ".hidden"),
        link_to_card_command("fs:a.txt", ""),
        link_to_card_command("fs:a.txt", ".canvas/x"),
    ):
        result = session.run(command)
        assert not result.ok and result.reason
    (world / "taken").write_text("mine")
    assert not session.run(link_to_card_command("fs:a.txt", "taken")).ok
    assert (world / "taken").read_text() == "mine"
    assert [name for name in sorted(os.listdir(world)) if name not in ("taken", ".canvas")] == [n for n in before if n != ".canvas"]


# ---- changing ----


# A link is locked like every file. Unlocked, only the link itself changes.
def test_changing_a_link_leaves_the_original(linked, world, own_trash):
    session = linked(place="sub")
    assert not session.run(trash_file_command("fs:place")).ok
    session.scene.unlocked.add("fs:place")
    assert session.run(rename_file_command("fs:place", "spot")).ok
    assert os.readlink(world / "spot") == "sub"
    assert session.run(trash_file_command("fs:spot")).ok
    assert not os.path.lexists(world / "spot") and (own_trash / "files" / "spot").is_symlink()
    assert (world / "sub" / "inner.txt").read_text() == "inner words"
    assert session.undo().ok and os.readlink(world / "spot") == "sub"


# Elsewhere a relative link would lead somewhere else, so it stays. A complete one can go, even into its own target.
def test_moving(linked, world):
    session = linked(near="a.txt", far=world / "sub")
    session.scene.unlocked |= {"fs:near", "fs:far"}
    result = session.run(move_file_command("fs:near", "sub"))
    assert not result.ok and "a.txt" in result.reason and (world / "near").is_symlink()
    assert session.run(group_command(["fs:near", "fs:a.txt"], group_id="g")).ok
    session.scene.unlocked.add("fs:a.txt")
    result = session.run(make_folder_command("g", "new"))
    assert not result.ok and "counted from this folder" in result.reason
    assert not (world / "new").exists() and (world / "near").is_symlink()
    assert session.run(move_file_command("fs:far", "sub")).ok, session.message
    assert (world / "sub" / "far").is_symlink()


# ---- menus ----


# The menus offer to make one and to follow one.
def test_the_menus(linked):
    session = linked(paper="sub/inner.txt", lost="nowhere")

    # List the entries for one card.
    def entries(name):
        return [item.id for item in build_context_menu(session.scene.card_by_id(name), session.registry).items]

    assert "ask_unix_link" in [item.id for item in build_canvas_menu(0, 0).items]
    assert "ask_link_to_card" in entries("fs:a.txt") and "follow_link" not in entries("fs:a.txt")
    assert "follow_link" in entries("fs:paper")
    assert not {"follow_link", "ask_copy_file", "ask_link_to_card"} & set(entries("fs:lost"))
