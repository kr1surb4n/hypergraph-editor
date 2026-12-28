"""Relations between two canvases in real windows."""

import json

from harness import ShellWindow, VirtualScreen

# The cards lie in name order: alpha.txt, beta.md / other, red.png.
ALPHA, OTHER = (70, 70), (70, 170)


# Read the relations that the library of a folder holds.
def joined(folder):
    path = folder / ".canvas" / "hypergraph.json"
    return json.loads(path.read_text())["edges"] if path.exists() else []


# R on a card, into the folder, R on the other card, a word. The tag leads back, and Ctrl+Z takes all back.
def test_in_one_window(shell, world):
    shell.click(*ALPHA)
    shell.key("r")
    shell.wait_for(lambda: shell.sees("“alpha.txt” waits to be related"), "the line at the bottom")
    shell.double_click(*OTHER)
    shell.wait_for(lambda: shell.sees("“alpha.txt” waits to be related"), "the line on the other canvas")
    shell.click(*ALPHA)
    shell.key("r")
    shell.wait_for(lambda: shell.sees("world/alpha.txt  —  … ?  →  inner.txt"), "the question")
    shell.wait_for_editor()
    shell.type("explains")
    shell.key("Return")
    (relation,) = shell.wait_for(lambda: joined(world), "the relation")
    assert relation["label"] == "explains" and relation["joins"][0] == "fs:alpha.txt"
    shell.wait_for(lambda: shell.sees("Related. It is kept in “world”"), "the answer")
    # The tag lies to the right of the card. A click goes back to the first canvas.
    shell.click(250, 90)
    shell.wait_for(lambda: shell.sees("4 cards · 1 relation · 1 selected"), "the first canvas")
    # Undo ends where the canvas is left, as always.
    shell.key("ctrl+z")
    shell.wait_for(lambda: shell.sees("Nothing to undo"), "the answer")
    assert joined(world)


# Two windows, two programs: begin in one, finish in the other, change it, take it back.
def test_in_two_windows(shell, world):
    deep, other_screen = world / "other" / "deep", VirtualScreen()
    deep.mkdir()
    (deep / "inner.txt").write_text("deep words")
    try:
        other = ShellWindow(other_screen, deep)
        shell.choose(*ALPHA, "Relate with something on another canvas…")
        other.wait_for(lambda: other.sees("“alpha.txt” waits to be related"), "the news in the other window")
        other.choose(*ALPHA, "Relate “alpha.txt” with this…")
        other.wait_for_editor()
        other.press("explains")
        shell.wait_for(lambda: shell.sees("4 cards · 1 relation"), "the tag in the first window")
        assert not shell.sees("waits to be related")
        other.choose(250, 90, "Turn around")
        shell.wait_for(lambda: joined(world)[0]["joins"][1] == "fs:alpha.txt", "the other direction")
        other.choose(250, 90, "Remove this relation")
        shell.wait_for(lambda: not joined(world) and not shell.sees("1 relation"), "the removal")
        other.key("ctrl+z")
        shell.wait_for(lambda: joined(world) and shell.sees("1 relation"), "the undo")
        other.close()
    finally:
        other_screen.close()


# Esc ends the waiting, here and in the other window.
def test_escape(shell):
    shell.click(*ALPHA)
    shell.key("r")
    shell.wait_for(lambda: shell.sees("waits to be related"), "the waiting")
    shell.key("Escape")
    shell.wait_for(lambda: shell.sees("Nothing waits"), "the end")
