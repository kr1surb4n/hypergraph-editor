# Pure helpers that turn a folder's read-only listing into a merged scene view.

from __future__ import annotations

import copy
import math
from pathlib import Path

from workspace_shell_dpg.listing import list_entries

from workspace_shell_dpg.scene import Scene, SceneCard


# Default size for a file-backed card that has no saved view state to copy.
_DEFAULT_CARD_W = 160.0
_DEFAULT_CARD_H = 80.0
# Grid origin and spacing used to auto-place newly discovered entries.
_AUTO_LAYOUT_ORIGIN_X = 50.0
_AUTO_LAYOUT_ORIGIN_Y = 50.0
_AUTO_LAYOUT_COL_GAP = 220.0
_AUTO_LAYOUT_ROW_GAP = 100.0


# Decide whether a saved card represents a file or folder on disk rather than a virtual note.
def _is_file_backed(card: SceneCard) -> bool:
    # A link points at a file elsewhere, so this folder's listing has no say in it.
    if card.proxy is not None:
        return False
    # A non-empty source path marks a filesystem-backed card.
    if card.source_path:
        return True
    # Older or hand-built records may rely on kind or a filesystem-style placement id.
    return card.kind in ("file", "folder") or str(card.placement_id).startswith("fs:")


# Build the stable placement id for an entry from its relative source path.
def _entry_id(rel_path: str) -> str:
    # Keep the id namespaced so it cannot collide with virtual note ids.
    return f"fs:{rel_path}"


# List the places of saved file cards under their path and their id, for quick lookups.
def _places_by_name(saved_cards: list[SceneCard]) -> dict[str, list[int]]:
    places: dict[str, list[int]] = {}
    for index, card in enumerate(saved_cards):
        if _is_file_backed(card):
            names = {str(card.placement_id)} | ({_entry_id(card.source_path)} if card.source_path else set())
            for name in names:
                places.setdefault(name, []).append(index)
    return places


# Name a file by its slot on the disk and the time it was last written.
# A rename changes neither, while a new file in a reused slot has another time.
def _file_id(path: Path) -> str | None:
    try:
        info = path.lstat()
    except OSError:
        return None
    return f"{info.st_ino}:{info.st_mtime_ns}"


# Merge the current folder listing with saved view state into one scene.
# A given dictionary is filled with the ids that changed because a file was renamed.
def build_folder_scene(
    folder: Path, saved: Scene | None = None, include_hidden: bool = False, renames: dict[str, str] | None = None
) -> Scene:
    # Treat a missing saved scene as empty so callers can pass None.
    if saved is None:
        saved = Scene()
    folder = Path(folder)

    # Read the direct entries; the listing is read-only and sorted. Hidden dotfiles are off by default.
    if include_hidden:
        entries = list(list_entries(folder))
    else:
        entries = [entry for entry in list_entries(folder) if not entry.hidden]

    # Match each current entry to a saved file-backed card, if any.
    saved_cards = list(saved.cards)
    places = _places_by_name(saved_cards)
    used_indices: set[int] = set()
    planned: list[tuple[object, int | None]] = []
    for entry in entries:
        # The first saved card that no other file has taken yet.
        candidates = places.get(_entry_id(entry.rel_path), ())
        saved_index = next((index for index in candidates if index not in used_indices), None)
        if saved_index is not None:
            used_indices.add(saved_index)
        planned.append((entry, saved_index))

    # Give unmatched entries the card of a vanished file that was the very same file on disk.
    file_ids = {entry.rel_path: _file_id(folder / entry.rel_path) for entry in entries}
    lost = {
        card.file_id: index
        for index, card in enumerate(saved_cards)
        if index not in used_indices and card.file_id and _is_file_backed(card)
    }
    renamed: dict[str, str] = {}
    for position, (entry, saved_index) in enumerate(planned):
        found = lost.pop(file_ids[entry.rel_path], None) if saved_index is None else None
        if found is not None:
            used_indices.add(found)
            planned[position] = (entry, found)
            renamed[saved_cards[found].placement_id] = _entry_id(entry.rel_path)

    if renames is not None:
        renames.update(renamed)

    # Auto-layout only the entries that have no saved view state.
    new_entries = [item for item in planned if item[1] is None]
    auto_positions: dict[str, tuple[float, float]] = {}
    if new_entries:
        count = len(new_entries)
        # A square-ish grid keeps the layout deterministic and compact.
        cols = max(1, math.ceil(math.sqrt(count)))
        # New files go below everything already arranged, never on top of it.
        arranged = [saved_cards[index] for _, index in planned if index is not None]
        arranged += [card for card in saved_cards if not _is_file_backed(card) and not card.ephemeral]
        bottom = max((placed.y + placed.h for placed in Scene(cards=arranged).layout()), default=None)
        top = _AUTO_LAYOUT_ORIGIN_Y if bottom is None else bottom + _AUTO_LAYOUT_ROW_GAP - _DEFAULT_CARD_H
        for index, (entry, _) in enumerate(new_entries):
            auto_positions[entry.rel_path] = (
                _AUTO_LAYOUT_ORIGIN_X + (index % cols) * _AUTO_LAYOUT_COL_GAP,
                top + (index // cols) * _AUTO_LAYOUT_ROW_GAP,
            )

    # Build file-backed cards in listing order, overlaying saved view state when matched.
    result_cards: list[SceneCard] = []
    used_ids: set[str] = set()
    for entry, saved_index in planned:
        placement_id = _entry_id(entry.rel_path)
        kind = "folder" if entry.is_dir else "file"
        if saved_index is None:
            # New entry: deterministic auto-layout and the path/name default representation.
            x, y = auto_positions[entry.rel_path]
            card = SceneCard(
                placement_id=placement_id,
                x=x,
                y=y,
                w=_DEFAULT_CARD_W,
                h=_DEFAULT_CARD_H,
                label=entry.rel_path,
                kind=kind,
                representation_id="path_name",
                source_path=entry.rel_path,
                file_id=file_ids[entry.rel_path],
            )
        else:
            saved_card = saved_cards[saved_index]
            # Restore everything the user arranged, but take name, kind and file facts from the disk.
            was_renamed = saved_card.placement_id in renamed
            card = copy.copy(saved_card)
            card.placement_id = placement_id
            card.kind = kind
            card.label = entry.rel_path if was_renamed or not saved_card.label else saved_card.label
            card.representation_id = saved_card.representation_id or "path_name"
            card.source_path = entry.rel_path
            card.file_id = file_ids[entry.rel_path]
            # File-backed cards are durable view state and must never be treated as ephemeral.
            card.ephemeral = False
        card.leads_to, card.missing = entry.leads_to, not entry.reached
        result_cards.append(card)
        used_ids.add(placement_id)

    # Keep everything else that lives on the canvas, without duplicates.
    parked: list[SceneCard] = list(saved.parked)
    for index, card in enumerate(saved_cards):
        if _is_file_backed(card):
            # A file that is not there now keeps its saved place for when it returns.
            if index not in used_indices and _entry_id(card.source_path or "") not in used_ids:
                parked.append(copy.copy(card))
            continue
        # Throwaway helpers are never kept, and an id can be on the canvas only once.
        if card.ephemeral or card.placement_id in used_ids:
            continue
        kept = copy.copy(card)
        # Relations and groups follow files that were renamed.
        if kept.ends is not None:
            kept.ends = tuple(renamed.get(name, name) for name in kept.ends)
        if kept.members is not None:
            kept.members = tuple(renamed.get(name, name) for name in kept.members)
        result_cards.append(kept)
        used_ids.add(card.placement_id)

    return Scene(cards=result_cards, parked=parked, far=dict(saved.far))

