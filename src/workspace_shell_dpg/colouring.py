# Keeps the colours of a text that is edited. A helper program finds them, so typing never waits.

from __future__ import annotations

import json
import subprocess
import sys
import threading
import time

from workspace_shell_dpg.code_colours import Piece, follow
from workspace_shell_dpg.text_buffer import Spot, TextBuffer

# So many letters are coloured, and a language may take so long for them, in seconds.
MOST_COLOURED = 1_000_000
MOST_TIME = 10.0

# After a slow text the helper rests as long as it worked, but not longer than this.
MOST_REST = 1.0


# Build the command that starts the helper. With -P no file of an opened folder is mistaken for a part of this program.
def helper_command() -> list[str]:
    return [sys.executable, "-P", "-m", "workspace_shell_dpg.code_colours"]


class Colouring:
    # Colour a text in a language, named as Pygments names it.
    def __init__(self, buffer: TextBuffer, language: str):
        self.buffer = buffer
        self.language = language
        # The coloured pieces of each line, or None as long as there are none.
        self.lines: list[list[Piece]] | None = None
        # Why there are no colours.
        self.problem = ""
        self.process: subprocess.Popen | None = None
        # Which version of the text was asked for last, and what changed since.
        self._asked = -1
        self._since: list[tuple[Spot, Spot, Spot]] = []
        self._began = 0.0
        self._rest_until = 0.0
        self._working = False
        self._failed = self._closed = False
        # The answer of the helper, handed over by the thread that waits for it.
        self._answer: list | None = None
        self._answered = threading.Event()
        buffer.watchers.append(self._changed)

    # The text changed, so the colours move along.
    def _changed(self, start: Spot, end: Spot, new_end: Spot) -> None:
        if self.lines is not None:
            follow(self.lines, start, end, new_end)
        if self._working:
            self._since.append((start, end, new_end))

    # Take over new colours and ask for the next ones. Say whether there is something new to see.
    def step(self) -> bool:
        if self._failed or self._closed:
            return False
        now, news = time.monotonic(), False
        if self._working:
            if not self._answered.is_set():
                if now - self._began < MOST_TIME:
                    return False
                return self._give_up()
            self._working = False
            if self._answer is None:
                return self._give_up()
            self.lines = [[(first, last, style) for first, last, style in line] for line in self._answer]
            # The text went on while the helper worked.
            for change in self._since:
                follow(self.lines, *change)
            self._rest_until = now + min(MOST_REST, now - self._began)
            news = True
        if self.buffer.version != self._asked and now >= self._rest_until:
            news = self._ask(now) or news
        return news

    # Send the text to the helper. Say whether there is something new to see.
    def _ask(self, now: float) -> bool:
        self._asked, self._since = self.buffer.version, []
        if sum(map(len, self.buffer.lines)) > MOST_COLOURED:
            news = self.problem == ""
            self.lines, self.problem = None, "too big for colours"
            return news
        self.problem = ""
        self._began, self._working = now, True
        self._answered.clear()
        # Lines are shared as they are; the thread puts them together.
        threading.Thread(target=self._talk, args=(list(self.buffer.lines),), daemon=True).start()
        return False

    # Give a text to the helper and wait for its answer. Runs in a thread of its own.
    def _talk(self, lines: list[str]) -> None:
        self._answer = None
        try:
            if self.process is None:
                self.process = subprocess.Popen(helper_command(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                # The editor may have been closed at this very moment.
                if self._closed:
                    self.process.kill()
            self.process.stdin.write(json.dumps([self.language, "\n".join(lines)]).encode() + b"\n")
            self.process.stdin.flush()
            answer = json.loads(self.process.stdout.readline() or b"null")
            # Colours for another number of lines would stand at wrong places.
            self._answer = answer if answer is not None and len(answer) == len(lines) else None
        except (OSError, ValueError):
            pass
        self._answered.set()

    # Go on without colours, because this language does not work.
    def _give_up(self) -> bool:
        self._failed, self._working, self.lines, self.problem = True, False, None, "without colours, because finding them failed"
        self._end_helper()
        return True

    # End the helper.
    def _end_helper(self) -> None:
        if self.process is not None:
            self.process.kill()
            self.process.wait()

    # Stop following the text.
    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self.buffer.watchers.remove(self._changed)
        self._end_helper()
