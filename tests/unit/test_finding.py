"""Finding a card by its name or its words."""

import pytest

from workspace_shell_dpg.menu import add_note_command, collapse_command, group_command, hide_command


# A canvas with two files and a note far away.
@pytest.fixture
def canvas(session):
    session.run(add_note_command(5000, 3000, placement_id="n", w=200, h=100, note_text="Buy seeds\nand a shovel"))
    return session


# Find the entries whose words contain a text.
def find(session, text):
    return [entry for entry in session.card_list() if text in entry[1]]


# Everything on the canvas is listed by name; a note is also found by words further down.
def test_what_is_found(canvas):
    assert [shown.split("   ")[0] for shown, _words, _place in canvas.card_list()] == ["a.txt", "Buy seeds", "sub"]
    ((shown, _words, place),) = find(canvas, "shovel")
    assert shown.startswith("Buy seeds") and place == "n"


# Going there chooses the card, puts it in the middle and comes close enough to read it.
def test_jump(canvas):
    canvas.camera.zoom = 0.1
    canvas.jump_to("n", 800, 600)
    assert canvas.scene.selected_ids() == ["n"] and canvas.camera.zoom == 1.0
    assert canvas.camera.world_to_screen(5100, 3050) == pytest.approx((400, 300))
    canvas.camera.zoom = 0.7
    canvas.jump_to("n", 800, 600)
    assert canvas.camera.zoom == 0.7


# A card in a folded group leads to the group; a hidden one explains itself.
def test_cards_out_of_sight(canvas):
    canvas.run(group_command(["n", "fs:a.txt"], group_id="g", label="Shop"))
    canvas.run(collapse_command("g", True))
    ((shown, _words, place),) = find(canvas, "shovel")
    assert "Shop" in shown and place == "g"
    canvas.run(hide_command(["fs:sub"]))
    ((shown, _words, place),) = find(canvas, "sub ")
    assert "hidden" in shown
    canvas.jump_to(place, 800, 600)
    assert "Show hidden" in canvas.message
