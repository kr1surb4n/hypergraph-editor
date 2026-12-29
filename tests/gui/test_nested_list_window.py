"""A file as a nested list in the real window, with a real keyboard and mouse."""

import pytest
from harness import ShellWindow

PAGE = '<body>\n  <ul id="menu">\n    <li>Home</li>\n    <li>Shop</li>\n  </ul>\n  <p>End</p>\n</body>\n'


# Open a folder in which the first card is a small page.
@pytest.fixture
def page(screen, world):
    path = world / "alpha.html"
    (world / "alpha.txt").rename(path)
    path.write_text(PAGE)
    window = ShellWindow(screen, world)
    yield window
    window.close()


# Choose rows with the mouse, copy them, and put them into the text of the same file.
def test_copy_rows(page, world):
    path = world / "alpha.html"
    page.choose(90, 90, "Open as nested list")
    page.wait_for(lambda: page.sees("alpha.html · 7 rows") or page.sees("alpha.html · 6 rows") or page.sees("alpha.html · 5 rows"), "the list")
    # The second row is the menu; its second entry is left out.
    page.click(200, 34)
    page.wait_for(lambda: page.sees("row 2 of 5") and page.sees("3 chosen"), "the chosen rows")
    page.key("Down")
    page.key("Down")
    page.wait_for(lambda: page.sees("row 4 of 5") and page.sees("1 chosen"), "the next rows")
    page.key("Up")
    page.key("shift+Down")
    page.wait_for(lambda: page.sees("2 chosen"), "two rows")
    page.key("ctrl+c")
    page.wait_for(lambda: page.sees("Copied 2 rows"), "the copy")
    # Letters alone change nothing here.
    page.type("x")
    page.wait_for(lambda: page.sees("Press Enter to change"), "the hint")
    page.press("Text")
    page.wait_for(lambda: page.sees("alpha.html · line 4 of 8"), "the text")
    page.key("ctrl+End")
    page.key("ctrl+v")
    page.key("ctrl+s")
    page.wait_for(lambda: path.read_text() == PAGE + "<li>Home</li>\n<li>Shop</li>", "the pasted rows")


# The menu folds everything, and a double-click opens the look that was used last.
def test_menu_and_memory(page):
    page.double_click(90, 90)
    page.wait_for(lambda: page.sees("alpha.html · line 1"), "the text")
    page.press("List")
    page.wait_for(lambda: page.sees("5 rows"), "the list")
    page.choose(200, 34, "Fold everything")
    page.wait_for(lambda: page.sees("row 1 of 1"), "one row")
    page.key("Escape")
    page.wait_for(lambda: page.sees("cards"), "the canvas")
    page.double_click(90, 90)
    page.wait_for(lambda: page.sees("5 rows"), "the list again")
    page.key("ctrl+f")
    page.type("shop")
    page.wait_for(lambda: page.sees("row 4 of 5"), "the found row")


# Change a row, take a suggestion, add a row, move it, and save. The canvas takes it all back.
def test_change_rows(page, world):
    path = world / "alpha.html"
    page.choose(90, 90, "Open as nested list")
    page.wait_for(lambda: page.sees("5 rows"), "the list")
    page.click(200, 34 + 19)
    page.wait_for(lambda: page.sees("row 3 of 5"), "the chosen row")
    page.key("Return")
    page.wait_for(lambda: page.sees("Changing a row"), "the open row")
    for _letter in "Home>":
        page.key("Left")
    # The Tab arrives between the letters.
    page.type(" cl\ton")
    page.key("Return")
    page.wait_for(lambda: page.sees("unsaved") and page.sees("row 3 of 5"), "the changed row")
    page.key("ctrl+Return")
    page.wait_for(lambda: page.sees("A new row"), "the new row")
    page.type("New")
    page.key("Return")
    page.wait_for(lambda: page.sees("row 4 of 6"), "one row more")
    page.key("alt+Down")
    page.wait_for(lambda: page.sees("row 5 of 6"), "the moved row")
    page.key("ctrl+s")
    items = '    <li class="on">Home</li>\n    <li>Shop</li>\n    <li>New</li>\n'
    changed = PAGE.replace("    <li>Home</li>\n    <li>Shop</li>\n", items)
    page.wait_for(lambda: path.read_text() == changed, "the saved file")
    page.key("ctrl+shift+Return")
    page.wait_for(lambda: page.sees("A new row"), "a row inside")
    page.key("Escape")
    page.wait_for(lambda: page.sees("row 5 of 6"), "the list as before")
    page.key("Escape")
    page.wait_for(lambda: page.sees("cards"), "the canvas")
    page.key("ctrl+z")
    page.wait_for(lambda: path.read_text() == PAGE, "the first text")


# Enter that is held a little too long opens a row and leaves it open. The next one finishes it.
def test_long_enter(page):
    page.choose(90, 90, "Open as nested list")
    page.wait_for(lambda: page.sees("5 rows"), "the list")
    page.click(200, 34 + 19)
    page.wait_for(lambda: page.sees("row 3 of 5"), "the chosen row")
    page.hold("Return", 0.8)
    assert page.sees("Changing a row")
    page.type("x")
    page.hold("Return", 0.8)
    assert page.sees("unsaved") and page.sees("row 3 of 5")


# Pull a chosen row above another one, and take a row out with the menu.
def test_pull_a_row(page, world):
    path = world / "alpha.html"
    page.choose(90, 90, "Open as nested list")
    page.wait_for(lambda: page.sees("5 rows"), "the list")
    page.click(200, 34 + 38)
    page.wait_for(lambda: page.sees("row 4 of 5"), "the chosen row")
    page.drag((200, 34 + 38), (200, 34 + 11))
    page.wait_for(lambda: page.sees("row 3 of 5") and page.sees("unsaved"), "the pulled row")
    page.choose(200, 34 + 38, "Take out   Delete")
    page.wait_for(lambda: page.sees("of 4"), "one row less")
    page.key("ctrl+s")
    page.wait_for(lambda: path.read_text() == PAGE.replace("    <li>Home</li>\n", ""), "the saved file")


# Python opens as blocks. A function moves into a class with the mouse, and Python can still read it.
def test_blocks_window(screen, world):
    path = world / "alpha.py"
    (world / "alpha.txt").rename(path)
    path.write_text("# Say it.\ndef say(self):\n    print(1)\n\n\nclass Shop:\n    size = 1\n")
    window = ShellWindow(screen, world)
    window.choose(90, 90, "Open as nested list")
    window.wait_for(lambda: window.sees("alpha.py · 5 rows"), "the blocks")
    window.click(200, 34)
    window.wait_for(lambda: window.sees("row 2 of 5"), "the chosen function")
    window.drag((200, 34), (200, 8 + 19 * 3 + 8))
    window.wait_for(lambda: window.sees("unsaved"), "the moved function")
    window.key("ctrl+s")
    changed = "class Shop:\n    size = 1\n\n    # Say it.\n    def say(self):\n        print(1)\n"
    window.wait_for(lambda: path.read_text() == changed, "the saved file")
    window.close()


# A file in C opens the same way, and a typed condition gets its braces.
def test_c_file(screen, world):
    path = world / "alpha.c"
    (world / "alpha.txt").rename(path)
    path.write_text("int go(int x) {\n    return x;\n}\n")
    window = ShellWindow(screen, world)
    try:
        window.choose(90, 90, "Open as nested list")
        window.wait_for(lambda: window.sees("alpha.c · 2 rows"), "the list")
        window.click(200, 34)
        window.wait_for(lambda: window.sees("row 2 of 2"), "the second row")
        window.key("ctrl+Return")
        window.wait_for(lambda: window.sees("A new row"), "the new row")
        window.type("if (x)")
        window.key("Return")
        window.wait_for(lambda: window.sees("unsaved"), "the taken row")
        window.key("ctrl+s")
        window.wait_for(lambda: "    if (x) {\n    }\n" in path.read_text(), "the new row")
    finally:
        window.close()
