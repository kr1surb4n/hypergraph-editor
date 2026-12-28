"""An application of its own beside the real window: what it writes shows up, comes onto the canvas, and goes on living."""

from hypergraph_library import Hypergraph


# The window tells about new things, shows them as notes, and follows what the application does next.
def test_own_application(shell, world):
    graph = Hypergraph(world)
    first = graph.join("Paint", "waits for", "Buy paint")
    shell.wait_for(lambda: shell.sees("2 things without a card"), "the news")
    shell.choose(60, 500, "Show what programs wrote here (2)")
    shell.wait_for(lambda: shell.sees("2 notes for what programs wrote here"), "the notes")
    shell.wait_for(lambda: len([card for card in (shell.saved() or {}).get("cards", []) if card.get("kind") == "note"]) == 2, "the saved notes")
    assert graph.find() == [first]
    graph.join("Paint", "is in", "alpha.txt")
    # Say whether the relation is in the list. It is made when it opens, so it has to be opened again each time.
    def listed():
        shell.press("Relations")
        found = shell.wait_for(lambda: shell.sees("waits for"), "the list") is not None and shell.sees("is in")
        shell.press("Close")
        return found

    shell.wait_for(listed, "the next relation")
