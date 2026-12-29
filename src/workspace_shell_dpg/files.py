# Changes to real files: rename, move, copy, link and trash, each with a way back. Nothing here overwrites or erases a file.

from __future__ import annotations

import ctypes
import errno
import os
import shutil
import time
from dataclasses import dataclass, replace
from pathlib import Path
from urllib.parse import quote

from workspace_shell_dpg.persistence import SIDECAR_DIR

# The file in the canvas folder that lists every change made to real files.
LOG_NAME = "file_changes.log"

# Values the Linux rename call needs: "seen from the current folder" and "refuse a taken name".
_AT_FDCWD = -100
_RENAME_NOREPLACE = 1


# Give a file or folder another name or place. The system itself refuses when the new name is taken.
def rename_without_overwriting(source: Path, target: Path) -> None:
    call = getattr(ctypes.CDLL(None, use_errno=True), "renameat2", None)
    if call is not None:
        if call(_AT_FDCWD, os.fsencode(source), _AT_FDCWD, os.fsencode(target), _RENAME_NOREPLACE) == 0:
            return
        code = ctypes.get_errno()
        # Some disks do not know this call; everything else is a real refusal.
        if code not in (errno.ENOSYS, errno.EINVAL, errno.EOPNOTSUPP):
            raise OSError(code, os.strerror(code), str(source), None, str(target))
    # Look first, then rename the ordinary way.
    if os.path.lexists(target):
        raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), str(source), None, str(target))
    os.rename(source, target)


# Find the desktop's trash folder.
def _trash_folder() -> Path:
    data = os.environ.get("XDG_DATA_HOME") or ""
    # The standard says that a relative path here must be ignored.
    return (Path(data) if os.path.isabs(data) else Path.home() / ".local" / "share") / "Trash"


# Put a file or folder in the trash. Give back where it is now and the note that says where it came from.
def _to_trash(source: Path) -> tuple[Path, Path]:
    trash = _trash_folder()
    try:
        for part in ("files", "info"):
            (trash / part).mkdir(mode=0o700, parents=True, exist_ok=True)
    except OSError as error:
        raise OSError(error.errno, f"The trash cannot be used ({error.strerror})") from error
    words = f"[Trash Info]\nPath={quote(os.fsencode(source))}\nDeletionDate={time.strftime('%Y-%m-%dT%H:%M:%S')}\n"
    # A very long name needs room for the ending of the note.
    name = source.name if len(os.fsencode(source.name)) <= 230 else os.fsencode(source.name)[:200].decode(errors="ignore")
    stem, ending = os.path.splitext(name)
    number = 1
    while True:
        kept = name if number == 1 else f"{stem}.{number}{ending}"
        info, target = trash / "info" / f"{kept}.trashinfo", trash / "files" / kept
        number += 1
        try:
            # Writing the note first reserves the name, as the standard asks.
            with open(info, "x", encoding="ascii") as handle:
                handle.write(words)
        except FileExistsError:
            continue
        try:
            rename_without_overwriting(source, target)
        except FileExistsError:
            info.unlink()
            continue
        except BaseException:
            info.unlink()
            raise
        return target, info


# Copy a file to a name that must be free.
def _copy(source: Path, target: Path) -> None:
    with open(source, "rb") as reader, open(target, "xb") as writer:
        try:
            shutil.copyfileobj(reader, writer)
        except BaseException:
            # Half a copy is worse than none, and this one is our own.
            target.unlink()
            raise
    try:
        shutil.copystat(source, target)
    except OSError:
        # Some disks cannot keep times or rights; the words are what counts.
        pass


# Tell one file from another, however it is called.
def _identity(path: Path) -> tuple[int, int]:
    info = os.lstat(path)
    return (info.st_dev, info.st_ino)


# The kinds of steps that make something new and leave everything else alone.
_NEW = ("copied", "linked", "written", "made")


@dataclass
class FileStep:
    # One change to a real file. The kind is renamed, moved, trashed, copied, linked, written (a new file) or made (a new folder).
    kind: str
    # The card before and, when the file got another name here, after.
    card: str
    source: Path
    target: Path | None = None
    card_after: str | None = None
    # What is written in a new Unix link, whose source is what it leads to, or in a new file.
    text: str = ""
    # Which file the result is, and the trash's note about it.
    _result: tuple[int, int] | None = None
    _info: Path | None = None

    # Name the file when it would have to be unlocked first. A copy and a link leave it as it is.
    def locked(self, unlocked: set[str]) -> list[str]:
        return [] if self.kind in _NEW or self.card in unlocked else [self.source.name]

    # Follow cards whose files were renamed outside.
    def renamed(self, names: dict[str, str]) -> FileStep:
        return replace(self, card=names.get(self.card, self.card), card_after=names.get(self.card_after, self.card_after))

    # Make the change.
    def do(self) -> None:
        if self.kind == "trashed":
            self.target, self._info = _to_trash(self.source)
        elif self.kind == "copied":
            _copy(self.source, self.target)
        elif self.kind == "linked":
            # The system itself refuses a taken name.
            os.symlink(self.text, self.target)
        elif self.kind == "made":
            os.mkdir(self.target)
        elif self.kind == "written":
            # Only a new file is opened, so nothing can be overwritten.
            with open(self.target, "x", encoding="utf-8", errors="surrogateescape", newline="") as handle:
                handle.write(self.text)
        else:
            rename_without_overwriting(self.source, self.target)
        self._result = _identity(self.target)

    # Take the change back, but only when the file is still the one that was changed.
    def undo(self) -> None:
        if not os.path.lexists(self.target) or _identity(self.target) != self._result:
            name = self.target.name if self.kind in _NEW else self.source.name
            raise OSError(errno.ENOENT, f"“{name}” is not where it was left, so nothing was taken back")
        if self.kind in _NEW:
            # The copy may have been worked on meanwhile, so it is not erased either.
            _to_trash(self.target)
            return
        rename_without_overwriting(self.target, self.source)
        if self._info is not None:
            self._info.unlink(missing_ok=True)

    # Say the change in a few words.
    def words(self) -> str:
        if self.kind == "linked":
            return f"linked {str(self.target)!r} to {self.text!r}"
        if self.kind in ("written", "made"):
            return f"{self.kind} {str(self.target)!r}"
        goal = "" if self.kind == "trashed" else f" → {str(self.target)!r}"
        return f"{self.kind} {str(self.source)!r}{goal}"


# Explain a failed change so that a person understands it.
def explain(error: OSError) -> str:
    if error.errno == errno.EEXIST:
        name = Path(os.fsdecode(error.filename2 or error.filename or "")).name
        return f"There is already something called “{name}”. Nothing was changed."
    if error.errno == errno.EXDEV:
        return "The other place is on another disk, so the file was left alone. Copy it instead."
    return f"Nothing was changed: {error.strerror or error}"


# Say why a name cannot be used for a file here, or None when it can.
def bad_name(name: str) -> str | None:
    if not name or name in (".", ".."):
        return "A file needs a name"
    if "/" in name or "\0" in name:
        return "A name cannot contain “/”. To put the file elsewhere, use Move to folder."
    if name.startswith("."):
        return "Names that start with a dot are hidden on the canvas, so this is not possible here"
    return None


# Say why a Unix link cannot go to another folder, or None when it can.
def tied_here(name: str, leads_to: str | None) -> str | None:
    if leads_to is None or os.path.isabs(leads_to):
        return None
    return f"“{name}” leads to “{leads_to}”, counted from this folder. Elsewhere it would lead to something else. Make a new link there instead."


# Write one line about a change into the canvas folder. A log that cannot be written stops nothing.
def write_log(folder: Path, words: str) -> None:
    try:
        sidecar = Path(folder) / SIDECAR_DIR
        sidecar.mkdir(exist_ok=True)
        with open(sidecar / LOG_NAME, "a", encoding="utf-8", errors="backslashreplace") as handle:
            handle.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {words}\n")
    except OSError:
        pass
