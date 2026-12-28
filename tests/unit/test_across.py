"""Relations between two canvases: made on both, stored once, seen and changed from either side."""

import json
import os
import random
import shutil

import pytest

from hypergraph_library import Library
from workspace_shell_dpg.across import home_for
from workspace_shell_dpg.drawing import Head, Line, Words, draw_canvas
from workspace_shell_dpg.hittest import select_only
from workspace_shell_dpg.interaction import LEFT, CanvasInput
from workspace_shell_dpg.menu import (
    add_note_command,
    build_context_menu,
    build_relation_menu,
    group_command,
    label_command,
    make_folder_command,
    move_command,
    relate_command,
    remove_command,
    rename_file_command,
    set_note_text_command,
    turn_relation_command,
)
from workspace_shell_dpg.persistence import load_shell_canvas
from workspace_shell_dpg.relations import relation_text
from workspace_shell_dpg.scene import clip_line
from workspace_shell_dpg.session import CanvasSession


# A project with two folders that know nothing of each other.
@pytest.fixture
def project(tmp_path):
    folder = tmp_path / "project"
    for name, file in (("src", "app.py"), ("design", "plan.md")):
        (folder / name).mkdir(parents=True)
        (folder / name / file).write_text(name)
    return folder.resolve()


# Two windows, one on each folder.
@pytest.fixture
def src(project):
    return CanvasSession(project / "src")


@pytest.fixture
def design(project):
    return CanvasSession(project / "design")


# Let a window look at the disk now.
def look(session):
    session._next_look = session._next_canvas_look = 0
    session.watch()


# Begin in one window and finish in the other.
def join(one, first, other, second, label="implements"):
    one.wait_for_other(one.ends_of([first]))
    look(other)
    result = other.relate_with_waiting(other.ends_of([second]), label)
    look(one)
    return result


# Give the tags that are visible on a canvas.
def tags(session):
    return [placed.card for placed in session.scene.layout() if placed.card.away]


# Both windows show their half, and it is stored once, in the folder around both.
def test_two_windows(src, design, project):
    assert join(src, "fs:app.py", design, "fs:plan.md").ok, design.message
    (here,), (there,) = tags(src), tags(design)
    assert (here.ends, here.subject_away, there.ends, there.subject_away) == (("fs:app.py",), False, ("fs:plan.md",), True)
    assert relation_text(here) == "→ implements · design/plan.md" and relation_text(there) == "← implements · src/app.py"
    (relation,) = Library(project).find()
    assert relation.ends == ((project / "src", "fs:app.py"), (project / "design", "fs:plan.md"))
    assert relation.sentence() == "app.py — implements → plan.md"
    assert not Library(project / "src").edges() and not Library(project / "design").edges()
    assert src.waiting == [] and "project" in design.message
    assert [entry.label for entry in src.relation_list(src.scene.card_by_id("fs:app.py"))] == ["implements"]


# The same within one window: the start waits while you walk to the other canvas.
def test_one_window(src, project):
    src.wait_for_other(src.ends_of(["fs:app.py"]))
    assert src.enter(project / "design") and [end.name for end in src.waiting] == ["app.py"]
    assert src.relate_with_waiting(src.ends_of(["fs:plan.md"]), "implements").ok
    assert len(tags(src)) == 1
    src.enter(project / "src")
    assert len(tags(src)) == 1


# Going back to where it began and choosing a second card makes an ordinary relation there.
def test_both_on_one_canvas(src, project):
    src.run(add_note_command(500, 0, placement_id="n", note_text="Idea"))
    src.wait_for_other(src.ends_of(["fs:app.py"]))
    assert src.relate_with_waiting(src.ends_of(["n"]), "explains").ok
    assert next(card for card in src.scene.cards if card.ends).ends == ("fs:app.py", "n") and not Library(project).edges()
    src.undo()
    assert not any(card.ends for card in src.scene.cards)


# What cannot be related is refused with a reason, and nothing is written.
def test_refusals(src, design, project):
    for ends, label in ((("fs:app.py", "fs:plan.md"), "  "), (("fs:app.py", "fs:plan.md"), "| sort")):
        assert not join(src, ends[0], design, ends[1], label).ok and design.message
    src.wait_for_other(src.ends_of(["fs:app.py"]))
    assert not src.relate_with_waiting(src.ends_of(["fs:app.py"]), "is").ok and "same" in src.message
    src.run(add_note_command(500, 0, placement_id="n", note_text="Idea"))
    src.run(relate_command(["fs:app.py", "n"], "x"))
    relation = next(card.placement_id for card in src.scene.cards if card.ends)
    assert src.ends_of([relation]) is None and "relation" in src.message
    assert not Library(project).path.exists()


# Waiting ends for all windows with Esc, and by itself after a while.
def test_waiting_ends(src, design):
    src.wait_for_other(src.ends_of(["fs:app.py"]))
    design.message = "something old"
    look(design)
    # What waits is said at the bottom, so nothing old may stand there.
    assert design.waiting and design.message == ""
    design.stop_waiting()
    look(src)
    assert src.waiting == []
    src.wait_for_other(src.ends_of(["fs:app.py"]))
    from workspace_shell_dpg.across import waiting_file

    old = waiting_file().stat().st_mtime - 3600
    os.utime(waiting_file(), (old, old))
    look(design)
    assert design.waiting == []
    waiting_file().write_text('[{"folder": 5}]')
    look(design)
    assert design.waiting == []


# From either side it can be renamed, turned around and removed, and each step can be taken back.
@pytest.mark.parametrize("side", ["src", "design"])
def test_changes_from_either_side(src, design, project, side):
    join(src, "fs:app.py", design, "fs:plan.md")
    here, there = (src, design) if side == "src" else (design, src)
    name = tags(here)[0].placement_id
    assert here.run(label_command(name, "follows")).ok, here.message
    assert here.run(turn_relation_command(name)).ok
    look(there)
    assert [(tag.label, tag.subject_away) for tag in tags(there)] == [("follows", side == "design")] or side == "src"
    assert Library(project).find()[0].sentence() == "plan.md — follows → app.py"
    assert here.run(remove_command([name])).ok and tags(here) == [] and not Library(project).edges()
    for sentence in ("plan.md — follows → app.py", "app.py — follows → plan.md", "app.py — implements → plan.md"):
        assert here.undo().ok, here.message
        assert Library(project).find()[0].sentence() == sentence and len(tags(here)) == 1
    here.redo()
    look(there)
    assert tags(there)[0].label == "follows"
    assert not here.run(move_command([name], 5, 5)).ok and "renamed" in here.message
    assert not here.run(label_command(name, "| sort")).ok


# When somebody else changed the relation since, an old step is not taken back over it.
def test_undo_after_others(src, design, project):
    join(src, "fs:app.py", design, "fs:plan.md")
    design.run(label_command(tags(design)[0].placement_id, "follows"))
    src_name = tags(src)[0].placement_id
    look(src)
    assert src.run(label_command(src_name, "needs")).ok
    assert not design.undo().ok and Library(project).edges()[0].label == "needs"


# One of the two canvases can be the folder around the other.
def test_a_folder_and_one_inside(src, project):
    outer = CanvasSession(project)
    outer.run(add_note_command(900, 0, placement_id="idea", note_text="Idea"))
    assert join(outer, "idea", src, "fs:app.py", "explains").ok
    assert [relation_text(tag) for tag in tags(outer)] == ["→ explains · src/app.py"]
    assert [relation_text(tag) for tag in tags(src)] == ["← explains · project/Idea"]
    outer.run(move_command(["idea"], 5, 5))
    outer.flush()
    assert len(Library(project).edges()) == 1 and len(tags(CanvasSession(project))) == 1
    assert outer.run(remove_command([tags(outer)[0].placement_id])).ok and tags(outer) == []
    assert outer.undo().ok and len(tags(outer)) == 1
    # Like every relation, it goes with its card on the canvas that keeps it.
    outer.run(remove_command(["idea"]))
    outer.flush()
    look(src)
    assert tags(src) == []
    outer.undo()
    outer.flush()
    look(src)
    assert [relation_text(tag) for tag in tags(src)] == ["← explains · project/Idea"]


# The canvas that keeps a relation without showing it does not lose it, whatever is done there.
def test_the_canvas_between_keeps_it(src, design, project):
    outer = CanvasSession(project)
    join(src, "fs:app.py", design, "fs:plan.md")
    outer.run(add_note_command(900, 0, placement_id="n"))
    outer.run(add_note_command(1200, 0, placement_id="m"))
    outer.run(relate_command(["n", "m"], "beside"))
    outer.flush()
    outer.run(remove_command(["n"]))
    outer.undo()
    outer.flush()
    assert tags(outer) == [] and [card for card in outer.scene.layout() if card.card.label == "implements"] == []
    assert Library(project).find(label="implements")[0].ends[1] == (project / "design", "fs:plan.md")
    # Its list has the relation, and a click leads to its first end.
    entry = next(one for one in outer.relation_list() if one.label == "implements")
    outer.show_relation(entry, 800, 600)
    assert outer.folder == project / "src" and outer.scene.selected_ids() == ["fs:app.py"]


# When both things can be seen here, it is an ordinary arrow.
def test_both_visible_here(src, design, project):
    join(src, "fs:app.py", design, "fs:plan.md")
    src.use_here(design.scene.card_by_id("fs:plan.md"), project / "design", (600, 0))
    (relation,) = src.scene.inherited
    assert not relation.away and len(relation.ends) == 2
    assert src.run(label_command(relation.placement_id, "follows")).ok and Library(project).edges()[0].label == "follows"


# A click on the tag goes to the other thing.
def test_a_click_goes_there(src, design, project):
    join(src, "fs:app.py", design, "fs:plan.md")
    x, y, w, h = src.scene.bounds(tags(src)[0].placement_id)
    src.view, pointer = (800, 600), CanvasInput(src)
    at = src.camera.world_to_screen(x + w / 2, y + h / 2)
    pointer.press(LEFT, *at)
    pointer.release(LEFT, *at)
    assert src.folder == project / "design" and src.scene.selected_ids() == ["fs:plan.md"]
    # What is not there any more is said.
    (project / "src" / "app.py").unlink()
    assert src.follow_tag(tags(src)[0], 800, 600) and "not on this canvas" in src.message


# The tag lies near its card and covers nothing.
def test_tags_find_room(src, design, project):
    for number in range(6):
        src.run(add_note_command(50 + 220 * (number % 3), 150 + 100 * (number // 3), placement_id=f"n{number}", w=160, h=80, note_text=str(number)))
    for number in range(4):
        assert join(src, "n1", design, "fs:plan.md", f"word {number}").ok
    boxes = [(p.x, p.y, p.x + p.w, p.y + p.h) for p in src.scene.layout()]
    assert len(tags(src)) == 4
    for i, a in enumerate(boxes):
        for b in boxes[i + 1 :]:
            assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]


# The arrow points at the card only when the subject is elsewhere.
def test_drawing(src, design):
    join(src, "fs:app.py", design, "fs:plan.md")
    for session, heads, words in ((src, 0, "→ implements"), (design, 1, "← implements")):
        ops = draw_canvas(session, 1000, 700)
        assert len([op for op in ops if isinstance(op, Head)]) == heads and any(isinstance(op, Line) for op in ops)
        assert any(words in op.text for op in ops if isinstance(op, Words))


# Names follow a renamed file and a rewritten note, also when the rename is taken back.
def test_names_follow(src, design, project):
    design.run(add_note_command(500, 0, placement_id="n", note_text="Plan"))
    join(src, "fs:app.py", design, "fs:plan.md")
    join(src, "fs:app.py", design, "n", "explains")
    design.run(set_note_text_command("n", "Better plan"))
    design.scene.unlocked.add("fs:plan.md")
    assert design.run(rename_file_command("fs:plan.md", "idea.md")).ok, design.message
    design.flush()
    look(src)
    assert {relation_text(tag) for tag in tags(src)} == {"→ implements · design/idea.md", "→ explains · design/Better plan"}
    assert len(tags(design)) == 2
    design.undo()
    design.flush()
    assert len(tags(design)) == 2 and Library(project).find(label="implements")[0].ends[1][1] == "fs:plan.md"
    # The same when another program renames it.
    (project / "design" / "plan.md").rename(project / "design" / "new.md")
    look(design)
    look(design)
    assert Library(project).find(label="implements")[0].ends[1][1] == "fs:new.md" and len(tags(design)) == 2


# The nearest shared folder keeps the relation; without a usable one it is the home folder, which both read.
def test_where_it_is_kept(tmp_path, monkeypatch):
    home = tmp_path / "home"
    places = [home / "a" / "x", home / "a" / "y", home / "b", tmp_path / "disk" / "z"]
    for place in places:
        place.mkdir(parents=True)
        (place / "f.txt").write_text("f")
    monkeypatch.setenv("HOME", str(home))
    x, y, b, z = places
    assert [home_for([x, y]), home_for([x, b]), home_for([home / "a", x]), home_for([x, x]), home_for([x, z]), home_for([z, x])] == [home / "a", home, home / "a", x, home, home]
    (home / "a").chmod(0o500)
    try:
        assert home_for([x, y]) == home
    finally:
        (home / "a").chmod(0o700)
    one, other = CanvasSession(x), CanvasSession(z)
    assert join(one, "fs:f.txt", other, "fs:f.txt").ok and len(tags(one)) == len(tags(other)) == 1
    assert Library(home).edges()


# Three things on three canvases are one relation.
def test_three_canvases(src, design, project):
    outer = CanvasSession(project)
    outer.run(add_note_command(900, 0, placement_id="n", note_text="Goal"))
    outer.flush()
    src.wait_for_other([*src.ends_of(["fs:app.py"]), *outer.ends_of(["n"])])
    look(design)
    assert design.relate_with_waiting(design.ends_of(["fs:plan.md"]), "together").ok
    look(src)
    look(outer)
    assert relation_text(tags(src)[0]) == "→ together · project/Goal +1"
    assert len(tags(outer)) == len(tags(design)) == 1


# The thing that is seen through a portal can be the other end.
def test_through_a_portal(src, design, project, add_portal):
    card = add_portal(src, "../design")
    seen = src.look_inside(card)
    src.wait_for_other(src.ends_of(["fs:app.py"]))
    ends = src.ends_of([], (seen.scene.card_by_id("fs:plan.md"), seen.folder))
    assert src.relate_with_waiting(ends, "implements").ok
    assert len(tags(src)) == 1 and len([one for one in src.look_inside(card).scene.inherited if one.away]) == 1


# A damaged library is named as the reason, and stays as it is.
def test_damaged_library(src, design, project):
    path = Library(project).path
    path.parent.mkdir()
    path.write_text("{ broken")
    assert not join(src, "fs:app.py", design, "fs:plan.md").ok and "hypergraph.json" in design.message
    assert path.read_text() == "{ broken" and design.waiting


# A deleted canvas is said, and the relation can still be removed.
def test_the_other_canvas_is_gone(src, design, project):
    join(src, "fs:app.py", design, "fs:plan.md")
    shutil.rmtree(project / "design")
    tag = tags(src)[0]
    assert not src.follow_tag(tag, 800, 600) and "not found" in src.message and src.folder == project / "src"
    assert src.run(remove_command([tag.placement_id])).ok and not Library(project).edges()


# The menus say what can be done.
def test_menus(src, design):
    join(src, "fs:app.py", design, "fs:plan.md")
    menu = build_relation_menu(tags(src)[0], [("fs:app.py", "app.py")])
    labels = [item.label for section in menu.sections for item in section.items]
    assert labels == ["Go to design/plan.md", "Change the words…", "Turn around", "Remove this relation", "Kind of arrow…"]
    card = src.scene.card_by_id("fs:app.py")
    select_only(src.scene, "fs:app.py")
    for waiting, words in ((None, "Relate with something on another canvas…"), ("plan.md", "Relate “plan.md” with this…")):
        menu = build_context_menu(card, src.registry, selected=["fs:app.py"], waiting=waiting)
        assert words in [item.label for section in menu.sections for item in section.items]


# Tags are never saved, and a program that knows nothing of them keeps what it reads.
def test_nothing_extra_is_saved(src, design, project):
    join(src, "fs:app.py", design, "fs:plan.md")
    src.run(move_command(["fs:app.py"], 5, 5))
    src.flush()
    assert not [card for card in load_shell_canvas(project / "src").scene.cards if card.ends]
    assert "far" not in json.loads((project / "src" / ".canvas" / "shell_canvas.json").read_text())


# A window hears of it too when its own folder keeps the relation and never had a canvas file.
def test_news_for_an_untouched_canvas(src, project):
    outer = CanvasSession(project)
    outer.wait_for_other(outer.ends_of(["fs:design"]))
    look(src)
    assert src.relate_with_waiting(src.ends_of(["fs:app.py"]), "explains").ok
    look(outer)
    assert [relation_text(tag) for tag in tags(outer)] == ["→ explains · src/app.py"]
    assert outer.waiting == [] and outer.message == ""


# In a dense grid a tag stays in sight when it can, and its line crosses no other card.
def test_tags_in_a_grid(tmp_path):
    for name in ("a", "b"):
        (tmp_path / name).mkdir()
        for number in range(6):
            (tmp_path / name / f"{number}.txt").write_text("x")
    one, other = CanvasSession(tmp_path / "a"), CanvasSession(tmp_path / "b")
    for word in ("implements", "describes"):
        assert join(one, "fs:0.txt", other, "fs:0.txt", word).ok
    boxes = {p.card.placement_id: (p.x, p.y, p.w, p.h) for p in one.scene.layout()}
    x, y, w, h = boxes["fs:0.txt"]
    for tag in tags(one):
        tx, ty, tw, th = boxes[tag.placement_id]
        assert tx >= 0 and ty >= 0
        line = (x + w / 2, y + h / 2, tx + tw / 2, ty + th / 2)
        for name, (bx, by, bw, bh) in boxes.items():
            assert name in ("fs:0.txt", tag.placement_id) or clip_line(line, (bx, by, bx + bw, by + bh)) is None


# A card with such a relation can move into a new folder with its group; the relation then leads to it there.
def test_a_group_becomes_a_folder(src, project):
    outer = CanvasSession(project)
    outer.run(add_note_command(900, 0, placement_id="idea", note_text="Idea"))
    outer.run(add_note_command(900, 300, placement_id="n", note_text="More"))
    assert join(outer, "idea", src, "fs:app.py", "explains").ok
    outer.run(group_command(["idea", "n"], "Ideas", "g"))
    assert outer.run(make_folder_command("g", "Ideas")).ok, outer.message
    outer.flush()
    look(src)
    assert Library(project).find()[0].ends == ((project / "Ideas", "fs:Idea.md"), (project / "src", "fs:app.py"))
    assert [relation_text(tag) for tag in tags(outer)] == ["→ explains · src/app.py"] and len(tags(src)) == 1


# Whatever is done in three windows, all of them agree in the end, and nothing had to be kept aside.
def test_three_windows_agree(src, design, project):
    lucky, outer = random.Random(7), CanvasSession(project)
    windows = [src, design, outer]
    for window in windows:
        for number in range(3):
            window.run(add_note_command(300 * number, 600, placement_id=f"n{number}", note_text=f"{window.folder.name} {number}"))
        window.flush()
    for step in range(120):
        one, other = lucky.sample(windows, 2)
        what, shown = lucky.randrange(7), tags(one)
        if what < 3:
            join(one, f"n{lucky.randrange(3)}", other, f"n{lucky.randrange(3)}", f"word {step}")
            one.stop_waiting()
        elif what == 3 and shown:
            one.run(lucky.choice([label_command(shown[0].placement_id, f"new {step}"), turn_relation_command(shown[0].placement_id), remove_command([shown[0].placement_id])]))
        elif what == 4:
            one.undo()
        elif what == 5:
            one.run(set_note_text_command(f"n{lucky.randrange(3)}", f"words {step}"))
        else:
            one.run(remove_command([f"n{lucky.randrange(3)}"]))
            one.undo()
        for window in windows:
            window._changed_at = 0.0
            window.flush()
        for _twice in range(2):
            for window in windows:
                look(window)
    assert Library(project).edges()
    for window in windows:
        fresh = CanvasSession(window.folder)
        assert sorted(relation_text(tag) for tag in tags(window)) == sorted(relation_text(tag) for tag in tags(fresh))
        assert len(tags(fresh)) == sum(any(end[0] == window.folder for end in entry.ends) for entry in Library(project).find())
    assert not list(project.rglob("*kept*"))
