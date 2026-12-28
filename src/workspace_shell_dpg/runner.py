# Runs scripts beside the window and keeps what they said last. Nothing in here starts by itself, and no window code.

from __future__ import annotations

import os
import queue
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import nullcontext
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO, Callable, ContextManager, Hashable

import hypergraph_library

# Keep at most this many bytes of what a script says; older ones are dropped.
MOST_OUTPUT = 65536

# So many letters may wait to be taken.
MOST_WAITING = 1_000_000

# How many earlier runs of a repeated program are remembered by their last line.
MOST_PAST = 300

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


# Make a program say its lines at once. Many collect them when nobody sits at a terminal, and a slow flow would seem dead.
def _at_once(command: list[str]) -> list[str]:
    helper = shutil.which("stdbuf")
    # A program that does not exist has to be missed under its own name.
    return [helper, "-oL", *command] if helper and shutil.which(command[0]) else command


# Work out how to run a command that was typed.
def command_line(words: str) -> list[str]:
    return [shutil.which("bash") or "sh", "-c", words]


@dataclass(frozen=True)
class Job:
    # One program that should be started: by which key it is kept, its name for people, and how it runs.
    key: Hashable
    name: str
    command: list[str]
    folder: Path
    values: dict[str, str]
    takes_input: bool = False
    # What it reads when no other program feeds it: words, or a file.
    source: bytes | Path | None = None
    # Whether all it says is wanted, not only the latest of it.
    collects: bool = False
    # What the window sends to its readers instead of what it says, to begin with. None means that they get what it says.
    own_words: bytes | None = None


class Inlet:
    # The input of a program that is fed by others. It closes when the last of them has ended.
    def __init__(self, process: subprocess.Popen, senders: int):
        self._pipe = process.stdin
        self._senders = senders
        self._lock = threading.Lock()
        self.open = True

    # Pass something on, waiting while the reader is busy. Say whether it still reads.
    def give(self, data: bytes) -> bool:
        with self._lock:
            left = memoryview(data)
            while self.open and left:
                try:
                    left = left[os.write(self._pipe.fileno(), left) :]
                except OSError:
                    self._close()
            return self.open

    # Note that one sender has nothing more to say.
    def one_ended(self) -> None:
        with self._lock:
            self._senders -= 1
            if not self._senders and self.open:
                self._close()

    # Tell the reader that this was all.
    def _close(self) -> None:
        self.open = False
        self._pipe.close()


# Make what a program said readable: no orders to a terminal and no letters that cannot be shown.
def readable(data: bytes | bytearray) -> str:
    plain = _ORDERS.sub("", data.decode("utf-8", errors="replace"))
    # A line that was written over, such as a progress bar, counts as it looks at the end.
    lines = [line.rstrip("\r").rsplit("\r", 1)[-1] for line in plain.split("\n")]
    return _UNSEEN.sub("", "\n".join(lines)).rstrip()


# Two runs are the same only when they are one, whatever they said.
@dataclass(eq=False)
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
    # All runs that were started together with this one, itself included.
    mates: list[Run] = field(default_factory=list)
    # Whether other cards feed it, and whether it was ended because nobody read on.
    fed: bool = False
    cut: bool = False
    # Whether it said an error message, which only a sender says apart.
    complained: bool = False
    # The run before, when this one only repeats it.
    before: Run | None = None
    # Whether it is one of many runs, and the last lines of those before it.
    repeats: bool = False
    past: list[str] = field(default_factory=list)
    # Whether all it says is kept until somebody takes it, and what waits.
    collects: bool = False
    _arrived: bytearray = field(default_factory=bytearray)
    # What the window sends to the readers instead of what this says. None at the end means that no more will come.
    _own: queue.SimpleQueue | None = None
    # What was handed to the readers: how many line breaks, and the latest of it.
    _breaks: int = 0
    _passed: bytearray = field(default_factory=bytearray)
    # The threads that carry on what it says, and whether they heard anything new.
    _carriers: list[threading.Thread] = field(default_factory=list)
    _news: bool = False
    _lock: threading.Lock = field(default_factory=threading.Lock)

    # Say whether the script is still going.
    @property
    def running(self) -> bool:
        return self.code is None

    # Say whether it or anything that was started with it is still going.
    @property
    def flowing(self) -> bool:
        return any(run.running for run in self.mates)

    # Say whether it ended badly.
    @property
    def failed(self) -> bool:
        return not self.running and self.code != 0 and not self.cut

    # Say whether a line can be sent to it.
    @property
    def hears(self) -> bool:
        return self.running and not self.fed and self.stopping is None and self.process.stdin is not None and not self.process.stdin.closed

    # Give what it said as clean text.
    @property
    def text(self) -> str:
        with self._lock:
            if self._text is None:
                self._text = readable(self._data)
            return self._text

    # Give what it said line by line.
    @property
    def lines(self) -> list[str]:
        return self.text.split("\n") if self.text else []

    # Give the run whose words should be shown. A repeated one that is still silent leaves the last result in place.
    @property
    def shown(self) -> Run:
        return self.before if self.before is not None and self.running and not self._data else self

    # The same for an arrow, on which something has to arrive first.
    @property
    def shown_passing(self) -> Run:
        return self.before if self.before is not None and self.running and not self._passed else self

    # Say whether the newest lines matter most. After a normal end one reads from the beginning.
    @property
    def reads_from_the_end(self) -> bool:
        return self.running or self.failed or self.stopping is not None or self.cut

    # Count the lines that were handed to the readers. A last line without an end counts too.
    @property
    def passed_count(self) -> int:
        with self._lock:
            return self._breaks + (bool(self._passed) and not self._passed.endswith(b"\n"))

    # Give the latest lines that were handed to the readers.
    @property
    def passed_lines(self) -> list[str]:
        with self._lock:
            text = readable(self._passed)
        return text.split("\n") if text else []

    # Give the last line that was handed to the readers.
    @property
    def passed_last(self) -> str:
        with self._lock:
            text = readable(self._passed[-4096:])
        return text.rsplit("\n", 1)[-1]

    # Note that readers were given something.
    def _pass(self, piece: bytes) -> None:
        with self._lock:
            self._breaks += piece.count(b"\n")
            self._passed += piece
            del self._passed[:-MOST_OUTPUT]
            self._news = True

    # Say in a few words when it ran and how it ended.
    @property
    def status(self) -> str:
        if self.running:
            return f"{self.began} · running…"
        if self.stopping is not None:
            return f"{self.began} · stopped"
        if self.cut and self.code != 0:
            return f"{self.began} · ended with its reader"
        return f"{self.began} · ok" if self.code == 0 else f"{self.began} · error {self.code}"

    # Add words to what was said, and drop the oldest when there are too many.
    def _note(self, piece: bytes) -> None:
        # What it says may come from a helper thread while the window reads.
        with self._lock:
            self._data += piece
            del self._data[:-MOST_OUTPUT]
            self._text, self._news = None, True

    # Keep something until it is taken.
    def _collect(self, piece: bytes) -> None:
        if self.collects:
            with self._lock:
                self._arrived += piece

    # Give all that it said since this was asked last.
    def take_arrived(self) -> bytes:
        with self._lock:
            data = bytes(self._arrived)
            self._arrived.clear()
        return data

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
        if self._carriers:
            heard, self._news = self._news, False
            return heard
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
            self._collect(piece)
            heard = True
        return heard

    # Send whole lines to the readers of a card that says nothing by itself.
    def say(self, data: bytes) -> None:
        if self._own is not None and data:
            self._own.put(data)

    # Start to pass on what it says to its readers. Errors stay here.
    def carry_to(self, inlets: list[Inlet], whole_lines: bool) -> None:
        works = [(self._carry, (inlets, whole_lines)), (self._note_errors, ())]
        if self._own is not None:
            # What it says ends here, and the readers get the words of the window.
            works = [(self._carry, ([], False)), (self._carry_own, (inlets,)), (self._note_errors, ())]
        for work, args in works:
            self._carriers.append(threading.Thread(target=work, args=args, daemon=True))
            self._carriers[-1].start()

    # Say whether something it said is still on its way.
    @property
    def carrying(self) -> bool:
        return any(thread.is_alive() for thread in self._carriers)

    # Pass on what the window sends, until what feeds this card has ended. Runs in a thread of its own.
    def _carry_own(self, inlets: list[Inlet]) -> None:
        while (piece := self._own.get()) is not None:
            for inlet in inlets:
                inlet.give(piece)
            self._pass(piece)
        for inlet in inlets:
            inlet.one_ended()

    # Pass on everything until it ends or nobody reads any more. Runs in a thread of its own.
    def _carry(self, inlets: list[Inlet], whole_lines: bool) -> None:
        rest = b""
        with self.process.stdout as source:
            while piece := os.read(source.fileno(), 65536):
                self._note(piece)
                self._collect(piece)
                # When the window is slower than the sender, the sender waits, or the memory would fill up.
                while len(self._arrived) > MOST_WAITING and self.stopping is None:
                    time.sleep(0.005)
                if self._own is not None:
                    continue
                if whole_lines:
                    # Keep an unfinished line back, but not one that never ends.
                    ready, line_break, rest = (rest + piece).rpartition(b"\n")
                    piece = ready + line_break
                    if len(rest) > MOST_OUTPUT:
                        piece, rest = piece + rest, b""
                # Every reader gets it, so all of them have to be asked.
                if piece and not any([inlet.give(piece) for inlet in inlets]):
                    self.cut = True
                    break
                self._pass(piece)
            # Closing our end tells a sender without readers to stop, as in Unix.
        if self._own is not None:
            self._own.put(None)
        for inlet in inlets:
            if rest and not self.cut:
                inlet.give(rest)
            inlet.one_ended()
        if rest and not self.cut:
            self._pass(rest)

    # Show its error messages. Runs in a thread of its own.
    def _note_errors(self) -> None:
        with self.process.stderr as source:
            while piece := os.read(source.fileno(), 65536):
                self.complained = True
                self._note(piece)

    # Send a signal to the script and everything it started.
    def signal(self, number: int) -> None:
        try:
            os.killpg(self.process.pid, number)
        except (ProcessLookupError, PermissionError):
            pass


# Open what a program should read: a file, or words in a file without a name. Nothing opens as None.
def _open_source(source: bytes | Path | None) -> ContextManager[BinaryIO | None]:
    if source is None:
        return nullcontext()
    if isinstance(source, Path):
        return open(source, "rb")
    handle = tempfile.TemporaryFile()
    handle.write(source)
    handle.seek(0)
    return handle


# Let every program find the command "hypergraph", after everything that was installed.
def _library_command() -> dict[str, str]:
    place = Path(hypergraph_library.__file__).parent / "bin"
    return {"PATH": f"{os.environ.get('PATH') or os.defpath}{os.pathsep}{place}", "HYPERGRAPH_PYTHON": sys.executable}


# Start one program. One that sends says its errors apart, so that they are not passed on.
def _start(job: Job, fed: bool, sends: bool) -> Run:
    # Python says things at once instead of collecting them first.
    environment = {**os.environ, "PYTHONUNBUFFERED": "1", **_library_command(), **job.values}
    with _open_source(None if fed else job.source) as source:
        process = subprocess.Popen(
            _at_once(job.command),
            cwd=job.folder,
            env=environment,
            stdin=source or (subprocess.PIPE if fed or job.takes_input else subprocess.DEVNULL),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE if sends else subprocess.STDOUT,
            # A session of its own, so that everything it starts can be ended with it.
            start_new_session=True,
        )
    # The window looks in now and then and must not wait. The threads that carry things on do wait.
    if not sends:
        os.set_blocking(process.stdout.fileno(), False)
    # A program that does not listen must not hold up the window.
    if process.stdin is not None and not fed:
        os.set_blocking(process.stdin.fileno(), False)
    run = Run(process, time.strftime("%H:%M:%S"), fed=fed, collects=job.collects)
    if sends and job.own_words is not None:
        run._own = queue.SimpleQueue()
        run.say(job.own_words)
    return run


class Runner:
    # Keep the last run of every script and command by the key that the window gave it.
    def __init__(self, clock: Callable[[], float]):
        self._clock = clock
        self.runs: dict[Hashable, Run] = {}

    # Start programs that belong together, senders before readers. Give back the reason when that does not work.
    # The readers of a program are given by key; what it says is passed on to them.
    # When a flow only repeats, its last results stay in sight until there are new ones.
    def start(
        self, jobs: list[Job], readers: dict[Hashable, tuple[Hashable, ...]] | None = None, again: bool = False, repeats: bool = False
    ) -> str | None:
        readers = readers or {}
        for job in jobs:
            if job.key in self.runs and self.runs[job.key].running:
                return f"“{job.name}” is still running"
        senders = {job.key: sum(job.key in others for others in readers.values()) for job in jobs}
        started: dict[Hashable, Run] = {}
        # Readers first, so that nobody says anything before all who listen are there.
        for job in reversed(jobs):
            try:
                started[job.key] = _start(job, fed=senders[job.key] > 0, sends=bool(readers.get(job.key)))
            except (OSError, ValueError) as error:
                # Without one of them the others make no sense.
                for run in started.values():
                    run.signal(signal.SIGKILL)
                    run.process.wait()
                    for pipe in (run.process.stdin, run.process.stdout, run.process.stderr):
                        if pipe is not None:
                            pipe.close()
                return f"“{job.name}” could not be started: {getattr(error, 'strerror', None) or error}"
        inlets = {key: Inlet(run.process, senders[key]) for key, run in started.items() if run.fed}
        mates = list(started.values())
        for key, run in started.items():
            run.mates, run.repeats = mates, repeats
            if again and key in self.runs:
                last = self.runs[key]
                run.past = [*last.past, *(last.lines[-1:] if not last.failed else ())][-MOST_PAST:]
                run.before = last.shown
                # Only one is remembered, not all since the beginning.
                run.before.before = None
            mine = readers.get(key, ())
            if mine:
                run.carry_to([inlets[one] for one in mine], whole_lines=any(senders[one] > 1 for one in mine))
        self.runs.update(started)
        return None

    # Ask a script to end, together with everything that was started with it.
    def stop(self, key: Hashable) -> None:
        for run in self.runs[key].mates if key in self.runs else ():
            if run.running and run.stopping is None:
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
            code, carrying = run.process.poll(), run.carrying
            news = run.listen() or news
            overdue = run.stopping is not None and self._clock() - run.stopping >= STOP_AFTER
            # What it said has to arrive before it counts as ended, but a stopped one is not waited for long.
            if code is not None and (not carrying or overdue):
                self._finish(run, code)
                news = True
            elif overdue:
                run.signal(signal.SIGKILL)
        return news

    # Note how a script ended.
    def _finish(self, run: Run, code: int) -> None:
        run.code = code
        # What threads read and write they also close.
        if not run._carriers:
            run.process.stdout.close()
        if not run.fed:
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
