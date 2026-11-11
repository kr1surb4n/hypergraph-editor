# Pure save/load of the shell canvas sidecar that holds durable scene cards and view state.

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from workspace_shell_dpg.scene import Scene, SceneCard

# The namespaced folder that holds this shell's canvas sidecar.
SIDECAR_DIR = ".canvas"
# The versioned document name for the shell canvas sidecar.
DOC_NAME = "shell_canvas.json"
# The document version this persistence layer writes for new shell canvas saves.
VERSION = 2
# Older sidecar versions this layer still reads, so saved virtual notes keep loading after an upgrade.
SUPPORTED_VERSIONS = (1, 2)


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
    # Remember the file-backed source path when the card points at a real filesystem object.
    if card.source_path:
        card_dict["source_path"] = card.source_path
    return card_dict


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
        source_path=str(record.get("source_path") or "") or None,
    )


# Write the scene into the versioned shell canvas sidecar, atomically, keeping durable cards only.
def save_shell_canvas(folder: Path, scene: Scene) -> None:
    # Save into the canvas sidecar folder, creating it when the folder is fresh.
    sidecar = Path(folder) / SIDECAR_DIR
    sidecar.mkdir(parents=True, exist_ok=True)
    # Only durable cards are written, so ephemeral helpers never reach the file.
    document = {
        "version": VERSION,
        "cards": [_card_to_dict(card) for card in scene.durable_cards()],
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


# Read the versioned shell canvas sidecar back into a scene, or an empty scene when absent.
def load_shell_canvas(folder: Path) -> Scene:
    path = Path(folder) / SIDECAR_DIR / DOC_NAME
    # A folder without a sidecar has no saved shell canvas yet, so start empty.
    if not path.is_file():
        return Scene()
    document = json.loads(path.read_text(encoding="utf-8"))
    # Read sidecars from older or current versions so saved virtual notes keep loading.
    version = int(document.get("version") or 1)
    if version not in SUPPORTED_VERSIONS:
        raise ValueError(f"unsupported shell canvas version: {version}")
    scene = Scene()
    # Restore every saved durable card, skipping any helper the save step left out.
    for record in document.get("cards", []):
        card = _card_from_dict(record)
        if card is not None:
            scene.cards.append(card)
    return scene
