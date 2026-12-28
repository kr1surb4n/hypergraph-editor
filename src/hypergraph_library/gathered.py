# Gathers pieces of any files: finds them again when their files change, and puts changed words back.

from __future__ import annotations

from collections.abc import Hashable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from hypergraph_library.arranging import CannotArrange, still_whole
from hypergraph_library.choosing import indent_of
from hypergraph_library.marks import Mark, find_again, mark_of
from hypergraph_library.pieces import NoPieces, Piece, Pieces, open_pieces

# So many files are kept in memory, and so many places are offered when several fit.
MOST_FILES = 40
MOST_CHOICES = 8


@dataclass(frozen=True)
class Place:
    # A piece of a file: the path of the file as seen from the folder, and what is remembered of the piece.
    file: str
    mark: Mark

    # Give it as something that can be saved as text.
    def as_record(self) -> dict[str, Any]:
        return {"file": self.file, "mark": self.mark.as_record()}

    # Read it back. Something damaged is no place.
    @classmethod
    def from_record(cls, record: Any) -> Place | None:
        try:
            return cls(str(record["file"]), Mark.from_record(record["mark"]))
        except (KeyError, TypeError, ValueError, AttributeError):
            return None


@dataclass
class Seen:
    # What stands at a place now. Its line is counted from 1; a problem says why there are no words.
    place: Place
    words: str = ""
    line: int = 0
    problem: str = ""
    # When several places fit equally well: the line, the first words and the place of each.
    choices: list[tuple[int, str, Place]] = field(default_factory=list)
    found: Pieces | None = None
    piece: Piece | None = None


# Give the words of a piece as if it stood at the edge of its file.
def words_alone(found: Pieces, piece: Piece) -> str:
    words, indent = found.text_of(piece), _shared_indent(found, piece)
    return "\n".join(line.removeprefix(indent) if number and line.strip() else line for number, line in enumerate(words.split("\n")))


# Find the room before a piece that all its lines have. When one of them has less, no line is moved at all.
def _shared_indent(found: Pieces, piece: Piece) -> str:
    indent = indent_of(found, piece)
    lines = found.text_of(piece).split("\n")[1:]
    return indent if all(line.startswith(indent) for line in lines if line.strip()) else ""


# Put changed words in the place of a piece and give the whole new text. Refuse what would break the file.
def put_back(found: Pieces, piece: Piece, words: str) -> str:
    indent = _shared_indent(found, piece)
    words = "\n".join(indent + line if number and line.strip() else line for number, line in enumerate(words.split("\n")))
    text = found.text[: piece.start] + words + found.text[piece.end :]
    still_whole(found, text)
    return text


# Tell one state of a file from another without reading it.
def _stamp(path: Path) -> Hashable:
    try:
        about = path.stat()
    except OSError:
        return None
    return about.st_ino, about.st_mtime_ns, about.st_size


class Gathered:
    # Looks at pieces of files, and reads each file only when it changed.
    def __init__(self) -> None:
        self._files: dict[Path, tuple[Hashable, Pieces | str]] = {}
        self._seen: dict[tuple[Path, Place], tuple[Hashable, Seen]] = {}

    # Read a file, or give the reason why its pieces are not known.
    def _read(self, path: Path) -> tuple[Hashable, Pieces | str]:
        now, known = _stamp(path), self._files.get(path)
        if known is None or known[0] != now:
            try:
                known = (now, open_pieces(path))
            except NoPieces as reason:
                known = (now, str(reason))
            self._files.pop(path, None)
            self._files[path] = known
            while len(self._files) > MOST_FILES:
                self._files.pop(next(iter(self._files)))
        return known

    # Say what stands at a place now.
    def look(self, folder: Path, place: Place) -> Seen:
        path = Path(folder) / place.file
        stamp, found = self._read(path)
        known = self._seen.get((path, place))
        if known is not None and known[0] == stamp:
            return known[1]
        # What was found last is nearer to the truth than what was remembered long ago.
        seen = find_place(place, found, known[1].place if known is not None else None)
        if seen.piece is None and known is not None and known[1].place != place:
            seen = find_place(place, found)
        if seen.piece is None and known is not None:
            # The piece may come back, and then the newest mark counts.
            seen.place = known[1].place
        self._seen[(path, place)] = (stamp, seen)
        return seen

    # Say whether a file that was looked at is not the same any more.
    def news(self) -> bool:
        return any(_stamp(path) != stamp for path, (stamp, _found) in self._files.items())

    # Forget everything, because other places are looked at now.
    def forget(self) -> None:
        self._files.clear()
        self._seen.clear()


# Find a place in a file that was read. "newest" is what was found of it last.
def find_place(place: Place, found: Pieces | str, newest: Place | None = None) -> Seen:
    if isinstance(found, str):
        return Seen(place, problem=found)
    fitting = find_again(found, (newest or place).mark)
    if not fitting:
        return Seen(place, problem=f"This piece is not in “{Path(place.file).name}” any more", found=found)
    if len(fitting) > 1:
        # Each of them is remembered by its number, so that choosing one settles it.
        choices = [(one.line, words_alone(found, one).split("\n")[0], Place(place.file, mark_of(found, one))) for one in fitting[:MOST_CHOICES]]
        return Seen(place, problem=f"It could be one of {len(fitting)} places in “{Path(place.file).name}”", choices=choices, found=found)
    piece = fitting[0]
    return Seen(Place(place.file, mark_of(found, piece)), words_alone(found, piece), piece.line, found=found, piece=piece)


__all__ = ["CannotArrange", "Gathered", "Place", "Seen", "find_place", "put_back", "words_alone"]
