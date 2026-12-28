"""The small server for the user's own browser."""

import http.client
import os

import pytest
from workspace_shell_dpg.serving import PageServer


# Serve a small page with a style, a hidden file and a link that leads out.
@pytest.fixture
def server(tmp_path):
    folder = tmp_path / "site"
    (folder / ".git").mkdir(parents=True)
    (folder / "css").mkdir()
    (folder / "a b.html").write_text('<html><head><link rel="stylesheet" href="css/a.css"></head><body>Hi</body></html>')
    (folder / "css" / "a.css").write_text("p { top: 0 }")
    (folder / ".git" / "config").write_text("secret")
    (tmp_path / "outside.txt").write_text("secret")
    (folder / "out.txt").symlink_to(tmp_path / "outside.txt")
    server = PageServer(folder)
    yield server
    server.close()


# Ask the server for something, and give the number of the answer, what it is, and its words.
def ask(server, path, method="GET", **headers):
    line = http.client.HTTPConnection("127.0.0.1", server.port, timeout=5)
    line.request(method, path, headers={"Host": f"127.0.0.1:{server.port}", **{name.replace("_", "-"): value for name, value in headers.items()}})
    answer = line.getresponse()
    words = answer.read().decode()
    line.close()
    return answer.status, answer.headers["Content-Type"], words


# A page comes with the line that follows changes; its file stays as it is.
def test_page(server):
    address = server.address("a b.html")
    assert address == f"http://127.0.0.1:{server.port}/a%20b.html"
    status, kind, words = ask(server, "/a%20b.html")
    assert status == 200 and kind.startswith("text/html") and "Hi" in words and "<script" in words
    assert "<script" not in (server.folder / "a b.html").read_text()
    assert ask(server, "/css/a.css") == (200, "text/css; charset=utf-8", "p { top: 0 }")


# Nothing hidden, nothing outside, nothing for others, and nothing can be written.
def test_refused(server):
    for path in ("/.git/config", "/../outside.txt", "/%2e%2e/outside.txt", "/out.txt", "/css", "/css%2f..%2f.git/config", "/nothing.html", "/%00"):
        assert ask(server, path)[0] == 404, path
    assert ask(server, "/css/a.css", Host="evil.example")[0] == 403
    assert ask(server, "/css/a.css", Sec_Fetch_Site="cross-site")[0] == 403
    # A link somewhere else may still lead here.
    assert ask(server, "/a%20b.html", Sec_Fetch_Site="cross-site", Sec_Fetch_Mode="navigate", Sec_Fetch_Dest="document")[0] == 200
    assert ask(server, "/css/a.css", method="POST")[0] == 501


# The page hears of a change to what it used: a style is swapped, everything else loads the page again.
def test_changes(server):
    ask(server, "/a%20b.html")
    ask(server, "/css/a.css")
    line = http.client.HTTPConnection("127.0.0.1", server.port, timeout=5)
    line.request("GET", "/.changes")
    answer = line.getresponse()
    assert answer.status == 200

    # Read until something is said.
    def said():
        while True:
            words = answer.readline().decode().strip()
            if words.startswith("data:"):
                return words[5:].strip()

    assert said() == "ready"
    for name, news in (("css/a.css", "style"), ("a b.html", "page")):
        path = server.folder / name
        path.write_text(path.read_text() + " ")
        os.utime(path, ns=(1, 1))
        assert said() == news
    line.close()
