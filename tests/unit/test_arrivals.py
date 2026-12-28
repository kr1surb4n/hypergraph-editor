"""Lines of a program become cards and relations in a group, or on the canvas behind a portal."""

import json
import time

import pytest

from workspace_shell_dpg.arrivals import MOST_THINGS, gone_in, has_arrived
from workspace_shell_dpg.drawing import Words, draw_canvas
from workspace_shell_dpg.flow import is_pipe
from workspace_shell_dpg.menu import (
    add_command_command,
    add_note_command,
    build_canvas_menu,
    build_context_menu,
    build_relation_menu,
    catch_lines_command,
    group_command,
    label_command,
    make_own_command,
    move_command,
    relate_command,
    remove_command,
    set_note_text_command,
    turn_relation_command,
)
from workspace_shell_dpg.session import CanvasSession


# End every program when a test is over.
@pytest.fixture
def session(session):
    yield session
    session.close()


# Give a program real time until something holds.
def until(session, check):
    deadline = time.time() + 15
    while not check():
        assert time.time() < deadline, "it took too long"
        session.tick()
        time.sleep(0.003)


# Put a command that prints a file on the canvas, with a group that catches its lines.
@pytest.fixture
def plug(session, world):
    session.run(add_command_command(900, 0, "cat lines", placement_id="c"))
    assert session.run(catch_lines_command("c", group_id="g", relation_id="p")).ok, session.message
    return session


# Run the command with some lines and wait until all of them have arrived.
def send(session, *lines, run="c", then=""):
    said = "".join((line if isinstance(line, str) else json.dumps(line)) + "\n" for line in lines) + then
    (session.folder / "lines").write_text(said)
    assert session.run_script(session.scene.card_by_id(run)), session.message
    until(session, lambda: session.script_state(session.scene.card_by_id(run)) != "running")


# Give the arrived cards by their names.
def cards(session, gone=False):
    return {one.label: one for one in session.scene.cards if has_arrived(one) and one.ends is None and gone_in(one) == gone}


# Give the arrived relations as sentences.
def said(session, gone=False):
    names = {one.placement_id: one.label for one in session.scene.cards}
    found = [one for one in session.scene.cards if has_arrived(one) and one.ends is not None and gone_in(one) == gone]
    return sorted(" ".join([names[one.ends[0]], one.label, *(names[end] for end in one.ends[1:])]) for one in found)


# Give the labels of a menu.
def labels(menu):
    return [item.label for section in menu.sections for item in section.items]


# ---- what lines say ----


# One entry of a menu makes a group that waits for lines, in one step.
def test_a_group_that_catches(plug):
    group = plug.scene.card_by_id("g")
    assert group.members == () and is_pipe(plug.scene.card_by_id("p"))
    plug.flush()
    assert CanvasSession(plug.folder).scene.find_card("g") is not None
    assert any("Nothing has arrived yet" in op.text for op in draw_canvas(plug, 3000, 900) if isinstance(op, Words))
    plug.undo()
    assert plug.scene.find_card("g") is None and plug.scene.find_card("p") is None


# A plain line is a card, and three words between tabs are a relation.
def test_plain_lines(plug):
    send(plug, "Ann", "", "Ann\tknows\tBob\tCid", "  two words  ")
    assert set(cards(plug)) == {"Ann", "Bob", "Cid", "two words"}
    assert said(plug) == ["Ann knows Bob Cid"]
    assert set(plug.scene.card_by_id("g").members) == {one.placement_id for one in cards(plug).values()}


# The words of HIF, in any order, also a whole document in one line.
@pytest.mark.parametrize("whole", [False, True])
def test_hif_lines(plug, whole):
    joins = [{"edge": 1, "node": "b", "direction": "head"}, {"edge": 1, "node": 1, "direction": "tail"}]
    nodes = [{"node": 1, "attrs": {"name": "One", "text": "first"}, "weight": 2}, {"node": "b"}, {"node": "alone"}]
    edges = [{"edge": 1, "attrs": {"name": "before"}}]
    send(plug, *([{"incidences": joins, "nodes": nodes, "edges": edges}] if whole else [*joins, *nodes, *edges]))
    assert set(cards(plug)) == {"One", "b", "alone"} and said(plug) == ["One before b"]
    assert cards(plug)["One"].note_text == "One\nfirst"


# What cannot be understood is counted and does no harm.
def test_damaged_lines(plug):
    send(plug, "{", '{"node": true}', '{"node": 1.5}', '{"x": 1}', '{"node": "a", "weight": NaN}', '{"node": "b", "attrs": 3}', "[1", "good")
    assert set(cards(plug)) == {"[1", "good"}
    assert "6 lines not understood" in plug.message
    # Signs that belong to a terminal, half letters and lines without an end.
    (plug.folder / "lines").write_bytes(b"\x1b[31mred\x1b[0m\n\xff\xfe\n{\"node\": \"\\ud800\"}\nlast")
    assert plug.run_script(plug.scene.card_by_id("c"))
    until(plug, lambda: plug.script_state(plug.scene.card_by_id("c")) != "running")
    assert {"red", "last"} <= set(cards(plug))
    plug.flush()
    assert "Not saved" not in plug.message
    assert set(cards(CanvasSession(plug.folder))) == set(cards(plug))


# A relation needs two things. One about another relation works, a circle does not.
def test_odd_relations(plug):
    send(
        plug,
        {"edge": "lonely", "node": "a"},
        "a\tlikes\tb",
        {"node": "e", "attrs": {"kind": "relation"}},
        {"edge": "e", "node": "a"}, {"edge": "e", "node": "b"},
        {"edge": "about", "node": "e"}, {"edge": "about", "node": "c"},
        {"node": "x", "attrs": {"kind": "relation"}}, {"node": "y", "attrs": {"kind": "relation"}},
        {"edge": "x", "node": "y"}, {"edge": "x", "node": "a"}, {"edge": "y", "node": "x"}, {"edge": "y", "node": "a"},
    )
    assert said(plug) == ["a e b", "a likes b", "e about c"]
    assert "3 relations left out" in plug.message
    plug.scene.layout()


# A long chain of relations about relations must not break the drawing.
def test_a_long_chain(plug):
    lines = []
    for one in range(1500):
        lines += [{"node": f"e{one}", "attrs": {"kind": "relation"}}, {"edge": f"e{one}", "node": "a"}]
        lines.append({"edge": f"e{one}", "node": f"e{one - 1}" if one else "b"})
    send(plug, *lines)
    assert plug.scene.layout() and "left out" in plug.message


# Too many things are cut off and said.
def test_too_many(plug):
    send(plug, *(f"n{one}" for one in range(MOST_THINGS + 10)))
    assert len(cards(plug)) == MOST_THINGS and "10 more" in plug.message


# ---- keeping up to date ----


# The same thing keeps its card with everything the user did to it.
def test_a_second_run(plug):
    send(plug, {"node": "a", "attrs": {"name": "Ann", "text": "old"}}, {"node": "b"}, "a\tx\tb")
    ann = cards(plug)["Ann"]
    plug.run(move_command([ann.placement_id], 500, 60))
    place = (ann.x, ann.y)
    send(plug, {"node": "a", "attrs": {"name": "Anna", "text": "new"}}, {"node": "b"}, "a\tx\tb", "c")
    now = cards(plug)["Anna"]
    assert now.placement_id == ann.placement_id and (now.x, now.y) == place and now.note_text == "Anna\nnew"
    assert len(cards(plug)) == 3 and said(plug) == ["Anna x b"]


# What a good run does not speak of is marked, and comes back when it is spoken of again.
def test_gone(plug):
    send(plug, "a\tx\tb", "c")
    send(plug, "a", "c")
    assert set(cards(plug, gone=True)) == {"b"} and said(plug, gone=True) == ["a x b"]
    assert "2 are gone" in plug.message
    send(plug, "a\tx\tb", "c")
    assert not cards(plug, gone=True) and said(plug) == ["a x b"]
    # An explicit word works too, also for one end of a relation.
    send(plug, "a\tx\tb", "c", {"node": "c", "gone": True}, {"edge": "a\tx\tb", "node": "d"}, {"edge": "a\tx\tb", "node": "b", "gone": True})
    assert "c" in cards(plug, gone=True) and said(plug) == ["a x d"]


# After an error or a stop nothing is marked, because the program did not say everything.
def test_a_failure_marks_nothing(plug):
    send(plug, "a", "b")
    plug.run(set_note_text_command("c", "echo a; exit 3"))
    send(plug)
    assert set(cards(plug)) == {"a", "b"}
    plug.run(set_note_text_command("c", "echo a; sleep 60"))
    assert plug.run_script(plug.scene.card_by_id("c"))
    plug.stop_everything()
    until(plug, lambda: plug.running_count() == 0)
    assert set(cards(plug)) == {"a", "b"}


# The menus take away what is gone, in one step that can be undone.
def test_taking_away_what_is_gone(plug):
    send(plug, "a\tx\tb", "c")
    send(plug, "c")
    group = plug.scene.card_by_id("g")
    menu = build_context_menu(group, plug.registry, gone=plug.gone_things(group))
    entry = next(item for section in menu.sections for item in section.items if item.label == "Remove what is gone (3)")
    assert "Remove what is gone (3)" in labels(build_canvas_menu(0, 0, gone=plug.gone_things()))
    assert plug.run(entry.action.build_command()).ok
    assert set(cards(plug)) == {"c"} and not cards(plug, gone=True)
    plug.undo()
    assert set(cards(plug, gone=True)) == {"a", "b"}
    # Without its last card the group still waits for lines.
    plug.run(remove_command([one.placement_id for one in plug.scene.cards if has_arrived(one)]))
    assert plug.scene.card_by_id("g").members == ()
    send(plug, "again")
    assert set(cards(plug)) == {"again"}


# Arrivals are no steps: Ctrl+Z takes back what the user did before.
def test_undo_skips_arrivals(plug):
    plug.run(add_note_command(900, 500, placement_id="mine", note_text="mine"))
    send(plug, "a", "b")
    plug.undo()
    assert plug.scene.find_card("mine") is None and set(cards(plug)) == {"a", "b"}
    plug.redo()
    assert plug.scene.find_card("mine") is not None and len(cards(plug)) == 2


# Redo of a removal also holds for relations and groups that got to know the card since.
def test_redo_after_new_arrivals(plug):
    send(plug, "a\tx\tb", "c")
    a = cards(plug)["a"].placement_id
    plug.run(remove_command([a]))
    plug.undo()
    send(plug, "a\tx\tb", "c", "a\ty\tc", "a\tz\tb\tc")
    plug.redo()
    ids = {one.placement_id for one in plug.scene.cards}
    assert a not in ids and all(ids.issuperset(one.ends or ()) and ids.issuperset(one.members or ()) for one in plug.scene.cards)
    assert said(plug) == ["b z c"]


# A flow without end changes the canvas while it runs, but not for every line.
def test_an_endless_flow(plug):
    plug.run(set_note_text_command("c", "i=0; while [ $i -lt 60000 ]; do i=$((i+1)); echo n$((i%7)); done; sleep 60"))
    assert plug.run_script(plug.scene.card_by_id("c"))
    # The clock of the test stands still, so this shows that only the first look is taken at once.
    until(plug, lambda: plug.passing(plug.scene.card_by_id("p"), plug.folder).passed_count == 60000)
    plug.clock.now += 1
    until(plug, lambda: len(cards(plug)) == 7)
    # What goes on without end is saved too.
    plug.clock.now += 1
    assert plug.save_if_due()
    assert len(CanvasSession(plug.folder).scene.card_by_id("g").members) == 7


# ---- whose cards they are ----


# Words that come from a program are read-only until the user takes the card over. Then the program leaves it alone.
def test_making_a_card_my_own(plug):
    send(plug, "a\tx\tb")
    card, relation = cards(plug)["a"], next(one for one in plug.scene.cards if has_arrived(one) and one.ends)
    for command in (set_note_text_command(card.placement_id, "z"), label_command(relation.placement_id, "z"), turn_relation_command(relation.placement_id)):
        assert not plug.run(command).ok and "program" in plug.message
    assert "Make it my own" in labels(build_context_menu(card, plug.registry))
    assert "Make it my own" in labels(build_relation_menu(relation, []))
    assert plug.run(make_own_command([card.placement_id])).ok
    assert plug.run(set_note_text_command(card.placement_id, "mine")).ok
    send(plug, "b\ty\ta")
    assert plug.scene.card_by_id(card.placement_id).note_text == "mine"
    assert not gone_in(plug.scene.card_by_id(card.placement_id))
    # A relation can still join it.
    assert any(one.label == "y" and card.placement_id in one.ends for one in plug.scene.cards if one.ends)
    # For a group this means everything in it.
    assert plug.run(make_own_command(["g"])).ok and not cards(plug)


# A program must not be able to put commands on arrows.
def test_an_arrived_relation_is_no_pipe(plug, world):
    send(plug, "a\t| touch bad\tb")
    relation = next(one for one in plug.scene.cards if one.label == "| touch bad")
    assert not is_pipe(relation) and plug.script_state(cards(plug)["a"]) is None
    assert not plug.run_script(cards(plug)["a"])
    assert not (world / "bad").exists()


# ---- places ----


# Cards do not cover each other, whether they come together or one by one.
def test_places(plug):
    send(plug, "a\tx\tb", "b\ty\tc", *(f"n{one}" for one in range(9)))
    for more in range(4):
        send(plug, "a\tx\tb", "b\ty\tc", *(f"n{one}" for one in range(10 + more)))
    boxes = [plug.scene.bounds(one.placement_id) for one in cards(plug).values()]
    assert len(boxes) == 16
    for place, (x, y, w, h) in enumerate(boxes):
        assert not any(x < a + c and a < x + w and y < b + d and b < y + h for a, b, c, d in boxes[place + 1 :])


# ---- other ways in and out ----


# An ordinary group can catch lines too. Its own cards stay as they are, and two programs can feed it.
def test_an_ordinary_group(session):
    for name in "mn":
        session.run(add_note_command(900, 0 if name == "m" else 300, placement_id=name, note_text=name))
        session.run(add_command_command(1400, 0 if name == "m" else 300, f"echo from-{name}", placement_id=f"c{name}"))
    session.run(group_command(["m", "n"], group_id="g"))
    for name in "mn":
        assert session.run(relate_command([f"c{name}", "g"], "|")).ok
    session.run_script(session.scene.card_by_id("cm"))
    until(session, lambda: session.script_state(session.scene.card_by_id("cm")) != "running")
    assert set(cards(session)) == {"from-m", "from-n"} and len(session.scene.card_by_id("g").members) == 4
    assert not gone_in(session.scene.card_by_id("m"))


# Behind a portal the cards land on the other canvas. Files there, and this canvas, stay as they are.
def test_a_portal(session, world, add_portal):
    add_portal(session, "sub")
    session.run(add_command_command(900, 500, "printf 'a\\tx\\tb\\n'", placement_id="c"))
    session.run(relate_command(["c", "p1"], "|"))
    before = len(session.scene.cards)
    for _run in range(2):
        assert session.run_script(session.scene.card_by_id("c")), session.message
        until(session, lambda: session.script_state(session.scene.card_by_id("c")) != "running")
    assert len(session.scene.cards) == before
    other = CanvasSession(world / "sub")
    assert set(cards(other)) == {"a", "b"} and said(other) == ["a x b"]
    assert sorted(one.name for one in (world / "sub").iterdir()) == [".canvas", "inner.txt"]
    # The portal shows it at once.
    assert {"a", "b"} <= {one.label for one in session.look_inside(session.scene.card_by_id("p1")).scene.cards}


# A portal that leads nowhere, or back to this canvas, says so before anything runs.
@pytest.mark.parametrize("path, words", [("nowhere", "not found"), (".", "this canvas"), ("", "leads nowhere")])
def test_a_portal_that_does_not_work(session, add_portal, path, words):
    add_portal(session, path)
    session.run(add_command_command(900, 500, "echo a", placement_id="c"))
    session.run(relate_command(["c", "p1"], "|"))
    assert not session.run_script(session.scene.card_by_id("c")) and words in session.message


# A group sends what it holds, and another group understands it. In the middle of a flow it keeps what arrives and sends only what the user changes.
def test_a_group_as_a_sender(plug):
    send(plug, {"node": 7, "attrs": {"name": "Seven", "text": "words", "color": "red"}}, {"edge": 7, "attrs": {"name": "x"}},
         {"edge": 7, "node": 7, "direction": "tail"}, {"edge": 7, "node": "b", "direction": "head"})
    plug.run(remove_command(["p"]))
    plug.run(add_command_command(2500, 0, "cat > got", placement_id="d"))
    plug.run(relate_command(["g", "d"], "|"))
    send(plug, run="g")
    lines = [json.loads(line) for line in (plug.folder / "got").read_text().splitlines()]
    # Things come out under the names their program gave them.
    assert {"node": 7, "attrs": {"kind": "note", "color": "red", "name": "Seven", "text": "Seven\nwords"}} in lines
    assert {"edge": 7, "node": 7, "direction": "tail"} in lines
    plug.run(relate_command(["c", "g"], "|"))
    send(plug, "through")
    assert (plug.folder / "got").read_text() == "" and "through" in cards(plug)


# Leaving the canvas or removing the group ends the flow without trouble.
def test_the_group_goes_away(plug):
    plug.run(set_note_text_command("c", "while echo a; do sleep 0.01; done"))
    assert plug.run_script(plug.scene.card_by_id("c"))
    until(plug, lambda: cards(plug))
    plug.run(remove_command(["g"]))
    until(plug, lambda: plug.running_count() == 0)
    assert "a" in cards(plug)
    assert plug.enter(plug.folder / "sub")
    plug.tick()
