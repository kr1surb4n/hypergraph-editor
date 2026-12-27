"""Finding a card and opening another folder in the real window."""


# Ctrl+F, a few letters and Enter lead to the card.
def test_find_a_card(shell):
    shell.key("ctrl+f")
    shell.wait_for_editor()
    shell.type("bet")
    shell.wait_for(lambda: not shell.sees("alpha.txt   (file)"), "the list to get shorter")
    shell.key("Return")
    shell.wait_for(lambda: shell.sees("1 selected"), "the card to be chosen")
    # The found card is the chosen one: moving it up a level saves it.
    shell.key("bracketright")
    shell.wait_for(lambda: (shell.saved_card("beta.md") or {}).get("z") == 1, "the right card")


# Ctrl+O and one click open a folder of this canvas.
def test_open_a_folder(shell):
    shell.key("ctrl+o")
    shell.wait_for_editor()
    shell.press("other")
    shell.key("ctrl+f")
    shell.wait_for(lambda: shell.sees("inner.txt   (file)"), "the other folder")
