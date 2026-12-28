"""Writing rich notes directly on the card, in the real window."""

from harness import ShellWindow


# Give the words of the only note, as they are saved.
def words(shell):
    return next((card["note_text"] for card in (shell.saved() or {"cards": []})["cards"] if card["kind"] == "note"), None)


# A heading, bold words and a list are typed; a click beside the card saves; one Ctrl+Z takes it back.
def test_write_a_rich_note(shell):
    shell.choose(500, 300, "Add note")
    shell.wait_for_note()
    shell.type("# Plan")
    shell.key("Return")
    shell.type("buy ")
    shell.key("ctrl+b")
    shell.type("milk")
    shell.key("End")
    shell.key("Return")
    shell.type("- one")
    shell.key("Return")
    shell.type("two")
    shell.press("Tasks")
    shell.click(300, 500)
    shell.wait_for(lambda: words(shell) == "# Plan\nbuy **milk**\n- one\n- [ ] two", "the saved note")
    assert not shell.sees("Writing a note") and shell.sees("Relations")
    shell.key("ctrl+z")
    shell.wait_for(lambda: words(shell) == "New note", "the note as it was")


# A double-click puts the cursor at the clicked letter. The window saves what was typed when it closes.
def test_double_click_and_close(screen, world):
    shell = ShellWindow(screen, world)
    shell.choose(500, 300, "Add note")
    shell.wait_for_note()
    shell.type("abc")
    shell.key("Return")
    shell.type("def")
    shell.key("Escape")
    # Behind the last letter of the first line.
    shell.double_click(600, 316)
    shell.wait_for_note()
    shell.type("X")
    shell.close()
    again = ShellWindow(screen, world)
    assert words(again) == "abcX\ndef"
    again.close()


# Every button of the bar works with the mouse.
def test_buttons(shell):
    shell.choose(500, 300, "Add note")
    shell.wait_for_note()
    shell.type("word")
    for button, text in (("Bold", "**word**"), ("Undo", "word"), ("Redo", "**word**"), ("Bold", "word"), ("Italic", "*word*"), ("Italic", "word"), ("Strike", "~~word~~"), ("Strike", "word"),
                         ("Code", "`word`"), ("Code", "word"), ("Heading", "# word"), ("List", "- word"), ("Numbers", "1. word"), ("Quote", "> word"), ("Tasks", "- [ ] word"), ("Link", "- [ ] word[]()")):
        shell.press(button)
        shell.key("ctrl+s")
        shell.wait_for(lambda: words(shell) == text, f"{button}: {text}")
