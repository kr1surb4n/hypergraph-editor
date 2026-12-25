# Pure helpers that turn a folder's read-only listing into a merged scene view.

from __future__ import annotations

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
    # A non-empty source path marks a filesystem-backed card.
    if card.source_path:
        return True
    # Older or hand-built records may rely on kind or a filesystem-style placement id.
    return card.kind in ("file", "folder") or str(card.placement_id).startswith("fs:")


# Build the stable placement id for an entry from its relative source path.
def _entry_id(rel_path: str) -> str:
    # Keep the id namespaced so it cannot collide with virtual note ids.
    return f"fs:{rel_path}"


# Find a saved file-backed card matching one current listing entry, or None when new.
def _find_saved_for_entry(entry_rel: str, saved_cards: list[SceneCard], used: set[int]) -> int | None:
    target_id = _entry_id(entry_rel)
    for index, card in enumerate(saved_cards):
        # Skip cards already claimed by an earlier entry.
        if index in used:
            continue
        # Only filesystem-backed saved cards can match a listed entry.
        if not _is_file_backed(card):
            continue
        # Match by source path first, then fall back to the stable placement id.
        if card.source_path == entry_rel or card.placement_id == target_id:
            return index
    return None


# Copy one durable non-file-backed card out of the saved scene without mutating the original.
def _copy_card(card: SceneCard) -> SceneCard:
    # Rebuild the card so the merged scene owns its own record.
    return SceneCard(
        placement_id=card.placement_id,
        x=card.x,
        y=card.y,
        w=card.w,
        h=card.h,
        label=card.label,
        kind=card.kind,
        selected=card.selected,
        representation_id=card.representation_id,
        ephemeral=card.ephemeral,
        note_text=card.note_text,
        source_path=card.source_path,
        portal=card.portal,
    )


# Merge the current folder listing with saved view state into one scene.
def build_folder_scene(folder: Path, saved: Scene | None = None, include_hidden: bool = False) -> Scene:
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
    used_indices: set[int] = set()
    planned: list[tuple[object, int | None]] = []
    for entry in entries:
        saved_index = _find_saved_for_entry(entry.rel_path, saved_cards, used_indices)
        if saved_index is not None:
            used_indices.add(saved_index)
        planned.append((entry, saved_index))

    # Auto-layout only the entries that have no saved view state.
    new_entries = [item for item in planned if item[1] is None]
    auto_positions: dict[str, tuple[float, float]] = {}
    if new_entries:
        count = len(new_entries)
        # A square-ish grid keeps the layout deterministic and compact.
        cols = max(1, math.ceil(math.sqrt(count)))
        for index, (entry, _) in enumerate(new_entries):
            auto_positions[entry.rel_path] = (
                _AUTO_LAYOUT_ORIGIN_X + (index % cols) * _AUTO_LAYOUT_COL_GAP,
                _AUTO_LAYOUT_ORIGIN_Y + (index // cols) * _AUTO_LAYOUT_ROW_GAP,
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
            )
        else:
            saved_card = saved_cards[saved_index]
            # Restore saved placement and view fields, but keep the stable id and current kind.
            label = saved_card.label if saved_card.label else entry.rel_path
            representation_id = saved_card.representation_id if saved_card.representation_id else "path_name"
            # Restore the saved size verbatim, including a literal zero, instead of falling back to defaults.
            w = saved_card.w
            h = saved_card.h
            card = SceneCard(
                placement_id=placement_id,
                x=saved_card.x,
                y=saved_card.y,
                w=w,
                h=h,
                label=label,
                kind=kind,
                selected=saved_card.selected,
                representation_id=representation_id,
                # File-backed cards are durable view state and must never be treated as ephemeral.
                ephemeral=False,
                note_text=saved_card.note_text,
                source_path=entry.rel_path,
            )
        result_cards.append(card)
        used_ids.add(placement_id)

    # Preserve durable virtual notes from the saved scene, without duplicates.
    for card in saved_cards:
        # File-backed cards are already represented by the current listing or omitted.
        if _is_file_backed(card):
            continue
        # Throwaway helpers are never kept on the merged canvas.
        if card.ephemeral:
            continue
        # Skip notes that collide with an already placed card id.
        if card.placement_id in used_ids:
            continue
        result_cards.append(_copy_card(card))
        used_ids.add(card.placement_id)

    return Scene(cards=result_cards)


# Backward/alternative friendly aliases for callers.
build_scene = build_folder_scene
merge_folder_scene = build_folder_scene
merge_scene = build_folder_scene
