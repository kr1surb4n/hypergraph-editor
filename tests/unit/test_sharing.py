"""Two windows on one canvas share their changes, and nothing gets lost."""

import json
import random
import subprocess
import sys

import pytest

from workspace_shell_dpg.menu import (
    add_note_command,
    add_portal_command,
    allow_editing_command,
    collapse_command,
    group_command,
    hide_command,
    join_group_command,
    label_command,
    leave_group_command,
    move_command,
    relate_command,
    remove_command,
    rename_file_command,
    set_note_text_command,
    set_portal_target_command,
    set_values_command,
    ungroup_command,
)
from workspace_shell_dpg.persistence import document_of, load_shell_canvas
from workspace_shell_dpg.session import CanvasSession
from workspace_shell_dpg.sharing import merge_documents, merge_members


# A clock the test moves by hand.
class Clock:
    now = 0.0

    def __call__(self):
        return self.now


# Two windows on the same folder with a note in it.
@pytest.fixture
def pair(world):
    one = CanvasSession(world, clock=Clock())
    one.run(add_note_command(600, 0, placement_id="n", w=200, h=100, note_text="first"))
    one.flush()
    return one, CanvasSession(world, clock=Clock())


# Save in one window and let another one look at the disk.
def pass_on(source, target):
    source.flush()
    target.clock.now += 1
    return target.watch()


# Give the saved versions that were kept aside.
def kept(world):
    return list((world / ".canvas").glob("*.kept-*"))


# Describe a canvas without the order of its cards.
def contents(session):
    document = document_of(session.folder, session._data)
    return {key: {one["placement_id"]: one for one in value} if isinstance(value, list) else value for key, value in document.items()}


# ---- merging ----


# Build a small document of cards given as name -> fields.
def document(**cards):
    return {"cards": [{"placement_id": name, **fields} for name, fields in cards.items()]}


# Each side's changes count, field by field. A place is one thing: it is never mixed from two.
def test_fields_are_merged():
    base = document(a={"x": 0, "y": 0, "note_text": "old", "z": 0})
    mine = document(a={"x": 5, "y": 0, "note_text": "old", "z": 0})
    theirs = document(a={"x": 0, "y": 7, "note_text": "new", "z": 2})
    merged, clashes = merge_documents(base, mine, theirs)
    assert merged == document(a={"x": 5, "y": 0, "note_text": "new", "z": 2}) and clashes == []


# Coming and going: new things of both stay, removed things go, unless the other side worked on them.
def test_records_come_and_go():
    base = document(gone={"x": 0}, edited={"x": 0}, noisy={"x": 0, "file_id": "1"})
    mine = document(mine={"x": 1})
    theirs = document(gone={"x": 0}, edited={"x": 9}, noisy={"x": 0, "file_id": "2"}, theirs={"x": 2})
    merged, _clashes = merge_documents(base, mine, theirs)
    assert {one["placement_id"] for one in merged["cards"]} == {"mine", "theirs", "edited"}


# Two versions of the same words are reported; other clashes are settled quietly.
def test_clashes():
    base, mine, theirs = (document(a={"x": place, "note_text": words}) for place, words in ((0, "o"), (1, "m"), (2, "t")))
    merged, clashes = merge_documents(base, mine, theirs)
    assert merged == mine and clashes == ["a"]


# When one side changed a group, its version is taken as it is, order included.
def test_members_of_one_side():
    assert merge_members("ab", "ab", "ba") == ["b", "a"] and merge_members("ab", "ba", "ab") == ["b", "a"]
    assert merge_members("ab", "bc", "abd") == ["b", "c", "d"]


# What neither side touched, also things nobody here knows, stays exactly as it is.
def test_unknown_things_survive():
    base = {**document(a={"x": 0}), "future": 1, "relations": [{"odd": True}, 5]}
    theirs = {**document(a={"x": 0}), "future": 2, "relations": [{"odd": True}, 5, "new"]}
    merged, _clashes = merge_documents(base, {**base}, theirs)
    assert merged == theirs


# ---- two windows ----


# Moving here and writing there both arrive, and looking does not make the other window save again.
def test_both_windows_work_on_one_note(pair, world):
    one, two = pair
    one.run(move_command(["n"], 100, 0))
    two.run(set_note_text_command("n", "second"))
    assert pass_on(one, two)
    assert two.scene.card_by_id("n").x == 700 and two.scene.card_by_id("n").note_text == "second"
    pass_on(two, one)
    assert contents(one) == contents(two)
    before = (world / ".canvas" / "shell_canvas.json").stat()
    one.flush(), two.flush()
    assert (world / ".canvas" / "shell_canvas.json").stat() == before and kept(world) == []


# Saving at the same moment, without having looked, loses nothing either.
def test_saving_without_looking(pair, world):
    one, two = pair
    one.run(add_note_command(0, 500, placement_id="one"))
    two.run(add_note_command(300, 500, placement_id="two"))
    one.flush(), two.flush()
    assert {"one", "two"} <= set(load_shell_canvas(world).scene.index())
    # The window that saved last shows the other's note at once.
    assert two.scene.find_card("one") is not None and kept(world) == []


# In a folder nobody arranged yet, the automatic places never win over a place chosen by hand.
def test_automatic_places_do_not_win(world):
    one, two = (CanvasSession(world, clock=Clock()) for _ in range(2))
    one.run(move_command(["fs:a.txt"], 500, 0))
    one.flush()
    two.run(add_note_command(0, 900, placement_id="n"))
    two.flush()
    assert two.scene.card_by_id("fs:a.txt").x == 550
    # The same for a file that comes later.
    (world / "late.txt").write_text("late")
    for session in (one, two):
        for _ in range(3):
            session.clock.now += 1
            session.watch()
    one.run(move_command(["fs:late.txt"], 333, 0))
    place = one.scene.card_by_id("fs:late.txt").x
    one.flush()
    two.run(move_command(["n"], 1, 0))
    two.flush()
    assert two.scene.card_by_id("fs:late.txt").x == place


# Undo takes back only what this window did, also when the other one changed the same card.
def test_undo_leaves_the_others_work(pair):
    one, two = pair
    one.run(move_command(["n"], 100, 0))
    pass_on(one, two)
    two.run(set_note_text_command("n", "second"))
    pass_on(two, one)
    one.undo()
    card = one.scene.card_by_id("n")
    assert (card.x, card.note_text) == (600, "second")
    one.redo()
    assert (card.x, card.note_text) == (700, "second")
    two.undo()
    assert two.scene.card_by_id("n").note_text == "first" and two.scene.card_by_id("n").x == 700


# A step on a card that the other window removed does not bring the card back.
def test_undo_after_the_other_removed_it(pair):
    one, two = pair
    one.run(move_command(["n"], 100, 0))
    pass_on(one, two)
    two.run(remove_command(["n"]))
    pass_on(two, one)
    assert one.scene.find_card("n") is None
    assert one.undo().ok and one.scene.find_card("n") is None


# Both windows fill one group; each undoes only its own card.
def test_groups_add_up(pair):
    one, two = pair
    one.run(add_note_command(900, 0, placement_id="m"))
    one.run(add_note_command(1200, 0, placement_id="k"))
    one.run(group_command(["n", "fs:sub"], group_id="g"))
    pass_on(one, two)
    one.run(join_group_command("g", ["m"]))
    two.run(join_group_command("g", ["k"]))
    pass_on(one, two)
    pass_on(two, one)
    assert set(one.scene.card_by_id("g").members) == {"n", "fs:sub", "m", "k"} == set(two.scene.card_by_id("g").members)
    one.undo()
    assert set(one.scene.card_by_id("g").members) == {"n", "fs:sub", "k"}


# A card ends up in one group only, and two groups never hold each other.
def test_groups_stay_sound(pair):
    one, two = pair
    for index, name in enumerate("abcd"):
        one.run(add_note_command(300 * index, 600, placement_id=name))
    one.run(group_command(["a", "b"], group_id="g"))
    one.run(group_command(["c", "d"], group_id="h"))
    pass_on(one, two)
    one.run(join_group_command("g", ["n", "h"]))
    two.run(join_group_command("h", ["n", "g"]))
    pass_on(one, two)
    pass_on(two, one)
    for session in pair:
        held = [name for card in session.scene.cards for name in card.members or ()]
        assert len(held) == len(set(held)) and not {"g", "h"} <= set(held)
        assert {"a", "n", "c"} <= {placed.card.placement_id for placed in session.scene.layout()}
    assert contents(one) == contents(two)


# When both rewrite the same note, the last one wins and the other words are kept in a file.
def test_the_same_words_changed_twice(pair, world):
    one, two = pair
    one.run(set_note_text_command("n", "words of one"))
    two.run(set_note_text_command("n", "words of two"))
    one.flush(), two.flush()
    assert load_shell_canvas(world).scene.card_by_id("n").note_text == "words of two"
    assert [("words of one" in path.read_text()) for path in kept(world)] == [True]
    assert kept(world)[0].name in two.message


# Words typed while the other window changed or removed the note are never dropped.
def test_typing_while_the_note_changes(pair):
    one, two = pair
    card = two.scene.card_by_id("n")
    one.run(set_note_text_command("n", "from one"))
    pass_on(one, two)
    two.write_note(card, "first", "typed in two")
    assert two.scene.card_by_id("n").note_text == "typed in two" and "Ctrl+Z" in two.message
    two.undo()
    assert two.scene.card_by_id("n").note_text == "from one"
    one.run(remove_command(["n"]))
    pass_on(one, two)
    two.write_note(card, "from one", "typed too late")
    assert "typed too late" in [other.note_text for other in two.scene.cards] and "removed" in two.message


# A file renamed in one window keeps its undo steps in the other.
def test_a_file_renamed_in_the_other_window(pair, world):
    one, two = pair
    two.run(move_command(["fs:a.txt"], 40, 0))
    pass_on(two, one)
    one.set_unlocked(one.scene.card_by_id("fs:a.txt"), True)
    assert one.run(rename_file_command("fs:a.txt", "b.txt")).ok
    pass_on(one, two)
    assert two.scene.card_by_id("fs:b.txt").x == 90 and two.scene.find_card("fs:a.txt") is None
    assert two.undo().ok and two.scene.card_by_id("fs:b.txt").x == 50


# A canvas that was damaged or deleted outside is not merged. Ours goes on, and the damaged one is kept.
def test_damaged_and_deleted(pair, world):
    one, _two = pair
    path = world / ".canvas" / "shell_canvas.json"
    path.write_text("{ broken")
    one.clock.now += 1
    one.watch()
    assert "cannot be read" in one.message and one.scene.find_card("n") is not None
    one.run(move_command(["n"], 1, 0))
    one.flush()
    assert [file.read_text() for file in kept(world)] == ["{ broken"] and load_shell_canvas(world).scene.find_card("n")
    path.unlink()
    one.clock.now += 1
    one.watch()
    assert one.scene.find_card("n") is not None
    one.run(move_command(["n"], 1, 0))
    one.flush()
    assert load_shell_canvas(world).scene.card_by_id("n").x == 602


# Each window keeps its own choice, view and perspective.
def test_what_is_not_shared(pair):
    one, two = pair
    two.scene.card_by_id("n").selected = True
    two.camera.zoom = 0.5
    one.run(relate_command(["n", "fs:a.txt"], "explains"))
    one.set_perspective("graph")
    pass_on(one, two)
    assert two.scene.selected_ids() == ["n"] and two.camera.zoom == 0.5 and two.scene.perspective == "canvas"
    two.run(remove_command([two.scene.cards[-1].placement_id]))
    pass_on(two, one)
    assert one.scene.layout() == [] and one.scene.perspective == "graph"


# Do one random thing, as a user would.
def do_something(session, pick, number):
    names = [card.placement_id for card in session.scene.cards]
    groups = [card.placement_id for card in session.scene.cards if card.members is not None]
    some = pick.sample(names, min(len(names), pick.randint(1, 3)))
    choices = [
        lambda: add_note_command(pick.randrange(999), pick.randrange(999), placement_id=f"new{number}", note_text=str(number)),
        lambda: add_portal_command(0, 0, placement_id=f"portal{number}"),
        lambda: move_command(some, pick.randrange(-99, 99), pick.randrange(-99, 99)),
        lambda: move_command(some, 10, 0),
        lambda: remove_command(some[:1]),
        lambda: group_command(some, group_id=f"group{number}"),
        lambda: leave_group_command(some),
        lambda: relate_command(some, f"word{number}"),
        lambda: hide_command(some, hidden=pick.random() < 0.5),
        lambda: label_command(some[0], f"name{number}"),
        lambda: set_portal_target_command(some[0], "sub"),
    ]
    if groups:
        choices += [
            lambda: join_group_command(pick.choice(groups), some),
            lambda: ungroup_command(pick.choice(groups)),
            lambda: set_values_command(pick.choice(groups), {pick.choice("abc"): str(number)}),
            lambda: collapse_command(pick.choice(groups), pick.random() < 0.5),
        ]
    kind = pick.random()
    session.undo() if kind < 0.15 else session.redo() if kind < 0.2 else session.run(pick.choice(choices)())


# Whatever two windows do, and whenever they save and look, in the end both show the same sound canvas.
@pytest.mark.parametrize("seed", range(25))
def test_two_busy_windows_agree(world, seed):
    pick = random.Random(seed)
    pair = [CanvasSession(world, clock=Clock()) for _ in range(2)]
    for number in range(80):
        session = pick.choice(pair)
        do_something(session, pick, number)
        if pick.random() < 0.3:
            session.flush()
        if pick.random() < 0.3:
            session.clock.now += 1
            session.watch()
    one, two = pair
    pass_on(one, two), pass_on(two, one), pass_on(one, two)
    assert contents(one) == contents(two) == contents(CanvasSession(world))
    held = [name for card in one.scene.cards for name in card.members or ()]
    assert len(held) == len(set(held))
    one.scene.layout()


# Four programs save again and again at the same time; every note of every program is there in the end.
def test_many_programs_at_once(world):
    script = """
import sys
from workspace_shell_dpg.menu import add_note_command
from workspace_shell_dpg.session import CanvasSession
session = CanvasSession(sys.argv[1])
for number in range(20):
    assert session.run(add_note_command(0, 0, placement_id=f"{sys.argv[2]}-{number}")).ok
    session.flush()
    assert not session.message, session.message
"""
    running = [subprocess.Popen([sys.executable, "-c", script, str(world), name]) for name in "abcd"]
    assert [process.wait(timeout=60) for process in running] == [0] * 4
    wanted = {f"{name}-{number}" for name in "abcd" for number in range(20)}
    assert wanted <= set(load_shell_canvas(world).scene.index()) and kept(world) == []


# Writing through a link into a canvas that is open in another window reaches that window.
def test_through_a_link(world):
    inner = CanvasSession(world / "sub", clock=Clock())
    inner.run(add_note_command(0, 300, placement_id="n", note_text="first"))
    inner.flush()
    outer = CanvasSession(world, clock=Clock())
    outer.use_here(outer.canvas_of(world / "sub").card_by_id("n"), world / "sub", (0, 0))
    link = outer.scene.cards[-1]
    outer.run(allow_editing_command(link.placement_id, True))
    inner.run(move_command(["n"], 11, 0))
    assert outer.run(set_note_text_command(link.placement_id, "through the link", linked=True)).ok
    inner.clock.now += 1
    inner.watch()
    inner.flush()
    card = load_shell_canvas(world / "sub").scene.card_by_id("n")
    assert (card.x, card.note_text) == (11, "through the link")
    assert json.loads((world / "sub" / ".canvas" / "shell_canvas.json").read_text())["version"] == 4
