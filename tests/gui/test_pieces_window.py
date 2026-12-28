"""Pieces of a small web page on one card, in the real window and in a web browser."""

import http.client
import os
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from harness import ShellWindow

PAGE = '<html>\n  <head>\n    <link rel="stylesheet" href="beta.css">\n  </head>\n  <body>\n    <p class="big">Hello</p>\n  </body>\n</html>\n'


# Open a folder with a page and its style. The "browser" only writes the address down that it is given.
@pytest.fixture
def site(screen, world, monkeypatch):
    (world / "alpha.txt").rename(world / "alpha.html")
    (world / "beta.md").rename(world / "beta.css")
    (world / "alpha.html").write_text(PAGE)
    (world / "beta.css").write_text(".big {\n  color: red;\n}\n")
    browser = world.parent / f"{world.name}-browser.sh"
    browser.write_text(f'#!/bin/sh\nprintf %s "$1" > "{browser}.address"\n')
    browser.chmod(0o700)
    monkeypatch.setenv("BROWSER", os.fspath(browser))
    window = ShellWindow(screen, world)
    window.address = Path(f"{browser}.address")
    yield window
    window.close()


# Read the card of pieces that was saved with the canvas.
def saved(window):
    return next((card for card in (window.saved() or {}).get("cards", []) if card["kind"] == "pieces"), None)


# An element and its rule stand on one card. The rule is changed there, its file changes, and the browser hears of it.
def test_pieces_and_browser(site, world):
    # The last row of the page is the paragraph.
    site.choose(90, 90, "Open as nested list")
    site.wait_for(lambda: site.sees("alpha.html · "), "the page as a list")
    site.key("End")
    site.choose(200, 34 + 19 * 3, "Show on the canvas")
    site.wait_for(lambda: site.sees("on the canvas now"), "the new card")
    site.key("Escape")
    site.choose(330, 90, "Open as nested list")
    site.wait_for(lambda: site.sees("beta.css · 2 rows"), "the style as a list")
    site.choose(200, 15, "Add to “p.big”")
    site.wait_for(lambda: site.sees("on the canvas now"), "the second piece")
    site.key("Escape")
    site.wait_for(lambda: saved(site) is not None and len(saved(site)["pieces"]) == 2, "the saved card")
    assert [one["file"] for one in saved(site)["pieces"]] == ["alpha.html", "beta.css"]

    site.choose(90, 90, "Open in browser")
    site.wait_for(lambda: site.address.exists() and site.address.read_text(), "the browser")
    address = urlsplit(site.address.read_text())
    assert (address.hostname, address.path) == ("127.0.0.1", "/alpha.html")
    line = http.client.HTTPConnection("127.0.0.1", address.port, timeout=10)
    for path in ("/alpha.html", "/beta.css"):
        line.request("GET", path)
        assert line.getresponse().read()
    line.request("GET", "/.changes")
    news = line.getresponse()
    assert b"ready" in news.readline()

    card = saved(site)
    site.double_click(card["x"] + 60, card["y"] + 26 + 17 * 3 + 6)
    site.wait_for(lambda: site.sees(".big in beta.css"), "the rule alone")
    site.key("ctrl+a")
    site.type(".big { color: blue; }")
    site.key("ctrl+s")
    site.wait_for(lambda: (world / "beta.css").read_text() == ".big { color: blue; }\n", "the changed file")
    while (words := news.readline()) and b"data" not in words:
        pass
    assert b"style" in words
    line.close()
