"""Ctrl + and Ctrl - in the real window."""

import pytest


# Each way to press plus and minus works on the selected card, and Ctrl 0 goes back.
def test_the_keys(shell):
    shell.click(100, 90)
    shell.wait_for(lambda: shell.sees("1 selected"), "the card to be chosen")

    # Read the saved size of the letters.
    def letters():
        return (shell.saved_card("alpha.txt") or {}).get("letters", 1.0)

    for keys, wanted in (("ctrl+equal", 1.25), ("ctrl+KP_Add", 1.5625), ("ctrl+shift+equal", 1.953), ("ctrl+minus", 1.5625), ("ctrl+KP_Subtract", 1.25)):
        shell.key(keys)
        shell.wait_for(lambda: letters() == pytest.approx(wanted, abs=0.01), f"{keys} to change the letters")
    assert shell.sees("letters 125%")
    shell.key("ctrl+0")
    shell.wait_for(lambda: letters() == 1.0, "the normal size")


# The menu does the same.
def test_the_menu(shell):
    shell.choose(100, 90, "Letters …")
    shell.press("Bigger   Ctrl +")
    shell.wait_for(lambda: (shell.saved_card("alpha.txt") or {}).get("letters") == pytest.approx(1.25), "bigger letters")
