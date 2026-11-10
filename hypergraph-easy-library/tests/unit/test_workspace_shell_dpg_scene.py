from workspace_shell_dpg.scene import Scene, SceneCard


# Check that a scene keeps committed card bounds unchanged while applying a drag preview offset.
def test_scene_holds_cards_and_preview_does_not_mutate_committed_bounds():
    card = SceneCard(placement_id="p1", x=10, y=20, w=100, h=50, label="note", kind="note")
    scene = Scene(cards=[card])

    scene.set_drag_preview("p1", dx=5, dy=7)

    assert card.x == 10 and card.y == 20
    assert scene.effective_position("p1") == (15, 27)
    assert scene.cards[0] is card
