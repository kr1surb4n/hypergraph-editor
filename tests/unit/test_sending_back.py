"""What is changed in a group that catches lines comes out at its other side, and waits until the program says the same."""

import json
import time

import pytest

from hypergraph_library import Edge, Library, Thing
from workspace_shell_dpg.menu import (
    add_command_command,
    build_context_menu,
    catch_lines_command,
    forget_changes_command,
    label_command,
    make_own_command,
    relate_command,
    remove_command,
    set_note_text_command,
    turn_relation_command,
)
from workspace_shell_dpg.scene import has_arrived
from workspace_shell_dpg.sending import waiting_changes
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
        assert time.time() < deadline, f"it took too long: {session.message}"
        # What waits between two looks needs a clock that goes on.
        session.clock.now = time.time()
        session.tick()
        session.watch()
        time.sleep(0.005)


# A command that says lines, a group, and a command that keeps what comes out of the group.
@pytest.fixture
def plug(session):
    say({"node": "a", "attrs": {"name": "Ann"}}, {"node": "b", "attrs": {"name": "Bob"}}, {"node": "c", "attrs": {"name": "Cem"}}, *knows(), folder=session.folder)
    session.run(add_command_command(900, 0, "cat lines", placement_id="in"))
    session.run(add_command_command(900, 400, "cat > sent", placement_id="out"))
    session.run(catch_lines_command("in", group_id="g", relation_id="p"))
    session.run(relate_command(["g", "out"], "|"))
    go(session)
    return session


# Write what the program will say.
def say(*lines, folder):
    (folder / "lines").write_text("".join(json.dumps(one) + "\n" for one in lines))


# The records of a relation between Ann and Bob.
def knows(word="knows", ends=("a", "b")):
    return [{"edge": 1, "attrs": {"name": word}}, *({"edge": 1, "node": one, "direction": "head" if place else "tail"} for place, one in enumerate(ends))]


# Run everything and wait for the end. Give what came out of the group.
def go(session):
    assert session.run_script(session.scene.card_by_id("in")), session.message
    until(session, lambda: session.running_count() == 0 and not session._plugs)
    return sent(session)


# Read what came out of the group.
def sent(session):
    return [json.loads(line) for line in (session.folder / "sent").read_text().splitlines()]


# Find an arrived card by its word.
def card(session, word):
    return next(one for one in session.scene.cards if has_arrived(one) and (one.label if one.ends else one.note_text) == word)


# Count what waits.
def waits(session):
    return len(waiting_changes(session.scene.card_by_id("g")))


# Only changes come out, not what arrived.
def test_nothing_changed_nothing_sent(plug):
    assert sent(plug) == [] and waits(plug) == 0


# New words wait, survive an old answer and the closing of the window, and are done when the program says the same.
def test_new_words(plug):
    relation = card(plug, "knows")
    assert plug.run(label_command(relation.placement_id, "likes")).ok, plug.message
    assert waits(plug) == 1
    plug.flush()
    again = CanvasSession(plug.folder)
    assert waits(again) == 1 and card(again, "likes")
    assert go(plug) == [{"edge": 1, "attrs": {"name": "likes"}}]
    # The program still said the old word.
    assert card(plug, "likes") and waits(plug) == 1
    say({"node": "a", "attrs": {"name": "Ann"}}, {"node": "b", "attrs": {"name": "Bob"}}, {"node": "c", "attrs": {"name": "Cem"}}, *knows("likes"), folder=plug.folder)
    go(plug)
    assert waits(plug) == 0 and card(plug, "likes")
    assert go(plug) == []


# The words of a thing go out too.
def test_words_of_a_thing(plug):
    assert plug.run(set_note_text_command(card(plug, "Ann").placement_id, "Anna\nmore")).ok, plug.message
    assert go(plug) == [{"node": "a", "attrs": {"name": "Anna", "text": "Anna\nmore"}}]


# Turning a relation sends who takes part, the subject as tail.
def test_turning(plug):
    plug.run(turn_relation_command(card(plug, "knows").placement_id))
    assert go(plug) == [{"edge": 1, "node": "b", "direction": "tail"}, {"edge": 1, "node": "a", "direction": "head"}]


# A new relation between arrived cards goes out with its things; one with a pipe or an own card is the user's own.
def test_a_new_relation(plug):
    ann, cem = card(plug, "Ann").placement_id, card(plug, "Cem").placement_id
    assert plug.run(relate_command([ann, cem], "calls")).ok
    said = go(plug)
    name = next(one["edge"] for one in said if "edge" in one)
    assert said == [
        {"node": "a", "attrs": {"name": "Ann"}},
        {"node": "c", "attrs": {"name": "Cem"}},
        {"edge": name, "attrs": {"name": "calls"}},
        {"edge": name, "node": "a", "direction": "tail"},
        {"edge": name, "node": "c", "direction": "head"},
    ]
    assert card(plug, "calls") and waits(plug) == 1
    plug.run(relate_command([ann, "fs:a.txt"], "uses"))
    assert not has_arrived(plug.scene.cards[-1])


# Removing a relation removes it at the source; it does not come back while that is on its way.
def test_removing_a_relation(plug):
    plug.run(remove_command([card(plug, "knows").placement_id]))
    assert go(plug) == [{"edge": 1, "gone": True}]
    assert not any(one.label == "knows" for one in plug.scene.cards) and waits(plug) == 1
    say({"node": "a", "attrs": {"name": "Ann"}}, {"node": "b", "attrs": {"name": "Bob"}}, folder=plug.folder)
    go(plug)
    assert waits(plug) == 0


# Removing a card is only for this view, also when a relation goes with it, and so is taking that back.
def test_removing_a_card(plug):
    plug.run(remove_command([card(plug, "Ann").placement_id]))
    assert waits(plug) == 0
    plug.undo()
    assert waits(plug) == 0 and card(plug, "knows")
    assert go(plug) == []


# Taking a change back before it went out leaves nothing; afterwards the old state goes out.
def test_undo(plug):
    plug.run(label_command(card(plug, "knows").placement_id, "likes"))
    plug.undo()
    assert waits(plug) == 0
    plug.redo()
    assert waits(plug) == 1
    say({"node": "a", "attrs": {"name": "Ann"}}, {"node": "b", "attrs": {"name": "Bob"}}, {"node": "c", "attrs": {"name": "Cem"}}, *knows("likes"), folder=plug.folder)
    go(plug)
    assert waits(plug) == 0
    plug.undo()
    assert waits(plug) == 1 and card(plug, "knows")
    assert go(plug) == [{"edge": 1, "attrs": {"name": "knows"}}]


# What somebody else changed after ours went out counts.
def test_somebody_else(plug):
    plug.run(label_command(card(plug, "knows").placement_id, "likes"))
    say({"node": "a", "attrs": {"name": "Ann"}}, {"node": "b", "attrs": {"name": "Bob"}}, *knows("hates"), folder=plug.folder)
    go(plug)
    assert card(plug, "hates") and waits(plug) == 0 and "somebody else" in plug.message


# Giving up brings the words of the program back.
def test_forget(plug):
    plug.run(label_command(card(plug, "knows").placement_id, "likes"))
    ann, cem = card(plug, "Ann").placement_id, card(plug, "Cem").placement_id
    plug.run(relate_command([ann, cem], "calls"))
    assert waits(plug) == 2
    menu = [item.label for section in build_context_menu(plug.scene.card_by_id("g"), plug.registry).sections for item in section.items]
    assert "Forget my changes (2)" in menu
    assert plug.run(forget_changes_command("g")).ok
    assert waits(plug) == 0 and card(plug, "knows") and not any(one.label == "calls" for one in plug.scene.cards)
    assert not plug.run(forget_changes_command("g")).ok
    assert go(plug) == []


# Without an arrow out nothing can be changed, and what is made one's own is not removed at the source.
def test_only_with_a_way_out(plug):
    plug.run(make_own_command([card(plug, "knows").placement_id]))
    assert waits(plug) == 0
    plug.run(remove_command([next(one.placement_id for one in plug.scene.cards if one.ends == ("g", "out"))]))
    assert not plug.run(set_note_text_command(card(plug, "Ann").placement_id, "x")).ok
    assert "comes from a program" in plug.message or "come from a program" in plug.message


# The whole circle with the library: a picture of another folder that is changed from here, while it runs.
def test_the_library_live(session, tmp_path):
    other = tmp_path / "it's far"
    other.mkdir()
    library = Library(other)
    library.change([Edge("r", "relation", "uses", ("n1", "n2"))], things=[Thing("n1", "note", "One"), Thing("n2", "note", "Two")])
    assert session.show_library(other, (900, 0)), session.message
    until(session, lambda: any(one.label == "uses" for one in session.scene.cards))
    group = next(one for one in session.scene.cards if one.members)
    session.run(label_command(card(session, "uses").placement_id, "needs"))
    until(session, lambda: library.get("r").label == "needs")
    until(session, lambda: not waiting_changes(group))
    session.run(relate_command([card(session, "Two").placement_id, card(session, "One").placement_id], "helps"))
    until(session, lambda: len(library.edges()) == 2 and not waiting_changes(group))
    made = next(one for one in library.edges() if one.label == "helps")
    assert made.joins == ("n2", "n1") and not made.copy
    session.run(remove_command([card(session, "helps").placement_id]))
    until(session, lambda: len(library.edges()) == 1 and not waiting_changes(group))
    session.undo()
    until(session, lambda: len(library.edges()) == 2 and not waiting_changes(group))
    # Changes from elsewhere arrive, and what is gone is marked.
    library.change(remove=["r"])
    until(session, lambda: session.gone_things())
    assert card(session, "needs").extra["arrived"]["gone"]
    # One step made it all.
    assert session.running_count() == 3


# A folder that watches itself does not copy its copies.
def test_a_folder_that_watches_itself(session):
    session.run(relate_command(["fs:a.txt", "fs:sub"], "uses"))
    session.flush()
    assert session.show_library(session.folder, (900, 0)), session.message
    until(session, lambda: sum(one.label == "uses" for one in session.scene.cards) == 2)
    session.flush()
    count, end = len(session.scene.cards), time.time() + 1.6
    until(session, lambda: time.time() > end)
    assert len(session.scene.cards) == count
    assert sum(one.copy for one in Library(session.folder).edges()) == 2
