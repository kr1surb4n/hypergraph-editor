"""Views: what a window shows, under a name, for any folder. The canvas itself never changes."""

import json

import pytest

from workspace_shell_dpg.drawing import BODY_SIZE, Box, Words, draw_canvas
from workspace_shell_dpg.menu import (
    add_command_command,
    add_note_command,
    build_canvas_menu,
    build_context_menu,
    collapse_command,
    group_command,
    relate_command,
    set_view_command,
)
from workspace_shell_dpg.persistence import document_of
from workspace_shell_dpg.representation_defaults import default_registry
from workspace_shell_dpg.saved_views import SavedView, views_around
from workspace_shell_dpg.session import CanvasSession
from workspace_shell_dpg.windows import command_for


# A folder with files, notes, a group and relations.
@pytest.fixture
def canvas(tmp_path):
    folder = (tmp_path / "project").resolve()
    (folder / "src").mkdir(parents=True)
    for name in ("app.py", "plan.md", "tool.py"):
        (folder / name).write_text(name * 10)
    (folder / "src" / "inner.py").write_text("x")
    (folder / "src" / "read.me").write_text("x")
    session = CanvasSession(folder)
    session.run(add_note_command(900, 0, placement_id="todo", note_text="Remember\nthe milk"))
    session.run(add_note_command(900, 200, placement_id="other", note_text="Other"))
    session.run(group_command(["todo", "other"], "Notes", "g"))
    session.run(relate_command(["fs:app.py", "fs:plan.md"], "implements"))
    session.run(relate_command(["fs:tool.py", "fs:app.py"], "calls"))
    session.flush()
    return session


# Name what a window shows, relations by their word.
def shown(session):
    return {placed.card.label or placed.card.placement_id for placed in session.scene.layout()}


# Let a window look at the disk now.
def look(session):
    session._next_look = session._next_canvas_look = 0
    session.watch()


# Kinds, names and words of relations decide what shows, in every form, and the canvas stays as it is.
@pytest.mark.parametrize("form", ["canvas", "list", "table"])
def test_what_shows(canvas, form):
    before, everything = document_of(canvas.folder, canvas._data), shown(canvas)
    canvas.use_view(SavedView("Python", form, names="*.PY"))
    assert shown(canvas) == {"app.py", "tool.py", "calls"}
    canvas.use_view(SavedView("Files", form, kinds=("file",)))
    assert shown(canvas) == {"app.py", "plan.md", "tool.py"}
    canvas.use_view(SavedView("Work", form, kinds=("file", "relation"), relations="impl"))
    assert shown(canvas) == {"app.py", "plan.md", "tool.py", "implements"}
    canvas.use_view(SavedView("Several", form, names="plan, src"))
    assert shown(canvas) == {"plan.md", "src"}
    assert document_of(canvas.folder, canvas._data) == before
    canvas.leave_view()
    canvas.set_perspective("canvas")
    assert shown(canvas) == everything


# In the graph only what has such a relation is left.
def test_the_graph_follows_relations(canvas):
    canvas.use_view(SavedView("Calls", "graph", relations="calls"))
    assert canvas.perspective == "graph" and shown(canvas) == {"app.py", "tool.py", "calls"}


# A group shows for what is in it, and a folded one gives its cards free when groups are not shown.
def test_groups(canvas):
    canvas.use_view(SavedView("Milk", names="milk"))
    assert {placed.card.placement_id for placed in canvas.scene.layout()} == {"g", "todo"}
    canvas.run(collapse_command("g", True))
    assert {placed.card.placement_id for placed in canvas.scene.layout()} == {"g"}
    canvas.use_view(SavedView("Notes", kinds=("note",)))
    assert {placed.card.placement_id for placed in canvas.scene.layout()} == {"todo", "other"}


# What is not shown cannot stay chosen, or Delete would take it unseen.
def test_nothing_unseen_is_chosen(canvas):
    from workspace_shell_dpg.hittest import select_many

    select_many(canvas.scene, ["fs:app.py", "todo"])
    canvas.use_view(SavedView("Files", kinds=("file",)))
    assert canvas.scene.selected_ids() == ["fs:app.py"]


# What does not fit is still there for commands: a new card keeps clear of it, and the window says when it cannot be seen.
def test_making_things_in_a_view(canvas):
    canvas.use_view(SavedView("Files", kinds=("file",)))
    x, y = canvas.scene.free_spot(900, 0, 160, 80)
    assert (x, y) != (900, 0)
    canvas.run(add_note_command(x, y, placement_id="new"))
    assert "not show" in canvas.message
    canvas.look_at_card("todo", 1000, 600)
    assert "view" in canvas.message
    canvas.run(add_command_command(0, 900, "true", placement_id="c"))
    canvas.leave_view()
    assert {"new", "c"} <= {placed.card.placement_id for placed in canvas.scene.layout()}


# The view goes along to other folders, and each view has a zoom of its own.
def test_on_other_folders(canvas):
    canvas.camera.zoom = 0.7
    canvas.use_view(SavedView("Python", names="*.py"))
    assert canvas.wants_fit
    canvas.camera.zoom = 0.3
    canvas.enter(canvas.folder / "src")
    assert shown(canvas) == {"inner.py"}
    canvas.go_to(0)
    assert shown(canvas) == {"app.py", "tool.py", "calls"} and canvas.camera.zoom == 0.3
    canvas.leave_view()
    assert canvas.camera.zoom == 0.7


# ---- rows ----


# A view chooses the columns and how big their letters are.
def test_columns_and_letters(canvas):
    canvas.use_view(SavedView("Sizes", "table", ("size", True), kinds=("file",), columns=("name", "size"), letters=1.5))
    words = [op for op in draw_canvas(canvas, 1000, 600) if isinstance(op, Words)]
    texts = [op.text for op in words]
    assert "Size" in texts and "Kind" not in texts and "Changed" not in texts
    assert {op.size for op in words if op.text == "app.py"} == {BODY_SIZE * 1.5}
    rows = canvas.scene.layout()
    assert [placed.card.label for placed in rows][:2] == ["plan.md", "tool.py"] and rows[1].y - rows[0].y == 39.0
    # The list can say the same.
    canvas.use_view(SavedView("Sizes", "list", kinds=("file",), columns=("size",)))
    texts = [op.text for op in draw_canvas(canvas, 1000, 600) if isinstance(op, Words)]
    assert "Name" in texts and "Size" in texts and any(text.startswith("70") for text in texts)


# A kind of thing can have a colour of its own, only in this window.
def test_colours(canvas):
    canvas.use_view(SavedView("Red", colors=(("file", "#ff0000"),)))
    borders = [op.border for op in draw_canvas(canvas, 2000, 1000) if isinstance(op, Box)]
    assert borders.count((255, 0, 0, 255)) == 3


# ---- saving ----


# A view saved everywhere is there for every folder below the home folder; one of a project only there, and it wins.
def test_where_views_are_kept(canvas, tmp_path):
    assert canvas.save_view(SavedView("Python", names="*.py"), everywhere=True), canvas.message
    assert canvas.save_view(SavedView("Notes", "list", kinds=("note",)))
    elsewhere = CanvasSession(tmp_path)
    assert [view.name for view in elsewhere.views.values()] == ["Python"]
    below = CanvasSession(canvas.folder / "src")
    assert [view.name for view in below.views.values()] == ["Notes", "Python"]
    canvas.save_view(SavedView("python", names="*.pyw"))
    assert views_around(canvas.folder / "src")["python"].names == "*.pyw"


# What the window shows now is what a new view begins with, and saving it uses it.
def test_a_view_of_what_is_shown(canvas):
    canvas.set_perspective("table")
    canvas.sort_by("size")
    now = canvas.view_now("Big ones")
    assert (now.form, now.sorting) == ("table", ("size", False))
    canvas.save_view(now)
    assert canvas.own_view == now and CanvasSession(canvas.folder).views["big ones"] == now


# Changing, renaming and removing can be taken back.
def test_undo(canvas):
    canvas.save_view(SavedView("One", names="a"))
    old = canvas.views["one"]
    assert canvas.save_view(SavedView("Two", names="b"), old)
    assert list(canvas.views) == ["two"]
    canvas.undo()
    assert canvas.views == {"one": old}
    # The view that was used has lost its name but still shows the same.
    assert (canvas.own_view.name, canvas.own_view.names) == ("", "b")
    canvas.use_view(old)
    assert canvas.remove_view(old) and canvas.views == {} and canvas.own_view is None
    canvas.undo()
    assert canvas.views == {"one": old}
    assert not canvas.save_view(SavedView("ONE")) and "already" in canvas.message


# Another window hears of a new view, and one that uses a view follows its change.
def test_two_windows(canvas):
    second = CanvasSession(canvas.folder)
    canvas.save_view(SavedView("Mine", names="*.py"))
    look(second)
    second.use_view(second.views["mine"])
    canvas.save_view(SavedView("Mine", names="*.md"), canvas.views["mine"])
    look(second)
    assert shown(second) == {"plan.md"}
    assert not second.remove_view(SavedView("Mine", names="old", folder=canvas.folder))


# A damaged file gives no views and is never written over; what a newer version added stays.
def test_the_file(canvas):
    path = canvas.folder / ".canvas" / "views.json"
    canvas.save_view(SavedView("One"))
    document = json.loads(path.read_text())
    document["views"][0]["future"], document["more"] = 1, 2
    document["views"] += [5, {"name": 7}, {"name": "Odd", "form": 3, "kinds": "x", "letters": "big", "sorting": [1]}]
    path.write_text(json.dumps(document))
    fresh = CanvasSession(canvas.folder)
    assert fresh.views["odd"] == SavedView("Odd")
    fresh.save_view(SavedView("One", "list"), fresh.views["one"])
    document = json.loads(path.read_text())
    assert document["more"] == 2 and document["views"][0]["future"] == 1 and 5 in document["views"]
    path.write_text("{")
    broken = CanvasSession(canvas.folder)
    assert broken.views == {} and not broken.save_view(SavedView("Two"))
    assert path.read_text() == "{" and broken.message


# What makes no sense is refused with a reason.
@pytest.mark.parametrize("view", [SavedView(" "), SavedView("x", kinds=("relation",)), SavedView("x", colors=(("file", "#1"),))])
def test_refused(canvas, view):
    assert not canvas.run(set_view_command(view, canvas.folder)).ok and canvas.message


# ---- finding them ----


# The menus and the command line lead to views.
def test_ways_to_a_view(canvas, tmp_path):
    entries = [item.label for section in build_canvas_menu(0, 0).sections for item in section.items]
    assert "Views…   V" in entries
    card = canvas.scene.card_by_id("fs:src")
    for there in (True, False):
        menu = build_context_menu(card, default_registry(), views=there)
        assert ("Open with a view…" in [item.label for section in menu.sections for item in section.items]) == there
    command = command_for(tmp_path, view="-My view")
    assert "--view=-My view" in command
