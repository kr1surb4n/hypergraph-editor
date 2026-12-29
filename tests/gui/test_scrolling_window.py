"""Scrolling inside a card with the real wheel."""

import json

from harness import ShellWindow


# The wheel moves the words of a card that scrolls, and with Ctrl it zooms.
def test_scroll(screen, world):
    (world / "alpha.txt").write_text("\n".join(f"line {number}" for number in range(3000)))
    window = ShellWindow(screen, world)
    window.choose(90, 90, "Preview")
    window.choose(90, 90, "Scroll its contents")
    window.wait_for(lambda: '"scrolls": true' in json.dumps(window.saved() or {}), "the saved choice")
    before = window.picture().crop((100, 100, 600, 400)).tobytes()
    window.wheel(90, 100, -5)
    window.wait_for(lambda: window.picture().crop((100, 100, 600, 400)).tobytes() != before, "other words")
    assert window.sees("zoom 100%")
    window._xdo("keydown", "Control_L")
    window.wheel(90, 100, 2)
    window._xdo("keyup", "Control_L")
    window.wait_for(lambda: not window.sees("zoom 100%"), "the zoom")
    window.close()
