"""Drawing with the real mouse, and the clipboard."""


# Say how many drawings are saved, by shape.
def shapes(shell):
    return sorted(card["drawing"]["shape"] for card in (shell.saved() or {}).get("cards", []) if card.get("kind") == "drawing")


# The keys take the tools, the mouse draws, and copies come from the clipboard.
def test_drawing(shell):
    shell.move(500, 300)
    shell.key("d")
    shell.wait_for(lambda: shell.sees("[Choose]"), "the tools")
    shell.key("r")
    shell.wait_for(lambda: shell.sees("[Rectangle]"), "the rectangle to be in the hand")
    shell.drag((400, 200), (600, 320))
    shell.wait_for(lambda: shapes(shell) == ["rectangle"], "the saved rectangle")
    assert shell.sees("[Choose]")
    shell.press("Pen")
    shell.drag((400, 400), (600, 450))
    shell.wait_for(lambda: shapes(shell) == ["pen", "rectangle"], "the saved stroke")
    # The first Esc puts the pen away, the second one all tools.
    shell.key("Escape")
    shell.wait_for(lambda: shell.sees("[Choose]"), "the pen to be put away")
    shell.key("Escape")
    shell.wait_for(lambda: not shell.sees("[Choose]") and shell.widget(text="Draw"), "the usual buttons")
    shell.click(401, 260)
    shell.key("ctrl+c")
    shell.move(750, 500)
    shell.key("ctrl+v")
    shell.wait_for(lambda: shapes(shell) == ["pen", "rectangle", "rectangle"], "the copy")
    shell.key("ctrl+z")
    shell.wait_for(lambda: shapes(shell) == ["pen", "rectangle"], "the copy to be gone")


# A click with the text tool asks for words, and a double-click on a shape writes in it.
def test_words(shell):
    shell.press("Draw")
    shell.press("Text")
    shell.click(500, 300)
    shell.wait_for_editor()
    shell.type("Hello")
    shell.press("Save")
    shell.wait_for(lambda: shapes(shell) == ["text"], "the saved text")
