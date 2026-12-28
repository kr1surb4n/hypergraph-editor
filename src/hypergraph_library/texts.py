# Reads files as text without losing anything, and writes them in one step. What was not changed stays as it is, byte for byte.

from __future__ import annotations

import errno
import hashlib
import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

# The marks at the beginning of a file that tell its encoding.
MARKS = ((b"\xef\xbb\xbf", "utf-8"), (b"\xff\xfe", "utf-16-le"), (b"\xfe\xff", "utf-16-be"))


# Tell one content from another.
def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# Turn all bytes of a file into text without losing any of them.
def decode_all(data: bytes) -> tuple[str, str, bytes]:
    for mark, encoding in MARKS:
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
class Change:
    # One change of a file. Only the part that differs is kept, and which content belongs before and after it.
    source: Path
    place: int
    old: bytes
    new: bytes
    before: str
    after: str

    # Read the file and give its other side, but only when it has the expected content.
    def other_side(self, forward: bool) -> bytes:
        old, new, expected = (self.old, self.new, self.before) if forward else (self.new, self.old, self.after)
        data = self.source.read_bytes()
        if digest(data) != expected:
            raise OSError(errno.ESTALE, f"“{self.source.name}” has other words by now")
        return data[: self.place] + new + data[self.place + len(old) :]

    # Write the new text.
    def do(self) -> None:
        write_bytes(self.source, self.other_side(True))

    # Write the old text again.
    def undo(self) -> None:
        write_bytes(self.source, self.other_side(False))


# Count how many bytes two contents have in common at their beginning, or at their end.
def _common(one: bytes, other: bytes, at_end: bool = False) -> int:
    low, high = 0, min(len(one), len(other))
    # Comparing big pieces and halving is much faster than going byte by byte.
    while low < high:
        middle = (low + high + 1) // 2
        same = one[len(one) - middle :] == other[len(other) - middle :] if at_end else one[:middle] == other[:middle]
        low, high = (middle, high) if same else (low, middle - 1)
    return low


# Work out the smallest change from one content to another.
def change_between(source: Path, before: bytes, after: bytes) -> Change:
    first = _common(before, after)
    last = _common(before[first:], after[first:], at_end=True)
    return Change(source, first, before[first : len(before) - last], after[first : len(after) - last], digest(before), digest(after))
