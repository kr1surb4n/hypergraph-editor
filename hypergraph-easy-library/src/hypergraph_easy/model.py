"""The element model: one plain record stands for one thing on a canvas."""

import uuid
from dataclasses import dataclass, field
from pathlib import Path


# Describe where an element sits and how big it is.
@dataclass
class Presentation:
    x: float = 0.0
    y: float = 0.0
    w: float = 180.0
    h: float = 60.0
    z: int = 0
    style: dict = field(default_factory=dict)


# Hold one thing on the canvas: its id, its address, and its dimensions.
@dataclass
class Element:
    id: str
    kind: str
    uri: str = ""
    presentation: Presentation = field(default_factory=Presentation)
    hidden: bool = False
    missing: bool = False
    members: list[str] = field(default_factory=list)
    relation_kind: str | None = None
    target_id: str | None = None
    target_canvas: str | None = None
    behaviour: dict | None = None
    data: dict = field(default_factory=dict)
    box: dict | None = None


# Build the id of an untouched entry from its canvas and its relative path.
def derived_id(canvas_id: str, rel_path: str) -> str:
    return str(uuid.uuid5(uuid.UUID(canvas_id), rel_path))


# Make the element that stands for one entry of a folder.
def make_element(folder: Path, rel_path: str, canvas_id: str) -> Element:
    # The kind is the only thing the renderer needs from the world.
    kind = "folder" if (folder / rel_path).is_dir() else "file"
    return Element(
        id=derived_id(canvas_id, rel_path),
        kind=kind,
        uri=rel_path,
    )
