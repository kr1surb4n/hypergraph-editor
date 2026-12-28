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
    # Letters change nothing here.
    page.type("x")
    page.wait_for(lambda: page.sees("press the button Text"), "the hint")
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
