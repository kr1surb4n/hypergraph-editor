"""The relations of another folder, live in the real window, and a change that goes back."""

from hypergraph_library import Edge, Library, Thing


# Show the relations of a folder with one click, turn one around there, and find that in the other folder's library.
def test_show_and_change(shell, world):
    library = Library(world / "other")
    library.change([Edge("r", "relation", "uses", ("n1", "n2"))], things=[Thing("n1", "note", "One"), Thing("n2", "note", "Two")])
    # The folder lies in the second row.
    shell.choose(100, 190, "Show its relations here, live")
    shell.wait_for(lambda: arrived(shell), "the relation")
    word = arrived(shell)
    ends = [shell.saved_card(name) for name in word["ends"]]
    middle = [sum(one[axis] + one[size] / 2 for one in ends) / 2 + word[axis] for axis, size in (("x", "w"), ("y", "h"))]
    # The group reaches beyond the window, so the canvas is pushed to the left.
    shell.drag((800, 600), (400, 600), button=2)
    shell.choose(middle[0] - 400, middle[1], "Turn around")
    shell.wait_for(lambda: library.get("r").joins == ("n2", "n1"), "the change in the other folder")
    shell.wait_for(lambda: not shell.sees("change waits"), "the answer")


# Give the saved relation that came through the group, or None.
def arrived(shell):
    return next((one for one in (shell.saved() or {}).get("relations", ()) if one["label"] == "uses"), None)
