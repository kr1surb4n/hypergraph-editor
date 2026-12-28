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
from typing import Callable

# Keep at most this many bytes of what a script says; older ones are dropped.
MOST_OUTPUT = 65536

# How long a script may take to end after it was asked to, in seconds.
STOP_AFTER = 2.0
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
            self._data += piece
            del self._data[:-MOST_OUTPUT]
            heard, self._text = True, None
        return heard

    # Send a signal to the script and everything it started.
    def signal(self, number: int) -> None:
        try:
            os.killpg(self.process.pid, number)
        except (ProcessLookupError, PermissionError):
            pass


class Runner:
    # Keep the last run of every script by its path.
    def __init__(self, clock: Callable[[], float]):
        self._clock = clock
        self.runs: dict[Path, Run] = {}

    # Start a script in its own folder. Give back the reason when that does not work.
    def start(self, path: Path, values: dict[str, str]) -> str | None:
        last = self.runs.get(path)
        if last is not None and last.running:
            return f"“{path.name}” is still running"
        command = command_of(path)
        if command is None:
            return f"“{path.name}” is not a script"
        # Python says things at once instead of collecting them first.
        environment = {**os.environ, "PYTHONUNBUFFERED": "1", **values}
        try:
            process = subprocess.Popen(
                command,
                cwd=path.parent,
                env=environment,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                # A session of its own, so that everything it starts can be ended with it.
                start_new_session=True,
            )
        except (OSError, ValueError) as error:
            return f"“{path.name}” could not be started: {getattr(error, 'strerror', None) or error}"
        os.set_blocking(process.stdout.fileno(), False)
        self.runs[path] = Run(process, time.strftime("%H:%M:%S"))
        return None

    # Ask a script to end.
    def stop(self, path: Path) -> None:
        run = self.runs.get(path)
        if run is not None and run.running and run.stopping is None:
            run.stopping = self._clock()
            run.signal(signal.SIGTERM)

    # Ask every script to end.
    def stop_all(self) -> None:
        for path in self.runs:
            self.stop(path)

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
