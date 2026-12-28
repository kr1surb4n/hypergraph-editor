"""A window that shows only what is inside one group."""

import json

import pytest

from workspace_shell_dpg.hif import export_document
from workspace_shell_dpg.menu import (
    add_note_command,
    build_context_menu,
    collapse_command,
    copy_file_command,
    group_command,
    hide_command,
    label_command,
    leave_group_command,
    move_command,
    relate_command,
    remove_command,
    ungroup_command,
)
from workspace_shell_dpg.session import CanvasSession
from workspace_shell_dpg.windows import command_for


# A clock the test moves by hand.
class Clock:
    now = 0.0

    def __call__(self):
        return self.now


# Notes a, b, c in group g and d outside; "a needs b", "b needs d".
@pytest.fixture
def grouped(session):
    for index, name in enumerate("abcd"):
        session.run(add_note_command(1000 + 300 * index, 0, placement_id=name, w=200, h=100, note_text=name))
    session.run(group_command(["a", "b", "c"], group_id="g", label="Garden"))
    session.run(relate_command(["a", "b"], "needs"))
    session.run(relate_command(["b", "d"], "needs"))
    return session


# List the visible things, without the words between them.
def things(session):
    return {placed.card.placement_id for placed in session.scene.layout() if placed.card.ends is None}


# Count the visible relations.
def relations(session):
    return sum(placed.card.ends is not None for placed in session.scene.layout())


# Inside the group only its cards and the relations between them are shown, and the trail leads back with undo intact.
def test_enter_and_come_back(grouped):
    everything = things(grouped)
    assert grouped.enter_card(grouped.scene.card_by_id("g"))
    assert things(grouped) == {"a", "b", "c"} and relations(grouped) == 1 and grouped.wants_fit
    assert [place.label for place in grouped.trail] == ["world", "Garden"]
    grouped.run(move_command(["a"], 7, 0))
    grouped.go_to(0)
    assert things(grouped) == everything and len(grouped.trail) == 1
    assert grouped.undo().ok and grouped.scene.card_by_id("a").x == 1000


# Folding or hiding the group on the canvas does not empty its own window. A nested group can be entered too.
def test_folded_outside(grouped):
    grouped.run(group_command(["g", "d"], group_id="outer"))
    grouped.run(collapse_command("g", True))
    grouped.run(hide_command(["outer"]))
    grouped.enter_group("g")
    assert things(grouped) == {"a", "b", "c"}
    grouped.go_to(0)
    grouped.enter_group("outer")
    assert things(grouped) == {"g", "d"}
    grouped.enter_card(grouped.scene.card_by_id("g"))
    assert things(grouped) == {"a", "b", "c"} and len(grouped.trail) == 3


# What is made in the group's window belongs to the group, in one undo step.
def test_new_things_join(grouped, world):
    grouped.enter_group("g")
    grouped.run(add_note_command(0, 300, placement_id="new"))
    assert "new" in things(grouped) and "new" in grouped.scene.card_by_id("g").members
    grouped.undo()
    assert "new" not in things(grouped) and grouped.scene.card_by_id("g").members == ("a", "b", "c")
    (world / "net.json").write_text(json.dumps({"incidences": [{"edge": "e", "node": name} for name in "xy"]}))
    assert grouped.import_hif("net.json")
    assert len(things(grouped)) == 5 and relations(grouped) == 2


# A copy of a file that lies in the group lands in the group.
def test_a_copied_file_joins(grouped):
    grouped.run(group_command(["fs:a.txt", "d"], group_id="h"))
    grouped.enter_group("h")
    assert grouped.run(copy_file_command("fs:a.txt", "b.txt")).ok
    assert things(grouped) == {"fs:a.txt", "fs:b.txt", "d"}


# Grouping in the window of a group makes a group inside it, also when it takes all of the cards.
def test_groups_made_inside_stay_inside(grouped):
    grouped.enter_group("g")
    grouped.run(group_command(["a", "b"], group_id="in"))
    assert set(grouped.scene.card_by_id("g").members) == {"c", "in"}
    grouped.run(group_command(["c", "in"], group_id="all"))
    assert things(grouped) == {"a", "b", "c", "in", "all"} and grouped.scene.card_by_id("g").members == ("all",)


# A new frame around the shown group itself goes outside of it, never into it.
def test_no_circle(grouped):
    grouped.enter_group("g")
    grouped.run(group_command(["g", "d"], group_id="around"))
    assert grouped.scene.card_by_id("g").members == ("a", "b", "c") and things(grouped) == {"a", "b", "c"}


# A card that is taken out leaves this window, and is not chosen any more.
def test_taking_out(grouped):
    grouped.enter_group("g")
    grouped.scene.card_by_id("a").selected = True
    grouped.run(leave_group_command(["a"]))
    assert things(grouped) == {"b", "c"} and grouped.scene.selected_ids() == []


# When the group goes away, here or in another window, this one shows the canvas and says why.
def test_the_group_disappears(grouped, world):
    grouped.enter_group("g")
    grouped.flush()
    other = CanvasSession(world, clock=Clock())
    other.enter_group("g")
    grouped.run(label_command("g", "Orchard"))
    assert grouped.trail[-1].label == "Orchard"
    grouped.flush()
    other.clock.now += 1
    other.watch()
    assert other.trail[-1].label == "Orchard"
    grouped.run(ungroup_command("g"))
    assert "d" in things(grouped) and len(grouped.trail) == 1 and "gone" in grouped.message
    grouped.flush()
    other.clock.now += 1
    other.watch()
    assert "d" in things(other) and len(other.trail) == 1 and "gone" in other.message


# Taking the last cards away ends the group, and with it its window.
def test_an_emptied_group(grouped):
    grouped.enter_group("g")
    grouped.run(remove_command(["a", "b", "c"]))
    assert things(grouped) >= {"d"} and "gone" in grouped.message


# The graph, the lists and the export speak only of what is inside.
def test_everything_else_stays_inside(grouped):
    grouped.enter_group("g")
    assert [place for _shown, _words, place in grouped.card_list()] == ["a", "b", "c"]
    assert [entry.sentence() for entry in grouped.relation_list()] == ["a — needs → b"]
    assert [name for _shown, name in grouped.most_connected()] == ["a", "b"]
    document = export_document(grouped.folder, grouped.scene)
    assert {one["node"] for one in document["nodes"]} == {"a", "b", "c"} and len(document["edges"]) == 1
    grouped.set_perspective("graph")
    assert things(grouped) == {"a", "b"}


# Reading the folder again and visiting another one lead back into the group.
def test_reload_and_return(grouped, world):
    grouped.run(group_command(["g", "fs:sub"], group_id="h"))
    grouped.enter_group("h")
    grouped.reload()
    assert "d" not in things(grouped) and len(grouped.trail) == 2
    grouped.enter(world / "sub")
    assert things(grouped) == {"fs:inner.txt"} and len(grouped.trail) == 3
    grouped.go_to(1)
    assert "fs:sub" in things(grouped) and "d" not in things(grouped)


# The menu offers both ways in, and the new window is told which group to show.
def test_menu_and_command(grouped, world):
    card = grouped.scene.card_by_id("g")
    for graph in (False, True):
        menu = build_context_menu(card, grouped.registry, perspective="graph" if graph else "canvas")
        assert {"enter_card", "open_window"} <= {item.id for part in menu.sections for item in part.items}
    assert grouped.folder_for_window(card) == world
    assert "--group=g" in command_for(world, "graph", "g") and command_for(world, "graph", "g")[-1] == str(world)
    assert not grouped.enter_group("nothing") and grouped.message
