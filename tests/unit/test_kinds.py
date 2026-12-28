"""Kinds of arrows: how a word looks and what it does, kept once and followed by every arrow with that word."""

import json
import random
import time

import pytest

from hypergraph_library import Edge, Kind, Library, NotPossible
from workspace_shell_dpg.drawing import ARROW, HEAD_LENGTH, PIPE_COLOR, Head, Line, Words, draw_canvas, sample_of
from workspace_shell_dpg.flow import filter_of, is_pipe
from workspace_shell_dpg.kinds import LINES
from workspace_shell_dpg.menu import (
    add_command_command,
    add_note_command,
    build_canvas_menu,
    build_relation_menu,
    label_command,
    relate_command,
    repeat_command,
    set_kind_command,
)
from workspace_shell_dpg.persistence import document_of
from workspace_shell_dpg.relations import relation_text
from workspace_shell_dpg.session import CanvasSession

RED = (255, 0, 0, 255)


# A project with a folder in it.
@pytest.fixture
def project(tmp_path):
    folder = (tmp_path / "project").resolve()
    (folder / "src").mkdir(parents=True)
    return folder


# A canvas with two notes far apart, and an arrow between them.
@pytest.fixture
def canvas(project):
    session = CanvasSession(project)
    for number, name in enumerate(("a", "b")):
        session.run(add_note_command(600 * number, 0, placement_id=name, note_text=name))
    session.run(relate_command(["a", "b"], "part of"))
    session.flush()
    return session


# Let a window look at the disk now.
def look(session):
    session._next_look = session._next_canvas_look = 0
    session.watch()


# Give the first arrow of a canvas.
def arrow(session):
    return next(card for card in session.scene.everything() if card.ends)


# Draw a canvas and keep the shapes of one sort.
def drawn(session, sort):
    return [op for op in draw_canvas(session, 1200, 700) if isinstance(op, sort)]


# ---- the library ----


# A kind is kept with everything that is said about it, and what a newer program added stays.
def test_the_library_keeps_kinds(project):
    library = Library(project)
    kind = Kind("part of", "dashed", "diamond", "#ff0000", ("part", "whole"), "| sort")
    library.change(put=[Edge("r", "relation", "part of", ("a", "b"))], kinds=[kind])
    document = json.loads(library.path.read_text())
    document["kinds"][0]["future"] = 1
    library.path.write_text(json.dumps(document))
    assert library.kinds() == [kind] and library.kinds()[0].folder == project
    library.change(kinds=[Kind("Part  Of", "dotted")])
    (saved,) = json.loads(library.path.read_text())["kinds"]
    assert saved["future"] == 1 and saved["line"] == "dotted"
    library.change(drop_kinds=["PART OF"])
    assert library.kinds() == [] and len(library.edges()) == 1


# The nearest folder decides, and the home folder holds for all.
def test_the_nearest_kind_wins(project, tmp_path):
    Library(project).change(kinds=[Kind("x", "dashed"), Kind("y", "dotted")])
    Library(project / "src").change(kinds=[Kind("X", "thick")])
    assert [(one.word, one.line) for one in Library(project / "src").kinds(above=True)] == [("X", "thick"), ("y", "dotted")]
    assert [one.line for one in Library(project).kinds()] == ["dashed", "dotted"]


# A kind without a word is refused, and records that make no sense are left alone.
def test_kinds_that_make_no_sense(project):
    library = Library(project)
    with pytest.raises(NotPossible):
        library.change(kinds=[Kind("  ")])
    assert not library.path.exists()
    library.change(kinds=[Kind("x")])
    document = json.loads(library.path.read_text())
    document["kinds"] += [7, {"word": ""}, {"word": "z", "line": 5, "roles": "no"}]
    library.path.write_text(json.dumps(document))
    assert [(one.word, one.line, one.roles) for one in library.kinds()] == [("x", "solid", ()), ("z", "solid", ())]
    library.change(kinds=[Kind("y")])
    assert 7 in json.loads(library.path.read_text())["kinds"]


# ---- on the canvas ----


# Arrows that are there already change at once, undo takes the look back, and the relation itself never changes.
def test_an_arrow_follows_its_kind(canvas):
    before = document_of(canvas.folder, canvas._data)
    solid = len(drawn(canvas, Line))
    assert canvas.run(set_kind_command(Kind("Part Of", "dashed", "none", "#ff0000"), canvas.folder, new=True)).ok, canvas.message
    lines = drawn(canvas, Line)
    assert len(lines) > solid + 10 and {line.color for line in lines} == {RED} and not drawn(canvas, Head)
    assert document_of(canvas.folder, canvas._data) == before
    canvas.undo()
    assert {line.color for line in drawn(canvas, Line)} == {ARROW} and len(drawn(canvas, Head)) == 1
    canvas.redo()
    assert not drawn(canvas, Head)
    # Other words are another kind.
    canvas.run(label_command(arrow(canvas).placement_id, "explains"))
    assert len(drawn(canvas, Head)) == 1
    canvas.undo()
    assert not drawn(canvas, Head)


# Folders below and other windows follow, also when a kind is taken away.
def test_other_windows_follow(canvas, project):
    below = CanvasSession(project / "src")
    for name in ("a", "b"):
        below.run(add_note_command(0 if name == "a" else 600, 0, placement_id=name))
    below.run(relate_command(["a", "b"], "part of"))
    second = CanvasSession(project)
    canvas.run(set_kind_command(Kind("part of", head="diamond"), project, new=True))
    for window in (below, second):
        look(window)
        assert len(drawn(window, Head)) == 2
    canvas.run(set_kind_command(None, project, word="part of"))
    for window in (canvas, below, second):
        look(window)
        assert len(drawn(window, Head)) == 1
    assert arrow(second).label == "part of"


# A kind from above is changed where it is kept, and one that another window changed is not taken back blindly.
def test_changes_at_home(canvas, project):
    below = CanvasSession(project / "src")
    below.run(set_kind_command(Kind("x", "dashed"), project, new=True))
    assert not (project / "src" / ".canvas" / "hypergraph.json").exists()
    assert not below.run(set_kind_command(Kind("X", "dotted"), project, new=True)).ok
    assert "already" in below.message
    Library(project).change(kinds=[Kind("x", "thick")])
    assert not below.undo().ok
    assert Library(project).kinds()[0].line == "thick"


# What the user can type wrong is said.
@pytest.mark.parametrize(
    "kind",
    [Kind(""), Kind("x", filter="|| sort"), Kind("| sort", filter="| uniq"), Kind("x", color="#12")],
)
def test_refused_kinds(canvas, kind):
    assert not canvas.run(set_kind_command(kind, canvas.folder, new=True)).ok
    assert canvas.message and Library(canvas.folder).kinds() == []


# A damaged library gives no kinds and no crash.
def test_damaged_library(canvas, project):
    (project / ".canvas" / "hypergraph.json").write_text("{")
    assert CanvasSession(project / "src").kinds == {}


# ---- roles ----


# Every end has its role beside it, and the last role holds for all ends that follow.
def test_roles(canvas):
    canvas.run(add_note_command(600, 500, placement_id="c"))
    canvas.run(relate_command(["a", "b", "c"], "has"))
    canvas.run(set_kind_command(Kind("has", roles=("whole", "part")), canvas.folder, new=True))
    shown = [op.text for op in drawn(canvas, Words)]
    assert shown.count("whole") == 1 and shown.count("part") == 2
    # Without room they are left out, and the menu still says them.
    canvas.camera.zoom = 0.2
    assert "whole" not in [op.text for op in drawn(canvas, Words)]
    card = next(card for card in canvas.scene.cards if card.label == "has")
    menu = build_relation_menu(card, [("a", "a"), ("b", "b"), ("c", "c")])
    labels = [item.label for item in menu.sections[-1].items]
    assert labels[:3] == ["Go to a (whole)", "Go to b (part)", "Go to c (part)"]
    assert "Kind of arrow…" in labels


# On a tag the end that is here keeps its own role, though it is not the first one shown.
def test_role_on_a_tag(canvas, project):
    (project / "src" / "f.txt").write_text("f")
    below = CanvasSession(project / "src")
    canvas.wait_for_other(canvas.ends_of(["a"]))
    look(below)
    assert below.relate_with_waiting(below.ends_of(["fs:f.txt"]), "owns").ok
    below.run(set_kind_command(Kind("owns", roles=("owner", "thing")), project, new=True))
    menu = build_relation_menu(arrow(below), [])
    assert menu.sections[-1].items[0].label == "Go to project/a (owner)"
    assert arrow(below).places == (1,)


# ---- filters ----


# A filter that comes with a kind makes the arrow a pipe, says so on the arrow, and runs only on Run.
def test_a_kind_with_a_filter(canvas):
    canvas.run(add_command_command(0, 300, "printf 'b\\na\\n'", placement_id="say"))
    canvas.run(add_note_command(600, 300, placement_id="screen"))
    canvas.run(relate_command(["say", "screen"], "sorted"))
    canvas.run(set_kind_command(Kind("sorted", filter="| sort"), canvas.folder, new=True))
    card = next(card for card in canvas.scene.cards if card.label == "sorted")
    assert is_pipe(card) and filter_of(card) == "sort" and relation_text(card) == "sorted | sort"
    assert not canvas.runner.runs
    assert PIPE_COLOR in {line.color for line in drawn(canvas, Line)}
    say, screen = canvas.scene.card_by_id("say"), canvas.scene.card_by_id("screen")
    assert canvas.run_script(say)
    for _ in range(300):
        canvas.tick()
        if canvas.script_state(say) != "running":
            break
        time.sleep(0.01)
    assert canvas.output_of(screen).lines == ["a", "b"]


# Somebody pressed Run for one filter, so another one does not go on by itself.
def test_a_new_filter_ends_repeating(canvas):
    canvas.run(add_command_command(0, 300, "true", placement_id="say"))
    canvas.run(relate_command(["say", "b"], "sorted"))
    canvas.run(set_kind_command(Kind("sorted", filter="| sort"), canvas.folder, new=True))
    canvas.run(repeat_command("say", 1.0))
    canvas._repeat_later(canvas.scene.card_by_id("say"))
    canvas.run(set_kind_command(Kind("sorted", filter="| uniq"), canvas.folder))
    canvas.tick()
    assert not canvas._repeating
    canvas.close()


# What a program said gets the look and never the filter. The same holds for a tag.
def test_words_of_programs_never_run(canvas):
    canvas.run(set_kind_command(Kind("part of", color="#ff0000", filter="| sort"), canvas.folder, new=True))
    card = arrow(canvas)
    assert is_pipe(card)
    card.extra["arrived"] = {}
    assert not is_pipe(card) and relation_text(card) == "part of"
    del card.extra["arrived"]
    card.away = (("/x", "y", "x/y"),)
    assert not is_pipe(card)


# ---- finding them ----


# Kinds are offered as words; those with a filter only where something can run.
def test_words_to_offer(canvas):
    canvas.run(set_kind_command(Kind("owns"), canvas.folder, new=True))
    canvas.run(set_kind_command(Kind("sorted", filter="| sort"), canvas.folder, new=True))
    canvas.run(add_command_command(0, 300, "true", placement_id="say"))
    assert "owns" in canvas.words_to_offer(["a", "b"]) and "sorted" not in canvas.words_to_offer(["a", "b"])
    assert "sorted" in canvas.words_to_offer(["say", "b"])
    assert "Kinds of arrows…" in [item.label for item in build_canvas_menu(0, 0).sections[0].items]


# The sample in the dialog shows the line, the head and the roles.
def test_sample():
    ops = sample_of(Kind("x", "dotted", "open", "#ff0000", ("from", "to")), 420, 90)
    assert {"x", "from", "to"} <= {op.text for op in ops if isinstance(op, Words)}
    assert not any(isinstance(op, Head) for op in ops) and HEAD_LENGTH > 0
    # Dots and strokes stay inside their picture.
    assert all(0 <= x <= 420 for op in ops if isinstance(op, Line) for x in (op.x1, op.x2))


# Whatever two windows do with kinds and relations, both end with what is on the disk, and nothing is kept aside.
def test_two_windows_agree(project):
    lucky = random.Random(5)
    windows = [CanvasSession(project), CanvasSession(project)]
    for name in ("a", "b", "c"):
        windows[0].run(add_note_command(300 * ord(name), 0, placement_id=name))
    windows[0].flush()
    look(windows[1])
    words = ("one", "two", "three")
    for _step in range(150):
        window, word = lucky.choice(windows), lucky.choice(words)
        what = lucky.randrange(5)
        if what == 0:
            window.run(relate_command(lucky.sample(["a", "b", "c"], 2), word))
        elif what < 3:
            window.run(set_kind_command(Kind(word, lucky.choice(LINES), filter=lucky.choice(("", "| sort"))), project))
        elif what == 3:
            window.run(set_kind_command(None, project, word=word))
        else:
            window.undo()
        for one in windows:
            one._changed_at = 0.0
            one.flush()
        for one in windows * 2:
            look(one)
    fresh = CanvasSession(project)
    for one in windows:
        assert one.kinds == fresh.kinds
        assert {(c.placement_id, c.label, c.arrow, c.w) for c in one.scene.cards if c.ends} == {(c.placement_id, c.label, c.arrow, c.w) for c in fresh.scene.cards if c.ends}
    assert not list(project.rglob("*kept*"))


# Through a portal the arrows look the same.
def test_through_a_portal(canvas, tmp_path):
    canvas.run(set_kind_command(Kind("part of", color="#ff0000"), canvas.folder, new=True))
    outside = CanvasSession(tmp_path)
    seen = outside.canvas_of(canvas.folder)
    assert [card.arrow.color for card in seen.cards if card.ends] == ["#ff0000"]
