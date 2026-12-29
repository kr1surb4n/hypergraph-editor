"""HTML files shown as finished pages, drawn by a browser of the system."""

import http.server
import shutil
import threading

import pytest
from PIL import Image
from workspace_shell_dpg import web_pages
from workspace_shell_dpg.drawing import Picture, draw_canvas
from workspace_shell_dpg.menu import scroll_command, set_representation_command
from workspace_shell_dpg.session import CanvasSession
from workspace_shell_dpg.web_pages import STRIP, WIDTH, read_web_page

BROWSERS = [pytest.param(draw, id=name, marks=pytest.mark.skipif(shutil.which(name) is None, reason=f"{name} is not installed")) for name, draw in (("chromium", web_pages._with_chrome), ("firefox", web_pages._with_firefox))]


# Say which colour a place of the page has.
def color_at(page, x, y):
    with Image.open(page.strips[y // STRIP]) as image:
        return image.getpixel((x, y % STRIP))


# Styles and pictures beside the file work. Scripts do not run, and nothing is asked from the network.
@pytest.mark.parametrize("draw", BROWSERS)
def test_page(draw, tmp_path, monkeypatch):
    asked = []

    class Listener(http.server.BaseHTTPRequestHandler):
        # Note every question.
        def do_GET(self):
            asked.append(self.path)
            self.send_response(404)
            self.end_headers()

        # Say nothing about it.
        def log_message(self, *_words):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Listener)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    (tmp_path / "style.css").write_text("body { margin: 0; background: #00ff00 } div { height: 1500px }")
    Image.new("RGB", (50, 50), (0, 0, 255)).save(tmp_path / "blue.png")
    page = tmp_path / "a b.html"
    page.write_text(f'<!DOCTYPE html><link rel="stylesheet" href="style.css"><img src="blue.png" style="display:block"><img src="http://127.0.0.1:{server.server_port}/spy.png" style="position:absolute;left:600px"><div></div><script>document.body.style.background = "red"</script>')
    name = "chromium" if draw is web_pages._with_chrome else "firefox"
    monkeypatch.setattr(web_pages, "find_browser", lambda: (shutil.which(name), draw))
    shown = read_web_page(page, tmp_path)
    server.shutdown()
    assert shown.size == (WIDTH, 1550) and len(shown.strips) == 4
    assert color_at(shown, 20, 20) == (0, 0, 255) and color_at(shown, 400, 1400) == (0, 255, 0) and asked == []


# The card shows the strips that fit in; scrolling brings others.
def test_on_the_card(tmp_path, monkeypatch):
    strips = []
    for number in range(5):
        strips.append(tmp_path / f"{number}.png")
        Image.new("RGB", (900, 400)).save(strips[-1])
    (tmp_path / "w").mkdir()
    (tmp_path / "w/a.html").write_text("<p>x</p>")
    monkeypatch.setattr(web_pages, "read_web_page", lambda _path, _place: web_pages.Page(strips=tuple(strips), size=(900, 2000)))
    session = CanvasSession(tmp_path / "w")
    card = session.scene.find_card("fs:a.html")
    card.w, card.h = 450.0, 300.0
    assert session.run(set_representation_command("fs:a.html", "rendered")).ok

    # Give the numbers of the strips that are drawn.
    def seen():
        for _again in range(200):
            shapes = [op for op in draw_canvas(session, 2000, 1500) if isinstance(op, Picture) and op.key[0] != "icon"]
            if shapes:
                return [strips.index(type(strips[0])(op.path)) for op in shapes]
            threading.Event().wait(0.01)

    assert seen() == [0, 1]
    assert session.run(scroll_command(["fs:a.html"], True)).ok and seen() == [0, 1]
    session.scrolled["fs:a.html"].go(0.0, 500.0)
    assert seen()[0] == 2
    session.close()


# Without a browser the card says what is missing.
def test_no_browser(tmp_path, monkeypatch):
    monkeypatch.setattr(web_pages.shutil, "which", lambda _name: None)
    with pytest.raises(web_pages.NotDone, match="install chromium"):
        read_web_page(tmp_path / "a.html", tmp_path)
