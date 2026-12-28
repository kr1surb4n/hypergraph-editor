"""Editing a text file in the real window, with a real keyboard and mouse."""

import shutil
import subprocess
import time

import pytest


# Without this tool there are no Polish keys on the virtual keyboard.
@pytest.mark.skipif(shutil.which("setxkbmap") is None, reason="needs setxkbmap")
# Open a file with a double-click, type, save with Ctrl+S, and take it back on the canvas.
def test_edit_and_save(shell, world):
    path = world / "alpha.txt"
    shell.double_click(90, 90)
    shell.wait_for(lambda: shell.sees("alpha.txt · line 1 of 2"), "the text")
    # Fast typing, Polish letters, Enter and Tab arrive in order. xdotool has no Enter among its letters.
    subprocess.run(["setxkbmap", "pl"], env=shell.env, check=True)
    shell.type("zażółć {x} fast typing")
    shell.key("Return")
    shell.type("ab\tq")
    shell.key("BackSpace")
    shell.key("Left")
    shell.type("Z")
    shell.wait_for(lambda: shell.sees("line 2 of 3") and shell.sees("unsaved"), "the typed text")
    assert path.read_text() == "alpha text\n"
    shell.key("ctrl+s")
    shell.wait_for(lambda: path.read_text() == "zażółć {x} fast typing\nabZ\talpha text\n", "the saved file")
    # Selecting, cutting and pasting with the keys, and undo.
    shell.key("ctrl+Home")
    shell.key("shift+End")
    shell.key("ctrl+x")
    shell.key("ctrl+End")
    shell.key("ctrl+v")
    shell.key("ctrl+v")
    shell.type("!")
    shell.key("ctrl+s")
    shell.wait_for(lambda: path.read_text() == "\nabZ\talpha text\n" + "zażółć {x} fast typing" * 2 + "!", "the pasted words")
    shell.key("ctrl+z")
    shell.key("ctrl+z")
    shell.key("ctrl+s")
    shell.wait_for(lambda: path.read_text().endswith("text\nzażółć {x} fast typing"), "the step back")
    # Letters of the canvas mean nothing here, and Esc leads back to it.
    shell.key("Escape")
    shell.wait_for(lambda: shell.sees("cards"), "the canvas")
    for _step in range(3):
        shell.key("ctrl+z")
    shell.wait_for(lambda: path.read_text() == "alpha text\n", "the first text")


# Leaving with unsaved words asks. Search finds, and the mouse puts the cursor.
def test_closing_asks(shell, world):
    path = world / "alpha.txt"
    shell.choose(90, 90, "Edit text")
    shell.wait_for(lambda: shell.sees("alpha.txt · line 1"), "the text")
    shell.key("ctrl+f")
    shell.type("text")
    shell.wait_for(lambda: shell.sees("column 11") and shell.sees("4 selected"), "the found word")
    shell.key("Escape")
    shell.type("words")
    shell.wait_for(lambda: shell.sees("unsaved"), "the change")
    shell.key("Escape")
    shell.wait_for(lambda: shell.sees("Go on writing"), "the question")
    shell.press("Go on writing")
    shell.wait_for(lambda: not shell.sees("Go on writing"), "the question to go")
    time.sleep(0.2)
    shell.type("!")
    shell.key("Escape")
    shell.wait_for(lambda: shell.sees("Throw away"), "the question again")
    shell.press("Save and close")
    shell.wait_for(lambda: path.read_text() == "alpha words!\n", "the saved file")
    shell.wait_for(lambda: shell.sees("Undo") and shell.sees("Graph"), "the canvas")


# A window that is closed in the middle of typing keeps the words for the next time.
def test_closing_the_window(screen, world):
    from harness import ShellWindow

    first = ShellWindow(screen, world)
    first.double_click(90, 90)
    first.wait_for(lambda: first.sees("alpha.txt · line 1"), "the text")
    first.type("precious ")
    first.wait_for(lambda: first.sees("unsaved"), "the change")
    first.close()
    assert (world / "alpha.txt").read_text() == "alpha text\n"
    second = ShellWindow(screen, world)
    second.double_click(90, 90)
    second.wait_for(lambda: second.sees("your unsaved text"), "the draft")
    second.key("ctrl+s")
    second.wait_for(lambda: (world / "alpha.txt").read_text() == "precious alpha text\n", "the saved draft")
    second.close()


# Code has colours and helps with indenting. Tab stays in the text, and the button leads to plain text.
def test_code(screen, world):
    from harness import ShellWindow

    path = world / "alpha.py"
    (world / "alpha.txt").rename(path)
    path.write_text("import os\n")
    shell = ShellWindow(screen, world)
    shell.double_click(90, 90)
    shell.wait_for(lambda: shell.sees("alpha.py · line 1 of 2") and shell.sees("Python"), "the code")

    # Say whether the colour of keywords is somewhere on the screen.
    def coloured():
        return any(abs(r - 214) < 12 and abs(g - 150) < 12 and abs(b - 220) < 12 for _count, (r, g, b) in shell.picture().convert("RGB").getcolors(1 << 24))

    shell.wait_for(coloured, "the colours")
    shell.key("ctrl+End")
    shell.type("def f():")
    shell.key("Return")
    shell.type("if x:")
    shell.key("Return")
    shell.type("pass")
    shell.key("shift+Up")
    shell.key("shift+Tab")
    shell.key("ctrl+End")
    shell.type("\ty")
    shell.key("ctrl+s")
    shell.wait_for(lambda: path.read_text() == "import os\ndef f():\nif x:\n    pass    y", "the saved code")
    shell.press("Plain")
    shell.wait_for(lambda: not coloured() and shell.sees("Code"), "the plain text")
    shell.close()


# Every button above the text works with the mouse, and typing goes on after each of them.
def test_buttons_of_the_text(shell, world):
    path = world / "alpha.txt"
    shell.double_click(90, 90)
    shell.wait_for(lambda: shell.sees("alpha.txt · line 1"), "the text")
    shell.type("ab ")
    shell.press("Undo")
    shell.wait_for(lambda: shell.sees("· saved"), "the text as it was")
    shell.press("Redo")
    shell.wait_for(lambda: shell.sees("unsaved"), "the change again")
    shell.type("cd ")
    shell.press("Save")
    shell.wait_for(lambda: path.read_text() == "ab cd alpha text\n", "the saved text")
    shell.press("Code")
    shell.wait_for(lambda: shell.sees("no colours for this kind of file"), "the line numbers")
    shell.press("Find")
    shell.type("text")
    shell.wait_for(lambda: shell.sees("4 selected"), "the found word")
    shell.press("Close")
    shell.wait_for(lambda: shell.widget(alias="text_redo") is None, "the canvas")
