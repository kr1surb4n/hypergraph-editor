"""Changing real files: only when unlocked, never overwriting, and with a way back."""

import os
from urllib.parse import quote

import pytest

from workspace_shell_dpg.files import FileStep
from workspace_shell_dpg.menu import (
    add_note_command,
    build_context_menu,
    copy_file_command,
    group_command,
    move_command,
    move_file_command,
    relate_command,
    remove_command,
    rename_file_command,
    trash_file_command,
)
from workspace_shell_dpg.session import CanvasSession

A = "fs:a.txt"


# A session in which a.txt is unlocked.
@pytest.fixture
def open_a(session):
    session.scene.unlocked.add(A)
    return session


# List the ids on the canvas.
def ids(session):
    return {card.placement_id for card in session.scene.cards}


# ---- the lock ----


# Everything starts locked, and a locked file stays as it is.
@pytest.mark.parametrize("command", [rename_file_command(A, "b.txt"), move_file_command(A, "sub"), trash_file_command(A)])
def test_locked_by_default(session, world, command):
    result = session.run(command)
    assert not result.ok and "locked" in result.reason
    assert (world / "a.txt").read_text() == "alpha"


# Unlocking one card unlocks nothing else.
def test_the_lock_is_per_card(open_a, world):
    assert not open_a.run(trash_file_command("fs:sub")).ok
    assert (world / "sub").is_dir()


# Leaving or reloading the canvas locks it again, and nothing about it is saved.
def test_it_locks_itself_again(open_a, world):
    open_a.run(move_command([A], 5, 5))
    open_a.flush()
    assert "unlocked" not in (world / ".canvas" / "shell_canvas.json").read_text()
    open_a.reload()
    assert not open_a.run(trash_file_command(A)).ok
    open_a.scene.unlocked.add(A)
    open_a.enter(world / "sub")
    open_a.go_to(0)
    assert open_a.scene.unlocked == set()


# The Delete key's command never touches a file, unlocked or not.
def test_removing_a_card_is_not_deleting_a_file(open_a, world):
    assert not open_a.run(remove_command([A])).ok
    assert (world / "a.txt").exists()


# ---- rename ----


# A renamed file keeps its place, group and relations, and stays unlocked. Undo and redo work.
def test_rename(open_a, world):
    open_a.run(add_note_command(900, 0, placement_id="n"))
    open_a.run(relate_command([A, "n"], "x"))
    open_a.run(group_command([A, "fs:sub"], group_id="g"))
    place = open_a.scene.bounds(A)
    assert open_a.run(rename_file_command(A, "b.txt")).ok
    assert (world / "b.txt").read_text() == "alpha" and not (world / "a.txt").exists()
    card = open_a.scene.card_by_id("fs:b.txt")
    assert (card.label, card.source_path, open_a.scene.bounds("fs:b.txt")) == ("b.txt", "b.txt", place)
    assert open_a.scene.card_by_id("g").members == ("fs:b.txt", "fs:sub")
    assert next(card for card in open_a.scene.cards if card.ends).ends == ("fs:b.txt", "n")
    assert open_a.scene.unlocked == {"fs:b.txt"}
    assert open_a.undo().ok
    assert (world / "a.txt").exists() and A in ids(open_a) and open_a.scene.unlocked == {A}
    assert open_a.redo().ok
    assert (world / "b.txt").exists() and "fs:b.txt" in ids(open_a)
    open_a.flush()
    assert CanvasSession(world).scene.bounds("fs:b.txt") == place


# Names that would do something else than rename are refused.
@pytest.mark.parametrize("name", ["", "  ", ".", "..", "sub/x", ".hidden", "a\0b", "sub", "x" * 300, "a.txt"])
def test_bad_names(open_a, world, name):
    before = sorted(os.listdir(world))
    result = open_a.run(rename_file_command(A, name))
    assert not result.ok and result.reason
    assert sorted(set(os.listdir(world)) - {".canvas"}) == before
    assert A in ids(open_a)


# ---- move ----


# A moved file takes its card along; undo brings file, card and relations back.
def test_move_and_undo(open_a, world):
    open_a.run(relate_command([A, "fs:sub"], "x"))
    before = ids(open_a)
    assert open_a.run(move_file_command(A, "sub")).ok
    assert (world / "sub" / "a.txt").read_text() == "alpha" and not (world / "a.txt").exists()
    assert ids(open_a) == {"fs:sub"}
    assert open_a.undo().ok
    assert (world / "a.txt").exists() and not (world / "sub" / "a.txt").exists()
    assert ids(open_a) == before


# What is already there is never overwritten, not even an empty folder.
def test_nothing_is_overwritten(open_a, world):
    (world / "sub" / "a.txt").write_text("other")
    result = open_a.run(move_file_command(A, "sub"))
    assert not result.ok and "already" in result.reason
    assert ((world / "a.txt").read_text(), (world / "sub" / "a.txt").read_text()) == ("alpha", "other")
    (world / "one").mkdir()
    (world / "sub" / "one").mkdir()
    open_a.reload()
    open_a.scene.unlocked.add("fs:one")
    assert not open_a.run(move_file_command("fs:one", "sub")).ok
    assert (world / "one").is_dir()


# Places that make no sense are refused.
@pytest.mark.parametrize("folder", ["nowhere", "", ".", "a.txt"])
def test_bad_places(open_a, world, folder):
    assert not open_a.run(move_file_command(A, folder)).ok
    assert (world / "a.txt").exists()


# A folder cannot go into itself, nor below itself.
def test_folder_into_itself(session, world):
    (world / "sub" / "deep").mkdir()
    session.scene.unlocked.add("fs:sub")
    for place in ("sub", "sub/deep"):
        result = session.run(move_file_command("fs:sub", place))
        assert not result.ok and "itself" in result.reason


# Portals and links here follow a folder that gets a new name.
def test_portals_and_links_follow_a_folder(session, world, add_portal):
    add_portal(session, "sub")
    sub = (world / "sub").resolve()
    session.use_here(session.canvas_of(sub).card_by_id("fs:inner.txt"), sub, (0, 900))
    link = session.scene.cards[-1].placement_id
    session.scene.unlocked.add("fs:sub")
    assert session.run(rename_file_command("fs:sub", "garden")).ok
    assert session.scene.card_by_id("p1").portal["target"]["path"] == "garden"
    assert session.look_inside(session.scene.card_by_id("p1")).folder == world / "garden"
    card = session.scene.card_by_id(link)
    assert (card.proxy["canvas"], card.missing) == ("garden", False)
    session.undo()
    assert session.scene.card_by_id("p1").portal["target"]["path"] == "sub"
    assert not session.scene.card_by_id(link).missing


# A folder the trail leads through must stay where it is.
def test_a_folder_in_the_trail_stays(world):
    session = CanvasSession(world / "sub")
    session.enter(world)
    session.scene.unlocked.add("fs:sub")
    result = session.run(rename_file_command("fs:sub", "other"))
    assert not result.ok and "trail" in result.reason
    assert (world / "sub").is_dir()


# ---- trash ----


# Delete puts the file in the desktop's trash, in the way every file manager understands.
def test_trash_and_undo(open_a, world, own_trash):
    assert open_a.run(trash_file_command(A)).ok
    assert not (world / "a.txt").exists() and A not in ids(open_a)
    assert (own_trash / "files" / "a.txt").read_text() == "alpha"
    info = (own_trash / "info" / "a.txt.trashinfo").read_text().splitlines()
    assert info[0] == "[Trash Info]" and info[1] == f"Path={quote(str(world.resolve() / 'a.txt'))}"
    assert open_a.undo().ok
    assert (world / "a.txt").read_text() == "alpha" and A in ids(open_a)
    assert os.listdir(own_trash / "files") == os.listdir(own_trash / "info") == []
    assert open_a.redo().ok and not (world / "a.txt").exists()
    assert open_a.undo().ok and (world / "a.txt").exists()


# Two files of one name both fit in the trash, and a folder goes with all it holds.
def test_trash_keeps_everything(session, world, own_trash):
    for text in ("one", "two"):
        (world / "a.txt").write_text(text)
        session.reload()
        session.scene.unlocked.add(A)
        assert session.run(trash_file_command(A)).ok
    assert sorted(path.read_text() for path in (own_trash / "files").iterdir()) == ["one", "two"]
    session.scene.unlocked.add("fs:sub")
    assert session.run(trash_file_command("fs:sub")).ok
    assert (own_trash / "files" / "sub" / "inner.txt").read_text() == "inner words"


# When the trash cannot be used, the file stays and nothing is left behind.
def test_trash_that_does_not_work(open_a, world, own_trash):
    own_trash.parent.mkdir(exist_ok=True)
    own_trash.write_text("not a folder")
    result = open_a.run(trash_file_command(A))
    assert not result.ok and result.reason
    assert (world / "a.txt").exists() and A in ids(open_a)


# A trash on another disk is refused, because getting there would mean copy and erase.
def test_trash_on_another_disk(open_a, world, own_trash, monkeypatch):
    import errno

    import workspace_shell_dpg.files as files

    # Behave like the system does between two disks.
    def other_disk(source, target):
        raise OSError(errno.EXDEV, "Invalid cross-device link")

    monkeypatch.setattr(files, "rename_without_overwriting", other_disk)
    result = open_a.run(trash_file_command(A))
    assert not result.ok and "another disk" in result.reason
    assert (world / "a.txt").exists() and os.listdir(own_trash / "info") == []


# ---- taking back ----


# Undo stops with a reason when the world has changed, and never destroys anything.
def test_undo_refuses_when_unsafe(open_a, world, own_trash):
    open_a.run(trash_file_command(A))
    (world / "a.txt").write_text("new one")
    result = open_a.undo()
    assert not result.ok and "already" in result.reason
    assert (world / "a.txt").read_text() == "new one"
    (world / "a.txt").unlink()
    kept = own_trash / "files" / "a.txt"
    kept.rename(own_trash / "elsewhere")
    assert not open_a.undo().ok
    kept.write_text("an impostor")
    assert not open_a.undo().ok and not (world / "a.txt").exists()
    kept.unlink()
    (own_trash / "elsewhere").rename(kept)
    assert open_a.undo().ok and (world / "a.txt").read_text() == "alpha"


# Doing it again needs the card unlocked, like the first time.
def test_redo_needs_the_lock_open(open_a, world):
    open_a.run(trash_file_command(A))
    open_a.undo()
    open_a.scene.unlocked.clear()
    assert not open_a.redo().ok and (world / "a.txt").exists()
    open_a.scene.unlocked.add(A)
    assert open_a.redo().ok and not (world / "a.txt").exists()


# ---- copy ----


# A copy needs no unlocking. Here it gets a card, elsewhere it does not. Undo puts it in the trash.
def test_copy(session, world, own_trash):
    assert session.run(copy_file_command(A, "c.txt")).ok
    assert (world / "c.txt").read_text() == (world / "a.txt").read_text() == "alpha"
    assert "fs:c.txt" in ids(session)
    assert session.undo().ok
    assert "fs:c.txt" not in ids(session) and not (world / "c.txt").exists()
    assert (own_trash / "files" / "c.txt").exists()
    before = ids(session)
    assert session.run(copy_file_command(A, "sub")).ok
    assert (world / "sub" / "a.txt").read_text() == "alpha" and ids(session) == before
    assert session.run(copy_file_command(A, "sub/d.txt")).ok and (world / "sub" / "d.txt").exists()


# A copy overwrites nothing, and folders are not copied yet.
def test_copy_refusals(session, world):
    (world / "sub" / "a.txt").write_text("other")
    for target in ("sub", "a.txt", "", "nowhere/x.txt", ".hidden"):
        assert not session.run(copy_file_command(A, target)).ok, target
    assert (world / "sub" / "a.txt").read_text() == "other"
    assert not session.run(copy_file_command("fs:sub", "sub2")).ok


# ---- everything else ----


# Links lead to files of other canvases, which are not changed from here.
def test_links_do_not_reach_the_file(session, world):
    sub = (world / "sub").resolve()
    session.use_here(session.canvas_of(sub).card_by_id("fs:inner.txt"), sub, (0, 900))
    link = session.scene.cards[-1].placement_id
    session.scene.unlocked.add(link)
    assert not session.run(trash_file_command(link)).ok
    assert (sub / "inner.txt").exists()


# A file that vanished meanwhile gives a reason, not a crash.
def test_a_vanished_file(open_a, world):
    (world / "a.txt").unlink()
    for command in (rename_file_command(A, "b"), move_file_command(A, "sub"), trash_file_command(A), copy_file_command(A, "b")):
        assert not open_a.run(command).ok


# Each change of a file is one line in the log, also when it is taken back.
def test_the_log(open_a, world):
    open_a.run(rename_file_command(A, "b.txt"))
    open_a.undo()
    lines = (world / ".canvas" / "file_changes.log").read_text().splitlines()
    assert len(lines) == 2 and "renamed" in lines[0] and "undone" in lines[1]


# The menu offers changes only on unlocked cards.
def test_the_menu(open_a):
    card = open_a.scene.card_by_id(A)
    labels = lambda **more: [item.label for item in build_context_menu(card, open_a.registry, **more).items]
    risky = {"Rename on disk…", "Move to folder…", "Move to trash…", "Lock again"}
    assert "Unlock for changes" in labels() and not risky & set(labels())
    assert risky <= set(labels(unlocked=True)) and "Unlock for changes" not in labels(unlocked=True)
    assert "Copy file…" in labels()


# An unlocked card looks different from all others.
def test_it_is_visible(open_a):
    from workspace_shell_dpg.drawing import UNLOCKED, Box, Words, draw_canvas

    ops = draw_canvas(open_a, 1000, 700)
    assert sum(isinstance(op, Box) and op.border == UNLOCKED for op in ops) == 1
    assert sum(isinstance(op, Words) and "unlocked" in op.text for op in ops) == 1


# The system call itself refuses a taken name, so nothing can slip in between.
def test_the_rename_itself_never_overwrites(tmp_path):
    from workspace_shell_dpg.files import rename_without_overwriting

    (tmp_path / "x").write_text("x")
    (tmp_path / "y").write_text("y")
    with pytest.raises(FileExistsError):
        rename_without_overwriting(tmp_path / "x", tmp_path / "y")
    assert (tmp_path / "y").read_text() == "y"
    assert FileStep is not None
