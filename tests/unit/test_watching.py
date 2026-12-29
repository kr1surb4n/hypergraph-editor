"""Watching the disk: changes show by themselves, and nothing the user did is lost."""

import json

import pytest

from workspace_shell_dpg.menu import (
    add_note_command,
    group_command,
    move_command,
    relate_command,
    rename_file_command,
    set_portal_projection_command,
    trash_file_command,
)
from workspace_shell_dpg.session import WATCH_EVERY, CanvasSession

A = "fs:a.txt"


# Let enough time pass for a change to be seen and trusted. Say whether anything must be drawn again.
def wait(session):
    seen = False
    for _look in range(3):
        session.clock.now += WATCH_EVERY + 0.01
        seen = session.watch() or seen
    return seen


# List the ids on the canvas.
def ids(session):
    return {card.placement_id for card in session.scene.cards}


# Nothing happens as long as nothing changes, and watching writes nothing.
def test_quiet(session, world):
    assert not wait(session)
    assert not (world / ".canvas").exists()


# A new file appears below the others and is announced; what was chosen stays chosen.
def test_a_new_file(session, world):
    session.scene.card_by_id(A).selected = True
    session.scene.unlocked.add(A)
    old = session.scene.card_by_id(A)
    (world / "new.txt").write_text("new")
    assert wait(session)
    card = session.scene.card_by_id("fs:new.txt")
    assert card.y > max(other.y for other in session.scene.cards if other is not card)
    assert "new.txt" in session.message
    assert session.scene.card_by_id(A) is old and old.selected
    assert session.scene.unlocked == {A}


# A list of files that is still changing is not believed yet.
def test_a_change_must_settle(session, world):
    (world / "half.tmp").write_text("x")
    session.clock.now += WATCH_EVERY + 0.01
    assert not session.watch()
    (world / "half.tmp").rename(world / "done.txt")
    wait(session)
    assert "fs:done.txt" in ids(session) and "fs:half.tmp" not in ids(session)


# Hidden files and the canvas folder are nobody's business.
def test_hidden_files_are_ignored(session, world):
    (world / ".secret").write_text("x")
    (world / ".canvas").mkdir()
    assert not wait(session)


# A vanished file leaves, and comes back to its place with its relations.
def test_vanish_and_return(session, world):
    session.run(add_note_command(900, 0, placement_id="n", note_text="n"))
    session.run(relate_command([A, "n"], "x"))
    session.run(move_command([A], 7, 9))
    place = session.scene.bounds(A)
    away = world.parent / "a.txt"
    (world / "a.txt").rename(away)
    wait(session)
    assert A not in ids(session) and "a.txt" in session.message
    assert len([p for p in session.scene.layout() if p.card.ends]) == 0
    away.rename(world / "a.txt")
    wait(session)
    assert session.scene.bounds(A) == place
    assert len([p for p in session.scene.layout() if p.card.ends]) == 1


# A file renamed outside keeps its place, group and relations, but not its open lock.
def test_renamed_outside(session, world):
    session.run(relate_command([A, "fs:sub"], "x"))
    session.run(group_command([A, "fs:sub"], group_id="g"))
    session.run(move_command([A], 7, 9))
    session.scene.unlocked.add(A)
    place = session.scene.bounds(A)
    (world / "a.txt").rename(world / "b.txt")
    wait(session)
    assert session.scene.bounds("fs:b.txt") == place and A not in ids(session)
    assert session.scene.card_by_id("g").members == ("fs:b.txt", "fs:sub")
    assert session.scene.unlocked == set()
    # The older steps can still be taken back, now for the file's new name.
    session.undo()
    assert session.scene.bounds("fs:b.txt")[:2] == (place[0] - 7, place[1] - 9)
    session.undo()
    session.undo()
    assert ids(session) == {"fs:b.txt", "fs:sub"}
    for _step in range(3):
        assert session.redo().ok
    assert session.scene.bounds("fs:b.txt") == place


# A file that was edited and later renamed is still recognised.
def test_edited_then_renamed(session, world):
    session.run(move_command([A], 7, 9))
    (world / "a.txt").write_text("other words")
    assert wait(session)
    (world / "a.txt").rename(world / "b.txt")
    wait(session)
    assert session.scene.card_by_id("fs:b.txt").x == 57


# Undo and redo of older steps leave files alone that came or went since.
def test_undo_with_newcomers_and_leavers(session, world):
    session.run(add_note_command(900, 0, placement_id="n"))
    session.run(move_command([A], 7, 9))
    (world / "new.txt").write_text("new")
    (world / "a.txt").unlink()
    wait(session)
    for step in (session.undo, session.undo, session.redo, session.redo):
        assert step().ok
        assert "fs:new.txt" in ids(session) and A not in ids(session)
    assert "n" in ids(session)


# Changes made here are no news, and can still be taken back after watching.
def test_own_changes(session, world):
    session.scene.unlocked |= {A, "fs:sub"}
    session.run(rename_file_command(A, "b.txt"))
    session.run(trash_file_command("fs:sub"))
    message = session.message
    wait(session)
    assert session.message == message and ids(session) == {"fs:b.txt"}
    assert session.undo().ok and session.undo().ok
    wait(session)
    assert ids(session) == {A, "fs:sub"}


# An open portal follows its folder, its canvas and the notes in it.
def test_portals_follow(session, world, add_portal):
    portal = add_portal(session, "sub")
    session.run(set_portal_projection_command("p1", open=True))
    session.look_inside(portal)
    (world / "sub" / "more.txt").write_text("x")
    assert wait(session)
    assert session.look_inside(portal).scene.find_card("fs:more.txt") is not None
    other = CanvasSession(world / "sub")
    other.run(add_note_command(0, 500, placement_id="idea", note_text="one"))
    other.flush()
    assert wait(session)
    assert session.look_inside(portal).scene.find_card("idea") is not None


# Linked notes and files follow their original.
def test_links_follow(session, world):
    sub = (world / "sub").resolve()
    other = CanvasSession(sub)
    other.run(add_note_command(0, 500, placement_id="idea", note_text="one"))
    other.flush()
    for name in ("idea", "fs:inner.txt"):
        session.use_here(session.canvas_of(sub).card_by_id(name), sub, (0, 900))
    note, file = session.scene.cards[-2:]
    wait(session)
    other.scene.card_by_id("idea").note_text = "two"
    other.run(move_command(["idea"], 1, 0))
    other.flush()
    (sub / "inner.txt").unlink()
    assert wait(session)
    assert note.note_text == "two" and file.missing


# A relation written in the folder above appears while the folder below is open.
def test_relations_from_above_follow(session, world):
    sub = (world / "sub").resolve()
    (sub / "b.txt").write_text("b")
    below = CanvasSession(sub, clock=type(session.clock)())
    for name in ("fs:inner.txt", "fs:b.txt"):
        session.use_here(session.canvas_of(sub).card_by_id(name), sub, (0, 900))
    session.run(relate_command([card.placement_id for card in session.scene.cards[-2:]], "explains"))
    session.flush()
    assert wait(below)
    assert [card.label for card in below.scene.inherited] == ["explains"]


# Another program that writes this canvas is noticed, once, and our own saving is not mistaken for it.
def test_another_writer(session, world):
    session.run(move_command([A], 1, 0))
    session.flush()
    wait(session)
    assert session.message == ""
    path = world / ".canvas" / "shell_canvas.json"
    document = json.loads(path.read_text())
    next(one for one in document["cards"] if one["placement_id"] == A)["x"] = 777
    path.write_text(json.dumps(document))
    assert wait(session) and session.scene.card_by_id(A).x == 777
    path.write_text("[]")
    wait(session)
    assert "Another program" in session.message
    session.message = ""
    wait(session)
    assert session.message == ""


# A folder that disappears empties the canvas instead of crashing it, and it all comes back.
def test_the_folder_disappears(session, world):
    away = world.parent / "gone"
    world.rename(away)
    wait(session)
    assert ids(session) == set() and "cannot be read" in session.message
    away.rename(world)
    wait(session)
    assert ids(session) == {A, "fs:sub"}


# A slow disk is looked at less often, so the window stays quick.
def test_slow_folders_are_watched_less(session, monkeypatch):
    import workspace_shell_dpg.session as module

    ticks = iter(range(0, 1000, 2))
    monkeypatch.setattr(module.time, "perf_counter", lambda: next(ticks))
    session.clock.now += WATCH_EVERY + 0.01
    session.watch()
    assert session._next_look - session.clock.now > 10


# News from the disk does not wipe out the answer to what somebody just did. Newer news takes the place of older news.
def test_news_leaves_the_answer(tmp_path):
    (tmp_path / "a.txt").write_text("a")
    now = [1e9]
    session = CanvasSession(tmp_path, clock=lambda: now[0])

    # Let the window look at the folder until it believes what it sees.
    def look():
        for _ in range(3):
            now[0] += 5
            session.watch()

    session.message = "Two tests use it"
    (tmp_path / "b.txt").write_text("b")
    look()
    assert session.message == "Two tests use it · New here: b.txt"
    (tmp_path / "c.txt").write_text("c")
    look()
    assert session.message == "Two tests use it · New here: c.txt"
    session.message = ""
    (tmp_path / "d.txt").write_text("d")
    look()
    assert session.message == "New here: d.txt"
    session.close()
