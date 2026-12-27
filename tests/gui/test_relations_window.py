"""Relations in the real window: write one, follow it, find it, and see it from the folder below."""


# Choose cards one after the other with Ctrl held.
def choose(shell, *places):
    shell.click(*places[0])
    shell._xdo("keydown", "ctrl")
    for place in places[1:]:
        shell.click(*place)
    shell._xdo("keyup", "ctrl")


# Relate the first two cards and wait until it is saved.
def relate(shell, word="explains it"):
    choose(shell, (70, 70), (70, 190))
    shell.key("r")
    shell.wait_for_editor()
    shell.type(word)
    shell.key("Return")
    return shell.wait_for(lambda: (shell.saved() or {}).get("relations"), "the relation")[0]


# Two clicks, R, a word and Enter make a relation; Ctrl+Z takes it back.
def test_write_and_undo(shell):
    record = relate(shell)
    assert record["label"] == "explains it" and len(record["ends"]) == 2
    shell.wait_for(lambda: shell.sees("1 relation"), "the count")
    shell.key("ctrl+z")
    shell.wait_for(lambda: shell.saved()["relations"] == [], "the undo")


# A suggested word needs no typing at all.
def test_a_suggested_word(shell):
    choose(shell, (70, 70), (70, 190))
    shell.press("Relate")
    shell.press("implements")
    shell.wait_for(lambda: [r["label"] for r in (shell.saved() or {}).get("relations", [])] == ["implements"], "the relation")


# The list finds a relation by a part of its words, and a click chooses it.
def test_find_in_the_list(shell):
    relate(shell)
    shell.key("Escape")
    shell.press("Relations")
    shell.wait_for_editor()
    shell.type("nothing like this")
    shell.wait_for(lambda: not shell.sees("— explains it →"), "the list to become empty")
    shell.key("ctrl+a")
    shell.type("expl")
    entry = shell.wait_for(lambda: next((w for w in shell.widgets() if "— explains it →" in w["text"]), None), "the entry")
    shell.press(entry["text"])
    shell.wait_for(lambda: shell.sees("1 selected"), "the relation to be chosen")
    # The chosen word is in the middle of the canvas now, and Delete removes it.
    shell.key("Delete")
    shell.wait_for(lambda: shell.saved()["relations"] == [], "the removal")
