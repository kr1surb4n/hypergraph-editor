"""The canvas in the real window: moving, sizing, looks, notes and popups.

Places in the small folder: alpha.txt (50,50), beta.md (270,50), other (50,150), red.png (270,150).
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
    shell.choose(290, 190, "Image")
    shell.wait_for(lambda: shell.colour(340, 200) == (200, 30, 30), "the red picture")


# A new note opens its editor with the keyboard ready, and the words are saved.
def test_new_note_can_be_typed_right_away(shell):
    shell.choose(500, 400, "Add note")
    shell.wait_for_note()
    # Typing takes the place of the words that a new note has.
    shell.type("remember the milk")
    shell.key("Escape")
    shell.wait_for(lambda: any("remember the milk" == c["note_text"] for c in (shell.saved() or {"cards": []})["cards"]), "the note")


# A window floating above a card takes the mouse; the card below must not move.
def test_popup_shields_the_card_below(shell):
    # Make alpha.txt so big that the info window has to open above it.
    shell.drag((205, 125), (700, 600))
    big = shell.wait_for(lambda: shell.saved_card("alpha.txt"), "the big card")
    shell.choose(60, 400, "Inspect")
    info = shell.wait_for(lambda: shell.widget(text="Kind: file"), "the info window")
    corner = shell.widget(alias="canvas_drawlist")["min"]
    start = (info["min"][0] - corner[0] + 5, info["min"][1] - corner[1] + 5)
    assert big["x"] < start[0] < big["x"] + big["w"] and big["y"] < start[1] < big["y"] + big["h"]
    shell.drag(start, (start[0] + 60, start[1] - 100))
    shell.press("Close")
    # The next real change is saved together with whatever the drag did.
    shell.choose(720, 620, "Add note")
    shell.wait_for(lambda: len(shell.saved()["cards"]) == 5, "the note")
    after = shell.saved_card("alpha.txt")
    assert (after["x"], after["y"]) == (big["x"], big["y"])


# The wheel zooms around the pointer: what is under it stays under it.
def test_wheel_zooms_around_the_pointer(shell):
    empty = shell.colour(700, 600)
    assert shell.colour(230, 90) == empty
    # Pointing at the corner of alpha.txt, its right edge grows past where it was.
    shell.wheel(52, 52, 3)
    assert shell.colour(230, 90) != empty
    assert shell.colour(40, 40) == empty


# Ctrl+Z takes a move back and Ctrl+Y makes it again.
def test_undo_and_redo_with_the_keyboard(shell):
    shell.drag(ALPHA, (170, 410))
    shell.wait_for(lambda: shell.saved_card("alpha.txt")["x"] == 150 if shell.saved() else False, "the move")
    shell.key("ctrl+z")
    shell.wait_for(lambda: shell.saved_card("alpha.txt")["x"] == 50, "the undo")
    shell.key("ctrl+y")
    shell.wait_for(lambda: shell.saved_card("alpha.txt")["x"] == 150, "the redo")


# Delete removes a note but never a file.
def test_delete_key(shell):
    shell.click(*ALPHA)
    shell.key("Delete")
    shell.wait_for(lambda: shell.sees("locked"), "the reason")
    assert (shell.folder / "alpha.txt").exists()
    shell.choose(500, 400, "Add note")
    shell.wait_for_note()
    shell.press("Done")
    shell.click(510, 410)
    shell.key("Delete")
    shell.wait_for(lambda: shell.sees("4 cards"), "the note to go")


# While words are typed, Delete, Ctrl+Z and single letters belong to the words.
def test_keys_in_a_note_do_not_touch_the_canvas(shell):
    shell.choose(500, 400, "Add note")
    shell.wait_for_note()
    shell.key("ctrl+a")
    shell.key("Delete")
    shell.type("kept glt")
    shell.key("ctrl+z")
    shell.press("Done")
    shell.wait_for(lambda: shell.sees("5 cards"), "the note")


# Several cards are chosen with Ctrl, grouped, folded up and opened again.
def test_group_fold_and_unfold(shell):
    shell.click(*ALPHA)
    shell._xdo("keydown", "ctrl")
    shell.click(*BETA)
    shell._xdo("keyup", "ctrl")
    shell.wait_for(lambda: shell.sees("2 selected"), "both chosen")
    shell.key("ctrl+g")
    shell.wait_for(lambda: (shell.saved() or {}).get("groups"), "the group")
    # The title of the frame sits above the first card.
    shell.double_click(60, 20)
    shell.wait_for(lambda: shell.saved()["groups"][0]["collapsed"], "the fold")
    shell.wait_for(lambda: shell.sees("3 cards"), "the members to hide")
    shell.double_click(60, 30)
    shell.wait_for(lambda: not shell.saved()["groups"][0]["collapsed"], "the unfold")


# A hidden card can be brought back from the canvas menu.
def test_hide_and_show_again(shell):
    shell.choose(*ALPHA, "Hide")
    shell.wait_for(lambda: shell.sees("3 cards"), "the card to hide")
    shell.choose(600, 500, "Show 1 hidden")
    shell.wait_for(lambda: shell.sees("4 cards"), "the card to return")


# Closing right after a change still saves it.
def test_closing_saves_the_last_change(shell):
    shell.drag(ALPHA, (170, 410))
    shell.process.terminate()
    shell.process.wait(timeout=10)
    assert shell.saved_card("alpha.txt")["x"] == 150


# A menu asked for near the edge still fits on the window, sub-entries included.
def test_menu_fits_at_the_edge(shell):
    # Move alpha.txt to the lower right corner and ask there.
    shell.drag(ALPHA, (920, 600))
    shell.wait_for(lambda: shell.saved_card("alpha.txt")["x"] == 900 if shell.saved() else False, "the move")
    shell.click(940, 620, button=3)
    entry = shell.wait_for(lambda: shell.widget(text="Preview"), "the menu")
    last = shell.widget(text="Inspect")
    assert entry["min"][0] + entry["size"][0] <= 1024
    assert last["min"][1] + last["size"][1] <= 768


# The keys and the buttons move a covered card up and down the pile.
def test_levels_with_keys_and_buttons(shell):
    level = lambda: (shell.saved_card("alpha.txt") or {}).get("z", 0)
    # Lay beta.md over the right half of alpha.txt, then choose alpha.txt by its free left edge.
    shell.drag(BETA, (BETA[0] - 140, BETA[1]))
    shell.click(60, 110)
    shell.wait_for(lambda: shell.sees("level 0"), "the level in the status line")
    shell.key("bracketright")
    shell.wait_for(lambda: level() == 1, "one step up")
    shell.press("Up one")
    shell.wait_for(lambda: level() == 2, "a second step up")
    shell.press("Down one")
    shell.wait_for(lambda: level() == 1, "a step down")
    shell.key("shift+bracketleft")
    shell.wait_for(lambda: level() == -1, "the bottom")
    shell.key("shift+bracketleft")
    shell.wait_for(lambda: shell.sees("Already at the bottom"), "the explanation")


# Shift and a drag choose several cards; the group made of them proves which.
def test_rectangle_select(shell):
    shell._xdo("keydown", "shift")
    shell.drag((20, 20), (400, 100))
    shell._xdo("keyup", "shift")
    shell.wait_for(lambda: shell.sees("2 selected"), "the choice")
    shell.key("ctrl+g")
    groups = shell.wait_for(lambda: (shell.saved() or {}).get("groups"), "the group")
    assert groups[0]["members"] == ["fs:alpha.txt", "fs:beta.md"]


# A card leaves its group with the menu.
def test_take_out_of_a_group(shell):
    shell.click(*ALPHA)
    shell._xdo("keydown", "ctrl")
    shell.click(*BETA)
    shell._xdo("keyup", "ctrl")
    shell.key("ctrl+g")
    shell.wait_for(lambda: (shell.saved() or {}).get("groups"), "the group")
    shell.choose(*ALPHA, "Take out of “Group”")
    shell.wait_for(lambda: shell.saved()["groups"][0]["members"] == ["fs:beta.md"], "the card to leave")
