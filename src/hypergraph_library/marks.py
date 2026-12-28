# Remembers a piece of a file in a few words, and finds it again after the file was edited.

from __future__ import annotations

from dataclasses import asdict, dataclass
from difflib import SequenceMatcher
from typing import Any

from hypergraph_library.pieces import Piece, Pieces
from hypergraph_library.texts import digest

# So many letters beside a piece are remembered.
BESIDE = 40

# So many letters of a piece are remembered, and words count as similar from this share on.
MOST_LETTERS = 200
SIMILAR = 0.6


@dataclass(frozen=True)
class Mark:
    # What has to be remembered of a piece: what it is, what is around it, and what it says.
    kind: str
    name: str
    # The kinds and names of the pieces around it, the nearest first.
    around: tuple[tuple[str, str], ...]
    # Which one it is among pieces with the same kind and name at the same place, counted from 0.
    number: int
    words: str
    content: str
    # What stands right before and right after it.
    before: str
    after: str

    # Give it as something that can be saved as text.
    def as_record(self) -> dict[str, Any]:
        return {**asdict(self), "around": [list(one) for one in self.around]}

    # Read it back.
    @classmethod
    def from_record(cls, record: dict[str, Any]) -> Mark:
        around = tuple((str(kind), str(name)) for kind, name in record["around"])
        return cls(str(record["kind"]), str(record["name"]), around, int(record["number"]), *(str(record[key]) for key in ("words", "content", "before", "after")))


# Name the pieces around a piece.
def _around(piece: Piece) -> tuple[tuple[str, str], ...]:
    return tuple((one.kind, one.name) for one in piece.around())


# Say which one a piece is among its neighbours with the same kind and name.
def _number(found: Pieces, piece: Piece) -> int:
    among = piece.parent.children if piece.parent is not None else found.roots
    alike = [one for one in among if (one.kind, one.name) == (piece.kind, piece.name)]
    return next(number for number, one in enumerate(alike) if one is piece)


# Tell the content of a piece from others. How far lines are moved in says nothing about it.
def _content(words: str) -> str:
    return digest("\n".join(line.strip() for line in words.splitlines()).encode("utf-8", errors="replace"))


# Give the letters right before and right after a piece. Empty room says nothing.
def _beside(found: Pieces, piece: Piece) -> tuple[str, str]:
    before, after = found.text[max(0, piece.start - 5 * BESIDE) : piece.start], found.text[piece.end : piece.end + 5 * BESIDE]
    return "".join(before.split())[-BESIDE:], "".join(after.split())[:BESIDE]


# Remember a piece.
def mark_of(found: Pieces, piece: Piece) -> Mark:
    words = found.text_of(piece)
    return Mark(piece.kind, piece.name, _around(piece), _number(found, piece), words[:MOST_LETTERS], _content(words), *_beside(found, piece))


# Find a remembered piece. Nothing means that it is gone; more than one, that several fit equally well and somebody has to choose.
def find_again(found: Pieces, mark: Mark) -> list[Piece]:
    fitting: list[tuple[tuple, Piece]] = []
    for piece in found.all():
        if piece.kind != mark.kind:
            continue
        words, named, placed = found.text_of(piece), piece.name == mark.name, _around(piece) == mark.around
        # A name says something only when there is one, and only at its old place. Otherwise the words have to be alike.
        sure = named and placed and bool(mark.name)
        same = _content(words) == mark.content
        if not (same or named or placed):
            continue
        alike = 1.0 if same else _alike(words[:MOST_LETTERS], mark.words)
        if same or sure or alike >= SIMILAR:
            beside = sum(one == other for one, other in zip(_beside(found, piece), (mark.before, mark.after)))
            fitting.append(((same, named and placed, placed, named, round(alike, 2), beside), piece))
    if not fitting:
        return []
    best = max(points for points, _piece in fitting)
    equal = [piece for points, piece in fitting if points == best]
    # Only among equals it matters which of its neighbours it was.
    same_number = [piece for piece in equal if piece.name == mark.name and _number(found, piece) == mark.number] if len(equal) > 1 else []
    return same_number or equal


# Say how much of two texts is the same, from 0 to 1.
def _alike(one: str, other: str) -> float:
    match = SequenceMatcher(None, one, other, autojunk=False)
    # The quick answers are never too low, so they can save the slow one.
    return match.ratio() if match.real_quick_ratio() >= SIMILAR and match.quick_ratio() >= SIMILAR else 0.0
