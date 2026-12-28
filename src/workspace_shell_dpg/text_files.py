# Reads text files for editing and saves them. What was not changed stays as it is, byte for byte.

from __future__ import annotations

import errno
import hashlib
import json
import os
import shutil
import stat
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path

from workspace_shell_dpg.persistence import SIDECAR_DIR
from workspace_shell_dpg.views import MOST_BYTES, decode_start
from workspace_shell_dpg.watch import Stamp, stamp

# The biggest file that is edited here, in bytes.
MOST_EDITED = 5_000_000

# The folder beside the saved canvas where unsaved texts wait.
DRAFTS = "drafts"

# The marks at the beginning of a file that tell its encoding.
_MARKS = ((b"\xef\xbb\xbf", "utf-8"), (b"\xff\xfe", "utf-16-le"), (b"\xfe\xff", "utf-16-be"))


class NotText(Exception):
    # Says why a file cannot be edited as text.
    pass


# Tell one content from another.
def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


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

    # Turn a text into the bytes of this file.
    def encode(self, text: str) -> bytes:
        return self.mark + text.replace("\n", self.line_break).encode(self.encoding)


# Turn all bytes of a file into text without losing any of them.
def _decode_all(data: bytes) -> tuple[str, str, bytes]:
    for mark, encoding in _MARKS:
        if data.startswith(mark):
            return data[len(mark) :].decode(encoding), encoding, mark
    if b"\0" in data:
        raise ValueError
    try:
        return data.decode("utf-8"), "utf-8", b""
    except UnicodeDecodeError:
        pass
    try:
        return data.decode("cp1252"), "cp1252", b""
    except UnicodeDecodeError:
        # In this encoding every byte is a letter.
        return data.decode("latin-1"), "latin-1", b""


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
        text, encoding, mark = _decode_all(data)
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


# Write over a file in place. When that fails, try to bring the old content back.
def _write_in_place(target: Path, data: bytes) -> None:
    old = target.read_bytes()
    with open(target, "r+b", buffering=0) as handle:
        # Write everything, however many turns it takes, and cut off what is left of a longer old text.
        def fill(content: bytes) -> None:
            handle.seek(0)
            left = memoryview(content)
            while left:
                left = left[handle.write(left) :]
            handle.truncate()

        try:
            fill(data)
            os.fsync(handle.fileno())
        except OSError:
            fill(old)
            raise


# Give a file another content in one step, so that a crash leaves either the old or the new one.
def write_bytes(path: Path, data: bytes) -> None:
    # A link stays a link; what it leads to is written.
    target = path.resolve(strict=True)
    about = target.stat()
    # Swapping files would get around this protection.
    if not os.access(target, os.W_OK):
        raise PermissionError(errno.EACCES, "This file may not be changed")
    # A file with several names, or of another user, would lose that by a swap.
    if about.st_nlink > 1 or about.st_uid != os.geteuid() or about.st_gid not in (os.getegid(), *os.getgroups()):
        _write_in_place(target, data)
        return
    try:
        handle, name = tempfile.mkstemp(dir=target.parent, prefix=".hypergraph-", suffix=".tmp")
    except PermissionError:
        # In this folder no file can be made, but this one may be written.
        _write_in_place(target, data)
        return
    try:
        with os.fdopen(handle, "wb") as new:
            os.fchown(new.fileno(), -1, about.st_gid)
            # Permissions first and the content afterwards, so that the file has a new date.
            shutil.copystat(target, name)
            new.write(data)
            new.flush()
            os.fsync(new.fileno())
        os.replace(name, target)
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise


@dataclass
class TextStep:
    # One saved change of a text file. Only the part that differs is kept, and which content belongs before and after it.
    card: str
    source: Path
    place: int
    old: bytes
    new: bytes
    before: str
    after: str
    # A text keeps its name and its place.
    card_after: str | None = None
    target: Path | None = None

    # Editing text needs no unlocking.
    def locked(self, _unlocked: set[str]) -> list[str]:
        return []

    # Follow a file that was renamed outside.
    def renamed(self, names: dict[str, str]) -> TextStep:
        if self.card not in names:
            return self
        new = names[self.card]
        return replace(self, card=new, source=self.source.with_name(new.rpartition(":")[2]))

    # Write one side of the change, but only over the other side.
    def _swap(self, old: bytes, new: bytes, expected: str) -> None:
        data = self.source.read_bytes()
        if digest(data) != expected:
            raise OSError(errno.ESTALE, f"“{self.source.name}” has other words by now")
        write_bytes(self.source, data[: self.place] + new + data[self.place + len(old) :])

    # Write the new text.
    def do(self) -> None:
        self._swap(self.old, self.new, self.before)

    # Write the old text again.
    def undo(self) -> None:
        self._swap(self.new, self.old, self.after)

    # Say the change in a few words.
    def words(self) -> str:
        return f"edited {str(self.source)!r}"


# Count how many bytes two contents have in common at their beginning, or at their end.
def _common(one: bytes, other: bytes, at_end: bool = False) -> int:
    low, high = 0, min(len(one), len(other))
    # Comparing big pieces and halving is much faster than going byte by byte.
    while low < high:
        middle = (low + high + 1) // 2
        same = one[len(one) - middle :] == other[len(other) - middle :] if at_end else one[:middle] == other[:middle]
        low, high = (middle, high) if same else (low, middle - 1)
    return low


# Work out the step from one content to another.
def text_step(card: str, source: Path, before: bytes, after: bytes) -> TextStep:
    first = _common(before, after)
    last = _common(before[first:], after[first:], at_end=True)
    return TextStep(card, source, first, before[first : len(before) - last], after[first : len(after) - last], digest(before), digest(after))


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
