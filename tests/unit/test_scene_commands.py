"""The commands that change a canvas: remove, hide, move many, and undo of every one."""

import copy

import pytest

from workspace_core.commands import Command, CommandScope
from workspace_core.dispatcher import Dispatcher
from workspace_core.history import History
from workspace_shell_dpg.menu import add_note_command, add_portal_command, set_portal_projection_command, set_portal_target_command
from workspace_shell_dpg.scene import Scene, SceneCard
from workspace_shell_dpg.scene_state import SceneState


# Build a view-local command the way the shell does.
def cmd(name, **payload):
    return Command(name=name, scope=CommandScope.VIEW_LOCAL, reversible=True, payload=payload)


# A canvas with a file, two notes and a portal, wired to a dispatcher.
@pytest.fixture
def canvas():
    scene = Scene(
        cards=[
            SceneCard("fs:a.txt", 0, 0, 160, 80, label="a.txt", kind="file", source_path="a.txt", representation_id="path_name"),
            SceneCard("n1", 200, 0, 160, 80, kind="note", note_text="one"),
            SceneCard("n2", 400, 0, 160, 80, kind="note", note_text="two"),
            SceneCard("p1", 600, 0, 200, 140, kind="portal", portal={"target": {"path": "x", "kind": "folder_canvas"}}),
        ]
    )
    return scene, Dispatcher(SceneState(scene), history=History())


# Every change can be taken back exactly and brought back exactly.
@pytest.mark.parametrize(
    "command",
    [
        cmd("move_placement", placement_id="n1", dx=5, dy=6),
        cmd("move_placement", placement_id="n1", placement_ids=["n1", "n2"], dx=5, dy=6),
        cmd("resize_placement", placement_id="n1", w=300, h=200),
        cmd("set_note_text", placement_id="n1", note_text="new"),
        cmd("set_representation", placement_id="fs:a.txt", representation_id="preview"),
        cmd("remove_placements", placement_ids=["n1", "p1"]),
        cmd("set_hidden", placement_ids=["fs:a.txt"], hidden=True),
        cmd("set_label", placement_id="p1", label="Work"),
        cmd("change_level", placement_ids=["n1", "p1"], by=1),
        cmd("change_level", placement_ids=["fs:a.txt"], edge="top"),
        cmd("group_placements", group_id="g1", placement_ids=["n1", "n2"], label="Pair"),
        add_note_command(1, 2, placement_id="n9"),
        add_portal_command(1, 2, placement_id="p9"),
        set_portal_target_command("p1", "elsewhere"),
        set_portal_projection_command("p1", open=True, zoom=2.0),
    ],
    ids=lambda command: command.name,
)
def test_every_command_undoes_and_redoes_exactly(canvas, command):
    scene, dispatcher = canvas
    before = copy.deepcopy(scene.cards)
    result = dispatcher.dispatch(command)
    assert result.ok, result.reason
    after = copy.deepcopy(scene.cards)
    assert after != before
    assert dispatcher.undo().ok
    assert scene.cards == before
    assert dispatcher.redo().ok
    assert scene.cards == after


# Removing takes canvas objects away.
def test_remove_takes_notes_and_portals(canvas):
    scene, dispatcher = canvas
    assert dispatcher.dispatch(cmd("remove_placements", placement_ids=["n1", "p1"])).ok
    assert [c.placement_id for c in scene.cards] == ["fs:a.txt", "n2"]


# A file is not ours to remove, and one file in the selection stops the whole step.
def test_remove_refuses_files_and_does_nothing_by_halves(canvas):
    scene, dispatcher = canvas
    result = dispatcher.dispatch(cmd("remove_placements", placement_ids=["n1", "fs:a.txt"]))
    assert not result.ok and "Hide" in result.reason
    assert scene.find_card("n1") is not None


# Moving several cards moves each once, also when a group and its member are both chosen.
def test_moving_a_group_moves_each_member_once(canvas):
    scene, dispatcher = canvas
    dispatcher.dispatch(cmd("group_placements", group_id="g1", placement_ids=["n1", "n2"], label="Pair"))
    dispatcher.dispatch(cmd("move_placement", placement_id="g1", placement_ids=["g1", "n1"], dx=10, dy=0))
    assert (scene.card_by_id("n1").x, scene.card_by_id("n2").x) == (210, 410)


# Undo keeps whatever is selected now; selection is not part of the canvas.
def test_undo_leaves_the_selection_alone(canvas):
    scene, dispatcher = canvas
    dispatcher.dispatch(cmd("move_placement", placement_id="n1", dx=5, dy=6))
    scene.card_by_id("n2").selected = True
    dispatcher.undo()
    assert scene.card_by_id("n2").selected and not scene.card_by_id("n1").selected


# Zooming inside a portal many times is one step back, but opening it is its own step.
def test_inner_zoom_steps_undo_together(canvas):
    scene, dispatcher = canvas
    dispatcher.dispatch(set_portal_projection_command("p1", open=True))
    for zoom in (1.1, 1.2, 1.3):
        dispatcher.dispatch(set_portal_projection_command("p1", zoom=zoom))
    dispatcher.undo()
    state = scene.card_by_id("p1").portal["view_state"]["projection"]
    assert (state["open"], state["zoom"]) == (True, 1.0)


# A move without a finite distance is refused, not stored.
def test_move_refuses_nonsense(canvas):
    scene, dispatcher = canvas
    assert not dispatcher.dispatch(cmd("move_placement", placement_id="n1", dx=float("nan"), dy=0)).ok
    assert not dispatcher.dispatch(cmd("move_placement", placement_id="ghost", dx=1, dy=0)).ok
    assert scene.card_by_id("n1").x == 200


# Grouping needs at least two things; a grouped card leaves its old group.
def test_grouping_rules(canvas):
    scene, dispatcher = canvas
    assert not dispatcher.dispatch(cmd("group_placements", group_id="g0", placement_ids=["n1"], label="")).ok
    dispatcher.dispatch(cmd("group_placements", group_id="g1", placement_ids=["n1", "n2", "p1"], label="A"))
    dispatcher.dispatch(cmd("group_placements", group_id="g2", placement_ids=["n1", "fs:a.txt"], label="B"))
    assert scene.card_by_id("g1").members == ("n2", "p1")
    assert scene.card_by_id("g2").members == ("n1", "fs:a.txt")


# Choosing a group and one of its members groups the group, not the member twice.
def test_grouping_a_group_with_its_own_member(canvas):
    scene, dispatcher = canvas
    dispatcher.dispatch(cmd("group_placements", group_id="g1", placement_ids=["n1", "n2"], label="A"))
    dispatcher.dispatch(cmd("group_placements", group_id="g2", placement_ids=["g1", "n1", "p1"], label="B"))
    assert scene.card_by_id("g2").members == ("g1", "p1")
    assert scene.card_by_id("g1").members == ("n1", "n2")


# Folding puts the small card where the frame was; ungrouping frees the members.
def test_fold_and_ungroup(canvas):
    scene, dispatcher = canvas
    dispatcher.dispatch(cmd("group_placements", group_id="g1", placement_ids=["n1", "n2"], label="A"))
    corner = scene.effective_position("g1")
    dispatcher.dispatch(cmd("set_collapsed", placement_id="g1", collapsed=True))
    assert scene.effective_position("g1") == corner
    assert [p.card.placement_id for p in scene.layout()] == ["fs:a.txt", "p1", "g1"]
    dispatcher.dispatch(cmd("ungroup", placement_id="g1"))
    assert scene.find_card("g1") is None
    assert len(scene.layout()) == 4


# A folded group that was moved unfolds in its new place.
def test_folded_group_moves_with_its_members(canvas):
    scene, dispatcher = canvas
    dispatcher.dispatch(cmd("group_placements", group_id="g1", placement_ids=["n1", "n2"], label="A"))
    dispatcher.dispatch(cmd("set_collapsed", placement_id="g1", collapsed=True))
    dispatcher.dispatch(cmd("move_placement", placement_id="g1", dx=0, dy=100))
    folded_at = scene.effective_position("g1")
    dispatcher.dispatch(cmd("set_collapsed", placement_id="g1", collapsed=False))
    assert scene.effective_position("g1") == folded_at
    assert scene.card_by_id("n1").y == 100


# Removing a group removes only the frame.
def test_removing_a_group_keeps_what_was_inside(canvas):
    scene, dispatcher = canvas
    dispatcher.dispatch(cmd("group_placements", group_id="g1", placement_ids=["n1", "fs:a.txt"], label="A"))
    assert dispatcher.dispatch(cmd("remove_placements", placement_ids=["g1"])).ok
    assert scene.find_card("g1") is None and scene.find_card("n1") and scene.find_card("fs:a.txt")


# Removing the last member also removes the empty frame.
def test_empty_groups_disappear(canvas):
    scene, dispatcher = canvas
    dispatcher.dispatch(cmd("group_placements", group_id="g1", placement_ids=["n1", "n2"], label="A"))
    dispatcher.dispatch(cmd("remove_placements", placement_ids=["n1", "n2"]))
    assert scene.find_card("g1") is None
    dispatcher.undo()
    assert scene.card_by_id("g1").members == ("n1", "n2")
