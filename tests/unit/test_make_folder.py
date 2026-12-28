"""A group becomes a real folder: all of it or nothing, only with unlocked files, and with a way back."""

import json
import os
import time

import pytest

from workspace_shell_dpg.menu import (
    add_link_command,
    add_note_command,
    add_portal_command,
    build_context_menu,
    group_command,
    make_folder_command,
    move_command,
    relate_command,
    rename_file_command,
    repeat_command,
    set_values_command,
    trash_file_command,
)
from hypergraph_library import Library
from workspace_shell_dpg.persistence import load_shell_canvas
from workspace_shell_dpg.session import CanvasSession

A, SUB = "fs:a.txt", "fs:sub"


# Group g holds a.txt, folder sub and note n; note o is outside. All files are unlocked.
@pytest.fixture
def ready(session):
    session.run(move_command([A], 700, 300))
    session.run(add_note_command(1000, 300, placement_id="n", w=220, h=130, note_text="Buy seeds\nand soil"))
    session.run(add_note_command(2000, 0, placement_id="o", note_text="outside"))
    session.run(group_command([A, SUB, "n"], group_id="g", label="Garden"))
    session.scene.unlocked |= {A, SUB}
    return session


# Turn g into a folder.
def make(session, name="Garden", **how):
    return session.run(make_folder_command("g", name, **how))


# Read the canvas of a folder as {id: card}.
def cards_in(folder):
    return CanvasSession(folder).scene.index()


# Describe a whole folder: every path with its content, without our own notes about it.
def tree(folder):
    return {
        str(path.relative_to(folder)): path.read_bytes() if path.is_file() else None
        for path in sorted(folder.rglob("*"))
        if ".canvas" not in path.relative_to(folder).parts
    }


# Files move, notes become files, and everything lies as it did, near the corner of the new canvas.
def test_the_folder(ready, world):
    before = {name: ready.scene.bounds(name) for name in (A, SUB, "n")}
    frame = ready.scene.bounds("g")
    assert make(ready).ok, ready.message
    assert tree(world) == {
        "Garden": None, "Garden/Buy seeds.md": b"Buy seeds\nand soil\n", "Garden/a.txt": b"alpha",
        "Garden/sub": None, "Garden/sub/inner.txt": b"inner words",
    }
    inside = cards_in(world / "Garden")
    assert set(inside) == {A, SUB, "fs:Buy seeds.md"}
    note = inside["fs:Buy seeds.md"]
    assert note.representation_id == "preview" and (note.w, note.h) == before["n"][2:]
    # The distances between the cards are the same as before.
    assert (note.x - inside[A].x, note.y - inside[A].y) == (before["n"][0] - before[A][0], before["n"][1] - before[A][1])
    assert min(card.x for card in inside.values()) == 50 == min(card.y for card in inside.values())
    assert {card.placement_id for card in ready.scene.cards} == {"o", "fs:Garden"}
    assert ready.scene.bounds("fs:Garden")[:2] == frame[:2] and "Garden" in ready.message
    # It is all on the disk at once, and a second look changes nothing.
    assert "fs:Garden" in cards_in(world)
    for _look in range(4):
        ready.clock.now += 1
        ready.watch()
    assert {card.placement_id for card in ready.scene.cards} == {"o", "fs:Garden"}


# One locked file stops everything, and the reason names it.
def test_locked_files(ready, world):
    ready.scene.unlocked.discard(SUB)
    before = tree(world)
    assert not make(ready).ok and "sub" in ready.message and "a.txt" not in ready.message and "lock" in ready.message
    assert tree(world) == before and ready.scene.find_card("g") is not None


# A group of notes needs no key, and the notes can stay notes. Awkward names and equal ones find their file.
def test_notes(session, world):
    for number, words in enumerate(("../same / name", "../same / name", "", ".hidden", "x" * 300)):
        session.run(add_note_command(300 * number, 900, placement_id=f"n{number}", note_text=words))
    names = [f"n{number}" for number in range(5)]
    session.run(group_command(names, group_id="g"))
    assert make(session, "first").ok, session.message
    files = sorted(path.name for path in (world / "first").iterdir() if path.name != ".canvas")
    assert len(files) == 5 and all(name.endswith(".md") and not name.startswith(".") and len(name) < 80 for name in files)
    session.undo()
    assert make(session, "second", notes_as_files=False).ok
    assert set(cards_in(world / "second")) == set(names) and len(list((world / "second").iterdir())) == 1


# Ctrl+Z brings files, notes and the group back; the folder goes to the trash. Again needs the locks open again.
def test_undo_and_redo(ready, world, own_trash):
    before = tree(world)
    make(ready)
    assert ready.undo().ok, ready.message
    assert tree(world) == before and set(ready.scene.card_by_id("g").members) == {A, SUB, "n"}
    assert (own_trash / "files" / "Garden" / "Buy seeds.md").exists()
    assert not ready.redo().ok and "ocked" in ready.message and tree(world) == before
    ready.scene.unlocked |= {A, SUB}
    assert ready.redo().ok and (world / "Garden" / "a.txt").exists()
    assert ready.undo().ok and tree(world) == before


# Work done in the new folder is never taken away by an undo here.
@pytest.mark.parametrize("change", ["note", "new", "canvas", "gone"])
def test_undo_after_work_in_the_folder(ready, world, change):
    make(ready)
    if change == "note":
        (world / "Garden" / "Buy seeds.md").write_text("rewritten")
    elif change == "new":
        (world / "Garden" / "new.txt").write_text("new")
    elif change == "canvas":
        other = CanvasSession(world / "Garden")
        other.run(move_command([A], 5, 5))
        other.flush()
    else:
        (world / "Garden" / "a.txt").unlink()
    before = tree(world)
    assert not ready.undo().ok and "Garden" in ready.message
    assert tree(world) == before


# Names that are taken, hidden or no names are refused, and nothing is left behind.
@pytest.mark.parametrize("name", ["", "sub", ".secret", "a/b", ".."])
def test_bad_names(ready, world, name):
    before = tree(world)
    assert not make(ready, name).ok and ready.message
    assert tree(world) == before


# When one file cannot be moved, the others go back and the new folder disappears.
def test_a_failure_on_the_way(ready, world, monkeypatch):
    from workspace_shell_dpg import materialize

    before, real, calls = tree(world), materialize.rename_without_overwriting, []

    # Fail at the second file.
    def rename(source, target):
        calls.append(source)
        if len(calls) == 2:
            raise PermissionError(13, "Permission denied", str(source))
        real(source, target)

    monkeypatch.setattr(materialize, "rename_without_overwriting", rename)
    assert not make(ready).ok and "Permission denied" in ready.message
    assert tree(world) == before and ready.scene.find_card("g") is not None and len(calls) > 2


# Relations inside go along. One to the outside stays, with links to what moved; the group itself becomes the folder.
def test_relations(ready, world):
    ready.run(relate_command([A, "n"], "explains"))
    ready.run(relate_command(["o", "n", A], "needs"))
    ready.run(relate_command(["o", "g"], "about"))
    assert make(ready).ok, ready.message
    inside = cards_in(world / "Garden")
    assert [card.ends for card in inside.values() if card.ends and not card.away] == [(A, "fs:Buy seeds.md")]
    # What also joins something outside shows its half.
    assert [(card.label, [shown for _folder, _id, shown in card.away]) for card in inside.values() if card.away] == [("needs", ["world/outside"])]
    here = ready.scene.index()
    needs, about = (next(card for card in here.values() if card.label == word) for word in ("needs", "about"))
    assert about.ends == ("o", "fs:Garden") and needs.ends[0] == "o"
    links = [here[name] for name in needs.ends[1:]]
    assert [link.proxy["element"] for link in links] == ["fs:Buy seeds.md", A]
    assert all(link.proxy["canvas"] == "Garden" and not link.missing for link in links)
    # The links lie free, not on the new folder.
    boxes = [ready.scene.bounds(name) for name in ("fs:Garden", *needs.ends)]
    for number, (x, y, w, h) in enumerate(boxes):
        for ox, oy, ow, oh in boxes[number + 1 :]:
            assert x + w <= ox or ox + ow <= x or y + h <= oy or oy + oh <= y
    ready.undo()
    assert {card.label for card in ready.scene.cards if card.ends} == {"explains", "needs", "about"}
    assert not [card for card in ready.scene.cards if card.proxy]


# A portal in the group cannot become a link, so a relation from outside stops everything and is named.
def test_relations_that_cannot_stay(ready, world):
    ready.run(add_portal_command(900, 900, placement_id="p"))
    ready.run(group_command(["g", "p"], group_id="big"))
    ready.run(relate_command(["o", "p"], "watches"))
    before = tree(world)
    result = ready.run(make_folder_command("big", "Big"))
    assert not result.ok and "watches" in result.reason and tree(world) == before


# Links and portals in the group lead to the same places as before, also into a folder that moved along.
def test_paths(ready, world):
    (world / "far").mkdir()
    (world / "far" / "f.txt").write_text("far")
    ready.reload()
    ready.scene.unlocked |= {A, SUB}
    ready.run(add_link_command(ready.canvas_of(world / "sub").card_by_id("fs:inner.txt"), "sub", "fs:inner.txt", 0, 1500))
    into = ready.scene.cards[-1].placement_id
    ready.run(add_link_command(ready.canvas_of(world / "far").card_by_id("fs:f.txt"), "far", "fs:f.txt", 300, 1500))
    away = ready.scene.cards[-1].placement_id
    for name, path in (("p1", "far"), ("p2", "sub"), ("p3", str(world / "far")), ("p4", ".")):
        ready.run(add_portal_command(0, 1800, placement_id=name, target={"path": path, "kind": "folder_canvas"}))
    ready.run(group_command(["g", into, away, "p1", "p2", "p3", "p4"], group_id="big"))
    ready.run(add_portal_command(0, 2500, placement_id="outside", target={"path": "sub", "kind": "folder_canvas"}))
    assert ready.run(make_folder_command("big", "Big")).ok, ready.message
    inner = CanvasSession(world / "Big")
    assert not inner.scene.card_by_id(into).missing and not inner.scene.card_by_id(away).missing
    leads = {name: inner.folder_for_window(inner.scene.card_by_id(name)) for name in ("p1", "p2", "p3", "p4")}
    assert leads == {"p1": world / "far", "p2": world / "Big" / "sub", "p3": world / "far", "p4": world}
    assert ready.folder_for_window(ready.scene.card_by_id("outside")) == world / "Big" / "sub"
    assert inner.scene.card_by_id("g").members == (A, SUB, "fs:Buy seeds.md")


# Values go along on a frame, notes that use them stay notes, and a script keeps how often it runs.
def test_values_go_along(session, world):
    (world / "job.sh").write_text("echo $place")
    session.reload()
    session.run(repeat_command("fs:job.sh", 5))
    session.run(add_note_command(900, 0, placement_id="n", note_text="in ${place}, ${colour}"))
    session.run(group_command(["n", "fs:job.sh"], group_id="g", label="Bed"))
    session.run(group_command(["g", A], group_id="outer"))
    session.run(set_values_command("outer", {"place": "Garden", "colour": "red"}))
    session.run(set_values_command("g", {"place": "Bed"}))
    session.scene.unlocked.add("fs:job.sh")
    assert make(session, "Bed").ok, session.message
    inside = cards_in(world / "Bed")
    frame = next(card for card in inside.values() if card.members)
    assert frame.values == {"place": "Bed", "colour": "red"} and frame.label == "Bed" and set(frame.members) == {"n", "fs:job.sh"}
    assert inside["fs:job.sh"].every == 5
    # The outer group holds the folder now.
    assert set(session.scene.card_by_id("outer").members) == {A, "fs:Bed"}


# The menu offers it for groups, in rows too, but not in the graph; a window of the group falls back to the canvas.
def test_menu_and_windows(ready, world):
    group = ready.scene.card_by_id("g")
    for shown, offered in (("canvas", True), ("list", True), ("graph", False)):
        menu = build_context_menu(group, ready.registry, perspective=shown)
        assert ("ask_make_folder" in {item.id for part in menu.sections for item in part.items}) == offered
    ready.set_perspective("graph")
    assert not make(ready).ok
    ready.set_perspective("canvas")
    ready.flush()
    other = CanvasSession(world, clock=type(ready.clock)())
    other.enter_group("g")
    make(ready)
    for _look in range(4):
        other.clock.now += 1
        other.watch()
    assert other.scene.focus is None and other.scene.find_card("fs:Garden") and not other.scene.find_card("n")
    # Everything is in the log of real changes.
    log = (world / ".canvas" / "file_changes.log").read_text()
    assert "Garden" in log and "a.txt" in log and json.loads((world / "Garden/.canvas/shell_canvas.json").read_text())["version"] == 4


# A folder that the way back leads through must stay where it is.
def test_the_way_back_stays(ready, world):
    ready.enter(world / "sub")
    session = ready
    session.open_folder(str(world / "sub"))
    session.enter(world)
    session.run(group_command([A, SUB], group_id="g"))
    session.scene.unlocked |= {A, SUB}
    assert not make(session).ok and "trail" in session.message and os.path.isdir(world / "sub")


# A running script keeps its card, because that is where Stop is. Its file moves only after it has ended.
@pytest.mark.parametrize("how", ["folder", "trash", "rename"])
def test_a_running_script_stays(session, world, how):
    (world / "job.sh").write_text("sleep 30")
    session.reload()
    job = "fs:job.sh"
    session.run(group_command([job, A], group_id="g"))
    session.scene.unlocked |= {job, A}
    command = {"folder": make_folder_command("g", "New"), "trash": trash_file_command(job), "rename": rename_file_command(job, "x.sh")}[how]
    session.run_script(session.scene.card_by_id(job))
    try:
        assert not session.run(command).ok and "running" in session.message and (world / "job.sh").exists()
        session.stop_script(session.scene.card_by_id(job))
        # The window looks every frame whether it has ended.
        until = time.monotonic() + 5
        while session.script_state(session.scene.card_by_id(job)) == "running" and time.monotonic() < until:
            session.tick()
            time.sleep(0.02)
        assert session.run(command).ok, session.message
    finally:
        session.close()


# What is joined inside the group goes along into the library of the new folder, and undo takes the folder away whole.
def test_the_library_goes_along(ready, world, own_trash):
    ready.run(relate_command([A, "n"], "explains"))
    assert make(ready).ok
    library = Library(world / "Garden")
    assert [one.label for one in library.find()] == ["explains"] and library.path.is_file()
    ready.undo()
    assert not (world / "Garden").exists() and ready.scene.find_card("g") and (world / "a.txt").is_file()
