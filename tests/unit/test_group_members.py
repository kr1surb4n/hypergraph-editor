"""Cards that leave a group or join one."""

import pytest

from workspace_shell_dpg.menu import (
    add_note_command,
    build_context_menu,
    group_command,
    join_group_command,
    leave_group_command,
    level_command,
    relate_command,
)


# Notes a, b, c in group g, and d outside of it.
@pytest.fixture
def grouped(session):
    for index, name in enumerate("abcd"):
        session.run(add_note_command(1000 + 300 * index, 0, placement_id=name, w=200, h=100, label=name, note_text=name))
    session.run(group_command(["a", "b", "c"], group_id="g"))
    return session


# Give the members of a group.
def members(session, name="g"):
    return session.scene.card_by_id(name).members


# Say whether two cards cover each other.
def overlap(session, one, two):
    (ax, ay, aw, ah), (bx, by, bw, bh) = session.scene.bounds(one), session.scene.bounds(two)
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah


# The card leaves, stands clear of the frame and of other cards, and keeps its height in the pile.
def test_leave(grouped):
    grouped.run(level_command(["g"], 2))
    assert grouped.run(leave_group_command(["b"])).ok
    assert members(grouped) == ("a", "c")
    assert not overlap(grouped, "b", "g") and not overlap(grouped, "b", "d")
    assert grouped.scene.level("b") == 2
    grouped.undo()
    assert members(grouped) == ("a", "b", "c") and grouped.scene.bounds("b")[:2] == (1300, 0)


# When the last one leaves, the empty frame goes too.
def test_the_last_ones_leave(grouped):
    assert grouped.run(leave_group_command(["a", "b", "c"])).ok
    assert grouped.scene.find_card("g") is None


# From a group in a group, a card goes one step out.
def test_leave_a_nested_group(grouped):
    grouped.run(group_command(["g", "d"], group_id="outer"))
    grouped.run(leave_group_command(["a"]))
    assert members(grouped) == ("b", "c") and members(grouped, "outer") == ("g", "d", "a")
    assert not overlap(grouped, "a", "g")
    # A whole group can leave too, with everything in it.
    gap = grouped.scene.bounds("c")[0] - grouped.scene.bounds("b")[0]
    grouped.run(leave_group_command(["g"]))
    assert members(grouped, "outer") == ("d", "a") and not overlap(grouped, "g", "outer")
    assert grouped.scene.bounds("c")[0] - grouped.scene.bounds("b")[0] == gap


# A card without a group cannot leave one.
def test_nothing_to_leave(grouped):
    assert "not in a group" in grouped.run(leave_group_command(["d"])).reason


# A card joins without moving, also straight from another group.
def test_join(grouped):
    place = grouped.scene.bounds("d")
    assert grouped.run(join_group_command("g", ["d"])).ok
    assert members(grouped) == ("a", "b", "c", "d") and grouped.scene.bounds("d") == place
    grouped.run(group_command(["a", "b"], group_id="h"))
    assert grouped.run(join_group_command("h", ["c"])).ok
    assert members(grouped, "h") == ("a", "b", "c") and members(grouped) == ("d",)


# Groups never end up inside themselves, and joining twice is refused.
def test_senseless_joins(grouped):
    grouped.run(group_command(["g", "d"], group_id="outer"))
    assert not grouped.run(join_group_command("g", ["outer"])).ok
    assert not grouped.run(join_group_command("g", ["a"])).ok
    assert not grouped.run(join_group_command("a", ["d"])).ok


# The menu offers leaving and joining only where they make sense.
def test_the_menu(grouped):
    card = grouped.scene.card_by_id("a")
    labels = lambda **more: [item.label for item in build_context_menu(card, grouped.registry, **more).items]
    assert "Take out of “Garden”" in labels(group="Garden")
    assert "Put into “Garden”" in labels(selected=["a", "g"], chosen_groups=[("g", "Garden")])
    assert not any("Take out" in label or "Put into" in label for label in labels(selected=["a", "d"]))


# A group that loses its last card disappears, and no relation goes on pointing at it.
@pytest.mark.parametrize("how", ["new group", "other group"])
def test_no_relation_to_an_emptied_group(grouped, how):
    grouped.run(add_note_command(3000, 0, placement_id="e"))
    grouped.run(group_command(["d", "e"], group_id="h"))
    grouped.run(relate_command(["g", "d"], "two"))
    grouped.run(relate_command(["g", "d", "e"], "three"))
    command = group_command(["a", "b", "c"], group_id="new") if how == "new group" else join_group_command("h", ["a", "b", "c"])
    assert grouped.run(command).ok, grouped.message
    assert grouped.scene.find_card("g") is None
    assert [card.ends for card in grouped.scene.cards if card.ends] == [("d", "e")]
    grouped.undo()
    assert [card.ends for card in grouped.scene.cards if card.ends] == [("g", "d"), ("g", "d", "e")]
