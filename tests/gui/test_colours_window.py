"""The colour of a card, chosen in the real menu."""


# The list of colours opens in the menu, and one is taken.
def test_colour(shell):
    shell.click(90, 90, button=3)
    shell.wait_for(lambda: shell.widget(text="Inspect"), "the menu")
    assert shell.widget(text="Red") is None
    shell.press("Colour …")
    shell.press("Red")
    shell.wait_for(lambda: (shell.saved_card("alpha.txt") or {}).get("color") == "#e85c5c" if shell.saved() else False, "the saved colour")


# At the lower edge the opened list stays inside the window.
def test_list_at_the_edge(shell):
    shell.drag((90, 90), (920, 600))
    shell.click(940, 620, button=3)
    shell.press("Colour …")
    shell.wait_for(lambda: (shell.widget(text="Inspect") or {"min": [0, 9999], "size": [0, 0]})["min"][1] + 20 <= 768, "the last entry in sight")
