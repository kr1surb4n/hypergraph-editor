# Gives the words of only the chosen pieces of a file, with the right indentation, line breaks and commas.

from __future__ import annotations

from collections.abc import Collection

from hypergraph_library.pieces import Piece, Pieces

# Between these stands a comma in JSON, and in the short form of YAML.
_VALUES = ("pair", "item")


# List what is in a piece, without the attributes, which belong to its head.
def content(piece: Piece) -> list[Piece]:
    return [one for one in piece.children if one.kind != "attribute"]


# Move the lines after the first one from one indentation to another.
def _moved(words: str, old: str, new: str) -> str:
    if old == new or "\n" not in words:
        return words
    first, *others = words.split("\n")
    lines = [first]
    for line in others:
        # A line that stands further left than expected loses only what it has.
        same = 0
        while same < min(len(old), len(line)) and line[same] == old[same]:
            same += 1
        lines.append(new + line[same:] if line.strip() else line)
    return "\n".join(lines)


class _Copy:
    # Prepare to copy from one file.
    def __init__(self, found: Pieces, chosen: Collection[Piece]):
        self.found = found
        self.text = found.text
        self.chosen = {id(one) for one in chosen}
        # The room before each piece, back to the one beside it.
        self.gaps: dict[int, str] = {}
        # The finished words of the chosen pieces, and what is chosen inside of the others.
        self.words: dict[int, str] = {}
        self.inner: dict[int, list[Piece]] = {}

    # Say how far a piece is moved in. In YAML that is where it begins, elsewhere how its line begins.
    def _indent(self, piece: Piece) -> str:
        begin = self.text.rfind("\n", 0, piece.start) + 1
        before = self.text[begin : piece.start]
        return " " * len(before) if self.found.language == "yaml" else before[: len(before) - len(before.lstrip())]

    # Copy everything that is chosen.
    def all(self) -> str:
        pieces = [one for one in self.found.all() if one.kind != "attribute"]
        for siblings in (self.found.roots, *(content(one) for one in pieces)):
            for before, piece in zip(siblings, siblings[1:]):
                self.gaps[id(piece)] = self.text[before.end : piece.start]
        whole: dict[int, bool] = {}
        # From the last to the first, so that everything inside a piece is ready before it.
        for piece in reversed(pieces):
            inside = content(piece)
            whole[id(piece)] = id(piece) in self.chosen and all(whole[id(one)] for one in inside)
            if whole[id(piece)]:
                continue
            if id(piece) in self.chosen:
                self.words[id(piece)] = self._without_some(piece, inside)
            else:
                self.inner[id(piece)] = [kept for one in inside for kept in ([one] if id(one) in self.chosen else self.inner[id(one)])]
        words = self._joined(self.found.roots, "", self.found.language == "json", at_left=True)
        # The last line break belongs to a text of several lines in YAML.
        last = next((one for one in reversed(pieces) if id(one) in self.chosen), None)
        first, end = last.spans.get("value", (0, 0)) if last is not None else (0, 0)
        return words + "\n" if self.found.language == "yaml" and self.text[first:end].startswith(("|", ">")) else words

    # Give the words of a piece of which something inside is left out.
    def _without_some(self, piece: Piece, inside: list[Piece]) -> str:
        head, tail = self.text[piece.start : inside[0].start], self.text[inside[-1].end : piece.end]
        value = piece.spans.get("value")
        commas = self.found.language == "json" or (self.found.language == "yaml" and value is not None and self.text[value[0]] in "[{")
        if commas and tail.lstrip().startswith(","):
            tail = tail.replace(",", "", 1)
        words = self._joined(inside, head, commas)
        return (words if words != head else head.rstrip()) + tail

    # Write the chosen pieces one after the other. What is chosen in a piece that is left out takes its place.
    def _joined(self, siblings: list[Piece], head: str, commas: bool, at_left: bool = False) -> str:
        kept = [(piece, place) for place in siblings for piece in ([place] if id(place) in self.chosen else self.inner[id(place)])]
        last_value = max((number for number, (piece, _place) in enumerate(kept) if piece.kind in _VALUES), default=-1)
        parts = [head]
        before: tuple[Piece, Piece] | None = None
        for number, (piece, place) in enumerate(kept):
            target = "" if at_left else self._indent(place)
            if before is not None:
                parts.append(self._between(before, piece, place, target, commas))
            parts.append(_moved(self.words.get(id(piece)) or self.found.text_of(piece), self._indent(piece), target))
            if commas and piece.kind in _VALUES and number < last_value:
                parts.append(",")
            before = (piece, place)
        return "".join(parts)

    # Give the room between two pieces that were not always neighbours.
    def _between(self, before: tuple[Piece, Piece], piece: Piece, place: Piece, target: str, commas: bool) -> str:
        if place is not before[1]:
            gap = self.gaps[id(place)]
        elif piece.parent is before[0].parent:
            gap = self.gaps[id(piece)]
        else:
            gap = "\n"
        if commas:
            gap = gap.replace(",", "")
        # Nothing may stand behind a comment that goes up to the end of its line.
        if "\n" not in gap and before[0].kind == "comment" and self.found.text_of(before[0]).startswith(("#", "//")):
            gap = "\n"
        return gap[: gap.rfind("\n") + 1] + target if "\n" in gap else gap


# Copy only the chosen pieces. What is complete stays as it stands; what is left out leaves no hole.
# A piece whose surrounding piece is left out moves out, so the copy begins at the left edge.
def words_of(found: Pieces, chosen: Collection[Piece]) -> str:
    return _Copy(found, chosen).all()
