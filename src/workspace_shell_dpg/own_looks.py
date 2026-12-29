# Looks that the user made: a command gets a file and says what its card shows. Nothing in here starts by itself.

from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from hypergraph_library.store import write_text
from workspace_shell_dpg.media import TOOL_MEMORY, _end

# The name of such a look on a card, and where the card keeps what it is.
OWN = "own"
KEPT_LOOK = "look"

# A command may take so long, in seconds, and say so many bytes. So many run at the same time, and so many answers are kept.
LOOK_TIME, MOST_ANSWER, AT_ONCE, MOST_KEPT = 60.0, 50_000_000, 3, 500

# What stands in the dialog. Lines with # are only for the reader.
HELP = """# The command gets the contents as its input,
# the path as $FILE and the name as $NAME.
# The card shows what it says: words, a picture or HTML.
# "answer" can name a kind of file, such as md or csv."""
EXAMPLE = """name = Lines
command = wc -l
fits = *.txt *.md
answer ="""


class NotALook(ValueError):
    # Says what is wrong with the description of a look.
    pass


@dataclass(frozen=True)
class Look:
    # A look: its name, the command that makes it, for which files it is, and which ending its answer has (nothing: find out).
    name: str
    command: str
    fits: str = "*"
    answer: str = ""

    # Say whether it is offered for a file or folder.
    def is_for(self, name: str) -> bool:
        return any(fnmatch.fnmatch(name.lower(), one.lower()) for one in self.fits.split() or ["*"])


# Read a look from what a card or a file keeps, or give None when it makes no sense.
def look_from(kept: Any) -> Look | None:
    if not isinstance(kept, dict) or not all(isinstance(kept.get(name, ""), str) for name in ("name", "command", "fits", "answer")):
        return None
    look = Look(kept.get("name", "").strip(), kept.get("command", "").strip(), kept.get("fits", "").strip() or "*", kept.get("answer", "").strip())
    return look if look.name and look.command else None


# Give the own look that a card shows now, or None.
def look_of(card: Any) -> Look | None:
    return look_from(getattr(card, "extra", {}).get(KEPT_LOOK)) if getattr(card, "representation_id", None) == OWN else None


# Write a look as lines that can be changed.
def write_look(look: Look) -> str:
    return "\n".join(f"{name} = {value}".rstrip() for name, value in asdict(look).items())


# Read a look from such lines.
def read_look(text: str) -> Look:
    found: dict[str, str] = {}
    for line in filter(str.strip, text.split("\n")):
        if line.lstrip().startswith("#"):
            continue
        name, sign, value = line.partition("=")
        name = name.strip().lower()
        if not sign or name not in ("name", "command", "fits", "answer"):
            raise NotALook(f"Begin each line with name, command, fits or answer, and “=”: {line.strip()[:40]}")
        found[name] = value.strip()
    if found.get("answer") and not re.fullmatch(r"\.?[A-Za-z0-9]{1,10}", found["answer"]):
        raise NotALook("The answer is an ending such as md, csv or html, or nothing")
    look = look_from({**found, "answer": found.get("answer", "").lstrip(".").lower()})
    if look is None:
        raise NotALook("A look needs a name and a command")
    return look


# ---- the list of the user ----


# Say where the looks of the user are kept.
def looks_file() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "hypergraph" / "looks.json"


# Read the looks of the user.
def read_looks() -> list[Look]:
    try:
        kept = json.loads(looks_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [look for one in kept if (look := look_from(one)) is not None] if isinstance(kept, list) else []


# Keep a look for later, in the place of one with the same name or of the one that it was before. None takes that one away.
def keep_look(look: Look | None, before: str = "") -> None:
    gone = {before, look.name if look is not None else before}
    looks = [one for one in read_looks() if one.name not in gone] + ([look] if look is not None else [])
    looks_file().parent.mkdir(parents=True, exist_ok=True)
    write_text(looks_file(), json.dumps([asdict(one) for one in sorted(looks, key=lambda one: one.name.lower())], indent=1, ensure_ascii=False))


# ---- the answers ----


# Find out what an answer is by its first letters.
def ending_of(data: bytes) -> str:
    for mark, ending in ((b"\x89PNG", "png"), (b"\xff\xd8\xff", "jpg"), (b"GIF8", "gif"), (b"%PDF", "pdf")):
        if data.startswith(mark):
            return ending
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    words = data[:2000].decode("utf-8", errors="replace").lstrip("\ufeff \t\r\n").lower()
    if words.startswith(("<!doctype html", "<html")):
        return "html"
    # Remarks and declarations may stand before the picture.
    return "svg" if re.match(r"(<\?.*?\?>\s*|<!.*?>\s*)*<svg[\s>]", words, re.S) else "txt"


class Answers:
    # Run looks in the background and keep what they said.
    def __init__(self) -> None:
        self._place = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "hypergraph" / "answers"
        self._change = threading.Lock()
        self._room = threading.Semaphore(AT_ONCE)
        self._found: dict[str, Path] = {}
        # Why a look has no answer.
        self.failed: dict[str, str] = {}
        # The card that waits for each answer, and the programs that work.
        self._busy: dict[str, str] = {}
        self._working: set[subprocess.Popen] = set()
        self._news = False
        self._round = 0

    # Name the answer of a look for a file as it is now. None when the file cannot be reached.
    @staticmethod
    def key(look: Look, path: Path) -> str | None:
        try:
            about = path.stat()
        except (OSError, ValueError):
            return None
        return hashlib.sha256(json.dumps([look.command, look.answer, str(path), about.st_mtime_ns, about.st_size]).encode()).hexdigest()

    # Give the file with an answer, also from an earlier day, or None.
    def find(self, key: str) -> Path | None:
        if key not in self._found and key not in self.failed:
            path = next(iter(self._place.glob(f"{key}.*")), None)
            if path is None:
                return None
            self._found[key] = path
        return self._found.get(key)

    # Forget an answer, so that it is asked for again.
    def forget(self, key: str) -> None:
        with self._change:
            self.failed.pop(key, None)
            path = self._found.pop(key, None) or next(iter(self._place.glob(f"{key}.*")), None)
        if path is not None:
            path.unlink(missing_ok=True)

    # Ask for an answer for a card, unless it waits for one already.
    def ask(self, key: str, look: Look, path: Path, card: str) -> None:
        with self._change:
            if card in self._busy.values() or key in self._busy:
                return
            self._busy[key] = card
            number = self._round
        threading.Thread(target=self._work, args=(key, look, path, number), daemon=True).start()

    # Say whether a card waits for an answer.
    def waits(self, card: str) -> bool:
        with self._change:
            return card in self._busy.values()

    # Get one answer. Runs in a thread of its own.
    def _work(self, key: str, look: Look, path: Path, number: int) -> None:
        with self._room:
            try:
                trouble = self._run(key, look, path, number)
            except OSError as error:
                trouble = f"It did not start: {error.strerror or error}"
        with self._change:
            # After the canvas was left nobody waits for it.
            if number != self._round:
                return
            self._busy.pop(key, None)
            if trouble:
                self.failed[key] = trouble
            self._news = True

    # Run the command, and keep its answer. Say what went wrong, or nothing.
    def _run(self, key: str, look: Look, path: Path, number: int) -> str:
        self._place.mkdir(parents=True, exist_ok=True)
        self._tidy()
        guard = ["setpriv", "--pdeathsig", "KILL"] if shutil.which("setpriv") else []
        guard += ["prlimit", f"--as={TOOL_MEMORY}", f"--fsize={MOST_ANSWER}"] if shutil.which("prlimit") else []
        words = [*guard, shutil.which("bash") or "sh", "-c", look.command, "look", str(path)]
        handle, name = tempfile.mkstemp(prefix="new-", dir=self._place)
        try:
            with open(handle, "wb") as said, open(path if path.is_file() else os.devnull, "rb") as contents, tempfile.TemporaryFile() as complained:
                with self._change:
                    if number != self._round:
                        return ""
                    process = subprocess.Popen(
                        words, cwd=path.parent, stdin=contents, stdout=said, stderr=complained, start_new_session=True,
                        env={**os.environ, "FILE": str(path), "NAME": path.name},
                    )  # fmt: skip
                    self._working.add(process)
                try:
                    process.wait(timeout=LOOK_TIME)
                except subprocess.TimeoutExpired:
                    return f"It took longer than {LOOK_TIME:.0f} seconds"
                finally:
                    _end(process)
                    process.wait()
                    with self._change:
                        self._working.discard(process)
                complained.seek(0)
                words_of_trouble = complained.read(4000).decode("utf-8", errors="replace").strip()
            if process.returncode:
                return f"It ended with {process.returncode}\n{words_of_trouble}".strip()
            with open(name, "rb") as said:
                began = said.read(4000)
            if not began:
                return f"It said nothing\n{words_of_trouble}".strip()
            target = self._place / f"{key}.{look.answer or ending_of(began)}"
            os.replace(name, target)
            self._found[key] = target
            return ""
        finally:
            Path(name).unlink(missing_ok=True)

    # Keep only the newest answers.
    def _tidy(self) -> None:
        kept = []
        for one in self._place.iterdir():
            try:
                kept.append((one.stat().st_mtime, one))
            except OSError:
                continue
        for _when, one in sorted(kept, key=lambda pair: pair[0], reverse=True)[MOST_KEPT:]:
            one.unlink(missing_ok=True)

    # Say whether an answer came since the last question.
    def take_news(self) -> bool:
        with self._change:
            news, self._news = self._news, False
        return news

    # End all commands, because the canvas is left.
    def stop(self) -> None:
        with self._change:
            self._round += 1
            self._busy.clear()
            for process in self._working:
                _end(process)
