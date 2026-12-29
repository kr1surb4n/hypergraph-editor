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


# A line is changed on the card, a method gets another name everywhere, and a class goes for good after a question.
def test_change_the_code(code, world):
    code.choose(90, 90, "Show classes as UML")
    code.wait_for(lambda: set(classes(code)) == {"Thing", "Shop"}, "the diagram")
    card = classes(code)["Thing"]
    x, line = card["x"] + 60, card["y"] + 44
    code.double_click(x, line)
    code.wait_for(lambda: code.sees("in the code"), "the question for the line")
    code.key("ctrl+a")
    code.type("name: bytes")
    code.key("Return")
    code.wait_for(lambda: "name: bytes" in (world / "alpha.py").read_text(), "the other type")
    code.double_click(x, line)
    code.wait_for(lambda: code.sees("in the code"), "the question for the line again")
    code.key("ctrl+a")
    code.type("title: bytes")
    code.key("Return")
    code.wait_for(lambda: code.sees("Rename name everywhere"), "the places")
    code.press("Rename")
    code.wait_for(lambda: "title: bytes" in (world / "alpha.py").read_text(), "the other name")
    code.choose(x, line, "Delete class from the project…")
    code.wait_for(lambda: code.sees("still use"), "the question")
    code.press("Cancel")
    code.key("ctrl+z")
    code.key("ctrl+z")
    code.wait_for(lambda: (world / "alpha.py").read_text() == CODE, "the old code")


# The test of a file comes to its card with an arrow, and can be edited there.
def test_tests_beside_the_code(code, world):
    (world / "test_alpha.py").write_text("from alpha import Shop\n\n\ndef test_shop():\n    Shop()\n")
    code.choose(90, 90, "Show its tests and documents")
    code.wait_for(lambda: code.sees("no test uses Thing"), "the message")
    code.wait_for(lambda: any(card["kind"] == "pieces" for card in (code.saved() or {}).get("cards", [])), "the card of the test")
    card = next(card for card in code.saved()["cards"] if card["kind"] == "pieces")
    code.double_click(card["x"] + 60, card["y"] + 60)
    code.wait_for(lambda: code.sees("test_shop in test_alpha.py"), "the test alone")


# A program in C has a diagram too, and its cards lead to the code: a type alone, the functions to the whole file.
def test_c_program(screen, world):
    (world / "alpha.txt").rename(world / "alpha.c")
    (world / "alpha.c").write_text("struct item { int price; };\nint sum(struct item *one) { return one->price; }\n")
    window = ShellWindow(screen, world)
    try:
        window.choose(90, 90, "Show classes as UML")
        window.wait_for(lambda: set(classes(window)) == {"item", "alpha.c"}, "the diagram")
        for name, words in (("item", "item in alpha.c"), ("alpha.c", "alpha.c · line 1")):
            card = classes(window)[name]
            window.double_click(card["x"] + 60, card["y"] + 20)
            window.wait_for(lambda: window.sees(words), "the code")
            window.key("Escape")
            window.wait_for(lambda: window.sees("cards"), "the canvas")
    finally:
        window.close()
