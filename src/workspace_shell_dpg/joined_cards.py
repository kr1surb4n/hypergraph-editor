# Cards with the tests, fixtures and documents of some code, and the arrows that say what they are to it.

from __future__ import annotations

import os
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

from hypergraph_library.gathered import Place, Seen
from hypergraph_library.joined import Join, Joined
from hypergraph_library.marks import mark_of
from hypergraph_library.program_classes import program_language
from hypergraph_library.pieces import NoPieces, Piece, Pieces, open_pieces
from workspace_shell_dpg.class_cards import OF_CODE, class_id, is_python, source_of
from workspace_shell_dpg.names import relation_size
from workspace_shell_dpg.piece_cards import PIECES, places_of, records_of
from workspace_shell_dpg.scene import Scene, SceneCard

# A card of pieces keeps under this name to which card it belongs.
JOINED = "joined"
# So many pieces are on one card, and so many cards come at once.
MOST_PIECES, MOST_CARDS = 12, 8


# Say which file, and which class of it, a card stands for. None means that it is no Python code.
def subject_of(card: Any) -> tuple[str, str] | None:
    kept = class_id(card)
    if kept is not None:
        file, _sign, name = kept.rpartition(":")
        return (file, name) if is_python(card) else None
    source = source_of(card)
    return (source, "") if source is not None and card.kind == "file" and program_language(source) is None else None


# Say to which card a card of pieces belongs.
def joined_to(card: Any) -> str | None:
    kept = getattr(card, "extra", {}).get(JOINED)
    return str(kept["to"]) if isinstance(kept, dict) and "to" in kept else None


# Say whether a canvas has such cards at all, so that all others need no look at tests and documents.
def has_joined(scene: Scene) -> bool:
    return any(joined_to(card) is not None for card in scene.cards)


# Find the piece of a file that a join means: the whole function, or the paragraph.
def _piece(found: Pieces, join: Join) -> Piece | None:
    piece = found.at(join.start)
    if piece is None or not join.name:
        return piece
    last = join.name.rpartition(".")[2]
    return next((one for one in (piece, *piece.around()) if one.kind == "function" and one.name == last), None)


# Turn joins into places, file by file. The files of the closest ones come first.
def places_for(folder: Path, joins: list[Join]) -> dict[str, list[Place]]:
    places: dict[str, list[Place]] = {}
    read: dict[str, Pieces | None] = {}
    for join in joins:
        if join.file not in read:
            try:
                read[join.file] = open_pieces(folder / join.file)
            except NoPieces:
                read[join.file] = None
        found = read[join.file]
        piece = _piece(found, join) if found is not None else None
        if piece is not None:
            place = Place(join.file, mark_of(found, piece))
            if place not in places.setdefault(join.file, []):
                places[join.file].append(place)
    return places


# Make a card for pieces that belong to another card.
def card_for(places: list[Place], to: str, x: float, y: float, w: float, h: float) -> SceneCard:
    return SceneCard(
        f"pieces:{uuid.uuid4().hex}", x, y, w, h, label=os.path.basename(places[0].file), kind=PIECES, representation_id=PIECES,
        extra={PIECES: records_of(places), JOINED: {"to": to}},
    )  # fmt: skip


# Make the arrows from such cards to their code. What does not speak of it any more has none.
def joined_relations(scene: Scene, joined: Joined, look: Callable[[Place], Seen]) -> list[SceneCard]:
    index, relations = scene.index(), []
    for card in scene.cards:
        target = index.get(joined_to(card) or "")
        subject = subject_of(target) if target is not None else None
        if subject is None:
            continue
        joins = joined.about(*subject)
        words: dict[str, None] = {}
        for place in places_of(card):
            mine = [join for join in joins if join.file == place.file]
            seen = look(place) if mine else None
            if seen is not None and seen.piece is not None:
                words |= dict.fromkeys(join.kind for join in mine if seen.piece.start <= join.start < seen.piece.end)
        if words:
            word = ", ".join(words)
            relation = SceneCard(
                f"code:joined:{card.placement_id}", 0.0, 0.0, *relation_size(word), label=word, kind="relation", representation_id="relation",
                ephemeral=True, ends=(card.placement_id, target.placement_id), written_in=places_of(card)[0].file, extra={OF_CODE: next(iter(words))},
            )  # fmt: skip
            relations.append(relation)
    return relations
