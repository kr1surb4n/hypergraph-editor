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


# Create a group-box: a box that groups members on the same canvas.
# A group-box has no folder behind it; it is a hide/show element.
def make_group_box(canvas: Canvas, member_ids: list[str], name: str, x: float, y: float) -> str:
    # A group around nothing or one item is not a group.
    if len(member_ids) < 2:
        raise ValueError("a group needs at least two members")
    # Every member must live on the same canvas as the group-box itself.
    for member_id in member_ids:
        member_owner = canvas.owner_of(member_id)
        if member_owner is not canvas:
            raise ValueError(f"member {member_id} does not live on this canvas")
    box_id = str(uuid.uuid4())
    new_box = Element(
        id=box_id,
        kind="box",
        uri=f"free:{box_id}",
        presentation=Presentation(x=x, y=y, w=200.0, h=120.0),
        members=list(member_ids),
        box={
            "mode": "frame",
            # A new group starts open: it must not swallow its members on
            # creation; the context menu closes it to hide them.
            "representation": "open",
            "canvas_id": None,
            "group_mode": "group",
            "group_id": box_id,
        },
        data={"name": name, "group_id": box_id},
    )
    canvas.elements[new_box.id] = new_box
    # Every member now belongs to this group-box on the same canvas.
    for member_id in member_ids:
        member = canvas.elements[member_id]
        # A member stolen from another group leaves that group's members list.
        previous_group_id = member.data.get("group_id")
        if previous_group_id is not None and previous_group_id != box_id:
            previous_group = canvas.elements.get(previous_group_id)
            if previous_group is not None and member_id in previous_group.members:
                previous_group.members.remove(member_id)
        member.data["group_id"] = box_id
    return box_id


# Dissolve a group-box: members leave the group, the box disappears.
def ungroup_group(canvas: Canvas, group_box_id: str) -> None:
    owner = canvas.owner_of(group_box_id)
    if owner is None:
        raise KeyError(group_box_id)
    # Only group-boxes dissolve; folder and hand-made boxes must survive.
    if not canvas.is_group_box(group_box_id):
        raise ValueError(f"{group_box_id} is not a group-box")
    group = owner.elements[group_box_id]
    for member_id in group.members:
        member = owner.elements.get(member_id)
        if member is not None:
            member.data.pop("group_id", None)
    del owner.elements[group_box_id]


# Record a directional bridge between a real element and a container box.
# The real element never moves; the bridge entry says which container and which
# way the virtual node faces ("out" = element inside, node outside; "in" = the
# mirror image).
def _bridge(canvas: Canvas, element_id: str, container_box_id: str, direction: str) -> None:
    owner = canvas.owner_of(element_id)
    if owner is None:
        raise KeyError(element_id)
    # The bridge needs a real container: a box with a child canvas behind it.
    container_owner = canvas.owner_of(container_box_id)
    if container_owner is None:
        raise ValueError(f"{container_box_id} is not an element")
    if canvas.container_canvas(container_box_id) is None:
        raise ValueError(f"{container_box_id} is not a container")
    element = owner.elements[element_id]
    entry = {"container": container_box_id, "direction": direction}
    bridges = element.data.setdefault("bridges", [])
    if entry not in bridges:
        bridges.append(entry)


# Take out: mark that a real element inside a container is bridged out to the
# main canvas. Task 6 turns this entry into a virtual node.
def take_out(canvas: Canvas, element_id: str, container_box_id: str) -> None:
    _bridge(canvas, element_id, container_box_id, "out")


# Put: mark that a real element on the main canvas is bridged into a container.
def put(canvas: Canvas, element_id: str, container_box_id: str) -> None:
    _bridge(canvas, element_id, container_box_id, "in")


# Drag a group-box as one unit: the frame and all its members move by the
# same delta, because members do not store an offset inside the frame.
def drag_group(canvas: Canvas, group_box_id: str, dx: float, dy: float) -> None:
    owner = canvas.owner_of(group_box_id)
    if owner is None:
        raise KeyError(group_box_id)
    drag(canvas, group_box_id, dx, dy)
    # Members live on the same canvas (make_group_box enforces this), so the
    # same delta is right for every one of them.
    for member in canvas.group_members(group_box_id):
        drag(canvas, member.id, dx, dy)


# Open a container view: the GUI creates a child_window + node_editor for the
# box's child canvas. This action only marks the box open on its owner canvas.
# A group-box is not a container: it has no child canvas to host a view for.
def open_container(canvas: Canvas, box_id: str) -> None:
    if canvas.is_group_box(box_id):
        raise ValueError(f"{box_id} is not a container")
    canvas.open(box_id)


# Close a container view: the GUI destroys the child_window. This action only
# marks the box closed on its owner canvas.
def close_container(canvas: Canvas, box_id: str) -> None:
    canvas.close(box_id)


# Leave: one member exits its group and the group survives. The drag clamp is
# absolute (user decision 2026-11-07), so leaving a group is only ever this
# explicit action, today reached from the Task 4 context menu.
def leave_group(canvas: Canvas, element_id: str) -> None:
    owner = canvas.owner_of(element_id)
    if owner is None:
        raise KeyError(element_id)
    element = owner.elements[element_id]
    group_box_id = element.data.get("group_id")
    if group_box_id is None:
        raise ValueError(f"{element_id} is not a group member")
    # Unstamp the leaver and drop it from the group's members list.
    element.data.pop("group_id", None)
    group = owner.elements.get(group_box_id)
    if group is not None and element_id in group.members:
        group.members.remove(element_id)
