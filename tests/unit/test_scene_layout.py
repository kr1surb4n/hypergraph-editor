"""What is on the canvas, where, and in which order, including groups that fold."""

from workspace_shell_dpg.camera import Camera
from workspace_shell_dpg.hittest import hit_test, hit_test_resize_handle
from workspace_shell_dpg.scene import GROUP_PAD, GROUP_TITLE_H, Scene, SceneCard


# Build a small note card.
def note(name, x=0, y=0, **more):
    return SceneCard(name, x=x, y=y, w=100, h=50, kind="note", **more)


# Build a group around the named cards.
def group(name, *members, collapsed=False, **more):
    return SceneCard(name, x=900, y=900, w=180, h=80, kind="group", members=tuple(members), collapsed=collapsed, **more)


# List the ids in the order they are drawn.
def drawn(scene):
    return [placed.card.placement_id for placed in scene.layout()]


# A hidden card is neither drawn nor clickable, but it is still there.
def test_hidden_card_is_kept_but_not_shown():
    scene = Scene(cards=[note("a", hidden=True), note("b", x=300)])
    assert drawn(scene) == ["b"]
    assert hit_test(scene, Camera(), 10, 10) is None
    assert scene.find_card("a") is not None


# An open group wraps its members and sits behind them.
def test_open_group_wraps_its_members():
    scene = Scene(cards=[note("a", 100, 100), note("b", 300, 200), group("g", "a", "b")])
    assert drawn(scene) == ["g", "a", "b"]
    placed = scene.layout()[0]
    assert (placed.x, placed.y) == (100 - GROUP_PAD, 100 - GROUP_PAD - GROUP_TITLE_H)
    assert (placed.x + placed.w, placed.y + placed.h) == (400 + GROUP_PAD, 250 + GROUP_PAD)
    # A click on a member hits the member; a click between them hits the group.
    assert hit_test(scene, Camera(), 110, 110) == "a"
    assert hit_test(scene, Camera(), 250, 160) == "g"


# A folded group shows one card and hides everything inside, also groups in groups.
def test_folded_group_hides_all_inside():
    scene = Scene(cards=[note("a"), note("b", 200), note("c", 600), group("in", "a"), group("out", "in", "b", collapsed=True)])
    assert drawn(scene) == ["c", "out"]
    placed = scene.layout()[1]
    assert (placed.x, placed.y, placed.w, placed.h) == (900, 900, 180, 80)


# An outer group is drawn behind an inner one, whatever order they were made in.
def test_nested_groups_draw_outside_in():
    scene = Scene(cards=[note("a", 100, 100), group("in", "a"), note("b", 500, 100), group("out", "in", "b")])
    assert drawn(scene)[:2] == ["out", "in"]


# While a group is dragged its frame moves with the members.
def test_group_frame_follows_the_drag_preview():
    scene = Scene(cards=[note("a", 100, 100), group("g", "a")])
    before = scene.effective_position("g")
    for name in scene.with_members(["g"]):
        scene.set_drag_preview(name, 40, 5)
    assert scene.effective_position("g") == (before[0] + 40, before[1] + 5)


# Members that no longer exist do not break the frame.
def test_group_survives_missing_members():
    scene = Scene(cards=[note("a", 100, 100), group("g", "a", "gone"), group("empty", "gone")])
    assert scene.effective_position("g") == (100 - GROUP_PAD, 100 - GROUP_PAD - GROUP_TITLE_H)
    assert scene.effective_position("empty") == (900, 900)


# An open group takes its size from its members, so it has no handle.
def test_open_group_has_no_resize_handle():
    scene = Scene(cards=[note("a", 100, 100), group("g", "a")])
    x, y, w, h = scene.bounds("g")
    assert hit_test_resize_handle(scene, Camera(), x + w - 2, y + h - 2) is None


# A new card finds room to the right of whatever is in its way.
def test_free_spot_avoids_other_cards():
    scene = Scene(cards=[note("a", 0, 0), note("b", 150, 30), note("low", 0, 500)])
    x, y = scene.free_spot(20, 10, 100, 50)
    assert y == 10 and x >= 250
    assert scene.free_spot(0, 200, 100, 50) == (0, 200)


# A file that appears later is put below what is already arranged, not on top of it.
def test_new_file_does_not_cover_arranged_cards(tmp_path):
    from workspace_shell_dpg.folder_scene import build_folder_scene

    (tmp_path / "a.txt").write_text("a")
    arranged = build_folder_scene(tmp_path)
    arranged.cards[0].h = 400
    arranged.cards.append(note("mine", 50, 500))
    (tmp_path / "b.txt").write_text("b")
    placed = {p.card.placement_id: p for p in build_folder_scene(tmp_path, arranged).layout()}
    assert placed["fs:b.txt"].y >= placed["mine"].y + placed["mine"].h
