"""The canvas document: what one folder shows, and how it is arranged."""

import copy
import math
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from .listing import list_entries
from .model import Element, Presentation, make_element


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
    # Track open boxes and their members for relative coordinate conversion.
    # box_id -> set of member element ids (in the child canvas)
    containers: dict[str, set[str]] = field(default_factory=dict)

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

    # Name a relation between two or more elements, drawn where the user put it.
    def relate(self, members: list[str], kind: str, x: float, y: float) -> Element:
        if len(members) < 2:
            raise ValueError("a relation needs at least two members")
        relation_id = str(uuid.uuid4())
        relation = Element(
            id=relation_id,
            kind="relation",
            uri=f"free:{relation_id}",
            presentation=Presentation(x=x, y=y),
            members=list(members),
            relation_kind=kind,
        )
        self.elements[relation.id] = relation
        return relation

    # List every relation drawn on this canvas.
    def relations(self) -> list[Element]:
        return [e for e in self.elements.values() if e.kind == "relation"]

    # Add a note: text that lives on the canvas alone, with no file behind it.
    def add_note(self, text: str, x: float, y: float) -> Element:
        note_id = str(uuid.uuid4())
        note = Element(
            id=note_id,
            kind="note",
            uri=f"free:{note_id}",
            presentation=Presentation(x=x, y=y),
            data={"text": text},
        )
        self.elements[note.id] = note
        return note

    # List the relations of this canvas and its ancestors that are readable here.
    def visible_relations(self, plateau: Path) -> list[Element]:
        visible_ids = set(self.visible())
        found: list[Element] = []
        seen: set[str] = set()
        for canvas in self._lineage(plateau):
            for relation in canvas.relations():
                if relation.id in seen:
                    continue
                # A relation shows only where every member is on screen.
                if all(member in visible_ids for member in relation.members):
                    seen.add(relation.id)
                    found.append(relation)
        return found

    # Walk from this canvas up to the plateau, loading the saved ones on the way.
    def _lineage(self, plateau: Path) -> list["Canvas"]:
        from .store import load

        line = [self]
        own = self.folder.resolve()
        for folder in ancestor_chain(self.folder, plateau):
            if folder.resolve() == own:
                continue
            line.append(load(folder))
        return line

    # Read a saved canvas from a folder; the sidecar wins where it knows more.
    @classmethod
    def load(cls, folder: Path) -> "Canvas":
        from .store import load

        return load(folder)

    # Find an element by its id, or by the path it stands for.
    def element(self, rel_or_id: str) -> Element:
        if rel_or_id in self.elements:
            return self.elements[rel_or_id]
        for element in self.elements.values():
            if element.uri == rel_or_id:
                return element
        raise KeyError(rel_or_id)

    # Turn one box from a closed place into an open one.
    def open(self, box_id: str) -> None:
        self._set_representation(box_id, "open")
        self._activate_container(box_id)

    # Turn one box back into a closed place.
    def close(self, box_id: str) -> None:
        self._deactivate_container(box_id)
        self._set_representation(box_id, "closed")

    # When a box opens: load its child canvas, record members for container tracking.
    # Coordinate conversion is handled by _walk (relative coords for children).
    def _activate_container(self, box_id: str) -> None:
        owner = self.owner_of(box_id)
        if owner is None:
            raise KeyError(box_id)
        box = owner.elements[box_id]
        if box.box is None:
            raise ValueError(f"{box_id} is not a box")
        child = self._child_canvas(owner, box)
        if child is None:
            return
        # Track this container's members (ids in the child canvas)
        self.containers[box_id] = set(child.elements.keys())

    # When a box closes: clear container tracking.
    def _deactivate_container(self, box_id: str) -> None:
        if box_id in self.containers:
            del self.containers[box_id]

    # Change the open/closed state on whichever canvas owns that element.
    def _set_representation(self, box_id: str, state: str) -> None:
        owner = self.owner_of(box_id)
        if owner is None:
            raise KeyError(box_id)
        box = owner.elements[box_id]
        if box.box is None:
            raise ValueError(f"{box_id} is not a box")
        box.box["representation"] = state

    # Find the canvas that owns an element id.
    def owner_of(self, element_id: str) -> "Canvas | None":
        if element_id in self.elements:
            return self
        for canvas in self.loaded.values():
            if element_id in canvas.elements:
                return canvas
        return None

    # List what sits inside a box: a folder's own canvas, or the ids it names.
    def members_of(self, box_id: str) -> list[Element]:
        owner = self.owner_of(box_id)
        if owner is None:
            raise KeyError(box_id)
        box = owner.elements[box_id]
        child = self._child_canvas(owner, box)
        if child is not None:
            return list(child.elements.values())
        return [owner.elements[m] for m in box.members if m in owner.elements]

    # Return the canvas a folder box opens, loading it when needed.
    # A hand-made box has no folder behind it, so it has no child canvas.
    def child_canvas(self, box_id: str) -> "Canvas | None":
        owner = self.owner_of(box_id)
        if owner is None:
            raise KeyError(box_id)
        box = owner.elements[box_id]
        if box.box is None:
            raise ValueError(f"{box_id} is not a box")
        return self._child_canvas(owner, box)

    # Build and remember the canvas of a folder box, if it points at a folder.
    def _child_canvas(self, canvas: "Canvas", box: Element) -> "Canvas | None":
        if not box.uri:
            return None
        path = (canvas.folder / box.uri).resolve()
        if not path.is_dir():
            return None
        # Reuse a child we already built, so its open boxes keep their state.
        for known in self.loaded.values():
            if known.folder.resolve() == path:
                return known
        # Load the child the way its own window would, so its saved id and state survive.
        from .store import load
        child = load(path)
        self.loaded[child.canvas_id] = child
        return child

    # Return the canvas a folder box points at; None for group-boxes or
    # anything unknown. Quiet face: callers get None and decide, unlike the
    # strict internal child_canvas.
    def container_canvas(self, box_id: str) -> "Canvas | None":
        owner = self.owner_of(box_id)
        if owner is None:
            return None
        box = owner.elements[box_id]
        if box.kind != "box" or not box.box:
            return None
        return self.child_canvas(box_id)

    # True when the element is a group-box (a box used only to group others).
    def is_group_box(self, element_id: str) -> bool:
        owner = self.owner_of(element_id)
        if owner is None:
            return False
        box = owner.elements[element_id]
        if box.kind != "box" or not box.box:
            return False
        return box.box.get("group_mode") == "group"

    # Elements whose data.group_id points at this group-box.
    def group_members(self, group_box_id: str) -> list[Element]:
        if not self.is_group_box(group_box_id):
            return []
        owner = self.owner_of(group_box_id)
        if owner is None:
            return []
        return [
            el
            for el in owner.elements.values()
            if el.data.get("group_id") == group_box_id and el.id != group_box_id
        ]

    # List what the user can see right now.
    # include_children=True expands open boxes inline (container view).
    # include_children=False keeps them as single nodes (tab view).
    def visible(self, include_children: bool = True) -> dict[str, Element]:
        seen: dict[str, Element] = {}
        self._walk(self, 0.0, 0.0, seen, set(), include_children)
        return seen

    # Walk one canvas, replacing every open folder box with its own contents.
    def _walk(
        self,
        canvas: "Canvas",
        dx: float,
        dy: float,
        seen: dict[str, Element],
        visiting: set[str],
        include_children: bool,
    ) -> None:
        # A folder that contains itself must not make the walk run forever.
        if canvas.canvas_id in visiting:
            return
        visiting.add(canvas.canvas_id)
        for element in canvas.elements.values():
            if element.hidden:
                continue
            # A member of a closed group-box stays out of the view until the
            # group is opened again; the group's own self-stamp hides nothing.
            group_id = element.data.get("group_id") if element.data else None
            if group_id and element.id != group_id:
                group = canvas.elements.get(group_id)
                if (
                    group is not None
                    and group.kind == "box"
                    and group.box
                    and group.box.get("group_mode") == "group"
                    and group.box.get("representation") == "closed"
                ):
                    continue
            child = None
            if (
                include_children
                and element.kind == "box"
                and element.box
                and element.box.get("representation") == "open"
            ):
                child = self._child_canvas(canvas, element)
            # An open folder box stays in the view as a container; its members
            # appear inside it. We yield the box itself first at its absolute
            # position, then recurse into its child canvas with ZERO offset
            # so children keep their RELATIVE coordinates (relative to box origin).
            if child is not None:
                seen[element.id] = _shifted(element, dx, dy)
                self._walk(
                    child,
                    0.0,  # relative coords: no offset for children
                    0.0,
                    seen,
                    visiting,
                    include_children,
                )
                continue
            seen[element.id] = _shifted(element, dx, dy)
        visiting.discard(canvas.canvas_id)


# Arrange the world elements in a square-ish grid; notes and hand-made boxes keep their place.
def apply_default_layout(canvas: Canvas) -> None:
    # Only the world behind the canvas gets a place; notes and relations already have one.
    world = [
        element
        for element in canvas.elements.values()
        if element.kind in ("file", "box")
        and not element.uri.startswith("free:")
        and not element.hidden
    ]
    count = len(world)
    # Nothing to place means nothing to do.
    if count == 0:
        return
    # Sort by uri, so two processes reading the same folder agree on the grid.
    world.sort(key=lambda element: element.uri)
    cols = max(1, math.ceil(math.sqrt(count)))
    for i, element in enumerate(world):
        element.presentation.x = 50 + (i % cols) * 220
        element.presentation.y = 50 + (i // cols) * 100


# Copy an element and move it into the space of the canvas showing it.
def _shifted(element: Element, dx: float, dy: float) -> Element:
    clone = copy.deepcopy(element)
    clone.presentation.x += dx
    clone.presentation.y += dy
    return clone


# List the folders from one folder up to the plateau that hold a canvas.
def ancestor_chain(folder: Path, plateau: Path) -> list[Path]:
    folder = Path(folder).resolve()
    plateau = Path(plateau).resolve()
    # A folder outside the plateau is not part of this world at all.
    if folder != plateau and plateau not in folder.parents:
        return []
    chain: list[Path] = []
    current = folder
    while True:
        # A folder with no sidecar has nothing to say; keep walking upward.
        if (current / ".canvas").is_dir():
            chain.append(current)
        if current == plateau:
            break
        current = current.parent
    return chain
