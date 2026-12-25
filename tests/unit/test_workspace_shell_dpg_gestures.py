from workspace_core.commands import CommandScope
from workspace_shell_dpg.camera import Camera
from workspace_shell_dpg.gestures import DragGesture, ResizeGesture
from workspace_shell_dpg.scene import Scene, SceneCard


# Check that ending a drag produces a reversible view-local move command with world deltas.
def test_drag_end_produces_view_local_move_command():
    scene = Scene(cards=[SceneCard(placement_id="p1", x=10, y=20, w=100, h=50)])
    camera = Camera(zoom=2.0)
    gesture = DragGesture(scene, camera, placement_id="p1", start_sx=0, start_sy=0)

    gesture.move(20, 10)

    assert scene.effective_position("p1") == (20.0, 25.0)
    cmd = gesture.end(20, 10)

    assert cmd is not None
    assert cmd.name == "move_placement"
    assert cmd.scope == CommandScope.VIEW_LOCAL
    assert cmd.reversible is True
    assert cmd.payload == {"placement_id": "p1", "placement_ids": ["p1"], "dx": 10.0, "dy": 5.0}
    assert scene.effective_position("p1") == (10.0, 20.0)


# Check that a click without movement does not produce a move command.
def test_click_without_drag_does_not_produce_move_command():
    scene = Scene(cards=[SceneCard(placement_id="p1", x=10, y=20, w=100, h=50)])
    camera = Camera()
    gesture = DragGesture(scene, camera, placement_id="p1", start_sx=5, start_sy=5)

    cmd = gesture.end(5, 5)

    assert cmd is None
    assert scene.effective_position("p1") == (10.0, 20.0)


# Check that ending a resize produces a reversible view-local resize command and clears the preview.
def test_resize_gesture_end_produces_resize_command_and_clears_preview():
    scene = Scene(cards=[SceneCard(placement_id="n1", x=10, y=20, w=160, h=80)])
    camera = Camera(zoom=2.0)
    gesture = ResizeGesture(scene, camera, placement_id="n1", start_sx=0, start_sy=0)

    gesture.move(40, 20)
    assert scene.effective_size("n1") == (180.0, 90.0)

    cmd = gesture.end(40, 20)
    assert cmd is not None
    assert cmd.name == "resize_placement"
    assert cmd.scope == CommandScope.VIEW_LOCAL
    assert cmd.reversible is True
    assert cmd.payload == {"placement_id": "n1", "w": 180.0, "h": 90.0}
    assert scene.effective_size("n1") == (160.0, 80.0)


# Check that dragging past the minimum clamps the preview to 120x80.
def test_resize_gesture_enforces_minimum_size():
    scene = Scene(cards=[SceneCard(placement_id="n1", x=0, y=0, w=160, h=100)])
    camera = Camera()
    gesture = ResizeGesture(scene, camera, placement_id="n1", start_sx=0, start_sy=0, min_w=120.0, min_h=80.0)

    gesture.move(-200, -200)
    assert scene.effective_size("n1") == (120.0, 80.0)


# Check that a resize gesture without a size change does not produce a command.
def test_resize_gesture_without_change_returns_none():
    scene = Scene(cards=[SceneCard(placement_id="n1", x=0, y=0, w=160, h=80)])
    camera = Camera()
    gesture = ResizeGesture(scene, camera, placement_id="n1", start_sx=5, start_sy=5)

    assert gesture.end(5, 5) is None
