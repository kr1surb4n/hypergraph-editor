"""The element model: one plain record stands for one thing on a canvas."""

import uuid
from dataclasses import dataclass, field
from pathlib import Path


# List the fields we know, so anything else can be carried along untouched.
PRESENTATION_FIELDS = ("x", "y", "w", "h", "z", "style")
ELEMENT_FIELDS = (
    "id",
    "kind",
    "uri",
    "presentation",
    "hidden",
    "missing",
    "members",
    "relation_kind",
    "target_id",
    "target_canvas",
    "behaviour",
    "data",
    "box",
)


# Describe where an element sits and how big it is.
@dataclass
class Presentation:
    x: float = 0.0
    y: float = 0.0
    w: float = 180.0
    h: float = 60.0
    z: int = 0
    style: dict = field(default_factory=dict)
    extra: dict = field(default_factory=dict)

    # Turn the dimensions into a plain record for the sidecar.
    def to_dict(self) -> dict:
        record = {
            "x": self.x,
            "y": self.y,
            "w": self.w,
            "h": self.h,
            "z": self.z,
            "style": self.style,
        }
        record.update(self.extra)
        return record

    # Rebuild dimensions from a record, keeping keys we do not know.
    @classmethod
    def from_dict(cls, data: dict) -> "Presentation":
        known = {key: data[key] for key in PRESENTATION_FIELDS if key in data}
        extra = {key: value for key, value in data.items() if key not in PRESENTATION_FIELDS}
        return cls(**known, extra=extra)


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
    extra: dict = field(default_factory=dict)

    # Turn the element into a plain record for the sidecar.
    def to_dict(self) -> dict:
        record = {
            "id": self.id,
            "kind": self.kind,
            "uri": self.uri,
            "presentation": self.presentation.to_dict(),
            "hidden": self.hidden,
            "missing": self.missing,
            "members": self.members,
            "relation_kind": self.relation_kind,
            "target_id": self.target_id,
            "target_canvas": self.target_canvas,
            "behaviour": self.behaviour,
            "data": self.data,
            "box": self.box,
        }
        # Keep whatever a newer version wrote, so saving does not eat it.
        record.update(self.extra)
        return record

    # Rebuild an element from a record, keeping keys we do not know.
    @classmethod
    def from_dict(cls, data: dict) -> "Element":
        known = {key: data[key] for key in ELEMENT_FIELDS if key in data}
        known["presentation"] = Presentation.from_dict(data.get("presentation") or {})
        extra = {key: value for key, value in data.items() if key not in ELEMENT_FIELDS}
        return cls(**known, extra=extra)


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
