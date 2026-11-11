from workspace_shell_dpg.camera import Camera
from workspace_shell_dpg.hittest import RESIZE_HANDLE_PX, hit_test, hit_test_resize_handle
from workspace_shell_dpg.scene import Scene, SceneCard


# Check that a screen point inside a card's world bounds returns that card's id.
def test_hit_test_returns_card_when_point_is_inside():
    scene = Scene(cards=[SceneCard(placement_id="a", x=10, y=10, w=100, h=50)])
    camera = Camera()

    assert hit_test(scene, camera, screen_x=20, screen_y=20) == "a"


# Check that a screen point outside every card returns nothing.
def test_hit_test_returns_none_when_point_is_outside():
    scene = Scene(cards=[SceneCard(placement_id="a", x=10, y=10, w=100, h=50)])
    camera = Camera()

    assert hit_test(scene, camera, screen_x=200, screen_y=200) is None


# Check that when cards overlap, the topmost card wins (last card in the scene is on top).
def test_hit_test_returns_topmost_card_when_cards_overlap():
    scene = Scene(
        cards=[
            SceneCard(placement_id="bottom", x=0, y=0, w=100, h=100),
            SceneCard(placement_id="top", x=50, y=50, w=100, h=100),
        ]
    )
    camera = Camera()

    assert hit_test(scene, camera, screen_x=60, screen_y=60) == "top"


# Check that the default resize handle is a small screen-space square at the bottom-right corner.
def test_resize_handle_constant_is_a_usable_screen_size():
    assert RESIZE_HANDLE_PX == 16


# Check that a point in the bottom-right corner of a card hits its resize handle.
def test_hit_test_resize_handle_returns_card_in_bottom_right_corner():
    scene = Scene(cards=[SceneCard(placement_id="n1", x=10, y=10, w=160, h=80)])
    camera = Camera()
    # inside bottom-right corner (screen == world at zoom 1, pan 0)
    assert hit_test_resize_handle(scene, camera, screen_x=168, screen_y=88) == "n1"


# Check that a point inside the card body but away from the corner does not hit the handle.
def test_hit_test_resize_handle_returns_none_inside_body_away_from_corner():
    scene = Scene(cards=[SceneCard(placement_id="n1", x=10, y=10, w=160, h=80)])
    camera = Camera()
    assert hit_test_resize_handle(scene, camera, screen_x=40, screen_y=40) is None


# Check that the handle belongs to the topmost card when both handles contain the point.
def test_hit_test_resize_handle_respects_topmost_card():
    scene = Scene(
        cards=[
            SceneCard(placement_id="bottom", x=0, y=0, w=200, h=200),
            SceneCard(placement_id="top", x=10, y=10, w=200, h=200),
        ]
    )
    camera = Camera()
    # Both handles span this point (bottom 184-200, top 194-210), so only topmost-first works.
    assert hit_test_resize_handle(scene, camera, screen_x=195, screen_y=195) == "top"


# Check that a hidden lower card's handle cannot win when a higher card body covers it.
def test_hit_test_resize_handle_ignores_handle_of_occluded_card():
    scene = Scene(
        cards=[
            SceneCard(placement_id="bottom", x=0, y=0, w=200, h=200),
            SceneCard(placement_id="top", x=100, y=100, w=200, h=200),
        ]
    )
    camera = Camera()
    # The point is in the bottom card's handle but under the top card's body, away from its handle.
    assert hit_test_resize_handle(scene, camera, screen_x=195, screen_y=195) is None


# Check that the handle is measured in screen space, so zoom and pan move it with the card.
def test_hit_test_resize_handle_follows_camera_zoom_and_pan():
    scene = Scene(cards=[SceneCard(placement_id="n1", x=10, y=10, w=160, h=80)])
    camera = Camera(pan_x=100, pan_y=50, zoom=2)

    # Card screen rect runs from (120, 70) to (440, 230); the handle is the last 16 px.
    assert hit_test_resize_handle(scene, camera, screen_x=435, screen_y=225) == "n1"
    assert hit_test_resize_handle(scene, camera, screen_x=200, screen_y=150) is None


# Check that an active resize preview moves the handle with the previewed corner.
def test_hit_test_resize_handle_uses_effective_size_from_resize_preview():
    scene = Scene(cards=[SceneCard(placement_id="n1", x=10, y=10, w=160, h=80)])
    camera = Camera()
    scene.set_resize_preview("n1", dw=40, dh=30)

    # The previewed corner sits at (210, 120), so the old corner is no longer a handle hit.
    assert hit_test_resize_handle(scene, camera, screen_x=205, screen_y=115) == "n1"
    assert hit_test_resize_handle(scene, camera, screen_x=168, screen_y=88) is None


# Check that an active drag preview moves the handle with the previewed position.
def test_hit_test_resize_handle_uses_effective_position_from_drag_preview():
    scene = Scene(cards=[SceneCard(placement_id="n1", x=10, y=10, w=160, h=80)])
    camera = Camera()
    scene.set_drag_preview("n1", dx=100, dy=0)

    assert hit_test_resize_handle(scene, camera, screen_x=268, screen_y=88) == "n1"
    assert hit_test_resize_handle(scene, camera, screen_x=168, screen_y=88) is None


# Check that at the 120x80 minimum size the corner is both a body hit and a handle hit.
def test_minimum_card_corner_is_both_body_and_handle_hit():
    scene = Scene(cards=[SceneCard(placement_id="n1", x=10, y=10, w=120, h=80)])
    camera = Camera()

    # Callers must check the handle first so this shared corner starts a resize, not a move.
    assert hit_test(scene, camera, screen_x=128, screen_y=88) == "n1"
    assert hit_test_resize_handle(scene, camera, screen_x=128, screen_y=88) == "n1"

