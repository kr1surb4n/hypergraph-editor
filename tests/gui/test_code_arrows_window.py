"""The connections of code in the real window."""

from harness import ShellWindow


# Arrows come from the menu, and the analysis speaks of the code.
def test_code_arrows(screen, world):
    (world / "main.c").write_text('#include "tool.h"\n')
    (world / "tool.h").write_text("")
    window = ShellWindow(screen, world)
    window.choose(60, 500, "Show how the code is connected")
    window.wait_for(lambda: window.sees("1 arrow from the code"), "the arrow", 30)
    window.choose(60, 500, "Analyse the relations…")
    window.wait_for(lambda: window.sees("The code: 2 files (2 C) with 1 connection."), "the findings", 60)
    window.close()
