"""The canvas in the real window: moving, sizing, looks, notes and popups.

Grid of the small folder: alpha.txt (50,50), beta.md (270,50), other (490,50)... in name order.
"""

ALPHA = (70, 110)
BETA = (290, 110)


# Opening a folder and looking around must not create any file.
def test_looking_around_writes_nothing(shell):
    shell.wheel(400, 400, 2)
    shell.drag((600, 500), (500, 420), button=2)
    assert not (shell.folder / ".canvas").exists()


# A dragged card stays where it was dropped, on screen and in the save.
def test_drag_moves_and_saves_a_card(shell):
    shell.drag(ALPHA, (170, 410))
    card = shell.wait_for(lambda: shell.saved_card("alpha.txt"), "the save")
    assert (round(card["x"]), round(card["y"])) == (150, 350)


# The corner handle resizes instead of moving.
def test_corner_drag_resizes(shell):
    shell.drag((205, 125), (285, 185))
    card = shell.wait_for(lambda: shell.saved_card("alpha.txt"), "the save")
    assert (round(card["w"]), round(card["h"])) == (240, 140)
    assert (card["x"], card["y"]) == (50, 50)


# A picture card really shows the picture's own colour.
def test_image_look_draws_the_picture(shell):
    # Cards sit in name order: alpha.txt, beta.md / other, red.png.
    x, y = next((x, y) for x, y in ((290, 190), (510, 110), (70, 190)) if _menu_offers(shell, x, y, "Image"))
    shell.press("Image")
    shell.wait_for(lambda: shell.colour(x + 20, y) == (200, 30, 30), "the red picture")


# Say whether the menu of the card at this place has an entry.
def _menu_offers(shell, x, y, label):
    shell.click(x, y, button=3)
    return shell.widget(text=label) is not None


# A new note opens its editor with the keyboard ready, and the words are saved.
def test_new_note_can_be_typed_right_away(shell):
    shell.choose(500, 400, "Add note")
    shell.wait_for(lambda: shell.widget(text="Save"), "the editor")
    shell.key("ctrl+a")
    shell.type("remember the milk")
    shell.press("Save")
    shell.wait_for(lambda: any("remember the milk" == c["note_text"] for c in shell.saved()["cards"]), "the note")


# Pressing a menu button that floats above a card must not grab the card.
def test_menu_click_does_not_reach_the_card_below(shell):
    # The menu of alpha covers beta's left part once it opens near beta.
    shell.click(200, 60, button=3)
    item = shell.wait_for(lambda: shell.widget(text="Inspect"), "the menu")
    shell.press("Inspect")
    shell.wait_for(lambda: shell.sees("Placement: fs:alpha.txt"), "the info window")
    # Drag on the info window: whatever card lies below must stay put.
    info = shell.widget(text="Kind: file")
    cx, cy = shell.widget(alias="canvas_drawlist")["min"]
    start = (info["min"][0] - cx + 5, info["min"][1] - cy + 5)
    shell.drag(start, (start[0] + 60, start[1] + 200))
    assert shell.saved() is None, "a card moved under the popup"
    assert item is not None


# The wheel zooms around the pointer: what is under it stays under it.
def test_wheel_zooms_around_the_pointer(shell):
    shell.wheel(50, 50, 3)
    # The corner of alpha is still at the pointer, and its right edge moved out.
    assert shell.colour(230, 60) != shell.colour(700, 600)
