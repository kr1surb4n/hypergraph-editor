# Runs scripts beside the window and keeps what they said last. Nothing in here starts by itself, and no window code.

from __future__ import annotations

import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Hashable

# Keep at most this many bytes of what a script says; older ones are dropped.
MOST_OUTPUT = 65536

# How long a script may take to end after it was asked to, in seconds.
STOP_AFTER = 2.0
# The longest line that can be sent to a program, in bytes. Up to this length the system takes a line whole or not at all.
LONGEST_LINE = 4096
# How long a closing window waits before it ends its scripts by force.
CLOSE_WAIT = 0.5

# Endings that make a file a script, and the programs that run them.
PROGRAMS = {".py": "python3", ".sh": "sh", ".bash": "bash"}

# Colours and other orders to a terminal, and letters that cannot be shown.
_ORDERS = re.compile(r"\x1b(\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(\x07|\x1b\\)?|.)")
_UNSEEN = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


# Work out how to run a file, or give None when it is not a script.
def command_of(path: Path) -> list[str] | None:
    try:
        # Opening a pipe would wait forever, so only ordinary files are read.
        if not path.is_file():
            return None
        with open(path, "rb") as handle:
            first = handle.readline(500)
    except OSError:
        return None
    if first.startswith(b"#!"):
        try:
            words = shlex.split(first[2:].decode("utf-8", errors="replace"))
        except ValueError:
            words = []
        if words:
            return [*words, str(path)]
    program = PROGRAMS.get(path.suffix.lower())
    if program is None:
        return None
    # Without a python3 on the way, the one that runs this window will do.
    return [shutil.which(program) or (sys.executable if program == "python3" else program), str(path)]


# Work out how to run a command that was typed.
def command_line(words: str) -> list[str]:
    return [shutil.which("bash") or "sh", "-c", words]


@dataclass
class Run:
    # One run of a script: its process, what it said, and how it ended.
    process: subprocess.Popen
    # The time of day at which it started.
    began: str
    code: int | None = None
    # When it was asked to stop, on the window's clock.
    stopping: float | None = None
    _data: bytearray = field(default_factory=bytearray)
    # The cleaned words, until something new is said.
    _text: str | None = None

    # Say whether the script is still going.
    @property
    def running(self) -> bool:
        return self.code is None

    # Say whether a line can be sent to it.
    @property
    def hears(self) -> bool:
        return self.running and self.stopping is None and self.process.stdin is not None and not self.process.stdin.closed

    # Give what it said as clean text.
    @property
    def text(self) -> str:
        if self._text is None:
            plain = _ORDERS.sub("", self._data.decode("utf-8", errors="replace"))
            # A line that was written over, such as a progress bar, counts as it looks at the end.
            lines = [line.rstrip("\r").rsplit("\r", 1)[-1] for line in plain.split("\n")]
            self._text = _UNSEEN.sub("", "\n".join(lines)).rstrip()
        return self._text

    # Give what it said line by line.
    @property
    def lines(self) -> list[str]:
        return self.text.split("\n") if self.text else []

    # Say in a few words when it ran and how it ended.
    @property
    def status(self) -> str:
        if self.running:
            return f"{self.began} · running…"
        if self.stopping is not None:
            return f"{self.began} · stopped"
        return f"{self.began} · ok" if self.code == 0 else f"{self.began} · error {self.code}"

    # Add words to what was said, and drop the oldest when there are too many.
    def _note(self, piece: bytes) -> None:
        self._data += piece
        del self._data[:-MOST_OUTPUT]
        self._text = None

    # Send it a line of text. Give back the reason when that does not work.
    def send(self, text: str) -> str | None:
        line = text.encode("utf-8", errors="replace") + b"\n"
        if not self.hears:
            return "It takes no input now"
        if len(line) > LONGEST_LINE:
            return f"This line is too long. Send at most {LONGEST_LINE - 1} letters at once."
        # What it said until now belongs before the answer.
        self.listen()
        try:
            os.write(self.process.stdin.fileno(), line)
        except BlockingIOError:
            return "It does not listen right now. Try again later."
        except OSError:
            self.end_input()
            return "It does not listen any more"
        # A terminal shows what was typed, so the talk can be read afterwards.
        self._note(line)
        return None

    # Tell it that no more input will come.
    def end_input(self) -> None:
        if self.process.stdin is not None:
            self.process.stdin.close()

    # Take in what was said since the last look. Say whether there was anything.
    def listen(self) -> bool:
        heard = False
        # A script that talks without end must not hold up the window.
        for _turn in range(16):
            try:
                piece = os.read(self.process.stdout.fileno(), 65536)
            except BlockingIOError:
                break
            if not piece:
                break
            self._note(piece)
            heard = True
        return heard

    # Send a signal to the script and everything it started.
    def signal(self, number: int) -> None:
        try:
            os.killpg(self.process.pid, number)
        except (ProcessLookupError, PermissionError):
            pass


class Runner:
    # Keep the last run of every script and command by the key that the window gave it.
    def __init__(self, clock: Callable[[], float]):
        self._clock = clock
        self.runs: dict[Hashable, Run] = {}

    # Start a program in a folder. Give back the reason when that does not work.
    def start(self, key: Hashable, name: str, command: list[str], folder: Path, values: dict[str, str], takes_input: bool) -> str | None:
        last = self.runs.get(key)
        if last is not None and last.running:
            return f"“{name}” is still running"
        # Python says things at once instead of collecting them first.
        environment = {**os.environ, "PYTHONUNBUFFERED": "1", **values}
        try:
            process = subprocess.Popen(
                command,
                cwd=folder,
                env=environment,
                stdin=subprocess.PIPE if takes_input else subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                # A session of its own, so that everything it starts can be ended with it.
                start_new_session=True,
            )
        except (OSError, ValueError) as error:
            return f"“{name}” could not be started: {getattr(error, 'strerror', None) or error}"
        os.set_blocking(process.stdout.fileno(), False)
        # A program that does not listen must not hold up the window.
        if process.stdin is not None:
            os.set_blocking(process.stdin.fileno(), False)
        self.runs[key] = Run(process, time.strftime("%H:%M:%S"))
        return None

    # Ask a script to end.
    def stop(self, key: Hashable) -> None:
        run = self.runs.get(key)
        if run is not None and run.running and run.stopping is None:
            run.stopping = self._clock()
            run.signal(signal.SIGTERM)

    # Ask every script to end.
    def stop_all(self) -> None:
        for key in self.runs:
            self.stop(key)

    # Listen to all running scripts. Say whether anything is new.
    def tick(self) -> bool:
        news = False
        for run in self.runs.values():
            if not run.running:
                continue
            # Ask first and listen then, so the last words are never missed.
            code = run.process.poll()
            news = run.listen() or news
            if code is not None:
                self._finish(run, code)
                news = True
            elif run.stopping is not None and self._clock() - run.stopping >= STOP_AFTER:
                run.signal(signal.SIGKILL)
        return news

    # Note how a script ended.
    def _finish(self, run: Run, code: int) -> None:
        run.code = code
        run.process.stdout.close()
        run.end_input()
        # What did not listen to the request to stop ends now.
        if run.stopping is not None:
            run.signal(signal.SIGKILL)

    # End everything for good, because the window closes.
    def close(self) -> None:
        self.stop_all()
        deadline = time.monotonic() + CLOSE_WAIT
        for run in [run for run in self.runs.values() if run.running]:
            try:
                run.process.wait(max(0.0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                run.signal(signal.SIGKILL)
                run.process.wait()
            self._finish(run, run.process.returncode)
