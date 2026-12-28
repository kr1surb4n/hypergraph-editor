"""The list and the table in the real window."""

from test_relations_window import relate

# Where the first row begins and how high a row is; the window shows the titles above it.
from workspace_shell_dpg.rows import HEADER_H, ROW_H


# Give the middle of a row on the drawing area.
def row(number):
    return 200, HEADER_H + number * ROW_H + ROW_H / 2


# L shows the list, a note made there is saved below the cards, Down and Delete work, and C goes back.
def test_the_list(shell):
    relate(shell)
    shell.key("l")
    shell.wait_for(lambda: shell.sees("List · 4 things · 1 relation"), "the list")
    before = shell.saved()["cards"]
    shell.choose(500, 600, "Add note")
    shell.wait_for_editor()
    # The first words are offered; typing replaces them only when they are chosen.
    shell.key("ctrl+a")
    shell.type("zebra")
    shell.press("Save")
    note = shell.wait_for(lambda: [one for one in shell.saved()["cards"] if one.get("note_text") == "zebra"], "the note")[0]
    assert all(note["y"] >= card["y"] + card["h"] for card in before)
    shell.wait_for(lambda: shell.sees("5 things"), "the new row")
    # The relation is the last row, right below the note that is chosen now.
    shell.key("Down")
    shell.key("Delete")
    shell.wait_for(lambda: shell.sees("List · 5 things · 0 relations"), "the relation to go")
    shell.key("c")
    shell.wait_for(lambda: shell.sees("5 cards"), "the canvas")


# The table sorts by a click on a title, Shift+click takes several rows, and its button leads back.
def test_the_table(shell):
    shell.press("Table")
    shell.wait_for(lambda: shell.sees("Table · 4 things"), "the table")
    shell.click(30, HEADER_H / 2)
    shell.click(*row(0))
    shell._xdo("keydown", "shift")
    shell.click(*row(2))
    shell._xdo("keyup", "shift")
    shell.wait_for(lambda: shell.sees("3 selected"), "three rows")
    shell.key("ctrl+g")
    group = shell.wait_for(lambda: (shell.saved() or {}).get("groups"), "the group")[0]
    # Turned round, the last name comes first.
    names = sorted((card["placement_id"] for card in shell.saved()["cards"]), key=str.casefold, reverse=True)
    assert set(group["members"]) == set(names[:3])
    shell.press("Canvas")
    shell.wait_for(lambda: shell.sees("5 cards"), "the canvas")
