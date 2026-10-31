"""M2 Task 2: drag a node, and create a group box around selected nodes."""

import uuid

from hypergraph_easy.model import Element, Presentation


# Drag a node's position by a delta.
def drag(element, dx: float, dy: float) -> None:
    element.presentation.x += dx
    element.presentation.y += dy


# Create a box grouping the given elements.
def make_box(canvas, member_ids, name, x, y):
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