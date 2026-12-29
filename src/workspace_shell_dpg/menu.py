# Toolkit-neutral menu model that the shell turns into a context menu popup.

from __future__ import annotations

import shlex
import uuid
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any, Callable, Sequence

from workspace_core.commands import Command, CommandScope
from workspace_core.representations import (
    ActionDescriptor,
    RepresentationContext,
    RepresentationRegistry,
    RepresentationSpec,
    set_representation_command,
)
from workspace_shell_dpg.class_cards import CLASS, OF_CODE, diagram_in, is_python, source_of
from workspace_shell_dpg.joined_cards import subject_of
from workspace_shell_dpg.piece_cards import PIECES
from workspace_shell_dpg.portal_projection import is_portal_projection_open
from workspace_shell_dpg.sending import changes_in
from workspace_shell_dpg.kinds import COLORS
from workspace_shell_dpg.own_looks import Look, look_of
from workspace_shell_dpg.sketches import ALIGN, DRAWING, FILLS, LINES, WIDTHS, Sketch, kept_sketch, sketch_of
from workspace_shell_dpg.scene import ARRIVED, CANVAS_LINK, METER_LOOKS, PLUG, has_arrived, is_canvas_link, may_scroll, scrolls, SceneCard
from workspace_shell_dpg.sources import READ_ONLY, READ_WRITE, may_edit_source

# The size of a new card with pieces of files, and how many such cards are offered in a list.
PIECES_W, PIECES_H = 380.0, 220.0
MOST_CARDS = 6
# No more programs than this are offered for one file.
MOST_PROGRAMS = 12
# For so many names of one row there are entries.
MOST_NAMES = 5


# Default size of a freshly created note, large enough for the placeholder text.
DEFAULT_NOTE_W = 180.0
DEFAULT_NOTE_H = 120.0

# Text a new note starts with until the user writes something else.
NOTE_PLACEHOLDER = "New note"

# Default size and label of a freshly created portal placeholder frame.
DEFAULT_PORTAL_W = 200.0
DEFAULT_PORTAL_H = 140.0
# A link to another canvas is as big as the card of a file.
LINK_W = 160.0
LINK_H = 80.0
PORTAL_PLACEHOLDER_LABEL = "Portal"

# From so many relations on a database is offered.
MANY_RELATIONS = 2000


@dataclass(frozen=True)
class MenuItem:
    # Describe one menu entry, optionally with a submenu and a command behind it.
    id: str
    label: str
    action: ActionDescriptor | None = None
    items: tuple["MenuItem", ...] = ()
    enabled: bool = True
    checked: bool = False


@dataclass(frozen=True)
class MenuSection:
    # Group related menu entries under one heading.
    id: str
    label: str = ""
    items: tuple[MenuItem, ...] = ()


@dataclass(frozen=True)
class MenuModel:
    # Hold the whole menu for one target, split into sections.
    target_id: str | None = None
    sections: tuple[MenuSection, ...] = ()

    # List the top level entries of every section in one flat list.
    @property
    def items(self) -> tuple[MenuItem, ...]:
        return tuple(item for section in self.sections for item in section.items)


# Build the read-only inspect command that shows the details of one card.
def inspect_command(placement_id: str | None) -> Command:
    return Command(
        name="inspect",
        scope=CommandScope.VIEW_LOCAL,
        reversible=False,
        payload={"placement_id": placement_id},
    )


# Generate a stable unique id for a new canvas-local note that never collides with file-backed ids.
def new_note_placement_id() -> str:
    return f"note:{uuid.uuid4().hex}"


# Generate a stable unique id for a new portal placeholder that never collides with other placements.
def new_portal_placement_id() -> str:
    return f"portal:{uuid.uuid4().hex}"


# Build the command that creates a durable virtual note at a world position.
def add_note_command(
    world_x: float,
    world_y: float,
    placement_id: str | None = None,
    placement_id_factory: Callable[[], str] = new_note_placement_id,
    w: float = DEFAULT_NOTE_W,
    h: float = DEFAULT_NOTE_H,
    label: str = NOTE_PLACEHOLDER,
    note_text: str = NOTE_PLACEHOLDER,
) -> Command:
    # A caller may pin the id; otherwise ask the factory for a fresh unique one.
    chosen_id = placement_id if placement_id is not None else placement_id_factory()
    return Command(
        name="add_note",
        scope=CommandScope.VIEW_LOCAL,
        reversible=True,
        payload={
            "placement_id": chosen_id,
            "x": float(world_x),
            "y": float(world_y),
            "w": float(w),
            "h": float(h),
            "label": label,
            "kind": "note",
            "representation_id": "virtual_note",
            "note_text": note_text,
            "ephemeral": False,
            "source_path": None,
        },
    )


# Build the command that creates a durable portal placeholder frame at a world position.
def add_portal_command(
    world_x: float,
    world_y: float,
    placement_id: str | None = None,
    placement_id_factory: Callable[[], str] = new_portal_placement_id,
    w: float = DEFAULT_PORTAL_W,
    h: float = DEFAULT_PORTAL_H,
    label: str = PORTAL_PLACEHOLDER_LABEL,
    target: Any = None,
    mode: str = "open_in_place",
    mutability: str = "read_only_linked",
) -> Command:
    # A caller may pin the id; otherwise ask the factory for a fresh unique one.
    chosen_id = placement_id if placement_id is not None else placement_id_factory()
    # Use a JSON-safe stub target when none is supplied so the portal stays navigable only as a placeholder.
    portal_target = target if target is not None else {"canvas_id": "stub", "kind": "placeholder"}
    return Command(
        name="add_portal",
        scope=CommandScope.VIEW_LOCAL,
        reversible=True,
        payload={
            "placement_id": chosen_id,
            "x": float(world_x),
            "y": float(world_y),
            "w": float(w),
            "h": float(h),
            "label": label,
            "kind": "portal",
            "representation_id": "portal_frame",
            "ephemeral": False,
            "source_path": None,
            "note_text": "",
            "portal": {
                "target": portal_target,
                "mode": mode,
                "mutability": mutability,
                "view_state": {},
                "extensions": {},
            },
        },
    )


# Build the command that puts a link to another canvas on this one, named after the folder it leads to.
def add_canvas_link_command(world_x: float, world_y: float, path: str, label: str | None = None, placement_id: str | None = None) -> Command:
    name = label or Path(path).name or path
    target = {"path": path, "kind": "folder_canvas"}
    command = add_portal_command(world_x, world_y, placement_id, w=LINK_W, h=LINK_H, label=name, target=target)
    command.payload["representation_id"] = CANVAS_LINK
    return command


# Build a reversible command that changes only this canvas.
def _view_command(name: str, **payload: Any) -> Command:
    return Command(name=name, scope=CommandScope.VIEW_LOCAL, reversible=True, payload=payload)


# Build a request for the shell itself, such as opening a dialog. It changes nothing on the canvas.
def _request(name: str, **payload: Any) -> Command:
    return Command(name=name, scope=CommandScope.VIEW_LOCAL, reversible=False, payload=payload)


# Move cards by a distance.
def move_command(placement_ids: list[str], dx: float, dy: float) -> Command:
    return _view_command("move_placement", placement_ids=list(placement_ids), dx=dx, dy=dy)


# Let the graph arrange itself again.
def tidy_graph_command() -> Command:
    return _view_command("tidy_graph")


# Put cards that were read from a file on the canvas.
# "more" gives cards of pieces that are here already their new pieces, by their ids.
def add_things_command(cards: list[Any], more: dict[str, list[dict]] | None = None) -> Command:
    return _view_command("add_things", cards=tuple(cards), more=more or {})


# Open the file of a card with a program of the system.
def open_with_command(placement_id: str, program: str) -> Command:
    return _request("open_with", placement_id=placement_id, program=program)


# Put something drawn on the canvas.
def add_drawing_command(x: float, y: float, w: float, h: float, sketch: Sketch, color: str | None = None, text: str = "") -> Command:
    return _view_command("add_drawing", placement_id=f"{DRAWING}:{uuid.uuid4().hex}", x=x, y=y, w=w, h=h, drawing=kept_sketch(sketch), color=color, text=text)


# Change how drawings look, or with "text" what is written in them.
def style_command(placement_ids: list[str], style: dict) -> Command:
    return _view_command("set_drawing", placement_ids=list(placement_ids), style=dict(style))


# Put cards in line with each other.
def align_command(placement_ids: list[str], way: str) -> Command:
    return _view_command("align", placement_ids=list(placement_ids), way=way)


# Put copies of cards on the canvas, moved by some distance.
def paste_command(cards: list[dict], dx: float, dy: float) -> Command:
    return _view_command("paste_cards", cards=cards, dx=dx, dy=dy)


# Build the list of ways to line up what is chosen.
def _align_item(placement_ids: list[str]) -> MenuItem:
    items = [_entry(f"align:{way}", label, lambda to=way: align_command(placement_ids, to)) for way, label in ALIGN.items()]
    return MenuItem(id="align", label="Line up", items=tuple(items))


# Build the entries that belong to a drawing.
def _drawing_items(card: Any, placement_id: str, meant: list[str]) -> list[MenuItem]:
    sketch = sketch_of(card)
    if sketch is None:
        return []

    # Build one style with its name.
    def one(name: str, label: str, style: dict) -> MenuItem:
        return replace(_entry(f"style:{name}", label, lambda: style_command(meant, style)), checked=all(getattr(sketch, key) == value for key, value in style.items()))

    items = [_entry("write_in", "Change the text…" if card.note_text else "Write in it…", lambda: _request("write_in", placement_id=placement_id))]
    if sketch.shape != "text":
        lines = [one(name, label, {"line": name}) for name, label in LINES.items()] + [one(name, name, {"width": width}) for name, width in WIDTHS.items()]
        lines.append(one("rough", "Drawn by hand", {"rough": True}) if not sketch.rough else one("clean", "Drawn cleanly", {"rough": False}))
        items.append(MenuItem(id="draw_line", label="Line", items=tuple(lines)))
    if sketch.shape in ("rectangle", "ellipse", "diamond"):
        items.append(MenuItem(id="draw_fill", label="Fill", items=tuple(one(name, label, {"fill": name}) for name, label in FILLS.items())))
    return items


# Give a card a look that the user made.
def look_command(placement_id: str, look: Look) -> Command:
    return _view_command("set_look", placement_id=placement_id, look=asdict(look))


# Give cards a colour, or with None the usual one.
def color_command(placement_ids: list[str], color: str | None) -> Command:
    return _view_command("set_color", placement_ids=list(placement_ids), color=color)


# Let what cards show scroll, or not.
def scroll_command(placement_ids: list[str], on: bool) -> Command:
    return _view_command("set_scrolling", placement_ids=list(placement_ids), on=on)


# Take notes, portals, links or group frames off the canvas.
def remove_command(placement_ids: list[str]) -> Command:
    return _view_command("remove_placements", placement_ids=list(placement_ids))


# Hide cards, or show them again.
def hide_command(placement_ids: list[str], hidden: bool = True) -> Command:
    return _view_command("set_hidden", placement_ids=list(placement_ids), hidden=hidden)


# Move cards up or down by a number of levels.
def level_command(placement_ids: list[str], by: int) -> Command:
    return _view_command("change_level", placement_ids=list(placement_ids), by=by)


# Move cards above everything else, or below it.
def to_edge_command(placement_ids: list[str], top: bool) -> Command:
    return _view_command("change_level", placement_ids=list(placement_ids), edge="top" if top else "bottom")


# Make the letters of things bigger or smaller by a number of steps; 0 gives them their normal size.
def letters_command(placement_ids: list[str], by: int) -> Command:
    return _view_command("size_letters", placement_ids=list(placement_ids), by=by)


# Change the words of a note.
def set_note_text_command(placement_id: str, text: str, linked: bool = False) -> Command:
    command = _view_command("set_note_text", placement_id=placement_id, note_text=text)
    # Through a link the words live on another canvas, so the read-only rule has a say.
    if linked:
        command.scope = CommandScope.SHARED_DATA
    return command


# Give a group the values it carries for what is inside.
def set_values_command(placement_id: str, values: dict[str, str]) -> Command:
    return _view_command("set_values", placement_id=placement_id, values=dict(values))


# Put a command on the canvas. This starts nothing.
def add_command_command(x: float, y: float, words: str, placement_id: str | None = None) -> Command:
    return _view_command(
        "add_note",
        placement_id=placement_id or f"command:{uuid.uuid4().hex}",
        kind="command",
        representation_id="output",
        x=float(x), y=float(y), w=300.0, h=130.0, label="", note_text=words.strip(),
    )


# Say after how many seconds a script runs again; None means that it does not. This starts nothing.
def repeat_command(placement_id: str, every: float | None) -> Command:
    return _view_command("set_every", placement_id=placement_id, every=every)


# Show another page, sheet or table of a file.
def set_part_command(placement_id: str, part: int) -> Command:
    return _view_command("set_part", placement_id=placement_id, part=part)


# Put a link to something on another canvas at a place on this one.
def add_link_command(source: Any, canvas: str, element: str, x: float, y: float) -> Command:
    return _view_command(
        "add_link",
        placement_id=f"link:{uuid.uuid4().hex}",
        target={"canvas": canvas, "element": element},
        x=x,
        y=y,
        w=source.w,
        h=source.h,
        label=source.label,
        kind=source.kind,
        representation_id=source.representation_id,
        note_text=source.note_text,
    )


# Allow or forbid changing the original through a link.
def allow_editing_command(placement_id: str, allowed: bool) -> Command:
    return _view_command("set_mutability", placement_id=placement_id, mutability=READ_WRITE if allowed else READ_ONLY)


# Give a card a new name on this canvas.
def label_command(placement_id: str, label: str) -> Command:
    return _view_command("set_label", placement_id=placement_id, label=label)


# Put a frame around several cards.
def group_command(placement_ids: list[str], label: str = "Group", group_id: str | None = None) -> Command:
    return _view_command(
        "group_placements",
        group_id=group_id or f"group:{uuid.uuid4().hex}",
        placement_ids=list(placement_ids),
        label=label,
    )


# Say in words how cards belong together. The first card is the subject.
def relate_command(placement_ids: list[str], label: str) -> Command:
    return _view_command("add_relation", placement_id=f"relation:{uuid.uuid4().hex}", ends=list(placement_ids), label=label)


# Say in words how things on different canvases belong together. The first one is the subject.
def relate_across_command(ends: list[Any], label: str) -> Command:
    return _view_command("relate_across", ends=list(ends), label=label)


# Say how all arrows with one word look, or with None take that away. The home is the folder that keeps it.
def set_kind_command(kind: Any, home: Any, word: str = "", new: bool = False) -> Command:
    return _view_command("set_kind", kind=kind, home=home, word=word, new=new)


# Keep a view, in place of an older one when that is given, or with None take the older one away.
def set_view_command(view: Any, home: Any, old: Any = None) -> Command:
    return _view_command("set_view", view=view, home=home, old=old)


# Put an empty group beside a card, in which the lines of the card become cards.
def catch_lines_command(placement_id: str, group_id: str | None = None, relation_id: str | None = None) -> Command:
    return _view_command(
        "catch_lines",
        placement_id=placement_id,
        group_id=group_id or f"group:{uuid.uuid4().hex}",
        relation_id=relation_id or f"relation:{uuid.uuid4().hex}",
    )


# Take cards over from the program that made them.
def make_own_command(placement_ids: list[str]) -> Command:
    return _view_command("make_own", placement_ids=list(placement_ids))


# Give up the changes that a program did not take over.
def forget_changes_command(group_id: str) -> Command:
    return _view_command("forget_changes", placement_id=group_id)


# Show the relations of a folder here, live and open for changes. The path is seen from the folder of this canvas.
def show_library_command(path: str, name: str, x: float, y: float) -> Command:
    # A name that begins with a dash would be taken for an option.
    words = shlex.quote(f"./{path}" if path.startswith("-") else path)
    watch = add_command_command(0, 0, f"hypergraph watch {words}").payload | {"label": f"Relations of {name}"}
    change = add_command_command(0, 0, f"hypergraph change {words}").payload | {"label": f"Changes to {name}"}
    group = {"group_id": f"group:{uuid.uuid4().hex}", "relation_id": f"relation:{uuid.uuid4().hex}"}
    return _view_command("show_library", x=float(x), y=float(y), label=name, watch=watch, change=change, group=group, back=f"relation:{uuid.uuid4().hex}")


# Build the entry that takes away what programs do not speak of any more, when there is any.
def _gone_items(gone: list[str] | None) -> list[MenuItem]:
    return [_entry("remove_gone", f"Remove what is gone ({len(gone)})", lambda: remove_command(gone))] if gone else []


# Make the next card the subject of a relation.
def turn_relation_command(placement_id: str) -> Command:
    return _view_command("turn_relation", placement_id=placement_id)


# Take cards out of the group around them.
def leave_group_command(placement_ids: list[str]) -> Command:
    return _view_command("leave_group", placement_ids=list(placement_ids))


# Put cards into an existing group.
def join_group_command(group_id: str, placement_ids: list[str]) -> Command:
    return _view_command("join_group", group_id=group_id, placement_ids=list(placement_ids))


# Build a command that changes a real file. The lock is checked for every one of them.
def _file_command(name: str, /, **payload: Any) -> Command:
    return Command(name=name, scope=CommandScope.FILESYSTEM, reversible=True, payload=payload)


# Give a real file another name.
def rename_file_command(placement_id: str, name: str) -> Command:
    return _file_command("rename_file", placement_id=placement_id, name=name)


# Move a real file into another folder.
def move_file_command(placement_id: str, folder: str) -> Command:
    return _file_command("move_file", placement_id=placement_id, folder=folder)


# Put a real file in the trash.
def trash_file_command(placement_id: str) -> Command:
    return _file_command("trash_file", placement_id=placement_id)


# Copy a real file to a folder or a new name.
def copy_file_command(placement_id: str, target: str) -> Command:
    return _file_command("copy_file", placement_id=placement_id, target=target)


# Make a Unix link to a card's file, in a folder or under a new name.
def link_to_card_command(placement_id: str, path: str) -> Command:
    return _file_command("make_link", placement_id=placement_id, path=path)


# Make a Unix link in this folder to a typed place.
def link_here_command(world_x: float, world_y: float, path: str) -> Command:
    return _file_command("make_link", x=world_x, y=world_y, path=path)


# Make a new empty text file or folder in this folder.
def new_file_command(world_x: float, world_y: float, name: str, folder: bool = False) -> Command:
    return _file_command("make_file", x=world_x, y=world_y, path=name, folder=folder)


# Put the words of a note into a new file. Its card takes the place of the note.
def note_to_file_command(placement_id: str, name: str) -> Command:
    return _file_command("make_file", placement_id=placement_id, path=name)


# Save the new text of a file. The step knows the file and what changes in it.
def write_text_command(placement_id: str, name: str, step: Any, **more: Any) -> Command:
    return _file_command("write_text", placement_id=placement_id, path=name, step=step, **more)


# Turn a group into a real folder. Real files in it move along, so each of them must be unlocked.
def make_folder_command(placement_id: str, name: str, notes_as_files: bool = True) -> Command:
    return _file_command("make_folder", placement_id=placement_id, name=name, notes_as_files=notes_as_files)


# Fold a group up, or open it.
def collapse_command(placement_id: str, collapsed: bool) -> Command:
    return _view_command("set_collapsed", placement_id=placement_id, collapsed=collapsed)


# Remove a group's frame and leave its members.
def ungroup_command(placement_id: str) -> Command:
    return _view_command("ungroup", placement_id=placement_id)


# Build the intent command that asks the shell to open the editor for one note.
def edit_note_command(placement_id: str | None) -> Command:
    # This is a request to show the editor, not a state change, so it is never reversible or persisted.
    return Command(
        name="edit_note",
        scope=CommandScope.VIEW_LOCAL,
        reversible=False,
        payload={"placement_id": placement_id},
    )


# Build the command that sets a portal placeholder's destination path.
def set_portal_target_command(placement_id: str, path: str) -> Command:
    # Store the chosen path in a reversible view-local command; trimming and clearing happen on apply.
    return Command(
        name="set_portal_target",
        scope=CommandScope.VIEW_LOCAL,
        reversible=True,
        payload={"placement_id": placement_id, "path": path},
    )


# Build the intent command that asks the shell to open the portal target dialog.
def edit_portal_target_command(placement_id: str | None) -> Command:
    # This is a request to show the dialog, not a state change, so it is never reversible or persisted.
    return Command(
        name="edit_portal_target",
        scope=CommandScope.VIEW_LOCAL,
        reversible=False,
        payload={"placement_id": placement_id},
    )


# Build the intent command that asks the shell to enter the portal's destination canvas.
def enter_portal_command(placement_id: str | None) -> Command:
    # Entering changes the active view; the adapter handles navigation without a scene mutation command.
    return Command(
        name="enter_portal",
        scope=CommandScope.VIEW_LOCAL,
        reversible=False,
        payload={"placement_id": placement_id},
    )


# Build the command that updates a portal projection's open state and camera fields.
def set_portal_projection_command(
    placement_id: str,
    *,
    open: bool | None = None,
    pan_x: float | None = None,
    pan_y: float | None = None,
    zoom: float | None = None,
) -> Command:
    # Include only the projection fields the caller explicitly provided so apply can merge them.
    payload: dict[str, Any] = {"placement_id": placement_id}
    if open is not None:
        payload["open"] = bool(open)
    if pan_x is not None:
        payload["pan_x"] = float(pan_x)
    if pan_y is not None:
        payload["pan_y"] = float(pan_y)
    if zoom is not None:
        payload["zoom"] = float(zoom)
    # Persist projection changes as a reversible view-local scene command.
    return Command(
        name="set_portal_projection",
        scope=CommandScope.VIEW_LOCAL,
        reversible=True,
        payload=payload,
        # Turning the wheel many times is one step back; opening or closing is its own step.
        coalesce_key=None if open is not None else f"portal_camera:{placement_id}",
    )


# Find the object behind a target, unwrapping a representation context when there is one.
def _target_object(target: Any) -> Any:
    if isinstance(target, RepresentationContext):
        return target.obj
    return target


# Find the placement id of the target card, when it has one.
def _placement_id(target: Any) -> str | None:
    return getattr(_target_object(target), "placement_id", None)


# Check whether the registry knows a representation with the given id.
def _has_spec(registry: RepresentationRegistry, representation_id: str) -> bool:
    return any(spec.id == representation_id for spec in registry.specs())


# Work out which representation the target is currently drawn with.
def current_representation_id(target: Any, registry: RepresentationRegistry) -> str | None:
    current = getattr(_target_object(target), "representation_id", None)
    # Keep the choice the target already carries when the registry knows it.
    if current and _has_spec(registry, current):
        return current
    # Otherwise fall back to the representation the registry resolves for the target.
    spec = registry.resolve_default(target)
    return spec.id if spec is not None else None


# Check whether the target is a note the editor can open.
def _is_note_target(target: Any) -> bool:
    obj = _target_object(target)
    # Throwaway helpers are not durable notes, so the editor never opens for them.
    if bool(getattr(obj, "ephemeral", False)):
        return False
    # A note card, or any card currently drawn with the note representation, can be edited.
    return (
        getattr(obj, "kind", None) == "note"
        or getattr(obj, "representation_id", None) == "virtual_note"
    )


# Check whether the target is a portal placeholder whose destination can be set.
def _is_portal_target(target: Any) -> bool:
    # Portal cards are identified by their kind marker.
    return getattr(_target_object(target), "kind", None) == "portal"


# Build one entry per representation that applies to the target.
def _represent_as_items(
    target: Any,
    registry: RepresentationRegistry,
    placement_id: str | None,
    current_id: str | None,
) -> tuple[MenuItem, ...]:
    items = []
    for spec in registry.applicable_for(target):
        # The entry carries the command that switches this card to the chosen representation.
        action = registry.represent_as_action(placement_id, spec.id, label=spec.label)
        items.append(
            MenuItem(
                id=f"represent_as:{spec.id}",
                label=spec.label,
                action=action,
                enabled=action.is_enabled(target),
                checked=spec.id == current_id,
            )
        )
    return tuple(items)


# Build the entry that opens the read-only info surface of the target card.
def _inspect_item(placement_id: str | None) -> MenuItem:
    # Build the command when the entry is clicked.
    def build_command(**_kwargs: Any) -> Command:
        return inspect_command(placement_id)

    action = ActionDescriptor(id="inspect", label="Inspect", command_factory=build_command)
    return MenuItem(id="inspect", label="Inspect", action=action)


# Build the entry that asks the shell to open the note editor for the target card.
def _edit_note_item(placement_id: str | None, enabled: bool = True) -> MenuItem:
    # Build the command when the entry is clicked.
    def build_command(**_kwargs: Any) -> Command:
        return edit_note_command(placement_id)

    action = ActionDescriptor(id="edit_note", label="Edit note", command_factory=build_command)
    return MenuItem(id="edit_note", label="Edit note", action=action, enabled=enabled)


# Build the entry that asks the shell to open the portal target dialog for the target card.
def _set_portal_target_item(placement_id: str | None) -> MenuItem:
    # The dialog is opened by intent so no state changes until the user confirms a target.
    def build_command(**_kwargs: Any) -> Command:
        return edit_portal_target_command(placement_id)

    action = ActionDescriptor(id="edit_portal_target", label="Set target…", command_factory=build_command)
    return MenuItem(id="edit_portal_target", label="Set target…", action=action)


# Build the entry that asks the shell to navigate into the portal's destination canvas.
def _enter_portal_item(placement_id: str | None) -> MenuItem:
    # Entering is a navigation intent handled by the adapter, not a persisted scene mutation.
    def build_command(**_kwargs: Any) -> Command:
        return enter_portal_command(placement_id)

    action = ActionDescriptor(id="enter_portal", label="Enter", command_factory=build_command)
    return MenuItem(id="enter_portal", label="Enter", action=action)


# Build the entry that opens or closes a portal's in-place projection.
def _toggle_portal_projection_item(target: Any, placement_id: str | None) -> MenuItem:
    # Choose the label and next state from whether the portal projection is currently open.
    open_now = is_portal_projection_open(target)
    label = "Close projection" if open_now else "Open in place"
    item_id = "close_portal_projection" if open_now else "open_portal_projection"

    # Build the reversible view-local command that flips the projection open state.
    def build_command(**_kwargs: Any) -> Command:
        return set_portal_projection_command(str(placement_id), open=not open_now)

    action = ActionDescriptor(id=item_id, label=label, command_factory=build_command)
    return MenuItem(id=item_id, label=label, action=action)


# Build one menu entry whose command is ready to run.
def _entry(entry_id: str, label: str, command: Callable[[], Command], enabled: bool = True) -> MenuItem:
    # The command is built on click, so ids made for new cards are fresh every time.
    action = ActionDescriptor(id=entry_id, label=label, command_factory=lambda **_kwargs: command())
    return MenuItem(id=entry_id, label=label, action=action, enabled=enabled)


# Build the command that puts an opened portal to a folder beside its card.
def _portal_beside_command(card: Any) -> Command:
    command = add_portal_command(
        card.x + card.w + 40.0,
        card.y,
        w=420.0,
        h=300.0,
        label=card.label or card.source_path,
        target={"path": card.source_path, "kind": "folder_canvas"},
    )
    command.payload["portal"]["view_state"] = {"projection": {"open": True, "pan_x": 0.0, "pan_y": 0.0, "zoom": 0.6}}
    return command


# Build the entry that opens the folder behind a card in a window of its own.
def _new_window_item(placement_id: str) -> MenuItem:
    return _entry("open_window", "Open in new window", lambda: _request("open_window", placement_id=placement_id))


# Build the entry that shows what the library of a folder says.
def _show_library_item(placement_id: str) -> MenuItem:
    return _entry("show_library", "Show its relations here, live", lambda: _request("show_library", placement_id=placement_id))


# Build the entries that fit the kind of the target card.
def _kind_items(card: Any, placement_id: str) -> list[MenuItem]:
    kind = getattr(card, "kind", None)
    items: list[MenuItem] = []
    if kind == "folder" and getattr(card, "source_path", None):
        items.append(_entry("enter_card", "Enter", lambda: _request("enter_card", placement_id=placement_id)))
        items.append(_new_window_item(placement_id))
        items.append(_entry("open_as_portal", "Open as portal", lambda: _portal_beside_command(card)))
        items.append(_show_library_item(placement_id))
    if source_of(card) is not None:
        items.append(_entry("show_uml", "Show classes as UML", lambda: _request("show_uml", placement_id=placement_id)))
    if subject_of(card) is not None:
        items.append(_entry("show_joined", "Show its tests and documents", lambda: _request("show_joined", placement_id=placement_id)))
    if kind == CLASS:
        items.append(_entry("edit_class", "Edit its code", lambda: _request("edit_class", placement_id=placement_id)))
    if diagram_in(card) is not None:
        items.append(_entry("show_classes", "Show all classes again", lambda: show_classes_command(placement_id)))
        items.append(_entry("remove_diagram", "Remove this diagram", lambda: remove_command([placement_id, *(name for name in card.members if name.startswith("class:"))])))
    if kind == "group":
        items.append(_entry("enter_card", "Enter", lambda: _request("enter_card", placement_id=placement_id)))
        items.append(_new_window_item(placement_id))
        folded = bool(card.collapsed)
        items.append(
            _entry("collapse", "Unfold" if folded else "Fold up", lambda: collapse_command(placement_id, not folded))
        )
        items.append(_entry("ungroup", "Ungroup", lambda: ungroup_command(placement_id)))
        items.append(_entry("ask_values", "Values…", lambda: _request("ask_values", placement_id=placement_id)))
        make = lambda: _request("ask_make_folder", placement_id=placement_id)
        items.append(_entry("ask_make_folder", "Turn into a folder…", make))
    if kind in ("group", "portal", "command", PIECES):
        items.append(_entry("rename", "Rename…", lambda: _request("rename", placement_id=placement_id)))
    return items


# Build the entries that only links have.
def _link_items(card: Any, placement_id: str) -> list[MenuItem]:
    if getattr(card, "proxy", None) is None:
        return []
    items = []
    if card.kind == "note":
        allowed = may_edit_source(card)
        label = "Make read-only" if allowed else "Allow editing the original"
        items.append(_entry("mutability", label, lambda: allow_editing_command(placement_id, not allowed)))
    items.append(_entry("real_copy", "Make a real copy", lambda: _request("make_real_copy", placement_id=placement_id)))
    items.append(_entry("go_to_source", "Go to the source", lambda: _request("go_to_source", placement_id=placement_id)))
    return items


# Build the choices that move the target, or all chosen cards, up and down the pile.
def _level_item(placement_ids: list[str]) -> MenuItem:
    return MenuItem(
        id="level",
        label="Level",
        items=(
            _entry("raise", "Up one   ]", lambda: level_command(placement_ids, 1)),
            _entry("lower", "Down one   [", lambda: level_command(placement_ids, -1)),
            _entry("to_top", "To the top   Shift+]", lambda: to_edge_command(placement_ids, top=True)),
            _entry("to_bottom", "To the bottom   Shift+[", lambda: to_edge_command(placement_ids, top=False)),
        ),
    )


# Build the entries that size the letters.
def _letters_item(placement_ids: list[str]) -> MenuItem:
    return MenuItem(
        id="letters",
        label="Letters",
        items=(
            _entry("letters_bigger", "Bigger   Ctrl +", lambda: letters_command(placement_ids, 1)),
            _entry("letters_smaller", "Smaller   Ctrl -", lambda: letters_command(placement_ids, -1)),
            _entry("letters_normal", "Normal size   Ctrl 0", lambda: letters_command(placement_ids, 0)),
        ),
    )


# Build the entries that give a colour.
def _color_item(placement_ids: list[str]) -> MenuItem:
    # Build one colour with its name.
    def one(name: str, code: str) -> MenuItem:
        return _entry(f"color:{name}", name.capitalize(), lambda: color_command(placement_ids, code))

    named = [one(name, code) for name, code in COLORS.items() if code]
    other = _entry("ask_color", "Another one…", lambda: _request("ask_color", placement_ids=placement_ids))
    return MenuItem(id="color", label="Colour", items=(*named, other, _entry("color:usual", "The usual one", lambda: color_command(placement_ids, None))))


# Build the entry that takes the target off the canvas: files are hidden, the rest is removed.
def _take_away_items(card: Any, placement_id: str) -> list[MenuItem]:
    kind = getattr(card, "kind", None)
    items = [_entry("hide", "Hide", lambda: hide_command([placement_id]))]
    # Removing a link never touches the original, so links to files may go too.
    if kind in ("note", "command", "portal", PIECES, CLASS) or getattr(card, "proxy", None) is not None:
        items.append(_entry("remove", "Remove from canvas", lambda: remove_command([placement_id])))
    return items


# Build the entries that touch the real file. The risky ones appear only when the card is unlocked.
def _file_items(card: Any, placement_id: str | None, unlocked: bool) -> tuple[MenuItem, ...]:
    kind = getattr(card, "kind", None)
    if kind not in ("file", "folder") or not getattr(card, "source_path", None) or getattr(card, "proxy", None) is not None:
        return ()

    # Build one entry that asks the window to do something with this card.
    def ask(name: str, label: str) -> MenuItem:
        return _entry(name, label, lambda: _request(name, placement_id=placement_id))

    # Of a link that leads nowhere there is nothing to copy or to link to.
    there = not getattr(card, "missing", False)
    items = [ask("ask_copy_file", "Copy file…")] if kind == "file" and there else []
    items += [ask("ask_link_to_card", "Make Unix link…")] if there else []
    if not unlocked:
        return (*items, ask("unlock", "Unlock for changes"))
    return (
        *items,
        ask("ask_rename_file", "Rename on disk…"),
        ask("ask_move_file", "Move to folder…"),
        ask("ask_trash_file", "Move to trash…"),
        ask("lock", "Lock again"),
    )


# Build the entries of a script or a command. The state is "ready", "repeating" or "running".
def _script_items(state: str, hears: bool, typed: bool, connected: int = 1, said: str = "Whole output…") -> tuple[MenuItem, ...]:
    # Say how many start and stop together.
    all_of_them = f" {connected} connected cards" if connected > 1 else ""
    items = [] if state == "running" else [_entry("run", f"Run{all_of_them}", lambda: _request("run_script"))]
    if hears:
        items.append(_entry("send_line", "Send a line…", lambda: _request("send_line")))
        items.append(_entry("end_input", "End the input", lambda: _request("end_input")))
    if state != "ready":
        items.append(_entry("stop", f"Stop{all_of_them}", lambda: _request("stop_script")))
    if typed:
        items.append(_entry("edit_command", "Edit command…", lambda: _request("edit_command")))
    items.append(_entry("repeat", "Run every…", lambda: _request("ask_repeat")))
    items.append(_entry("whole_output", said, lambda: _request("whole_output")))
    return tuple(items)


# Build the entries that act on all chosen cards at once.
def _selection_items(selected: list[str], groups: list[tuple[str, str]]) -> tuple[MenuItem, ...]:
    count = len(selected)
    # With one group among them it is clear where the others can go.
    join = []
    if len(groups) == 1:
        (group_id, label), others = groups[0], [name for name in selected if name != groups[0][0]]
        join.append(_entry("join_group", f"Put into “{label}”", lambda: join_group_command(group_id, others)))
    return (
        _entry("relate", f"Relate {count} cards…", lambda: _request("relate", placement_ids=list(selected))),
        *join,
        _entry("group", f"Group {count} cards", lambda: group_command(selected)),
        _entry("hide_selection", f"Hide {count} cards", lambda: hide_command(selected)),
        _entry("remove_selection", f"Remove {count} cards", lambda: remove_command(selected)),
    )


# The perspectives with the keys that lead to them.
PERSPECTIVES = {"canvas": "C", "graph": "G", "list": "L", "table": "T"}


# Build the entries that lead to the other perspectives, here and in a new window.
def _perspective_items(shown: str) -> tuple[MenuItem, ...]:
    others = [name for name in PERSPECTIVES if name != shown]
    return (
        *(_entry(f"show_{name}", f"Show the {name}   {PERSPECTIVES[name]}", lambda to=name: _request("perspective", to=to)) for name in others),
        *(_entry(f"beside_{name}", f"{name.capitalize()} in a new window", lambda to=name: _request("open_beside", to=to)) for name in others),
        _entry("show_3d", "Fly through everything in 3D   3", lambda: _request("perspective", to="3d")),
        _entry("beside_3d", "3D in a new window", lambda: _request("open_beside", to="3d")),
        _entry("views", "Views…   V", lambda: _request("views")),
    )


# Build the empty-canvas menu with the actions that create new canvas objects.
def build_canvas_menu(
    world_x: float,
    world_y: float,
    placement_id_factory: Callable[[], str] = new_note_placement_id,
    portal_placement_id_factory: Callable[[], str] = new_portal_placement_id,
    hidden_ids: list[str] | None = None,
    perspective: str = "canvas",
    running: int = 0,
    gone: list[str] | None = None,
    found: bool = False,
    relations: int = 0,
    in_database: bool = False,
    without_card: int = 0,
) -> MenuModel:
    # The menu only carries the click position; the note id is generated when the action runs.
    def build_note_command(**_kwargs: Any) -> Command:
        return add_note_command(world_x, world_y, placement_id_factory=placement_id_factory)

    # The menu only carries the click position; the portal id is generated when the action runs.
    def build_portal_command(**_kwargs: Any) -> Command:
        return add_portal_command(world_x, world_y, placement_id_factory=portal_placement_id_factory)

    note_action = ActionDescriptor(id="add_note", label="Add note", command_factory=build_note_command)
    portal_action = ActionDescriptor(
        id="add_portal",
        label="Add portal placeholder",
        command_factory=build_portal_command,
    )
    # Hidden cards need a way back, but only when there are any.
    more = []
    if hidden_ids:
        more.append(_entry("show_hidden", f"Show {len(hidden_ids)} hidden", lambda: hide_command(hidden_ids, hidden=False)))
    # What runs may be out of sight, so it can be stopped from anywhere.
    if running:
        more.append(_entry("stop_all", "Stop everything that runs", lambda: _request("stop_all")))
    more += _gone_items(gone)
    more.append(_entry("reload", "Reload folder", lambda: _request("reload")))
    more.append(_entry("fit", "Fit everything", lambda: _request("fit")))
    more.append(_entry("most_connected", "Most connected…", lambda: _request("most_connected")))
    if without_card:
        more.append(_entry("show_things", f"Show what programs wrote here ({without_card})", lambda: _request("show_things")))
    more.append(_entry("show_code", "Show how the code is connected", lambda: _request("show_code")))
    more.append(_entry("analyse", "Analyse the relations…", lambda: _request("analyse")))
    if found:
        more.append(_entry("findings", "What the analysis found…", lambda: _request("findings")))
    # Only where it is of use: a text file is fast enough for the others, and can be read.
    if in_database:
        more.append(_entry("keep_in_text", "Keep the relations as text", lambda: _request("keep_library", to="text")))
    elif relations >= MANY_RELATIONS:
        more.append(_entry("keep_in_database", "Keep the relations in a database", lambda: _request("keep_library", to="database")))
    more.append(_entry("kinds", "Kinds of arrows…", lambda: _request("kinds")))
    more.append(_entry("ask_export", "Export to HIF…", lambda: _request("ask_export")))
    more.append(_entry("ask_import", "Import from HIF…", lambda: _request("ask_import")))
    # New notes and portals have no relation yet, so they could not be seen in the graph.
    new = [
        MenuItem(id="add_note", label="Add note", action=note_action),
        _entry("draw", "Draw   D", lambda: _request("draw")),
        _entry("ask_new_file", "New text file…", lambda: _request("ask_new_file", x=world_x, y=world_y)),
        _entry("ask_new_folder", "New folder…", lambda: _request("ask_new_folder", x=world_x, y=world_y)),
        _entry("ask_command", "Add command…", lambda: _request("ask_command", x=world_x, y=world_y)),
        _entry("ask_monitor", "Add monitor…", lambda: _request("ask_monitor", x=world_x, y=world_y)),
        MenuItem(id="add_portal", label="Add portal placeholder", action=portal_action),
        _entry("ask_canvas_link", "Add canvas link…", lambda: _request("ask_canvas_link", x=world_x, y=world_y)),
        _entry("ask_unix_link", "Add Unix link…", lambda: _request("ask_unix_link", x=world_x, y=world_y)),
    ]
    if perspective == "graph":
        new = [_entry("tidy", "Tidy up", lambda: _request("tidy"))]
    return MenuModel(
        target_id=None,
        sections=(
            MenuSection(
                id="canvas",
                label=perspective.capitalize(),
                items=(*new, *more),
            ),
            MenuSection(id="perspectives", label="See it differently", items=_perspective_items(perspective)),
        ),
    )


# Build the entries for the actions the current representation declares.
def _representation_action_items(spec: RepresentationSpec, target: Any) -> tuple[MenuItem, ...]:
    return tuple(
        MenuItem(
            id=action.id,
            label=action.label,
            action=action,
            enabled=action.is_enabled(target),
        )
        for action in spec.actions
    )


# Build the menu of a relation. The ends are given as (id, name), because the relation knows only their ids.
# For a pipe the state of its flow is given too, and how many cards are in it.
def build_relation_menu(card: Any, ends: list[tuple[str, str]], flow: str | None = None, connected: int = 1, fixed: bool = True) -> MenuModel:
    name = card.placement_id

    # Build the entry that follows the relation to one of its ends.
    def follow(end: str, label: str) -> MenuItem:
        return _entry(f"go_to:{end}", f"Go to {label}", lambda: _request("go_to_card", placement_id=end))

    # Build the entry that follows a tag to a thing on another canvas.
    def follow_away(place: int, label: str) -> MenuItem:
        return _entry(f"go_away:{place}", f"Go to {label}", lambda: _request("go_away", number=place))

    # Name something together with its role.
    def with_role(label: str, place: int) -> str:
        role = card.arrow.role(place) if card.arrow is not None else ""
        return f"{label} ({role})" if role else label

    items = [follow(end, with_role(label, place)) for place, (end, label) in enumerate(ends)] if not card.away else []
    # The places that no end here has belong to the things elsewhere.
    elsewhere = [place for place in range(len(card.away) + len(card.places)) if place not in card.places]
    items += [follow_away(number, with_role(shown, place)) for number, (place, (_folder, _element, shown)) in enumerate(zip(elsewhere, card.away))]
    if card.across is not None:
        # It belongs to all its canvases, so it can be changed from each of them.
        items += [
            _entry("rename", "Change the words…", lambda: _request("rename", placement_id=name)),
            _entry("turn", "Turn around", lambda: turn_relation_command(name)),
            _entry("remove", "Remove this relation", lambda: remove_command([name])),
        ]
    elif OF_CODE in card.extra:
        # The code asks for this arrow, so only the code can change it.
        items.append(_entry("go_to_home", "Edit the code that says it", lambda: _request("go_to_home", placement_id=name)))
        if card.extra[OF_CODE] == "extends" and str(card.written_in).endswith((".py", ".pyi")):
            items.append(_entry("stop_extending", "Stop extending (changes the code)", lambda: _request("stop_extending", placement_id=name)))
        return MenuModel(target_id=name, sections=(MenuSection(id="relation", label=f"Relation: {card.label}", items=tuple(items)),))
    elif card.written_in is not None:
        # A relation from above can only be changed at its home.
        home = card.written_in.rstrip("/").rsplit("/", 1)[-1] or card.written_in
        items.append(
            _entry("go_to_home", f"Go to {home}, where it was written", lambda: _request("go_to_home", placement_id=name))
        )
    else:
        # What a program said cannot be changed before it is taken over, unless the program hears of it.
        words = [
            _entry("rename", "Change the words…", lambda: _request("rename", placement_id=name)),
            _entry("turn", "Turn around", lambda: turn_relation_command(name)),
        ]
        items += [_entry("make_own", "Make it my own", lambda: make_own_command([name]))] if has_arrived(card) else []
        items += words if not has_arrived(card) or not fixed else []
        items += [
            _entry("hide", "Hide", lambda: hide_command([name])),
            _entry("remove", "Remove from canvas", lambda: remove_command([name])),
        ]
    items.append(_entry("kind", "Kind of arrow…", lambda: _request("kind")))
    relation = MenuSection(id="relation", label=f"Relation: {card.label}", items=tuple(items))
    if flow is None:
        return MenuModel(target_id=name, sections=(relation,))
    pipe = MenuSection(id="script", label="Pipe", items=_script_items(flow, False, False, connected, said="What passed…"))
    return MenuModel(target_id=name, sections=(pipe, relation))


# Menu entries that belong to the canvas and do not work in the graph.
_CANVAS_ENTRIES = {
    "level", "group", "ungroup", "collapse", "leave_group", "join_group", "real_copy",
    "open_as_portal", "open_portal_projection", "close_portal_projection", "ask_make_folder", "catch_lines", "show_library",
}

# The same for a list and a table, where groups can be made and taken apart.
_NOT_IN_ROWS = {"level", "letters", "collapse", "open_portal_projection", "close_portal_projection"}


# Build the context menu for one target card from the registry and its representations.
def build_context_menu(
    target: Any,
    registry: RepresentationRegistry,
    selected: list[str] | None = None,
    inside: Any = None,
    relations: int = 0,
    unlocked: bool = False,
    group: str | None = None,
    chosen_groups: list[tuple[str, str]] | None = None,
    perspective: str = "canvas",
    script: str | None = None,
    hears: bool = False,
    connected: int = 1,
    scripted: bool = True,
    gone: list[str] | None = None,
    part: tuple[int, int, str] | None = None,
    editable: bool = False,
    listable: bool = False,
    waiting: str | None = None,
    views: bool = False,
    fixed: bool | None = None,
    piece: tuple[int, str, int, list[tuple[int, str, dict]]] | None = None,
    browsable: bool = False,
    programs: Sequence[Any] = (),
    playing: str | None = None,
    own_looks: Sequence[Look] | None = None,
    member: str | None = None,
) -> MenuModel:
    # Work out where the target sits so the menu commands can name it.
    placement_id = _placement_id(target)
    current_id = current_representation_id(target, registry)
    current_spec = registry.get(current_id) if current_id and _has_spec(registry, current_id) else None

    # The submenu offers every representation that fits the target.
    represent_as = MenuItem(
        id="represent_as",
        label="Represent as...",
        items=_represent_as_items(target, registry, placement_id, current_id),
    )
    # The looks of the user follow, and a way to make another one.
    mine = look_of(_target_object(target))
    if placement_id is not None and own_looks is not None:
        items = tuple(replace(item, checked=False) for item in represent_as.items) if mine is not None else represent_as.items
        own = [_entry(f"own:{one.name}", one.name, lambda look=one: _request("use_look", placement_id=placement_id, look=asdict(look))) for one in own_looks]
        own = [replace(item, checked=mine is not None and item.label == mine.name) for item in own]
        new = _entry("new_look", "New look…", lambda: _request("ask_look", placement_id=placement_id))
        represent_as = replace(represent_as, items=(*items, *own, new))
    # Only a note at which something arrives can be a meter.
    if getattr(_target_object(target), "kind", None) == "note" and script is None:
        meters = {f"represent_as:{name}" for name in METER_LOOKS}
        represent_as = replace(represent_as, items=tuple(item for item in represent_as.items if item.id not in meters or item.checked))

    # The actions of the current representation come first, inspect is always offered.
    action_items: list[MenuItem] = []
    if current_spec is not None:
        action_items.extend(_representation_action_items(current_spec, target))
    if placement_id is not None and editable:
        action_items.append(_entry("edit_text", "Edit text", lambda: _request("edit_text", placement_id=placement_id)))
    if placement_id is not None and listable:
        action_items.append(_entry("open_list", "Open as nested list", lambda: _request("open_list", placement_id=placement_id)))
    if placement_id is not None and mine is not None and own_looks is not None:
        action_items.append(_entry("run_look", "Run this look", lambda: _request("run_look", placement_id=placement_id)))
        action_items.append(_entry("change_look", "Change this look…", lambda: _request("ask_look", placement_id=placement_id, look=asdict(mine))))
        if any(one.name == mine.name for one in own_looks):
            action_items.append(_entry("drop_look", "Take this look off the list", lambda: _request("drop_look", placement_id=placement_id, name=mine.name)))
    if placement_id is not None and playing is not None:
        action_items.append(_entry("play", f"{playing}   Space", lambda: _request("play", placement_id=placement_id)))
    if placement_id is not None and programs:
        listed = [_entry(f"open_with:{one.id}", one.name + " (usual)" * (number == 0), lambda name=one.id: open_with_command(placement_id, name)) for number, one in enumerate(programs[:MOST_PROGRAMS])]
        action_items.append(MenuItem(id="open_with", label="Open with", items=tuple(listed)))
    if placement_id is not None and browsable:
        action_items.append(_entry("open_browser", "Open in browser", lambda: _request("open_browser", placement_id=placement_id)))
    if placement_id is not None and piece is not None:
        action_items.extend(_piece_items(_target_object(target), placement_id, piece))
    # A class can be changed through its card.
    if placement_id is not None and getattr(_target_object(target), "kind", None) == CLASS and is_python(_target_object(target)):
        action_items.extend(_class_items(placement_id, member))
    # A file with several pages, sheets or tables can be turned.
    if placement_id is not None and part is not None and part[1] > 1:
        now, count, word = part
        action_items.append(_entry("next_part", f"Next {word}   PgDn", lambda: set_part_command(placement_id, now + 1), enabled=now < count))
        action_items.append(_entry("previous_part", f"Previous {word}   PgUp", lambda: set_part_command(placement_id, now - 1), enabled=now > 1))
    # Notes get an editor entry so an existing note can be reopened without an add flow.
    if placement_id is not None and _is_note_target(target):
        card = _target_object(target)
        writable = (getattr(card, "proxy", None) is None or may_edit_source(card)) and not (getattr(card, "extra", {}).get(ARRIVED) if fixed is None else fixed)
        action_items.append(_edit_note_item(placement_id, enabled=writable))
        action_items.append(_entry("ask_note_to_file", "Turn into a text file…", lambda: _request("ask_note_to_file", placement_id=placement_id)))
    # Portals get entries to enter, toggle projection, and choose or clear their destination.
    if placement_id is not None and _is_portal_target(target):
        action_items.append(_enter_portal_item(placement_id))
        action_items.append(_new_window_item(placement_id))
        action_items.append(_show_library_item(placement_id))
        link = is_canvas_link(_target_object(target))
        # A link only leads somewhere; to look inside it has to be a portal again.
        if not link:
            action_items.append(_toggle_portal_projection_item(target, placement_id))
        action_items.append(_set_portal_target_item(placement_id))
        name, label, look = ("as_portal", "Show as a portal", "portal_frame") if link else ("as_link", "Show as a link", CANVAS_LINK)
        action_items.append(_entry(name, label, lambda: set_representation_command(placement_id, look)))
    if placement_id is not None:
        action_items.extend(_kind_items(_target_object(target), placement_id))
        action_items.extend(_link_items(_target_object(target), placement_id))
        card = _target_object(target)
        extra = getattr(card, "extra", {})
        if extra.get(ARRIVED) or extra.get(PLUG):
            words = "Make it my own" if extra.get(ARRIVED) else "Make all cards my own"
            action_items.append(_entry("make_own", words, lambda: make_own_command([placement_id])))
        waits = len(changes_in(card)) if getattr(card, "members", None) is not None else 0
        if waits:
            action_items.append(_entry("forget_changes", f"Forget my changes ({waits})", lambda: forget_changes_command(placement_id)))
        action_items += _gone_items(gone)
        if getattr(card, "leads_to", None) is not None and not card.missing:
            action_items.append(_entry("follow_link", "Go to where it leads", lambda: _request("follow_link", placement_id=placement_id)))
        if relations:
            open_list = _entry("relations", f"Relations ({relations})…", lambda: _request("relations", placement_id=placement_id))
            action_items.append(open_list)
        words = f"Relate “{waiting}” with this…" if waiting is not None else "Relate with something on another canvas…"
        action_items.append(_entry("relate_across", words, lambda: _request("relate_across", placement_id=placement_id)))
        if group is not None:
            leave = lambda: leave_group_command([placement_id])
            action_items.append(_entry("leave_group", f"Take out of “{group}”", leave))
        meant = selected if selected and placement_id in selected else [placement_id]
        if perspective == "canvas" and isinstance(card, SceneCard) and may_scroll(card):
            on = scrolls(card)
            action_items.append(_entry("scroll", "Do not scroll its contents" if on else "Scroll its contents", lambda: scroll_command(meant, not on)))
        action_items.extend(_drawing_items(card, placement_id, meant))
        action_items.append(_color_item(meant))
        action_items.append(_letters_item(meant))
        action_items.append(_level_item(meant))
        action_items.extend(_take_away_items(_target_object(target), placement_id))
    action_items.append(_inspect_item(placement_id))

    sections = []
    file_items = _file_items(_target_object(target), placement_id, unlocked)
    # The thing pointed at inside an open portal can be brought here as a link.
    if inside is not None:
        use = _entry("use_here", "Use on this canvas", lambda: _request("use_here", placement_id=inside.placement_id))
        words = f"Relate “{waiting}” with this…" if waiting is not None else "Relate this with something else…"
        relate = _entry("relate_inside", words, lambda: _request("relate_inside", placement_id=inside.placement_id))
        sections.append(MenuSection(id="inside", label=inside.label or "Inside the portal", items=(use, relate)))
    # With several cards chosen, what can be done with all of them comes first.
    if selected and len(selected) > 1:
        sections.append(MenuSection(id="selection", label="Selection", items=(*_selection_items(selected, chosen_groups or []), *([_align_item(selected)] if perspective == "canvas" else []))))
    # A script is there to be run, so that comes before its looks.
    if script is not None:
        typed = getattr(_target_object(target), "kind", None) == "command"
        items = _script_items(script, hears, typed, connected)
        if scripted and placement_id is not None:
            items += (_entry("catch_lines", "Turn its lines into cards", lambda: catch_lines_command(placement_id)),)
        label = "Pipe" if not scripted else "Command" if typed else "Script"
        sections.append(MenuSection(id="script", label=label, items=items))
    # A choice of one look is no choice, so it is left out.
    if len(represent_as.items) > 1:
        sections.append(MenuSection(id="representations", label="Representations", items=(represent_as,)))
    # What opens in a window can open with a view, when there are any.
    place = next((number for number, item in enumerate(action_items) if item.id == "open_window"), None)
    if views and place is not None:
        action_items.insert(place + 1, _entry("open_with_view", "Open with a view…", lambda: _request("open_with_view", placement_id=placement_id)))
    sections.append(MenuSection(id="actions", label="Actions", items=tuple(action_items)))
    if file_items:
        sections.append(MenuSection(id="file", label="File on disk", items=file_items))
    if perspective != "canvas":
        unfit = _CANVAS_ENTRIES if perspective == "graph" else _NOT_IN_ROWS
        sections = [replace(one, items=tuple(item for item in one.items if item.id not in unfit)) for one in sections]
    return MenuModel(target_id=placement_id, sections=tuple(sections))


# Build the entries for names that files share. The keys mean the first name.
def _name_section(names: list[Any], do: Callable[[str, str], MenuItem]) -> tuple[MenuSection, ...]:
    items = []
    for number, name in enumerate(names[:MOST_NAMES]):
        items.append(do(f"where:{number}", f"Where is {name.shown}?" + "   F12" * (number == 0)))
        if name.kind != "file":
            items.append(do(f"rename:{number}", f"Rename {name.shown} everywhere…" + "   F2" * (number == 0)))
    return (MenuSection("names", "Names", tuple(items)),) if items else ()


# Build the menu of a text that is being edited.
def build_text_menu(chosen: bool, writable: bool, code: bool = False, names: list[Any] | None = None) -> MenuModel:
    # Build one entry that the editor does.
    def do(name: str, label: str, enabled: bool = True) -> MenuItem:
        return _entry(name, label, lambda: _request(name), enabled=enabled)

    return MenuModel(sections=(
        *_name_section(names or [], do),
        MenuSection("text", "Text", (
            do("cut", "Cut   Ctrl X", chosen and writable),
            do("copy", "Copy   Ctrl C", chosen),
            do("paste", "Paste   Ctrl V", writable),
            do("all", "Select all   Ctrl A"),
        )),
        MenuSection("look", "Look", (replace(do("code", "Colours and line numbers"), checked=code),)),
        MenuSection("file", "File", (do("find", "Find…   Ctrl F"), do("save", "Save   Ctrl S", writable), do("close", "Close   Esc"))),
    ))


# Build the menu of a text that is seen as a nested list.
# "cards" are the cards of the canvas that can take the chosen rows, as (id, name); None means that none can.
def build_list_menu(chosen: bool, writable: bool = True, cards: list[tuple[str, str]] | None = None, names: list[Any] | None = None) -> MenuModel:
    # Build one entry that the editor does.
    def do(name: str, label: str, enabled: bool = True) -> MenuItem:
        return _entry(name, label, lambda: _request(name), enabled=enabled)

    onto = tuple(do(f"onto:{name}", f"Add to “{label}”", chosen) for name, label in (cards or [])[:MOST_CARDS])
    canvas = (MenuSection("canvas", "Canvas", (do("on_canvas", "Show on the canvas", chosen), *onto)),) if cards is not None else ()
    return MenuModel(sections=(
        *_name_section(names or [], do),
        *canvas,
        MenuSection("change", "Change", (
            do("change_row", "Change   Enter", chosen and writable),
            do("new_row", "New row below   Ctrl Enter", writable),
            do("new_inside", "New row inside   Ctrl Shift Enter", chosen and writable),
            do("take_out", "Take out   Delete", chosen and writable),
        )),
        MenuSection("move", "Move", (
            do("move_up", "Up   Alt ↑", chosen and writable),
            do("move_down", "Down   Alt ↓", chosen and writable),
            do("move_in", "Into the row above   Alt →", chosen and writable),
            do("move_out", "Out of its row   Alt ←", chosen and writable),
        )),
        MenuSection("rows", "Rows", (
            do("cut", "Cut   Ctrl X", chosen and writable),
            do("copy", "Copy   Ctrl C", chosen),
            do("paste", "Paste below   Ctrl V", writable),
            do("only_this", "Only this row itself", chosen),
            do("all", "Choose all   Ctrl A"),
        )),
        MenuSection("look", "Look", (do("unfold_all", "Unfold everything"), do("fold_all", "Fold everything"), do("list", "Show as text"))),
        MenuSection("file", "File", (do("find", "Find…   Ctrl F"), do("save", "Save   Ctrl S", writable), do("close", "Close   Esc"))),
    ))


# Build the menu of a note that is being written.
def build_writing_menu(chosen: bool) -> MenuModel:
    # Build one entry that the editor does.
    def do(name: str, label: str, enabled: bool = True) -> MenuItem:
        return _entry(name, label, lambda: _request(name), enabled=enabled)

    return MenuModel(sections=(
        *_name_section(names or [], do),
        MenuSection("text", "Text", (
            do("cut", "Cut   Ctrl X", chosen),
            do("copy", "Copy   Ctrl C", chosen),
            do("paste", "Paste   Ctrl V"),
            do("all", "Select all   Ctrl A"),
        )),
        MenuSection("look", "Words", (do("bold", "Bold   Ctrl B"), do("italic", "Italic   Ctrl I"), do("link", "Link   Ctrl K"))),
        MenuSection("note", "Note", (do("close", "Done   Esc"),)),
    ))


# ---- pieces of files ----


# Put a card with pieces of files at a place.
def add_pieces_command(x: float, y: float, label: str, records: list[dict]) -> Command:
    return _view_command("add_note", placement_id=f"pieces:{uuid.uuid4().hex}", x=x, y=y, w=PIECES_W, h=PIECES_H, label=label, kind=PIECES, representation_id=PIECES, note_text="", pieces=records)


# Choose which pieces a card shows.
def set_pieces_command(placement_id: str, records: list[dict]) -> Command:
    return _view_command("set_pieces", placement_id=placement_id, pieces=records)


# Build the entries for the piece that was pointed at: its number, its name, how many there are, and the places it could be.
def _piece_items(card: Any, placement_id: str, piece: tuple[int, str, int, list[tuple[int, str, dict]]]) -> list[MenuItem]:
    number, name, count, choices = piece
    records = card.extra[PIECES]
    items = [
        # Several places fit, so somebody has to say which one is meant.
        _entry(f"place:{at}", f"It is line {line}: {words.strip()[:40]}", lambda record=record: set_pieces_command(placement_id, [*records[:number], record, *records[number + 1 :]]))
        for at, (line, words, record) in enumerate(choices)
    ]
    items.append(_entry("edit_piece", f"Edit “{name}”", lambda: _request("edit_piece", placement_id=placement_id, number=number), enabled=not choices))
    items.append(_entry("piece_in_file", "Show it in its file", lambda: _request("piece_in_file", placement_id=placement_id, number=number)))
    items.append(_entry("add_belonging", "Add what belongs to it", lambda: _request("add_belonging", placement_id=placement_id, number=number), enabled=not choices))
    if count > 1:
        items.append(_entry("drop_piece", f"Take “{name}” off this card", lambda: set_pieces_command(placement_id, [*records[:number], *records[number + 1 :]])))
    return items


# ---- class diagrams ----


# Let a diagram show all classes again.
def show_classes_command(placement_id: str) -> Command:
    return _view_command("show_classes", placement_id=placement_id)


# List what can be done to the code of a class: first with the member under the pointer, then with the class itself.
def _class_items(placement_id: str, member: str | None) -> list[MenuItem]:
    # Make an entry that asks the window for something.
    def ask(name: str, label: str) -> MenuItem:
        return _entry(name, label, lambda: _request(name, placement_id=placement_id, member=member))

    of_member = [
        ask("change_member", f"Change “{member}”…"),
        ask("rename_member", f"Rename “{member}” everywhere…"),
        ask("delete_member", f"Delete “{member}” from the project…"),
    ]
    return [
        *(of_member if member is not None else []),
        ask("add_attribute", "Add attribute…"),
        ask("add_method", "Add method…"),
        ask("rename_class", "Rename class everywhere…"),
        ask("new_subclass", "New class that extends this one…"),
        ask("new_class", "New class in the same file…"),
        ask("delete_class", "Delete class from the project…"),
    ]
