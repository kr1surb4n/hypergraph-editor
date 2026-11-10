from workspace_shell_dpg.camera import Camera
from workspace_shell_dpg.hittest import hit_test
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
