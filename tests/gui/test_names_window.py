"""A name that a page and its style share, in the real window: followed with F12, renamed with F2."""

import pytest
from harness import ShellWindow

PAGE = '<p class="big">One</p>\n<script>say("big");</script>\n'
STYLE = "p { top: 0; }\n.big { top: 1; }\n"


# Open a folder with a page and its style.
@pytest.fixture
def site(screen, world):
    (world / "alpha.txt").rename(world / "alpha.html")
    (world / "beta.md").rename(world / "beta.css")
    (world / "alpha.html").write_text(PAGE)
    (world / "beta.css").write_text(STYLE)
    window = ShellWindow(screen, world)
    yield window
    window.close()


# From the page to its rule, then another name for both; the canvas takes it back in one step.
def test_follow_and_rename(site, world):
    site.choose(90, 90, "Edit text")
    site.wait_for(lambda: site.sees("line 1 of 3"), "the page")
    for _ in range(11):
        site.key("Right")
    site.key("F12")
    site.wait_for(lambda: site.sees("beta.css · line 2"), "the places")
    site.press("beta.css · line 2 · .big { top: 1; }")
    site.wait_for(lambda: site.sees("beta.css · line 2 of 3"), "the rule")
    site.key("Right")
    site.key("Right")
    site.key("F2")
    site.wait_for(lambda: site.sees("3 places in 2 files"), "the question")
    site.key("ctrl+a")
    site.type("large")
    site.press("Rename")
    site.wait_for(lambda: ".large" in (world / "beta.css").read_text(), "the new name")
    # The word in the script may mean anything, so it had no tick.
    assert (world / "alpha.html").read_text() == PAGE.replace('class="big"', 'class="large"')
    site.wait_for(lambda: site.sees("Renamed 2 places in 2 files"), "the message")
    site.key("Escape")
    site.wait_for(lambda: site.sees("Relations"), "the canvas")
    site.key("ctrl+z")
    site.wait_for(lambda: (world / "beta.css").read_text() == STYLE and (world / "alpha.html").read_text() == PAGE, "the old names")
