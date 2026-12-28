"""What gets drawn: shapes and words as plain data, checked without a window."""

import pytest

from workspace_shell_dpg.drawing import Box, Picture, Words, draw_canvas
from workspace_shell_dpg.menu import add_note_command, set_portal_projection_command
from workspace_shell_dpg.menu import set_representation_command as look_as


# Collect all drawn words into one text.
def words(ops):
    return "\n".join(op.text for op in ops if isinstance(op, Words))


# Draw the whole canvas on a big enough screen.
def draw(session, w=2000, h=1500):
    return draw_canvas(session, w, h)


# Every card shows its name, whatever it is shown as.
def test_cards_always_show_their_name(session):
    for look in ("path_name", "preview", "properties", "fallback"):
        session.run(look_as("fs:a.txt", look))
        assert "a.txt" in words(draw(session)), look


# The preview shows the file's words.
def test_preview_shows_content(session):
    session.run(look_as("fs:a.txt", "preview"))
    assert "alpha" in words(draw(session))


# Zooming scales words and shapes alike, and lines break at the same places.
def test_text_keeps_its_shape_when_zooming(session):
    session.run(add_note_command(0, 600, placement_id="n", note_text="many small words that need several lines to fit in here"))
    near = [op for op in draw(session) if isinstance(op, Words) and op.y > 600]
    session.camera.zoom = 0.5
    far = [op for op in draw(session) if isinstance(op, Words) and op.y > 300]
    assert [op.text for op in near] == [op.text for op in far]
    assert far[0].size == pytest.approx(near[0].size / 2)


# Text too small to read is left out instead of becoming noise.
def test_unreadable_text_is_not_drawn(session):
    session.camera.zoom = 0.05
    assert words(draw(session)) == ""
    assert any(isinstance(op, Box) for op in draw(session))


# A very long name without spaces stays inside its card.
def test_long_names_stay_inside(session, world):
    (world / ("x" * 120 + ".txt")).write_text("")
    session.reload()
    from workspace_shell_dpg.text_layout import text_width

    for op in draw(session):
        if isinstance(op, Words) and "x" * 5 in op.text:
            assert text_width(op.text, op.size) <= 160


# Cards far off screen cost nothing.
def test_offscreen_cards_are_skipped(session):
    session.camera.pan_x = -100000
    assert draw(session) == []


# Inside an open portal everything stays within the frame, also when zoomed and moved.
@pytest.mark.parametrize("zoom", [0.5, 1.0, 3.0])
def test_open_portal_content_stays_in_the_frame(session, world, add_portal, zoom):
    for number in range(12):
        (world / "sub" / f"file{number}.txt").write_text("x")
    add_portal(session, "sub", x=100, y=400, w=300, h=200)
    session.run(set_portal_projection_command("p1", open=True, pan_x=-60, pan_y=-20, zoom=zoom))
    ops = draw(session)
    # Everything after the portal's own frame belongs to the portal.
    start = next(i for i, op in enumerate(ops) if isinstance(op, Box) and (op.x1, op.y1) == (100, 400))
    inside = [op for op in ops[start + 1 :]]
    assert len(inside) >= 3
    from workspace_shell_dpg.text_layout import text_width

    for op in inside:
        if isinstance(op, Words):
            assert op.x >= 100 and op.x + text_width(op.text, op.size) <= 401
            assert op.y >= 400 and op.y + op.size <= 600
        else:
            assert op.x1 >= 100 and op.x2 <= 400 and op.y1 >= 400 and op.y2 <= 600


# What is inside a portal shrinks together with the portal.
def test_portal_content_scales_with_the_canvas(session, add_portal):
    add_portal(session, "sub", x=100, y=400)
    session.run(set_portal_projection_command("p1", open=True))
    near = next(op for op in draw(session) if isinstance(op, Words) and "inner.txt" in op.text)
    session.camera.zoom = 0.7
    far = next(op for op in draw(session) if isinstance(op, Words) and "inner.txt" in op.text)
    assert far.size == pytest.approx(near.size * 0.7)


# A portal in a loop says so inside its frame.
def test_loop_is_explained_in_the_frame(session, add_portal):
    add_portal(session, ".")
    session.run(set_portal_projection_command("p1", open=True))
    assert "loop" in words(draw(session)).lower()


# Pictures cut by the frame show the matching part of the image, not a squeezed one.
def test_cut_picture_shows_the_matching_part():
    from workspace_shell_dpg.drawing import cut_picture

    whole = Picture("k", "pic", 0, 0, 100, 100, (0.0, 0.0, 1.0, 1.0))
    cut = cut_picture(whole, (50, 0, 200, 25))
    assert (cut.x1, cut.y1, cut.x2, cut.y2) == (50, 0, 100, 25)
    assert cut.uv == (0.5, 0.0, 1.0, 0.25)
    assert cut_picture(whole, (200, 200, 300, 300)) is None


# A portal named like its target says the name once.
def test_portal_title_does_not_repeat_itself(session, add_portal):
    card = add_portal(session, "sub")
    card.label = "sub"
    assert "→ sub" in [op.text for op in draw(session) if isinstance(op, Words)]


# Find the drawn line that holds these words.
def line(ops, text):
    return next(op for op in ops if isinstance(op, Words) and text in op.text)


# A bigger box shows more; the letters of its contents stay as they are.
def test_contents_keep_their_letters(session):
    session.run(look_as("fs:a.txt", "preview"))
    before = line(draw(session), "alpha").size
    card = session.scene.card_by_id("fs:a.txt")
    card.w, card.h = card.w * 3, card.h * 4
    assert line(draw(session), "alpha").size == before


# A card that is only a name: twice as high means twice the letters.
def test_a_name_follows_the_height(session):
    before = line(draw(session), "a.txt").size
    session.scene.card_by_id("fs:a.txt").h *= 2
    assert line(draw(session), "a.txt").size == pytest.approx(before * 2)


# Only wider changes no letters, but shows more of a name that was cut.
def test_width_uncovers_the_name(session):
    card = session.scene.card_by_id("fs:a.txt")
    card.label, card.h = "a rather long name for a file.txt", card.h * 2
    cut = line(draw(session), "a rat")
    assert cut.text.endswith("…")
    card.w *= 4
    whole = line(draw(session), "a rat")
    assert (whole.text, whole.size) == (card.label, cut.size)


# Above contents the title grows more slowly, so that a tall card is there for its contents.
def test_a_title_leaves_room_for_the_contents(session):
    session.run(look_as("fs:a.txt", "preview"))
    before = line(draw(session), "a.txt").size
    session.scene.card_by_id("fs:a.txt").h *= 4
    assert line(draw(session), "a.txt").size == pytest.approx(before * 2)


# A bigger note shows more words, not bigger ones.
def test_a_bigger_note_shows_more(session):
    session.run(add_note_command(0, 600, placement_id="n", w=180, h=120, note_text="many small words that need lines " * 9))
    small = [op for op in draw(session) if isinstance(op, Words) and op.y > 600]
    card = session.scene.card_by_id("n")
    card.h = 360
    big = [op for op in draw(session) if isinstance(op, Words) and op.y > 600]
    assert len(big) > len(small)
    assert big[0].size == small[0].size


# Zoomed far out, a name stays readable while its content goes away.
def test_names_stay_readable_when_zoomed_out(session):
    session.run(look_as("fs:a.txt", "preview"))
    session.camera.zoom = 0.3
    ops = draw(session)
    assert line(ops, "a.t").size >= 8
    assert "alpha" not in words(ops)


# A bigger name never lies on top of the content below it.
@pytest.mark.parametrize("zoom", [0.42, 0.5, 0.6, 1.0])
def test_name_and_content_do_not_overlap(session, zoom):
    from workspace_shell_dpg.text_layout import line_pitch

    session.run(look_as("fs:a.txt", "preview"))
    session.camera.zoom = zoom
    ops = draw(session)
    name = line(ops, "a.txt")
    if "alpha" in words(ops):
        assert name.y + line_pitch(name.size) - 2 <= line(ops, "alpha").y


# The name of a big group is big, and stays above its members.
def test_group_name_grows_with_the_group(session):
    from workspace_shell_dpg.menu import group_command

    session.scene.card_by_id("fs:sub").x, session.scene.card_by_id("fs:sub").y = 1400, 1000
    session.run(group_command(["fs:a.txt", "fs:sub"], group_id="g", label="Everything"))
    # The title rises above the first card, so bring it on screen.
    session.camera.pan_y = 200
    name = line(draw(session, 3000, 3000), "Everything")
    assert name.size > 30
    assert name.y + name.size <= 200 + min(session.scene.card_by_id(n).y for n in ("fs:a.txt", "fs:sub"))


# In a big portal the inside starts below its bigger name.
def test_portal_name_grows_with_the_portal(session, add_portal):
    add_portal(session, "sub", x=0, y=400, w=1260, h=900)
    session.run(set_portal_projection_command("p1", open=True))
    ops = draw(session)
    name = line(ops, "→ sub")
    assert name.size == pytest.approx(14 * 3**0.5)
    assert line(ops, "inner.txt").y >= name.y + name.size


# The corner square is as big on screen at every zoom, so it can always be seen and grabbed.
@pytest.mark.parametrize("zoom", [0.5, 1.0, 3.0])
def test_the_corner_square_keeps_its_size(session, zoom):
    from workspace_shell_dpg.drawing import SELECTED

    session.scene.card_by_id("fs:a.txt").selected = True
    session.camera.zoom = zoom
    square = next(op for op in draw(session) if isinstance(op, Box) and op.fill == SELECTED)
    assert (square.x2 - square.x1, square.y2 - square.y1) == pytest.approx((10, 10))


# On a card that is tiny on screen the square gets smaller, so that the card itself can still be dragged.
def test_the_corner_square_leaves_room_on_tiny_cards(session):
    from workspace_shell_dpg.hittest import hit_test_resize_handle

    card = session.scene.card_by_id("fs:a.txt")
    card.x, card.y, card.w, card.h = 0, 0, 160, 80
    session.camera.zoom = 0.2
    # On screen this card is 32 by 16.
    assert hit_test_resize_handle(session.scene, session.camera, 16, 8) is None
    assert hit_test_resize_handle(session.scene, session.camera, 30, 14) == "fs:a.txt"
