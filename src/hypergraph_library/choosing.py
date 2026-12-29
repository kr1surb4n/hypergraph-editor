# Gives the words of only the chosen pieces of a file, with the right indentation, line breaks and commas.

from __future__ import annotations

from collections.abc import Collection

from hypergraph_library.pieces import Piece, Pieces

# Stands for a line break in words that must keep their spaces. No text file holds this sign.
KEPT_BREAK = "\0"

# Between these stands a comma in JSON, and in the short form of YAML.
VALUES = ("pair", "item")


# List what is in a piece, without the attributes, which belong to its head.
def content(piece: Piece) -> list[Piece]:
    return [one for one in piece.children if one.kind != "attribute"]


# Move the lines after the first one from one indentation to another.
def moved_in(words: str, old: str, new: str) -> str:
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


# Say how far a piece is moved in. In YAML that is where it begins, elsewhere how its line begins.
def indent_of(found: Pieces, piece: Piece) -> str:
    begin = found.text.rfind("\n", 0, piece.start) + 1
    before = found.text[begin : piece.start]
    return " " * len(before) if found.language == "yaml" else before[: len(before) - len(before.lstrip())]


# Give the text of a file in which the line breaks inside of long strings are marked.
def with_marks(found: Pieces) -> str:
    text, done, parts = found.text, 0, []
    for first, last in found.fixed:
        if first >= done:
            parts += [text[done:first], text[first:last].replace("\n", KEPT_BREAK)]
            done = last
    return "".join(parts) + text[done:] if parts else text


# Turn the marks into line breaks again.
def unmarked(text: str) -> str:
    return text.replace(KEPT_BREAK, "\n")


# The word that does nothing, in languages whose blocks may not be empty.
NOTHING = {"python": "pass", "bash": ":"}


class _Copy:
    # Prepare to copy from one file.
    def __init__(self, found: Pieces, chosen: Collection[Piece], stand_ins: Collection[Piece] = ()):
        self.found = found
        self.text = with_marks(found)
        self.chosen = {id(one) for one in chosen}
        # The room before each piece, back to the one beside it.
        self.gaps: dict[int, str] = {}
        # The finished words of the chosen pieces, and what is chosen inside of the others.
        self.words: dict[int, str] = {}
        self.inner: dict[int, list[Piece]] = {}
        # In Python and bash a block needs at least one row, so this one becomes a word that does nothing.
        self.stand_ins = {id(one) for one in stand_ins}
        self.chosen |= self.stand_ins

    # Say how far a piece is moved in.
    def _indent(self, piece: Piece) -> str:
        return indent_of(self.found, piece)

    # Get the words of all chosen pieces ready.
    def _prepare(self) -> list[Piece]:
        pieces = [one for one in self.found.all() if one.kind != "attribute"]
        for siblings in (self.found.roots, *(content(one) for one in pieces)):
            for before, piece in zip(siblings, siblings[1:]):
                self.gaps[id(piece)] = self.text[before.end : piece.start]
        whole: dict[int, bool] = {}
        # From the last to the first, so that everything inside a piece is ready before it.
        for piece in reversed(pieces):
            inside = content(piece)
            if id(piece) in self.stand_ins:
                self.words[id(piece)], whole[id(piece)] = NOTHING[self.found.language], False
                continue
            whole[id(piece)] = id(piece) in self.chosen and all(whole[id(one)] for one in inside)
            if whole[id(piece)]:
                continue
            if id(piece) in self.chosen:
                self.words[id(piece)] = self._without_some(piece, inside)
            else:
                self.inner[id(piece)] = [kept for one in inside for kept in ([one] if id(one) in self.chosen else self.inner[id(one)])]
        return pieces

    # Copy everything that is chosen.
    def all(self) -> str:
        pieces = self._prepare()
        words = self._joined(self.found.roots, "", self.found.language == "json", at_left=True)
        # The last line break belongs to a text of several lines in YAML.
        last = next((one for one in reversed(pieces) if id(one) in self.chosen), None)
        first, end = last.spans.get("value", (0, 0)) if last is not None else (0, 0)
        return words + "\n" if self.found.language == "yaml" and self.text[first:end].startswith(("|", ">")) else words

    # Give the whole file, but only with what is chosen.
    def file(self) -> str:
        self._prepare()
        roots = self.found.roots
        if not roots:
            return self.text
        head, tail = self.text[: roots[0].start], self.text[roots[-1].end :]
        commas = self.found.language == "json"
        if not commas:
            head, tail = self._carried(roots, head, tail)
        words = self._joined(roots, head, commas)
        if words != head:
            return words + self._after_last(tail, roots, commas)
        # Between brackets nothing is left, not even room. Elsewhere an empty file is empty.
        return head.rstrip() + tail if commas else (head + tail).strip("\n")

    # What is no piece itself, such as a closing bracket or the line between two documents, stays when its neighbour goes.
    def _carried(self, siblings: list[Piece], head: str, tail: str) -> tuple[str, str]:
        kept = ""
        begun = False
        for one in siblings:
            gap = kept + self.gaps.get(id(one), "")
            used = id(one) in self.chosen or bool(self.inner[id(one)])
            kept = gap.rstrip() if not used and gap.strip() else ""
            self.gaps[id(one)] = gap
            if used and not begun:
                begun = True
                if one is not siblings[0] and gap.strip():
                    head = head.rstrip() + gap if head.strip() else gap.lstrip("\n")
        return head if begun or not kept else head.rstrip(), kept + tail

    # Give what stands behind the last piece. When that one is left out, no comma may stay.
    def _after_last(self, tail: str, siblings: list[Piece], commas: bool) -> str:
        complete = all(id(one) in self.chosen for one in siblings)
        return tail.replace(",", "", 1) if commas and not complete and tail.lstrip().startswith(",") else tail

    # Give the words of a piece of which something inside is left out.
    def _without_some(self, piece: Piece, inside: list[Piece]) -> str:
        head, tail = self.text[piece.start : inside[0].start], self.text[inside[-1].end : piece.end]
        value = piece.spans.get("value")
        commas = self.found.language == "json" or (self.found.language == "yaml" and value is not None and self.text[value[0]] in "[{")
        tail = self._after_last(tail, inside, commas)
        if not commas:
            head, tail = self._carried(inside, head, tail)
        words = self._joined(inside, head, commas)
        return (words if words != head else head.rstrip()) + tail

    # Write the chosen pieces one after the other. What is chosen in a piece that is left out takes its place.
    def _joined(self, siblings: list[Piece], head: str, commas: bool, at_left: bool = False) -> str:
        kept = [(piece, place) for place in siblings for piece in ([place] if id(place) in self.chosen else self.inner[id(place)])]
        renewed = self._renewed(siblings, kept) if commas else set()
        parts = [head]
        before: tuple[Piece, Piece] | None = None
        for number, (piece, place) in enumerate(kept):
            target = "" if at_left else self._indent(place)
            if before is not None:
                parts.append(self._between(before, piece, place, target, number in renewed))
            parts.append(moved_in(self.words.get(id(piece)) or self.text[piece.start : piece.end], self._indent(piece), target))
            if piece.kind in VALUES and number + 1 in renewed and any(one.kind in VALUES for one, _place in kept[number + 1 :]):
                parts.append(",")
            before = (piece, place)
        return "".join(parts)

    # Say before which of the kept pieces the commas have to be written anew. Between old neighbours they stay as they are.
    def _renewed(self, siblings: list[Piece], kept: list[tuple[Piece, Piece]]) -> set[int]:
        places = {id(one): number for number, one in enumerate(siblings)}
        found: set[int] = set()
        first = 0
        # From one value to the next, everything between them is judged together.
        for number in [*(number for number, (piece, _place) in enumerate(kept) if piece.kind in VALUES), len(kept)]:
            among = kept[first : number + 1]
            neighbours = all(one[0] is one[1] and other[0] is other[1] and places[id(other[1])] == places[id(one[1])] + 1 for one, other in zip(among, among[1:]))
            if not neighbours or (number == len(kept) and kept and kept[-1][1] is not siblings[-1]):
                found.update(range(first + 1, number + 1))
            first = number
        return found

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
        upper, line_break, last = gap.rpartition("\n")
        return upper + line_break + target + last.lstrip() if line_break else gap


# Copy only the chosen pieces. What is complete stays as it stands; what is left out leaves no hole.
# A piece whose surrounding piece is left out moves out, so the copy begins at the left edge.
def words_of(found: Pieces, chosen: Collection[Piece]) -> str:
    return unmarked(marked_words_of(found, chosen))


# Do the same for further work: line breaks in long strings are still marked.
def marked_words_of(found: Pieces, chosen: Collection[Piece]) -> str:
    return _Copy(found, chosen).all()


# Find the rows that become "pass" or ":" when their blocks lose everything else.
def _needed(found: Pieces, gone: set[int]) -> list[Piece]:
    rows, needed = [one for one in found.all() if one.kind != "attribute"], []
    # Count the rows that stay, from the innermost ones outwards.
    staying: dict[int, bool] = {}
    for piece in reversed(rows):
        staying[id(piece)] = (id(piece) not in gone and piece.kind != "comment") or any(staying[id(one)] for one in content(piece) if one.kind != "branch")
    for piece in rows:
        body = [one for one in content(piece) if one.kind not in ("branch", "comment")]
        if id(piece) not in gone and "inside" in piece.spans and body and not any(staying[id(one)] for one in body):
            needed.append(body[0])
    return needed


# Give the file without the chosen pieces. Everything else stays as it stands.
def rest_of(found: Pieces, chosen: Collection[Piece]) -> str:
    gone = {id(one) for one in chosen}
    needed = _needed(found, gone) if found.language in NOTHING else []
    return unmarked(_Copy(found, [one for one in found.all() if id(one) not in gone], needed).file())
