# Cards that show pieces of files: which pieces, how much room each gets, and editing one of them.

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from hypergraph_library.arranging import CannotArrange
from hypergraph_library.gathered import Place, Seen, find_place, put_back
from hypergraph_library.marks import mark_of
from hypergraph_library.pieces import Piece, Pieces, pieces_of
from workspace_shell_dpg.text_files import NotText, TextFile, TextStep, digest, open_text, text_step

# The kind and the look of such a card, and under which name it keeps its pieces.
PIECES = "pieces"
# No more than so many pieces are added at once.
MOST_BELONGING = 12


# List the places a card shows. Damaged ones are left out.
def places_of(card: Any) -> list[Place]:
    records = getattr(card, "extra", {}).get(PIECES)
    return [place for one in records if (place := Place.from_record(one)) is not None] if isinstance(records, list) else []


# Give what a card keeps about its places.
def records_of(places: list[Place]) -> list[dict[str, Any]]:
    return [place.as_record() for place in places]


# Let a card follow files that are elsewhere now. "moved" gives the new path of a file, or None.
def follow_files(card: Any, moved: Callable[[str], str | None]) -> None:
    extra = getattr(card, "extra", {})
    # A card of a class and a diagram follow in the same way.
    kept, diagram = extra.get("class"), extra.get("classes")
    if isinstance(kept, dict) and moved(str(kept.get("file"))) is not None:
        card.extra = {**card.extra, "class": {**kept, "file": moved(str(kept["file"]))}}
    if isinstance(diagram, dict) and isinstance(diagram.get("known"), list):
        known = [f"{moved(file) or file}:{name}" for file, _sign, name in (str(one).rpartition(":") for one in diagram["known"])]
        source = str(diagram.get("source"))
        if known != diagram["known"] or moved(source) is not None:
            card.extra = {**card.extra, "classes": {**diagram, "source": moved(source) or source, "known": known}}
    places = places_of(card)
    now = [replace(place, file=moved(place.file) or place.file) for place in places]
    if now != places:
        # A new dictionary, because remembered steps still hold the old one.
        card.extra = {**card.extra, PIECES: records_of(now)}


# Give the path of a file after things in the folder of the canvas got other names.
def renamed_path(path: str, names: dict[str, str]) -> str | None:
    first, slash, rest = path.partition("/")
    return names[first] + slash + rest if first in names else None


# Say what a piece is called, in a few letters.
def name_of(place: Place) -> str:
    name = " ".join((place.mark.name or place.mark.words or place.mark.kind).split())
    return name if len(name) <= 40 else name[:39] + "…"


# Find the piece that is worth showing for a name at a place: a rule, an element, or the function around it.
def belonging_piece(found: Pieces, place: int) -> Piece | None:
    piece = found.at(place)
    if piece is None:
        return None
    around = [piece, *piece.around()]
    wanted = ("function", "class") if any(one.kind == "function" for one in around) else ("rule", "at-rule", "element")
    # In a script outside of any function the whole statement counts.
    return next((one for one in around if one.kind in wanted), around[-1])


# Share the lines of a card among its pieces: each gets what it needs, or the same as the others.
def share_lines(needed: list[int], room: int) -> list[int]:
    given = [0] * len(needed)
    while room > 0 and any(have < need for have, need in zip(given, needed)):
        waiting = [number for number, need in enumerate(needed) if given[number] < need]
        each = max(1, room // len(waiting))
        for number in waiting:
            more = min(each, needed[number] - given[number], room)
            given[number] += more
            room -= more
    return given


# ---- editing one piece ----


@dataclass
class PieceFile(TextFile):
    # One piece of a file, edited alone. "text" is only its words.
    place: Place | None = None
    # Which piece of its card it is.
    number: int = 0

    # Say what is edited.
    @property
    def title(self) -> str:
        return f"{name_of(self.place)} in {self.place.file}"

    # Unsaved words of a piece are kept apart from those of its file.
    @property
    def draft_path(self) -> Path:
        mark = self.place.mark
        return Path(f"{os.fspath(self.path)}/{mark.kind} {mark.name} {mark.number}")


# Find a piece in its file, together with the whole file. Say why when that does not work.
def _look(folder: Path, place: Place) -> tuple[TextFile, Seen]:
    whole = open_text(folder / place.file)
    seen = find_place(place, pieces_of(whole.path, whole.text))
    if seen.piece is None:
        raise NotText(seen.problem)
    return whole, seen


# Read one piece for editing.
def open_piece(folder: Path, card: str, number: int, place: Place) -> PieceFile:
    whole, seen = _look(folder, place)
    return PieceFile(whole.path, seen.words, whole.encoding, whole.mark, whole.line_break, digest(seen.words.encode("utf-8", "surrogatepass")), whole.seen, whole.writable, card, place=seen.place, number=number)


# Work out how the file changes when a piece gets other words. Give the step, or None when nothing changes, and the new place.
# Raises NotText with the reason when it does not work, and UnicodeEncodeError when the file does not know a letter.
def piece_step(folder: Path, file: PieceFile, words: str, sure: bool, as_utf8: bool) -> tuple[TextStep | None, Place] | None:
    whole, seen = _look(folder, file.place)
    if seen.words != words and digest(seen.words.encode("utf-8", "surrogatepass")) != file.known and not sure:
        # Somebody else changed this very piece.
        return None
    try:
        text = put_back(seen.found, seen.piece, words)
    except CannotArrange as reason:
        raise NotText(str(reason)) from None
    before = whole.encode(whole.text)
    after = (replace(whole, encoding="utf-8", mark=b"") if as_utf8 else whole).encode(text)
    found = pieces_of(whole.path, text)
    piece = next((one for one in found.all() if one.start == seen.piece.start and one.kind == seen.piece.kind), None)
    place = Place(file.place.file, mark_of(found, piece)) if piece is not None else seen.place
    return (text_step(file.card, whole.path, before, after) if before != after else None), place
