# Links to things on other canvases: finding the original, reading it and writing to it.

from __future__ import annotations

import json
import os
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from hypergraph_library import Library, Thing
from workspace_shell_dpg.names import short_name
from workspace_shell_dpg.persistence import CanvasFile, DOC_NAME, SIDECAR_DIR, load_shell_canvas, locked, write_document
from workspace_shell_dpg.scene import Scene, SceneCard

# What a link may do to its original.
READ_ONLY = "read_only_linked"
READ_WRITE = "read_write_linked"

READ_ONLY_REASON = "Linked data is read-only. Right-click the card and choose Allow editing the original."

# The biggest text file that may be copied into a note, in bytes.
MAX_COPY_BYTES = 64 * 1024

# Placement ids of files start with this, followed by the file's path in its folder.
FILE_ID_PREFIX = "fs:"


@dataclass(frozen=True)
class SourceEdit:
    # One change made to a note on another canvas.
    proxy: dict[str, Any]
    before: str
    after: str


# Say whether a link may change its original.
def may_edit_source(card: SceneCard) -> bool:
    return card.proxy is not None and card.proxy.get("mutability") == READ_WRITE


# Find the folder a link points into.
def source_folder(folder: Path, proxy: dict[str, Any]) -> Path:
    return (Path(folder) / str(proxy["canvas"])).resolve()


# Give a linked file's path as seen from the canvas that holds the link, or None for other links.
def source_file_path(proxy: dict[str, Any]) -> str | None:
    element = str(proxy["element"])
    if not element.startswith(FILE_ID_PREFIX):
        return None
    return os.path.normpath(os.path.join(str(proxy["canvas"]), element[len(FILE_ID_PREFIX) :]))


# Bring every link on a canvas up to date with its original.
def refresh_links(folder: Path, scene: Scene) -> None:
    # Read each other canvas only once, however many links lead there.
    # The other canvas is read as saved, so links in both directions never go round in circles.
    canvases: dict[Path, Scene] = {}
    for card in scene.cards:
        if card.proxy is None:
            continue
        path = source_file_path(card.proxy)
        if path is not None:
            real = Path(folder) / path
            card.source_path = path
            card.missing = not os.path.exists(real)
            if not card.missing:
                card.kind = "folder" if real.is_dir() else "file"
            continue
        other = source_folder(folder, card.proxy)
        if other not in canvases:
            canvases[other] = CanvasFile(other).load().scene
        source = canvases[other].find_card(str(card.proxy["element"]))
        card.missing = source is None or source.kind != "note"
        # A lost original leaves the last known words in place.
        if not card.missing:
            card.note_text = source.note_text


# Change the words of a note on another canvas. Give back the reason when it was not done.
def write_source_note(folder: Path, edit: SourceEdit, backwards: bool = False) -> str | None:
    expected, wanted = (edit.after, edit.before) if backwards else (edit.before, edit.after)
    sidecar = source_folder(folder, edit.proxy) / SIDECAR_DIR
    try:
        # Another window may be saving that canvas right now.
        with locked(sidecar):
            return _write_note(sidecar, str(edit.proxy["element"]), expected, wanted)
    except OSError as error:
        return f"The original could not be opened: {error.strerror or error}"


# Change one note in a saved canvas, if it still says what is expected.
def _write_note(sidecar: Path, element: str, expected: str, wanted: str) -> str | None:
    try:
        # Reading it the normal way first refuses damaged and too new canvases.
        load_shell_canvas(sidecar.parent)
        document = json.loads((sidecar / DOC_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError, AttributeError) as error:
        return f"The original could not be opened: {error}"
    for record in document.get("cards") or []:
        if record.get("placement_id") != element:
            continue
        # Never write over words nobody here has seen.
        if str(record.get("note_text") or "") != expected:
            return "The original has changed in the meantime, so it was left alone. Reload to see it."
        record["note_text"] = wanted
        try:
            write_document(sidecar, document)
        except OSError as error:
            return f"The original could not be saved: {error.strerror or error}"
        _tell_library(sidecar.parent, element, wanted)
        return None
    return "Source not found"


# Give a note its new name in the library too, when something joins it there.
def _tell_library(folder: Path, element: str, words: str) -> None:
    library = Library(folder)
    try:
        thing = library.get(element)
        if isinstance(thing, Thing):
            named = SceneCard(element, 0.0, 0.0, 0.0, 0.0, kind="note", note_text=words)
            library.change(things=[replace(thing, name=short_name(named))])
    except (OSError, ValueError):
        # The note itself is saved, and the name is written again with that canvas.
        pass


# Read what a real copy of a card would contain, as (words, None) or (None, reason).
def text_to_copy(folder: Path, card: SceneCard) -> tuple[str | None, str | None]:
    if card.kind == "note":
        return card.note_text, None
    if card.kind != "file" or not card.source_path:
        return None, "Only notes and text files can be copied so far"
    try:
        with open(Path(folder) / card.source_path, "rb") as handle:
            data = handle.read(MAX_COPY_BYTES + 1)
    except OSError as error:
        return None, f"The file could not be read: {error.strerror or error}"
    # A copy that silently ends in the middle would be worse than none.
    if len(data) > MAX_COPY_BYTES:
        return None, f"This file is too big to copy into a note (limit {MAX_COPY_BYTES // 1024} KB)"
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = "\0"
    if "\0" in text:
        return None, "Only notes and text files can be copied so far"
    return text, None
