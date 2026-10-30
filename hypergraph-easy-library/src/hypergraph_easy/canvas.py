"""The canvas document: what one folder shows, and how it is arranged."""

import uuid
from dataclasses import dataclass, field
from pathlib import Path

from .listing import list_entries
from .model import Element, make_element


# Name the world once, so a folder without a sidecar still gets a stable id.
CANVAS_NAMESPACE = uuid.UUID("0b6f3a2e-1c4d-5e6f-8a90-123456789abc")

# A folder the user has not opened yet is a closed box.
CLOSED_BOX = {"mode": "frame", "representation": "closed", "canvas_id": None}


# Build the canvas id a folder has before anything is saved.
def default_canvas_id(folder: Path) -> str:
    return str(uuid.uuid5(CANVAS_NAMESPACE, str(Path(folder).resolve())))


# Hold the document for one folder: its elements and its settings.
@dataclass
class Canvas:
    canvas_id: str
    folder: Path
    elements: dict[str, Element] = field(default_factory=dict)
    settings: dict = field(default_factory=dict)
    loaded: dict[str, "Canvas"] = field(default_factory=dict)

    # Read a folder as a canvas: one element per entry, one closed box per folder.
    @classmethod
    def build(cls, folder: Path, canvas_id: str | None = None) -> "Canvas":
        folder = Path(folder)
        canvas = cls(canvas_id=canvas_id or default_canvas_id(folder), folder=folder)
        for entry in list_entries(folder):
            element = make_element(folder, entry.rel_path, canvas.canvas_id)
            # A subfolder is a place you can step into, so it starts closed.
            if entry.is_dir:
                element.kind = "box"
                element.box = dict(CLOSED_BOX)
            element.hidden = entry.hidden
            canvas.elements[element.id] = element
        return canvas

    # Find an element by its id, or by the path it stands for.
    def element(self, rel_or_id: str) -> Element:
        if rel_or_id in self.elements:
            return self.elements[rel_or_id]
        for element in self.elements.values():
            if element.uri == rel_or_id:
                return element
        raise KeyError(rel_or_id)
