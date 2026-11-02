"""Reading and writing the sidecar that holds one canvas."""

import json
import os
import tempfile
from pathlib import Path

from .canvas import Canvas, apply_default_layout
from .identity import repair
from .model import Element

# The sidecar lives in the folder it describes, and nowhere else.
SIDECAR_DIR = ".canvas"
DOC_NAME = "canvas.json"

# The keys this version understands at the top of the document.
TOP_FIELDS = ("version", "canvas_id", "elements", "settings")


# Write the canvas into its own folder, in a way a crash cannot half-finish.
def save(canvas: Canvas) -> None:
    folder = Path(canvas.folder)
    sidecar = folder / SIDECAR_DIR
    # A plain file where our folder should be is a mistake we must not overwrite.
    if sidecar.exists() and not sidecar.is_dir():
        raise RuntimeError(f"{sidecar} exists but is not a directory")
    sidecar.mkdir(parents=True, exist_ok=True)

    document = {
        "version": 1,
        "canvas_id": canvas.canvas_id,
        "elements": [
            canvas.elements[element_id].to_dict() for element_id in sorted(canvas.elements)
        ],
        "settings": {
            key: value for key, value in canvas.settings.items() if key != "_unknown"
        },
    }
    document.update(canvas.settings.get("_unknown", {}))

    target = sidecar / DOC_NAME
    handle_fd, temp_path = tempfile.mkstemp(dir=sidecar, prefix="canvas-", suffix=".json")
    try:
        with os.fdopen(handle_fd, "w", encoding="utf-8") as handle:
            json.dump(document, handle, indent=2, sort_keys=True, ensure_ascii=False)
            handle.write("\n")
        # Replace in one step, so a reader never sees half a file.
        os.replace(temp_path, target)
    except BaseException:
        Path(temp_path).unlink(missing_ok=True)
        raise


# Read a folder as a canvas, letting the sidecar win where it knows more.
def load(folder: Path) -> Canvas:
    folder = Path(folder)
    document_path = folder / SIDECAR_DIR / DOC_NAME
    if not document_path.is_file():
        # A fresh canvas gets the default grid; a saved one keeps its positions.
        canvas = Canvas.build(folder)
        apply_default_layout(canvas)
        return canvas

    document = json.loads(document_path.read_text(encoding="utf-8"))
    canvas = Canvas.build(folder, canvas_id=document.get("canvas_id") or None)

    stored: dict[str, Element] = {}
    for record in document.get("elements", []):
        element = Element.from_dict(record)
        stored[element.id] = element

    # Give the stored records their identity back before mixing them with the disk.
    remembered = Canvas(canvas_id=canvas.canvas_id, folder=folder, elements=dict(stored))
    repair(remembered)

    # A stored record beats the element derived from the disk for the same path.
    stored_paths = {element.uri for element in remembered.elements.values() if element.uri}
    stored = remembered.elements
    merged = dict(stored)
    for element in canvas.elements.values():
        if element.uri not in stored_paths:
            merged[element.id] = element
    canvas.elements = merged

    # Whatever the sidecar claimed, the disk decides what still exists.
    for element in canvas.elements.values():
        # A note or a relation has no file behind it, so it can never be missing.
        if element.uri and not element.uri.startswith("free:"):
            element.missing = not (folder / element.uri).exists()

    canvas.settings = dict(document.get("settings") or {})
    canvas.settings["_unknown"] = {
        key: value for key, value in document.items() if key not in TOP_FIELDS
    }
    return canvas
