"""Making a look of one's own in the real window."""

from workspace_shell_dpg.own_looks import read_looks


# The dialog describes the look, it is shown at once, and the menu offers it from then on.
def test_new_look(shell, world):
    shell.choose(90, 90, "New look…")
    shell.wait_for_editor()
    shell.key("ctrl+a")
    shell.type("name = Mine")
    shell.key("Return")
    shell.type("command = touch was-here; echo answer")
    shell.press("Keep and run")
    shell.wait_for(lambda: (world / "was-here").exists(), "the command to run")
    shell.wait_for(lambda: (shell.saved_card("alpha.txt") or {}).get("look", {}).get("name") == "Mine", "the saved look")
    assert [one.name for one in read_looks()] == ["Mine"]
    shell.click(90, 90, button=3)
    shell.wait_for(lambda: shell.sees("Run this look"), "the menu of the look")
