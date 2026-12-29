# Keeps the pages of files. Quick files are read at once, slow ones in the background, and the window never waits for them.

from __future__ import annotations

import os
import shutil
import tempfile
import threading
import time
from pathlib import Path

from workspace_shell_dpg.media import end_tools
from workspace_shell_dpg.page import Page, say
from workspace_shell_dpg.views import RENDERED, is_slow, read_page

# What is new in one picture of the canvas may take so long, in seconds.
PICTURE_TIME = 0.05

# So many pages are remembered, and so many files are read at the same time.
MOST_PAGES = 500
READERS = 2


class Shelf:
    # Give pages by file, look and part.
    def __init__(self):
        self._pages: dict[tuple, Page] = {}
        # What was shown last for a file, so that something stays in sight until the new page is there.
        self._last: dict[tuple[str, str], Page] = {}
        self._until = 0.0
        self._read_one = False
        # Whether a page was asked for that has to wait for the next picture.
        self.waiting = False
        # Slow files that wait, and those that are being read.
        self._wanted: dict[tuple, Path] = {}
        self._reading: set[tuple] = set()
        self._readers: list[threading.Thread] = []
        self._news = False
        self._closed = False
        self._change = threading.Condition()
        self._place: Path | None = None

    # Note that a new picture of the canvas begins.
    def begin(self) -> None:
        self._until, self._read_one, self.waiting = time.monotonic() + PICTURE_TIME, False, False

    # Say whether the canvas should be drawn again because of new pages.
    def take_news(self) -> bool:
        with self._change:
            news, self._news = self._news or self.waiting, False
        return news

    # Forget everything when it got too much. An old page is never shown for a changed file, so there is no other need.
    def tidy(self) -> None:
        with self._change:
            if len(self._pages) <= MOST_PAGES:
                return
            pictures = [one for page in self._pages.values() for one in (page.image, *page.strips) if one is not None]
            self._pages.clear()
            self._last.clear()
        for picture in pictures:
            picture.unlink(missing_ok=True)

    # Read nothing more of a canvas that was left.
    def forget_waiting(self) -> None:
        with self._change:
            self._wanted.clear()

    # Draw finished pages again when they are seen next: a style beside them may be new. The old ones stay in sight until then.
    def forget_drawn(self) -> None:
        with self._change:
            for key in [key for key in self._pages if key[1] is not None and key[4] == RENDERED]:
                del self._pages[key]

    # Give what is shown of a file right now, without reading anything.
    def shown(self, path: Path, look: str) -> Page | None:
        return self._last.get((str(path), look))

    # Give the page of a file, or of much more of it for a card that scrolls. While it is being read this is the page before it, or None.
    def page(self, path: Path, look: str, part: int = 1, whole: bool = False) -> Page | None:
        # A finished page is drawn once for both ways of showing it.
        whole = whole and look != RENDERED
        try:
            about = path.stat()
            key = (str(path), about.st_mtime_ns, about.st_size, about.st_ino, look, part, whole)
        except (OSError, ValueError):
            key = (str(path), None, look, part, whole)
        # What cannot be read now may be readable later without a change of its time.
        if key in self._pages and key[1] is not None:
            self._last[(str(path), look)] = self._pages[key]
            return self._pages[key]
        if key[1] is not None and is_slow(path, look, whole):
            self._ask(key, path)
            return self.shown(path, look)
        if self._read_one and time.monotonic() > self._until:
            self.waiting = True
            return self.shown(path, look)
        self._read_one = True
        self.tidy()
        page = self._pages[key] = self._last[(str(path), look)] = read_page(path, look, part, None, whole)
        return page

    # Ask for a slow file, once.
    def _ask(self, key: tuple, path: Path) -> None:
        with self._change:
            if self._closed or key in self._reading or key in self._wanted:
                return
            self._wanted[key] = path
            if self._place is None:
                self._place = Path(tempfile.mkdtemp(prefix="hypergraph-pictures-"))
            if len(self._readers) < READERS:
                self._readers.append(threading.Thread(target=self._read_on, daemon=True))
                self._readers[-1].start()
            self._change.notify()

    # Read one wanted file after another. Runs in a thread of its own.
    def _read_on(self) -> None:
        while True:
            with self._change:
                while not self._wanted and not self._closed:
                    self._change.wait()
                if self._closed:
                    return
                # What was asked for last is what the user looks at now.
                key, path = self._wanted.popitem()
                self._reading.add(key)
            try:
                page = read_page(path, key[4], key[5], self._place, key[6])
            except Exception as error:  # noqa: BLE001 - one strange file must not end this for all others
                page = Page((say("Cannot read this file", "wrong"), say(f"{type(error).__name__}: {error}")))
            self.tidy()
            with self._change:
                self._reading.discard(key)
                self._pages[key] = page
                self._news = True

    # End the work in the background and take its pictures away.
    def close(self) -> None:
        with self._change:
            self._closed = True
            self._wanted.clear()
            self._change.notify_all()
        if self._readers:
            end_tools()
        for reader in self._readers:
            reader.join(timeout=1.0)
        if self._place is not None and os.path.isdir(self._place):
            shutil.rmtree(self._place, ignore_errors=True)
