"""Unix links in the real window."""

import os


# Make a link to a file of another folder, and follow it by double-click.
def test_make_and_follow(shell, world):
    shell.choose(500, 400, "Add Unix link…")
    shell.wait_for_editor()
    # Something that does not exist is said at once.
    shell.type("nowhere")
    shell.key("Return")
    shell.wait_for(lambda: shell.sees("There is nothing at"), "the mistake to be named")
    shell.key("ctrl+a")
    shell.type("other/inner.txt")
    shell.key("Return")
    shell.wait_for(lambda: os.path.lexists(world / "inner.txt"), "the link on the disk")
    assert os.readlink(world / "inner.txt") == "other/inner.txt"
    shell.double_click(520, 420)
    # Its original lies on the other canvas, where alpha.txt is not.
    shell.key("ctrl+f")
    shell.wait_for(lambda: shell.sees("inner.txt   (file)") and not shell.sees("alpha.txt   (file)"), "the other canvas")


# Make a link from a card's menu.
def test_make_from_a_card(shell, world):
    shell.choose(60, 60, "Make Unix link…")
    shell.wait_for_editor()
    shell.key("ctrl+a")
    shell.type("again.txt")
    shell.key("Return")
    shell.wait_for(lambda: os.path.lexists(world / "again.txt"), "the link on the disk")
    assert os.readlink(world / "again.txt") == "alpha.txt"
