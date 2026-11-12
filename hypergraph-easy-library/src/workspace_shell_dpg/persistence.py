# Pure save/load of the shell canvas sidecar that holds durable scene cards and view state.

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from workspace_shell_dpg.canvas_state import ShellCanvasData
from workspace_shell_dpg.scene import Scene, SceneCard

# The namespaced folder that holds this shell's canvas sidecar.
SIDECAR_DIR = ".canvas"
# The versioned document name for the shell canvas sidecar.
DOC_NAME = "shell_canvas.json"
# The document version this persistence layer writes for new shell canvas saves.
VERSION = 3
# Older sidecar versions this layer still reads, so saved virtual notes keep loading after an upgrade.
SUPPORTED_VERSIONS = (1, 2, 3)


# Turn one durable scene card into a plain dictionary for the versioned canvas document.
def _card_to_dict(card: SceneCard) -> dict:
    # Only durable cards arrive here, so ephemeral helpers never get a saved record.
    card_dict = {
        "placement_id": card.placement_id,
        "x": card.x,
        "y": card.y,
        "w": card.w,
        "h": card.h,
        "label": card.label,
        "kind": card.kind,
        "representation_id": card.representation_id,
        "note_text": card.note_text,
    }
    # Remember the file-backed source path whenever it is present, even when empty, so loading stays non-lossy.
    if card.source_path is not None:
        card_dict["source_path"] = card.source_path
    return card_dict


# Read the source path from a saved record without losing an explicit empty string or null.
def _source_path_from_record(record: dict) -> str | None:
    # A missing key means the older record had no source path at all.
    if "source_path" not in record:
        return None
    raw = record.get("source_path")
    # Preserve None explicitly; otherwise stringify the saved value.
    if raw is None:
        return None
    return str(raw)


# Rebuild one scene card from a saved canvas record, or None for ephemeral helpers.
def _card_from_dict(record: dict) -> SceneCard | None:
    # Throwaway helpers are marked ephemeral, and loading must never resurrect them.
    if bool(record.get("ephemeral", False)):
        return None
    # Rebuild the card with its saved placement, view data, source path, and durable note text.
    return SceneCard(
        placement_id=str(record.get("placement_id", "")),
        x=float(record.get("x", 0.0)),
        y=float(record.get("y", 0.0)),
        w=float(record.get("w", 0.0)),
        h=float(record.get("h", 0.0)),
        label=str(record.get("label", "")),
        kind=str(record.get("kind", "")),
        representation_id=str(record.get("representation_id") or "fallback"),
        note_text=str(record.get("note_text") or ""),
        # Restore the source path without collapsing an explicit empty string into None.
        source_path=_source_path_from_record(record),
    )


# Build a minimal canvas document for a folder-backed canvas when none is saved.
def _minimal_canvas(folder: Path) -> dict[str, Any]:
    # Use the folder as the stable source context for this canvas.
    folder_path = str(Path(folder))
    return {
        "canvas_id": folder_path,
        "source": folder_path,
        "title": Path(folder).name,
    }


# Copy a persisted list section so callers get plain JSON-safe records.
def _copy_records(value: Any) -> list[dict[str, Any]]:
    # Missing or non-list sections normalize to an empty list.
    if not isinstance(value, list):
        return []
    # Copy each record mapping so the loaded data stays independent of the raw document.
    records: list[dict[str, Any]] = []
    for item in value:
        if isinstance(item, dict):
            records.append(dict(item))
    return records


# Write the shell canvas data into the versioned sidecar, atomically, keeping durable cards only.
def save_shell_canvas(folder: Path, data: Scene | ShellCanvasData) -> None:
    # Accept a bare scene for compatibility and wrap it in default canvas data.
    if isinstance(data, Scene):
        data = ShellCanvasData(canvas=_minimal_canvas(folder), scene=data)
    # Save into the canvas sidecar folder, creating it when the folder is fresh.
    sidecar = Path(folder) / SIDECAR_DIR
    sidecar.mkdir(parents=True, exist_ok=True)
    # Only durable cards are written, so ephemeral helpers never reach the file.
    document = {
        "version": VERSION,
        "canvas": data.canvas if data.canvas is not None else _minimal_canvas(folder),
        "cards": [_card_to_dict(card) for card in data.scene.durable_cards()],
        "portals": list(data.portals),
        "proxies": list(data.proxies),
    }
    target = sidecar / DOC_NAME
    # Write the finished document to a temp file first, then swap it in one step.
    handle_fd, temp_path = tempfile.mkstemp(dir=sidecar, prefix="shell_canvas-", suffix=".json")
    try:
        with os.fdopen(handle_fd, "w", encoding="utf-8") as handle:
            json.dump(document, handle, indent=2, sort_keys=True, ensure_ascii=False)
            handle.write("\n")
        os.replace(temp_path, target)
    except BaseException:
        # Remove the half-written temp file so a crash cannot leave debris behind.
        Path(temp_path).unlink(missing_ok=True)
        raise


# Read the versioned shell canvas sidecar back into canvas data, or empty data when absent.
def load_shell_canvas(folder: Path) -> ShellCanvasData:
    path = Path(folder) / SIDECAR_DIR / DOC_NAME
    # A folder without a sidecar has no saved shell canvas yet, so start with minimal canvas data.
    if not path.is_file():
        return ShellCanvasData(canvas=_minimal_canvas(folder), scene=Scene(), portals=[], proxies=[])
    document = json.loads(path.read_text(encoding="utf-8"))
    # Read sidecars from older or current versions so saved virtual notes keep loading.
    raw_version = document.get("version")
    # Missing, null, zero, or other falsy versions keep the historical version-1 default.
    if not raw_version:
        version = 1
    else:
        try:
            version = int(raw_version)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"invalid shell canvas version: {raw_version!r}") from exc
    if version not in SUPPORTED_VERSIONS:
        raise ValueError(f"unsupported shell canvas version: {version}")
    scene = Scene()
    # Restore every saved durable card, skipping any helper the save step left out.
    for record in document.get("cards", []):
        card = _card_from_dict(record)
        if card is not None:
            scene.cards.append(card)
    # Synthesize a minimal canvas for older sidecars or documents missing a canvas section.
    canvas = document.get("canvas")
    if canvas is None:
        canvas = _minimal_canvas(folder)
    # Normalize missing portal and proxy sections to empty lists.
    portals = _copy_records(document.get("portals"))
    proxies = _copy_records(document.get("proxies"))
    return ShellCanvasData(canvas=canvas, scene=scene, portals=portals, proxies=proxies)
