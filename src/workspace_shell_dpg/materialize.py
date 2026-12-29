# Turns a group into a real folder: works out what goes there, and makes the folder as one step with a way back.

from __future__ import annotations

import errno
import os
import re
import uuid
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from workspace_shell_dpg.canvas_state import ShellCanvasData
from workspace_shell_dpg.files import _identity, _to_trash, rename_without_overwriting, tied_here
from workspace_shell_dpg.note_lines import plain_words
from workspace_shell_dpg.piece_cards import follow_files
from workspace_shell_dpg.persistence import DOC_NAME, LIBRARY_NAME, SIDECAR_DIR, Saved, document_of, read_saved, save_document
from workspace_shell_dpg.relations import name_of_end
from workspace_shell_dpg.scene import Scene, SceneCard, portal_target_path
from workspace_shell_dpg.sources import FILE_ID_PREFIX, READ_ONLY
from workspace_shell_dpg.values import fill, filled, values_around

# Size of the folder's card, and the corner where things begin on its canvas.
CARD_W, CARD_H = 180.0, 80.0
CORNER = 50.0

# The first words of a note name its file, up to this many letters.
MOST_NAME = 50


class NotPossible(ValueError):
    # Says in plain words why a group cannot become a folder.
    pass


@dataclass
class FolderStep:
    # One new folder: its canvas, the notes that become files, and the files that move into it.
    target: Path
    document: dict[str, Any]
    notes: dict[str, bytes]
    # The real files as (card, path).
    moves: list[tuple[str, Path]]
    # How the folder looked when it was finished: which files moved, and what was written.
    _moved: dict[str, tuple[int, int]] = field(default_factory=dict)
    _canvas: Saved = Saved(None, None)

    # Name the files that would have to be unlocked first.
    def locked(self, unlocked: set[str]) -> list[str]:
        return [source.name for card, source in self.moves if card not in unlocked]

    # Follow cards whose files were renamed outside.
    def renamed(self, names: dict[str, str]) -> FolderStep:
        return replace(self, moves=[(names.get(card, card), source) for card, source in self.moves])

    # Make the folder and fill it. When anything goes wrong, everything is as before.
    def do(self) -> None:
        # This fails when the name is taken, so whatever is in the folder later is ours.
        os.mkdir(self.target)
        sidecar, written, moved = self.target / SIDECAR_DIR, [], []
        try:
            sidecar.mkdir()
            save_document(self.target, self.document)
            for name, content in self.notes.items():
                written.append(self.target / name)
                with open(written[-1], "xb") as handle:
                    handle.write(content)
            for _card, source in self.moves:
                rename_without_overwriting(source, self.target / source.name)
                moved.append(source)
            self._canvas = read_saved(self.target)
            self._moved = {source.name: _identity(self.target / source.name) for source in moved}
        except BaseException:
            for source in reversed(moved):
                rename_without_overwriting(self.target / source.name, source)
            # Only what was written a moment ago goes, one by one. A folder with anything else in it stays.
            for path in (*written, sidecar / DOC_NAME, sidecar / LIBRARY_NAME):
                path.unlink(missing_ok=True)
            for place in (sidecar, self.target):
                if place.exists():
                    place.rmdir()
            raise

    # Say whether somebody worked in the folder since it was made.
    def _was_worked_in(self) -> bool:
        sidecar = self.target / SIDECAR_DIR
        try:
            return (
                set(os.listdir(self.target)) != {SIDECAR_DIR, *self.notes, *self._moved}
                or not set(os.listdir(sidecar)) <= {DOC_NAME, LIBRARY_NAME}
                or read_saved(self.target) != self._canvas
                or any((self.target / name).read_bytes() != content for name, content in self.notes.items())
                or any(_identity(self.target / name) != known for name, known in self._moved.items())
            )
        except OSError:
            return True

    # Put the files back and the folder in the trash, but only when nobody worked in it.
    def undo(self) -> None:
        if self._was_worked_in():
            raise OSError(errno.EBUSY, f"“{self.target.name}” was changed since, so it stays as it is")
        back = []
        try:
            for _card, source in self.moves:
                rename_without_overwriting(self.target / source.name, source)
                back.append(source)
            _to_trash(self.target)
        except BaseException:
            for source in reversed(back):
                rename_without_overwriting(source, self.target / source.name)
            raise

    # Say the change in a few words.
    def words(self) -> str:
        moved = f", moved into it: {[str(source) for _card, source in self.moves]}" if self.moves else ""
        return f"made folder {str(self.target)!r} from a group{moved}"


# List the cards of real files and folders of this canvas that are in a group.
def real_files(scene: Scene, group_id: str) -> list[SceneCard]:
    inside = [scene.find_card(name) for name in scene.with_members([group_id])]
    return [card for card in inside if card is not None and card.kind in ("file", "folder") and card.proxy is None and card.source_path]


# Make a file name from the first words of a note, one that nobody has yet.
def file_name_for(text: str, taken: set[str]) -> str:
    first = next((line for line in text.splitlines() if line.strip()), "")
    first = plain_words(first).strip() or first
    stem = " ".join(re.sub(r"[/\\\x00-\x1f\x7f]+", " ", first).split()).lstrip(". ")[:MOST_NAME].rstrip(". ") or "Note"
    name, number = f"{stem}.md", 2
    # Some disks do not tell capital letters from small ones.
    while name.casefold() in taken:
        name, number = f"{stem} {number}.md", number + 1
    taken.add(name.casefold())
    return name


# Write a path that was seen from one folder as it is seen from another. Complete paths stay.
# A path with values in it is given as it reads too, and keeps its values.
def _seen_from(path: str, old: Path, new: Path, reads: str | None = None) -> str:
    if reads is not None and reads != path:
        complete = os.path.isabs(reads) or reads.startswith("~")
        return path if complete else os.path.join(os.path.relpath(old, new), path)
    if not path or os.path.isabs(path) or path.startswith("~"):
        return path
    return os.path.relpath(os.path.normpath(old / path), new)


# Work out the whole move. Give back the step for the disk and the cards that stay on this canvas.
# The paths on the canvas must already follow the folders that move along.
def plan(scene: Scene, folder: Path, group: SceneCard, name: str, notes_as_files: bool) -> tuple[FolderStep, list[SceneCard]]:
    target, known, around = folder / name, scene.index(), scene.groups_around()
    inside = [one for one in scene.with_members([group.placement_id]) if one != group.placement_id and one in known]
    files = real_files(scene, group.placement_id)
    gone = [card.source_path for card in files if not os.path.lexists(folder / card.source_path)]
    if gone:
        raise NotPossible(f"“{gone[0]}” is not there any more. Reload to see what is.")

    tied = next((reason for card in files if (reason := tied_here(card.source_path, card.leads_to))), None)
    if tied:
        raise NotPossible(tied)

    # Notes get a file and with it a new id. One that uses values stays a note, because a file cannot fill them in.
    new_ids, notes, taken = {}, {}, {card.source_path.casefold() for card in files}
    for one in inside:
        card = known[one]
        uses_values = fill(card.note_text, values_around(scene, one, around)) != card.note_text
        if notes_as_files and card.kind == "note" and card.proxy is None and not uses_values:
            file = file_name_for(card.note_text, taken)
            words = card.note_text if card.note_text.endswith("\n") or not card.note_text else f"{card.note_text}\n"
            notes[file], new_ids[one] = words.encode("utf-8", errors="backslashreplace"), f"{FILE_ID_PREFIX}{file}"

    # Relations go along when everything they join does. Those about relations have to wait for these.
    going = set(inside)
    waiting = [card for card in scene.cards if card.ends is not None]
    while ready := [card for card in waiting if going.issuperset(card.ends)]:
        going |= {card.placement_id for card in ready}
        waiting = [card for card in waiting if card.placement_id not in going]

    there = [_card_there(known[one], folder, target, new_ids, portal_target_path(filled(scene, known[one], around))) for one in (card.placement_id for card in scene.cards) if one in going]
    values = {**values_around(scene, group.placement_id, around), **(group.values or {})}
    if values:
        # The frame goes along, because it is what carries the values.
        members = tuple(new_ids.get(one, one) for one in group.members if one in known)
        there.append(replace(group, members=members, values=values, collapsed=False, hidden=False, z=0, selected=False))
    # Files that go along are beside their pieces again; all others are further away now, or in the new folder.
    along = {card.source_path for card in files}
    for card in there:
        follow_files(card, lambda path: None if path.partition("/")[0] in along else _seen_from(path, folder, target))
    _move_to_corner(there)
    document = document_of(target, ShellCanvasData(canvas={"canvas_id": str(target), "source": str(target), "title": name}, scene=Scene(cards=there)))
    step = FolderStep(target, document, notes, [(card.placement_id, folder / card.source_path) for card in files])
    return step, _cards_here(scene, group, name, going, new_ids)


# Copy a card for the canvas of the new folder.
def _card_there(card: SceneCard, folder: Path, target: Path, new_ids: dict[str, str], leads_to: str | None) -> SceneCard:
    clone = replace(card, selected=False)
    new = new_ids.get(card.placement_id)
    if new is not None:
        path = new.removeprefix(FILE_ID_PREFIX)
        clone = replace(clone, placement_id=new, kind="file", label=path, source_path=path, representation_id="preview", note_text="")
    if clone.members is not None:
        clone.members = tuple(new_ids.get(name, name) for name in clone.members)
    if clone.ends is not None:
        clone.ends = tuple(new_ids.get(name, name) for name in clone.ends)
    # Paths are seen from the new folder now.
    if clone.proxy is not None:
        clone.proxy = {**clone.proxy, "canvas": _seen_from(str(clone.proxy["canvas"]), folder, target)}
    if clone.origin and isinstance(clone.origin.get("canvas"), str):
        clone.origin = {**clone.origin, "canvas": _seen_from(clone.origin["canvas"], folder, target)}
    leads = clone.portal.get("target") if isinstance(clone.portal, dict) else None
    if isinstance(leads, dict) and isinstance(leads.get("path"), str):
        clone.portal = {**clone.portal, "target": {**leads, "path": _seen_from(leads["path"], folder, target, leads_to)}}
    return clone


# Move everything together so that it begins at the corner of the canvas.
def _move_to_corner(cards: list[SceneCard]) -> None:
    placed = [one for one in Scene(cards=cards).layout() if one.card.ends is None]
    things = placed or [card for card in cards if card.ends is None]
    left, top = min((one.x for one in things), default=CORNER), min((one.y for one in things), default=CORNER)
    for card in cards:
        # The place of a relation is only a distance from its middle.
        if card.ends is None:
            card.x, card.y = card.x + CORNER - left, card.y + CORNER - top


# Work out what stays here: the folder in place of the group, and links for relations that reach into it.
def _cards_here(scene: Scene, group: SceneCard, name: str, going: set[str], new_ids: dict[str, str]) -> list[SceneCard]:
    known, outer = scene.index(), scene.groups_around().get(group.placement_id)
    x, y, _w, _h = scene.bounds(group.placement_id)
    made = SceneCard(
        f"{FILE_ID_PREFIX}{name}", x, y, CARD_W, CARD_H, name, "folder", z=group.z,
        representation_id="path_name", source_path=name, hidden=group.hidden, graph=group.graph,
    )
    # What stands for each end that is not here any more.
    stands_for = {group.placement_id: made}
    here = [made if card is group else card for card in scene.cards if card.placement_id not in going]
    for relation in [card for card in here if card.ends is not None]:
        for end in relation.ends:
            if end in going and end not in stands_for:
                stands_for[end] = _link_to(known[end], name, new_ids)
                if stands_for[end] is None:
                    raise NotPossible(
                        f"“{relation.label}” joins “{name_of_end(end, known)}” with something outside of the group. "
                        "Remove that relation, or put everything it joins into the group."
                    )
        relation.ends = tuple(stands_for[end].placement_id if end in stands_for else end for end in relation.ends)
    along = {known[one].source_path for one in going if known[one].source_path and known[one].proxy is None}
    for card in here:
        follow_files(card, lambda path: os.path.join(name, path) if path.partition("/")[0] in along else None)
    links = [card for card in stands_for.values() if card is not made]
    for link in links:
        # Find room one after the other, so that they do not cover each other or the folder.
        link.x, link.y = Scene(cards=[card for card in here if card.ends is None]).free_spot(link.x, link.y, link.w, link.h)
        here.append(link)
    if outer is not None:
        members = [made.placement_id if one == group.placement_id else one for one in outer.members]
        outer.members = (*members, *(link.placement_id for link in links))
    return here


# Make a link to a thing that moved into the new folder, or give None when it cannot be linked.
def _link_to(card: SceneCard, canvas: str, new_ids: dict[str, str]) -> SceneCard | None:
    fresh = {"placement_id": f"link:{uuid.uuid4().hex}", "selected": False}
    # A link needs no link to itself; a second one to the same original does it.
    if card.proxy is not None:
        return replace(card, **fresh)
    if card.kind not in ("note", "file", "folder"):
        return None
    element = new_ids.get(card.placement_id, card.placement_id)
    if element != card.placement_id:
        fresh |= {"kind": "file", "label": element.removeprefix(FILE_ID_PREFIX), "representation_id": "preview", "note_text": ""}
    proxy = {"canvas": canvas, "element": element, "mutability": READ_ONLY}
    return replace(card, **fresh, proxy=proxy, source_path=None, file_id=None, every=None, origin=None, leads_to=None, extra={})
