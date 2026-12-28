"""How relations look and how the pointer and the menu treat them."""

import pytest

from workspace_shell_dpg.drawing import Head, Line, Words, clip_line, draw_canvas
from workspace_shell_dpg.hittest import hit_test, hit_test_resize_handle, select_only, toggle_selection
from workspace_shell_dpg.interaction import LEFT, RIGHT, CanvasInput
from workspace_shell_dpg.menu import add_note_command, build_context_menu, build_relation_menu, hide_command, relate_command
from workspace_shell_dpg.relations import relation_size, relation_text, seen_box, statements_in


# A canvas with only three notes in a row: a and b are related.
@pytest.fixture
def notes(session):
    session.run(hide_command(["fs:a.txt", "fs:sub"]))
    for index, name in enumerate("abc"):
        session.run(add_note_command(100 + 300 * index, 100, placement_id=name, w=140, h=100, label=name, note_text=name))
    session.run(relate_command(["a", "b"], "implements"))
    return session


# Give the id of the only relation written here.
def relation_of(session):
    return next(card.placement_id for card in session.scene.cards if card.kind == "relation")


# Draw and keep only one sort of shape.
def shapes(session, sort):
    return [op for op in draw_canvas(session, 1000, 700) if isinstance(op, sort)]


# The arrow leaves the first card, points at the second, and carries its word.
def test_an_arrow_with_a_word(notes):
    (head,) = shapes(notes, Head)
    assert (head.x1, head.y1) == pytest.approx((400, 150))
    xs = [x for line in shapes(notes, Line) for x in (line.x1, line.x2)]
    assert (min(xs), max(xs)) == pytest.approx((240, 400))
    assert "implements" in [words.text for words in shapes(notes, Words)]


# With three cards the arrows go from the first one to all the others.
def test_three_ends(notes):
    notes.run(relate_command(["a", "b", "c"], "feeds"))
    assert len(shapes(notes, Line)) == 2 + 3
    assert len(shapes(notes, Head)) == 1 + 2


# A relation from above is paler and says where it comes from.
def test_from_above(notes, world):
    entry = statements_in(world.parent, notes.scene)[0]
    here = tuple((notes.folder, name) for name in ("a", "b"))
    entry = type(entry)("r", "explains", world.parent, here, ("a", "b"))
    notes._above = [entry]
    notes.run(add_note_command(900, 600, placement_id="z", note_text="z"))
    texts = [words.text for words in shapes(notes, Words)]
    assert f"explains · from {world.parent.name}" in texts
    alphas = {line.color[3] for line in shapes(notes, Line)}
    assert len(alphas) == 2 and max(alphas) == 255


# The word stays readable when zoomed out, and can be clicked where it is seen.
def test_the_word_stays_readable(notes):
    notes.camera.zoom = 0.4
    (word,) = [words for words in shapes(notes, Words) if words.text == "implements"]
    assert word.size >= 9
    assert hit_test(notes.scene, notes.camera, word.x + 1, word.y + 1) == relation_of(notes)


# An arrow is drawn also when its word is outside the window.
def test_the_word_is_off_screen(notes):
    notes.camera.pan_x = -330
    assert shapes(notes, Line)


# Lines are cut at the edge of what may be drawn on.
@pytest.mark.parametrize(
    "line, seen",
    [((-10, 5, 20, 5), (0, 5, 10, 5)), ((2, 2, 8, 8), (2, 2, 8, 8)), ((-5, -1, 15, -1), None), ((5, -10, 5, 30), (5, 0, 5, 10))],
)
def test_clip_line(line, seen):
    assert clip_line(line, (0, 0, 10, 10)) == (pytest.approx(seen) if seen else None)


# The word can be dragged, but there is no corner to pull.
def test_dragging_the_word(notes):
    name, pointer = relation_of(notes), CanvasInput(notes)
    x, y, w, h = notes.scene.bounds(name)
    assert hit_test_resize_handle(notes.scene, notes.camera, x + w - 2, y + h - 2) is None
    pointer.press(LEFT, x + w - 2, y + h - 2)
    pointer.move(x + w - 2, y + 80)
    pointer.release(LEFT, x + w - 2, y + 80 + h - 2)
    assert notes.scene.bounds(name)[:2] == pytest.approx((x, y + 80))


# A double-click on the word asks for a new one.
def test_double_click(notes):
    x, y, w, h = notes.scene.bounds(relation_of(notes))
    request = CanvasInput(notes).double_click(x + w / 2, y + h / 2)
    assert (request.kind, request.card.label) == ("rename", "implements")


# The order of choosing is remembered, because it decides the subject.
def test_order_of_choosing(notes):
    select_only(notes.scene, "c")
    toggle_selection(notes.scene, "a")
    toggle_selection(notes.scene, "b")
    assert notes.scene.selected_ids() == ["c", "a", "b"]
    toggle_selection(notes.scene, "a")
    toggle_selection(notes.scene, "a")
    assert notes.scene.selected_ids() == ["c", "b", "a"]


# The menu of a relation follows it, turns it and removes it.
def test_the_menu_of_a_relation(notes):
    card = notes.scene.card_by_id(relation_of(notes))
    menu = build_relation_menu(card, [("a", "Plan"), ("b", "Code")])
    assert [item.label for item in menu.items] == ["Go to Plan", "Go to Code", "Change the words…", "Turn around", "Hide", "Remove from canvas", "Kind of arrow…"]
    card.written_in = "/somewhere/project"
    assert [item.label for item in build_relation_menu(card, [("a", "Plan")]).items] == ["Go to Plan", "Go to project, where it was written", "Kind of arrow…"]


# The menu of a card offers its relations only when it has some.
def test_the_menu_of_a_card(notes):
    card = notes.scene.card_by_id("a")
    labels = lambda **more: [item.label for item in build_context_menu(card, notes.registry, **more).items]
    assert "Relations (2)…" in labels(relations=2)
    assert not any("Relations" in label for label in labels())
    assert "Relate 2 cards…" in labels(selected=["a", "b"])


# A click inside a portal means the card there, not the word of a relation above it.
def test_words_inside_a_portal_are_not_things(notes, add_portal, world):
    from workspace_shell_dpg.session import CanvasSession

    sub = CanvasSession(world / "sub")
    sub.run(add_note_command(300, 40, placement_id="n", note_text="n"))
    sub.run(relate_command(["fs:inner.txt", "n"], "x"))
    sub.flush()
    portal = add_portal(notes, "sub", x=100, y=300, w=600, h=350)
    from workspace_shell_dpg.menu import set_portal_projection_command

    notes.run(set_portal_projection_command("p1", open=True, zoom=1.0))
    look = notes.look_inside(portal)
    name = next(card.placement_id for card in look.scene.cards if card.kind == "relation")
    x, y, w, h = look.scene.bounds(name)
    from workspace_shell_dpg.portal_projection import portal_inner_rect

    left, top, _w, _h = portal_inner_rect(100, 300, 600, 350)
    request = CanvasInput(notes).press(RIGHT, left + x + w / 2, top + y + h / 2)
    assert request.inside is None


# A long phrase is cut on the arrow, so that it covers no cards; the list still shows all of it.
def test_long_words_are_cut(session):
    phrase = "is described in much more detail than anybody ever wanted by"
    session.run(add_note_command(600, 0, placement_id="n", note_text="n"))
    session.run(relate_command(["n", "fs:a.txt"], phrase))
    card = session.scene.cards[-1]
    assert card.label == phrase and phrase in session.relation_list()[0].sentence()
    assert relation_text(card).endswith("…") and len(relation_text(card)) == 40
    assert card.w == relation_size(relation_text(card))[0]


# Words grow to stay readable, but where nobody can read them they do not cover the cards.
def test_words_far_away_get_small():
    seen = lambda zoom: seen_box((0, 0, 100, 20), zoom)[2]
    assert seen(1.0) == 100 and seen(0.4) > 150
    assert seen(0.05) == 100


# In the graph the arrows run behind the cards, so they never cross out a name.
def test_arrows_run_behind_cards_in_the_graph(notes):
    notes.set_perspective("graph")
    shapes = draw_canvas(notes, 1000, 700)
    last_line = max(place for place, shape in enumerate(shapes) if isinstance(shape, (Line, Head)))
    first_name = min(place for place, shape in enumerate(shapes) if isinstance(shape, Words))
    assert last_line < first_name
