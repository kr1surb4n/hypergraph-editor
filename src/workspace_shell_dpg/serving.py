# Shows a folder to the web browser of this computer, and tells open pages when their files change.

from __future__ import annotations

import mimetypes
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

HOST = "127.0.0.1"
# Where a page asks for news. Real files never begin with a dot here.
NEWS = "/.changes"
LOOK_EVERY = 0.25
# After so many looks without news something is sent, because only then a closed page is noticed.
STILL_THERE = 40

PAGES = (".html", ".htm", ".xhtml")
BROWSABLE = (*PAGES, ".svg", ".pdf")

# This is added to pages when they are sent. A changed style is swapped, so that the page keeps what was typed in it.
SCRIPT = b"""<script>new EventSource("/.changes").onmessage = (news) => {
  if (news.data === "page") location.reload();
  if (news.data === "style") for (const link of document.querySelectorAll('link[rel~="stylesheet"]')) {
    const address = new URL(link.href);
    if (address.origin !== location.origin) continue;
    address.searchParams.set("changed", Date.now());
    link.href = address.href;
  }
};</script>"""


# Tell one state of a file from another.
def _stamp(path: Path) -> tuple[int, int, int] | None:
    try:
        about = path.stat()
    except OSError:
        return None
    return about.st_ino, about.st_mtime_ns, about.st_size


class _Answer(BaseHTTPRequestHandler):
    # Answers one question of the browser.
    server: _Server

    # Say nothing in the terminal.
    def log_message(self, *_args) -> None:
        pass

    # Say whether the question comes from a page of this server, or from the person at the browser.
    def _is_ours(self) -> bool:
        if self.headers.get("Host") != f"{HOST}:{self.server.server_port}":
            return False
        # Other web pages may lead here, but they may not use the files.
        opened = self.headers.get("Sec-Fetch-Mode") == "navigate" and self.headers.get("Sec-Fetch-Dest") == "document"
        return opened or self.headers.get("Sec-Fetch-Site", "none") in ("none", "same-origin")

    # Find the file behind an address, or give None when nobody may see it.
    def _file(self) -> Path | None:
        name = unquote(urlsplit(self.path).path).lstrip("/")
        parts = name.split("/")
        if "\0" in name or "\\" in name or any(not part or part.startswith(".") for part in parts):
            return None
        try:
            path = (self.server.folder / name).resolve(strict=True)
            # A link may lead anywhere, so look at where it ends. Hidden things stay hidden there too.
            inside = path.relative_to(self.server.folder)
        except (OSError, ValueError, RuntimeError):
            return None
        return path if path.is_file() and not any(part.startswith(".") for part in inside.parts) else None

    # Give a file, or news.
    def do_GET(self) -> None:
        if not self._is_ours():
            self.send_error(403)
            return
        if self.path == NEWS:
            self._tell_news()
            return
        path = self._file()
        try:
            # Look before reading, so that a change in between is not missed.
            stamp = _stamp(path) if path is not None else None
            data = path.read_bytes() if path is not None else None
        except OSError:
            data = None
        if data is None:
            self.send_error(404)
            return
        self.server.used[path] = stamp
        kind = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        if path.suffix.lower() in PAGES:
            data += SCRIPT
        if kind.startswith("text/") or kind in ("application/javascript", "application/json", "image/svg+xml"):
            kind += "; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    # Stay on the line and say when a used file changes.
    def _tell_news(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        known, still = dict(self.server.used), 0
        try:
            self._say("ready")
            while not self.server.ended.wait(LOOK_EVERY):
                changed = []
                for path, stamp in list(self.server.used.items()):
                    now = _stamp(path)
                    # A file that is just being swapped is there again a moment later.
                    if now is not None and now != known.get(path, stamp):
                        changed.append(path)
                        known[path] = now
                    known.setdefault(path, stamp)
                still += 1
                if changed:
                    self._say("style" if all(path.suffix.lower() == ".css" for path in changed) else "page")
                elif still % STILL_THERE == 0:
                    self.wfile.write(b": still here\n\n")
        except OSError:
            # The page was closed.
            pass

    # Send one piece of news.
    def _say(self, words: str) -> None:
        self.wfile.write(f"data: {words}\n\n".encode())


class _Server(ThreadingHTTPServer):
    # Knows which folder it shows and which files the pages used.
    daemon_threads = True
    block_on_close = False

    # Take a port that the system picks.
    def __init__(self, folder: Path):
        self.folder = folder
        self.used: dict[Path, tuple[int, int, int] | None] = {}
        self.ended = threading.Event()
        super().__init__((HOST, 0), _Answer)

    # A browser that goes away in the middle of an answer is nothing to talk about.
    def handle_error(self, _request, _client_address) -> None:
        pass


class PageServer:
    # Show one folder to this computer until it is closed.
    def __init__(self, folder: Path):
        self.folder = Path(folder).resolve()
        self._server = _Server(self.folder)
        self.port = self._server.server_port
        threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()

    # Give the address of a file in the folder.
    def address(self, name: str) -> str:
        return f"http://{HOST}:{self.port}/{quote(name)}"

    # End it, and all open lines with it.
    def close(self) -> None:
        self._server.ended.set()
        self._server.shutdown()
        self._server.server_close()
