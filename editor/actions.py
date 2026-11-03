"""The editor action layer: the moves the GUI's callbacks make, testable without a display."""

import uuid

from hypergraph_easy.canvas import Canvas
from hypergraph_easy.model import Element, Presentation
from hypergraph_easy import store


# Move one element by a delta, found by its id on whichever canvas owns it.
def drag(canvas: Canvas, element_id: str, dx: float, dy: float) -> None:
    # Look the id up first; an unknown id must fail, not invent an element.
    owner = canvas.owner_of(element_id)
    if owner is None:
        raise KeyError(element_id)
    element = owner.elements[element_id]
    # Add the delta to wherever it currently sits.
    element.presentation.x += dx
    element.presentation.y += dy


# Create a box that names the given members as its contents.
def make_box(canvas: Canvas, member_ids: list[str], name: str, x: float, y: float) -> str:
    # A box around nothing or one item is not a group.
    if len(member_ids) < 2:
        raise ValueError("a box needs at least two members")
    box_id = str(uuid.uuid4())
    new_box = Element(
        id=box_id,
        kind="box",
        uri=f"free:{box_id}",
        presentation=Presentation(x=x, y=y, w=200.0, h=120.0),
        members=list(member_ids),
        box={"mode": "frame", "representation": "closed", "canvas_id": None},
        data={"name": name},
    )
    canvas.elements[new_box.id] = new_box
    return box_id


# Add a note: text that lives on the canvas alone, exactly where the cursor is.
def add_note(canvas: Canvas, text: str, x: float, y: float) -> Element:
    return canvas.add_note(text, x, y)


# Change the text of a note element and mark it dirty so it gets saved.
def edit_note(canvas: Canvas, element_id: str, text: str) -> None:
    # Look the id up first; an unknown id must fail, not invent an element.
    owner = canvas.owner_of(element_id)
    if owner is None:
        raise KeyError(element_id)
    element = owner.elements[element_id]
    if element.kind != "note":
        raise ValueError(f"element {element_id} is not a note")
    # Store the new text; save_canvas will persist it to the sidecar.
    element.data["text"] = text


# Step into one box: turn it from a closed place into an open one.
def open_box(canvas: Canvas, box_id: str) -> None:
    canvas.open(box_id)


# Step back out of one box: turn it into a closed place again.
def close_box(canvas: Canvas, box_id: str) -> None:
    canvas.close(box_id)


# Write the canvas into the sidecar of its own folder.
def save_canvas(canvas: Canvas) -> None:
    # Save every child reached through an open box first, then the canvas itself.
    for child in canvas.loaded.values():
        store.save(child)
    store.save(canvas)
