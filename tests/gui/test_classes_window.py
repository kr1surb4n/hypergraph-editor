"""Python classes as a diagram in the real window: made from a file, following the code, taken away only from the view."""

import pytest
from harness import ShellWindow

CODE = "class Thing:\n    name: str\n\n\nclass Shop(Thing):\n    size: int\n"


# Open a folder with a Python file.
@pytest.fixture
def code(screen, world):
    (world / "alpha.txt").rename(world / "alpha.py")
    (world / "alpha.py").write_text(CODE)
    window = ShellWindow(screen, world)
    yield window
    window.close()


# Give the saved class cards by the names of their classes.
def classes(window):
    return {card["label"]: card for card in (window.saved() or {}).get("cards", []) if card["kind"] == "class"}


# The diagram appears, follows a change from outside, and a class can be opened and edited from its card.
def test_diagram_follows(code, world):
    code.choose(90, 90, "Show classes as UML")
    code.wait_for(lambda: set(classes(code)) == {"Thing", "Shop"}, "the diagram")
    (world / "alpha.py").write_text(CODE.replace("Shop", "Market") + "\n\nclass Third:\n    pass\n")
    code.wait_for(lambda: set(classes(code)) == {"Thing", "Market", "Third"}, "the new names")
    # A double-click on the first class shows its code alone.
    card = classes(code)["Thing"]
    code.double_click(card["x"] + 60, card["y"] + 20)
    code.wait_for(lambda: code.sees("Thing in alpha.py"), "the code of the class")
    code.key("ctrl+a")
    code.type("class Thing: price = 3")
    code.key("ctrl+s")
    code.wait_for(lambda: "price = 3" in (world / "alpha.py").read_text(), "the changed file")
    assert "class Market(Thing):" in (world / "alpha.py").read_text()
    assert "class Third" in (world / "alpha.py").read_text()
