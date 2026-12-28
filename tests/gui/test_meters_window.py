"""Monitors in the real window."""


# Put a monitor on the canvas. It runs at once and can be shown in another way.
def test_add_a_monitor(shell):
    shell.choose(540, 300, "Add monitor…")
    shell.press("Memory")
    shell.wait_for(lambda: shell.sees("1 running"), "the monitor to run")

    # Read the saved card of the monitor.
    def saved():
        return next((one for one in (shell.saved() or {}).get("cards", ()) if one["label"] == "Memory"), None)

    assert shell.wait_for(saved, "the card")["representation_id"] == "number"
    shell.choose(600, 380, "Bars")
    shell.wait_for(lambda: saved()["representation_id"] == "bars", "the other look")
    shell.choose(600, 380, "Stop")
    shell.wait_for(lambda: not shell.sees("1 running"), "the end")
