"""Commands and answers in the real window."""

from harness import ShellWindow


# Read the one command card that was saved, or None.
def saved_command(shell):
    return next((one for one in (shell.saved() or {}).get("cards", ()) if one["kind"] == "command"), None)


# Type a command, run it, answer it with a double-click, and change it afterwards.
def test_a_command_from_start_to_end(screen, world):
    shell = ShellWindow(screen, world)
    place = (500, 450)
    shell.choose(*place, "Add command…")
    shell.wait_for_editor()
    shell.key("Return")
    shell.wait_for(lambda: shell.sees("Type a command"), "the hint")
    shell.type("read name; echo $name > answer")
    shell.key("Return")
    card = shell.wait_for(lambda: saved_command(shell), "the command to be saved")
    assert card["note_text"] == "read name; echo $name > answer" and not (world / "answer").exists()
    middle = (card["x"] + card["w"] / 2, card["y"] + card["h"] / 2)
    shell.choose(*middle, "Run")
    shell.click(*middle, button=3)
    shell.wait_for(lambda: shell.widget(text="Send a line…"), "the menu of a running command")
    shell.key("Escape")
    shell.wait_for(lambda: not shell.widget(text="Send a line…"), "the menu to close")
    shell.double_click(*middle)
    shell.wait_for_editor()
    shell.type("Ada")
    shell.key("Return")
    shell.wait_for(lambda: (world / "answer").exists() and (world / "answer").read_text() == "Ada\n", "the answer")
    # Now that it has ended, a double-click changes the command.
    shell.click(*middle, button=3)
    shell.press("Edit command…")
    shell.wait_for_editor()
    shell.key("ctrl+a")
    shell.type("echo two")
    shell.key("Return")
    shell.wait_for(lambda: saved_command(shell)["note_text"] == "echo two", "the new words")
    shell.close()
