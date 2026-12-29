# Reads text files for editing and saves them. What was not changed stays as it is, byte for byte.

from __future__ import annotations

import json
import os
import stat
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path

from hypergraph_library.languages import SUFFIXES
from hypergraph_library.patches import Edit
from hypergraph_library.texts import Change, change_between, decode_all, digest
from workspace_shell_dpg.persistence import SIDECAR_DIR
from workspace_shell_dpg.views import MOST_BYTES, decode_start
from workspace_shell_dpg.watch import Stamp, stamp

# The biggest file that is edited here, in bytes.
MOST_EDITED = 5_000_000

# The folder beside the saved canvas where unsaved texts wait.
DRAFTS = "drafts"

# The languages that open as a nested list, and what is said about all others.
LISTED = {"html", "xml", "css", "javascript", "python", "yaml", "json", "c", "cpp", "java", "rust", "bash"}
NO_LIST = "Only HTML, XML, CSS, JavaScript, Python, C, C++, Java, Rust, bash, YAML and JSON files open as a list"


class NotText(Exception):
    # Says why a file cannot be edited as text.
    pass


# Say whether files with this name open as a nested list.
def may_list(path: Path) -> bool:
    return SUFFIXES.get(path.suffix.lower()) in LISTED


@dataclass
class TextFile:
    # A text and everything that is needed to write it the way it was.
    path: Path
    text: str
    encoding: str = "utf-8"
    mark: bytes = b""
    line_break: str = "\n"
    # Which content was read or saved last, and what tells quickly whether the file changed since.
    known: str = ""
    seen: Stamp | None = None
    writable: bool = True
    # The card it was opened from, and what was typed last time but never saved.
    card: str = ""
    draft: str | None = None

    # Say what is edited.
    @property
    def title(self) -> str:
        return self.path.name

    # Under this name unsaved words are kept.
    @property
    def draft_path(self) -> Path:
        return self.path

    # Turn a text into the bytes of this file.
    def encode(self, text: str) -> bytes:
        return self.mark + text.replace("\n", self.line_break).encode(self.encoding)


# Read a file for editing.
def open_text(path: Path) -> TextFile:
    try:
        about = path.stat()
        # Reading a pipe or a device may wait forever.
        if not stat.S_ISREG(about.st_mode):
            raise NotText(f"“{path.name}” is no ordinary file, so it cannot be edited")
        if about.st_size > MOST_EDITED:
            raise NotText(f"“{path.name}” is too big to be edited here (more than {MOST_EDITED // 1_000_000} MB)")
        seen = stamp(path)
        data = path.read_bytes()
    except OSError as error:
        raise NotText(f"Cannot open “{path.name}”: {error.strerror or error}") from error
    try:
        if decode_start(data[:MOST_BYTES], len(data) > MOST_BYTES) is None:
            raise ValueError
        text, encoding, mark = decode_all(data)
    except ValueError:
        raise NotText(f"“{path.name}” is not text, so it cannot be edited here") from None
    # Only when every line ends the Windows way are new lines written like that. A mixture stays a mixture.
    pairs = text.count("\r\n")
    windows = pairs > 0 and pairs == text.count("\n") == text.count("\r")
    file = TextFile(path, text.replace("\r\n", "\n") if windows else text, encoding, mark, "\r\n" if windows else "\n", digest(data), seen, os.access(path, os.W_OK))
    # Some odd byte orders do not survive the way there and back.
    if file.encode(file.text) != data:
        raise NotText(f"“{path.name}” could not be saved exactly as it is, so it is not opened for editing")
    return file


# Say quickly whether a file looks like text that can be edited.
def looks_like_text(path: Path) -> bool:
    try:
        about = path.stat()
        if not stat.S_ISREG(about.st_mode) or about.st_size > MOST_EDITED:
            return False
        with open(path, "rb") as source:
            return decode_start(source.read(MOST_BYTES), about.st_size > MOST_BYTES) is not None
    except (OSError, ValueError):
        return False


# ---- writing ----


@dataclass
class TextStep(Change):
    # One saved change of a text file, made through a card.
    card: str = ""
    # A text keeps its name and its place.
    card_after: str | None = None
    target: Path | None = None

    # Editing text needs no unlocking.
    def locked(self, _unlocked: set[str]) -> list[str]:
        return []

    # Follow a file that was renamed outside.
    def renamed(self, names: dict[str, str]) -> TextStep:
        # A piece is saved through its own card, so the name of the file may be the only thing to go by.
        old = self.card if self.card in names else f"fs:{self.source.name}"
        if old not in names or not old.endswith(f":{self.source.name}"):
            return self
        new = names[old]
        if self.card != old:
            return replace(self, source=self.source.with_name(new.rpartition(":")[2]))
        return replace(self, card=new, source=self.source.with_name(new.rpartition(":")[2]))

    # Say the change in a few words.
    def words(self) -> str:
        return f"edited {str(self.source)!r}"


@dataclass
class FilesStep:
    # One change in several text files at once: all of them or none.
    edit: Edit
    about: str
    # It belongs to no card.
    card: str = ""
    card_after: str | None = None
    target: Path | None = None

    # Editing text needs no unlocking.
    def locked(self, _unlocked: set[str]) -> list[str]:
        return []

    # Follow files that were renamed outside. Only those directly in the folder of a canvas get other names there.
    def renamed(self, names: dict[str, str]) -> FilesStep:
        changes = tuple(replace(one, source=one.source.with_name(names[f"fs:{one.source.name}"].rpartition(":")[2])) if f"fs:{one.source.name}" in names else one for one in self.edit.changes)
        return replace(self, edit=replace(self.edit, changes=changes))

    # Say the change in a few words.
    def words(self) -> str:
        return f"{self.about} in {', '.join(repr(str(one.source)) for one in self.edit.changes)}"

    # Write all changes.
    def do(self) -> None:
        self.edit.do()

    # Take all changes back.
    def undo(self) -> None:
        self.edit.undo()


# Work out the step from one content to another.
def text_step(card: str, source: Path, before: bytes, after: bytes) -> TextStep:
    return TextStep(**vars(change_between(source, before, after)), card=card)


# ---- drafts ----


# Find the place where the unsaved text of a file waits.
def _draft_place(folder: Path, path: Path) -> Path:
    return folder / SIDECAR_DIR / DRAFTS / f"{digest(os.fsencode(path))[:32]}.json"


# Keep an unsaved text. Where nothing can be written there is no draft, and that stops nothing.
def write_draft(folder: Path, path: Path, text: str) -> None:
    place = _draft_place(folder, path)
    try:
        place.parent.mkdir(parents=True, exist_ok=True)
        # Only this user can read such a file.
        handle, name = tempfile.mkstemp(dir=place.parent, suffix=".tmp")
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as new:
                json.dump({"path": os.fspath(path), "text": text}, new)
            os.replace(name, place)
        except BaseException:
            Path(name).unlink(missing_ok=True)
            raise
    except (OSError, ValueError):
        pass


# Read the unsaved text of a file, or give None.
def read_draft(folder: Path, path: Path) -> str | None:
    try:
        found = json.loads(_draft_place(folder, path).read_text(encoding="utf-8"))
        return found["text"] if isinstance(found["text"], str) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


# Give an unsaved text up.
def remove_draft(folder: Path, path: Path) -> None:
    try:
        _draft_place(folder, path).unlink(missing_ok=True)
    except OSError:
        pass
