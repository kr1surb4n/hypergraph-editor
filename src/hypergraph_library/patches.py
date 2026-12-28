# Changes exactly the asked parts of one or several files: all of them or none, and it can be taken back.

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from hypergraph_library.model import NotPossible
from hypergraph_library.texts import Change, change_between, write_bytes

if TYPE_CHECKING:
    from hypergraph_library.pieces import Pieces


@dataclass(frozen=True)
class Patch:
    # Other words for a part of a file, from "start" up to "end", counted in letters of the text that was read.
    path: Path
    start: int
    end: int
    new: str


@dataclass(frozen=True)
class Edit:
    # What one action changes, in any number of files.
    changes: tuple[Change, ...]
    # The files that were sound and would not be any more.
    broken: tuple[Path, ...] | list[Path] = ()

    # Write all changes, or none.
    def do(self) -> None:
        self._write(forward=True)

    # Take all of them back, or none.
    def undo(self) -> None:
        self._write(forward=False)

    # Check all files first, then write them. When one cannot be written, those before it get their content back.
    def _write(self, forward: bool) -> None:
        contents = [change.other_side(forward) for change in self.changes]
        done: list[Change] = []
        try:
            for change, content in zip(self.changes, contents):
                write_bytes(change.source, content)
                done.append(change)
        except OSError as error:
            for change in reversed(done):
                try:
                    write_bytes(change.source, change.other_side(not forward))
                except OSError as other:
                    # This is worth knowing more than the reason itself.
                    raise OSError(other.errno, f"“{change.source.name}” was changed but another file was not, and it could not be put back") from error
            raise


# Work out what patches change in files that were read. Nothing is written yet.
def edit_of(files: Iterable[Pieces], patches: Iterable[Patch]) -> Edit:
    known = {file.path: file for file in files}
    sorted_out: dict[Path, list[Patch]] = {}
    for patch in patches:
        if patch.path not in known:
            raise NotPossible(f"“{patch.path.name}” was not read, so it cannot be changed")
        sorted_out.setdefault(patch.path, []).append(patch)
    changes, broken = [], []
    for path, mine in sorted_out.items():
        file = known[path]
        text = _patched(file, mine)
        if text == file.text:
            continue
        try:
            before, after = (file.mark + one.encode(file.encoding) for one in (file.text, text))
        except UnicodeEncodeError as error:
            raise NotPossible(f"“{error.object[error.start]}” cannot be written in the encoding of “{path.name}” ({file.encoding})") from None
        change = change_between(path, before, after)
        # What was read counts, whatever is on the disk by now.
        change.before = file.known or change.before
        changes.append(change)
        if not file.broken and _is_broken(path, text):
            broken.append(path)
    return Edit(tuple(changes), broken)


# Put patches into the text of a file. New lines end like the others.
def _patched(file: Pieces, patches: list[Patch]) -> str:
    windows = "\r\n" in file.text and not re.search(r"(?<!\r)\n", file.text)
    parts, place = [], 0
    # Sorting keeps the order of those that begin at the same place.
    for patch in sorted(patches, key=lambda patch: (patch.start, patch.end)):
        if not 0 <= patch.start <= patch.end <= len(file.text):
            raise NotPossible(f"This place is outside of “{file.path.name}”")
        if patch.start < place:
            raise NotPossible(f"Two changes of “{file.path.name}” overlap")
        new = patch.new.replace("\r\n", "\n").replace("\n", "\r\n") if windows else patch.new
        parts += [file.text[place : patch.start], new]
        place = patch.end
    return "".join([*parts, file.text[place:]])


# Say whether a text is not understood somewhere.
def _is_broken(path: Path, text: str) -> bool:
    from hypergraph_library.pieces import pieces_of

    return bool(pieces_of(path, text).broken)
