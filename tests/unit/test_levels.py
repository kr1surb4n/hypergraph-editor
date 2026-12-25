"""Levels: which card lies on top, one step at a time, and that groups and saving respect it."""

import json

import pytest

from workspace_core.dispatcher import Dispatcher
from workspace_core.history import History
from workspace_shell_dpg.camera import Camera
from workspace_shell_dpg.hittest import hit_test
from workspace_shell_dpg.menu import (
    add_note_command,
    build_context_menu,
    group_command,
    level_command,
    to_edge_command,
    ungroup_command,
)
from workspace_shell_dpg.persistence import load_shell_canvas
from workspace_shell_dpg.scene import Scene, SceneCard
from workspace_shell_dpg.scene_state import SceneState


# Three notes on the same spot, wired to a dispatcher.
@pytest.fixture
def pile():
    scene = Scene(cards=[SceneCard(name, 0, 0, 160, 80, kind="note") for name in ("a", "b", "c")])
    return scene, Dispatcher(SceneState(scene), history=History())


# List the ids from the bottom to the top.
def drawn(scene):
    return [placed.card.placement_id for placed in scene.layout()]


# Everything starts on level zero, also what the user adds.
def test_everything_starts_on_the_same_level(session, add_portal):
    session.run(add_note_command(0, 0, placement_id="n"))
    add_portal(session, "sub")
    assert {card.z for card in session.scene.cards} == {0}


# One step up puts a card above its neighbours, for the eye and for the mouse.
def test_one_step_up_and_down(pile):
    scene, dispatcher = pile
    assert dispatcher.dispatch(level_command(["a"], 1)).ok
    assert drawn(scene) == ["b", "c", "a"]
    assert hit_test(scene, Camera(), 10, 10) == "a"
    dispatcher.dispatch(level_command(["a"], -1))
    dispatcher.dispatch(level_command(["a"], -1))
    assert (scene.level("a"), drawn(scene)) == (-1, ["a", "b", "c"])
    dispatcher.undo()
    assert scene.level("a") == 0


# Several chosen cards go to the edge together and keep their order.
def test_to_the_top_and_bottom(pile):
    scene, dispatcher = pile
    dispatcher.dispatch(level_command(["c"], 5))
    dispatcher.dispatch(level_command(["b"], 2))
    assert dispatcher.dispatch(to_edge_command(["a", "b"], top=True)).ok
    assert drawn(scene) == ["c", "a", "b"]
    again = dispatcher.dispatch(to_edge_command(["a", "b"], top=True))
    assert not again.ok and "already" in again.reason.lower()
    assert dispatcher.dispatch(to_edge_command(["b"], top=False)).ok
    assert drawn(scene)[0] == "b"


# A nonsense step changes nothing.
@pytest.mark.parametrize("by", [None, "x", 0, float("nan"), float("inf")])
def test_bad_steps_are_refused(pile, by):
    scene, dispatcher = pile
    command = level_command(["a"], 1)
    command.payload["by"] = by
    assert not dispatcher.dispatch(command).ok
    assert scene.level("a") == 0


# Raising a group raises everything in it, once, even when a member is chosen too.
def test_a_group_rises_as_one(pile):
    scene, dispatcher = pile
    dispatcher.dispatch(group_command(["a", "b"], group_id="g"))
    dispatcher.dispatch(level_command(["g", "a"], 1))
    assert [scene.level(name) for name in ("g", "a", "b", "c")] == [1, 1, 1, 0]
    assert drawn(scene) == ["c", "g", "a", "b"]


# A card sent down inside its group never slips behind the frame, where no click would reach it.
def test_a_frame_stays_behind_its_members(pile):
    scene, dispatcher = pile
    dispatcher.dispatch(group_command(["a", "b"], group_id="g"))
    dispatcher.dispatch(level_command(["b"], -3))
    assert drawn(scene) == ["g", "b", "c", "a"] or drawn(scene) == ["g", "b", "a", "c"]


# Taking a frame away, or moving a card to another group, leaves the pile looking the same.
def test_levels_survive_ungrouping_and_regrouping(pile):
    scene, dispatcher = pile
    dispatcher.dispatch(group_command(["a", "b"], group_id="in"))
    dispatcher.dispatch(group_command(["in", "c"], group_id="out"))
    dispatcher.dispatch(level_command(["in"], 2))
    dispatcher.dispatch(level_command(["out"], 3))
    dispatcher.dispatch(ungroup_command("in"))
    assert [scene.level(name) for name in ("a", "b", "c")] == [5, 5, 3]
    dispatcher.dispatch(group_command(["a", "c"], group_id="new"))
    assert [scene.level(name) for name in ("a", "c")] == [5, 3]


# Levels are saved for every kind of card, and a damaged level counts as zero.
def test_levels_are_saved(session, add_portal, world):
    add_portal(session, "sub")
    session.run(group_command(["fs:a.txt", "fs:sub"], group_id="g"))
    for name in ("fs:a.txt", "p1", "g"):
        session.run(level_command([name], 2))
    session._changed_at = 0.0
    session.flush()
    path = world / ".canvas" / "shell_canvas.json"
    index = load_shell_canvas(world).scene.index()
    assert [index[name].z for name in ("fs:a.txt", "p1", "g", "fs:sub")] == [2, 2, 2, 0]
    session.reload()
    assert session.scene.level("fs:a.txt") == 4
    document = json.loads(path.read_text())
    document["portals"][0]["z"] = "high"
    path.write_text(json.dumps(document))
    assert load_shell_canvas(world).scene.index()["p1"].z == 0


# The menu offers all four moves, for all chosen cards.
def test_menu_moves_the_whole_selection(session):
    card = session.scene.card_by_id("fs:a.txt")
    menu = build_context_menu(card, session.registry, selected=["fs:a.txt", "fs:sub"])
    level = next(item for item in menu.items if item.id == "level")
    assert [item.id for item in level.items] == ["raise", "lower", "to_top", "to_bottom"]
    session.run(level.items[0].action.build_command())
    assert (session.scene.level("fs:a.txt"), session.scene.level("fs:sub")) == (1, 1)
