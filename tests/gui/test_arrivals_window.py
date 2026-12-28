"""Lines that become cards, in the real window."""


# One menu entry makes the group, Run fills it, and an arrived card says why it cannot be edited.
def test_lines_become_cards(shell, world):
    shell.choose(40, 280, "Add command…")
    shell.wait_for_editor()
    shell.type("seq 2")
    shell.key("Return")
    shell.wait_for(lambda: any(one["kind"] == "command" for one in (shell.saved() or {}).get("cards", ())), "the command")
    shell.choose(100, 380, "Turn its lines into cards")
    shell.wait_for(lambda: (shell.saved() or {}).get("relations"), "the group and its pipe")
    shell.choose(100, 380, "Run 2 connected cards")
    shell.wait_for(lambda: shell.sees("2 things and 0 relations"), "what arrived")
    shell.wait_for(lambda: sum("arrived" in one for one in shell.saved()["cards"]) == 2, "the saved cards")
    # The first card stands where the empty frame was, to the right of the command.
    shell.choose(530, 340, "Make it my own")
    shell.wait_for(lambda: sum("arrived" in one for one in shell.saved()["cards"]) == 1, "the card that was taken over")
