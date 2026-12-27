"""The graph perspective in the real window."""

from test_relations_window import relate


# G shows the graph and G goes back; a drag there is saved without moving anything on the canvas.
def test_there_and_back(shell):
    relate(shell)
    before = {card["placement_id"]: (card["x"], card["y"]) for card in shell.saved()["cards"]}
    shell.key("g")
    shell.wait_for(lambda: shell.sees("Graph · 2 things · 1 relation"), "the graph")
    # Two things and a word are fitted into the middle of the window; find the left one by dragging.
    size = shell.widget(alias="canvas_drawlist")["size"]
    # Both cards are still chosen, and a drag would move both.
    shell.key("Escape")
    left = (size[0] / 2 - 200, size[1] / 2)
    shell.drag(left, (left[0], left[1] + 100))
    moved = shell.wait_for(lambda: [card for card in shell.saved()["cards"] if "graph" in card], "the new place")
    assert len(moved) == 1
    assert {card["placement_id"]: (card["x"], card["y"]) for card in shell.saved()["cards"]} == before
    shell.press("Canvas")
    shell.wait_for(lambda: shell.sees("4 cards"), "the canvas")


# Without relations the graph says how to get some.
def test_an_empty_graph_explains_itself(shell):
    shell.press("Graph")
    shell.wait_for(lambda: shell.sees("No relations here yet"), "the hint")


# Export and import through the menu: a file is written, and reading it back adds nothing.
def test_exchange_through_the_menu(shell, world):
    relate(shell)
    shell.choose(700, 500, "Export to HIF…")
    shell.wait_for_editor()
    shell.key("Return")
    shell.wait_for(lambda: (world / "world.hif.json").exists(), "the file")
    shell.wait_for(lambda: shell.sees("Wrote"), "the message")
    shell.choose(700, 500, "Import from HIF…")
    shell.wait_for_editor()
    shell.press("world.hif.json")
    shell.wait_for(lambda: shell.sees("already here"), "the answer")
