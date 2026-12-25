# Toolkit-neutral menu model that the shell turns into a context menu popup.

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any, Callable

from workspace_core.commands import Command, CommandScope
from workspace_core.representations import (
    ActionDescriptor,
    RepresentationContext,
    RepresentationRegistry,
    RepresentationSpec,
)
from workspace_shell_dpg.portal_projection import is_portal_projection_open


# Default size of a freshly created note, large enough for the placeholder text.
DEFAULT_NOTE_W = 180.0
DEFAULT_NOTE_H = 120.0

# Text a new note starts with until the user writes something else.
NOTE_PLACEHOLDER = "New note"

# Default size and label of a freshly created portal placeholder frame.
DEFAULT_PORTAL_W = 200.0
DEFAULT_PORTAL_H = 140.0
PORTAL_PLACEHOLDER_LABEL = "Portal"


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
    def build_command(**_kwargs: Any) -> Command:
        return inspect_command(placement_id)

    action = ActionDescriptor(id="inspect", label="Inspect", command_factory=build_command)
    return MenuItem(id="inspect", label="Inspect", action=action)


# Build the entry that asks the shell to open the note editor for the target card.
def _edit_note_item(placement_id: str | None) -> MenuItem:
    def build_command(**_kwargs: Any) -> Command:
        return edit_note_command(placement_id)

    action = ActionDescriptor(id="edit_note", label="Edit note", command_factory=build_command)
    return MenuItem(id="edit_note", label="Edit note", action=action)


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


# Build the empty-canvas menu with the actions that create new canvas objects.
def build_canvas_menu(
    world_x: float,
    world_y: float,
    placement_id_factory: Callable[[], str] = new_note_placement_id,
    portal_placement_id_factory: Callable[[], str] = new_portal_placement_id,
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
    return MenuModel(
        target_id=None,
        sections=(
            MenuSection(
                id="canvas",
                label="Canvas",
                items=(
                    MenuItem(id="add_note", label="Add note", action=note_action),
                    MenuItem(id="add_portal", label="Add portal placeholder", action=portal_action),
                ),
            ),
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


# Build the context menu for one target card from the registry and its representations.
def build_context_menu(target: Any, registry: RepresentationRegistry) -> MenuModel:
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

    # The actions of the current representation come first, inspect is always offered.
    action_items: list[MenuItem] = []
    if current_spec is not None:
        action_items.extend(_representation_action_items(current_spec, target))
    # Notes get an editor entry so an existing note can be reopened without an add flow.
    if placement_id is not None and _is_note_target(target):
        action_items.append(_edit_note_item(placement_id))
    # Portals get entries to enter, toggle projection, and choose or clear their destination.
    if placement_id is not None and _is_portal_target(target):
        action_items.append(_enter_portal_item(placement_id))
        action_items.append(_toggle_portal_projection_item(target, placement_id))
        action_items.append(_set_portal_target_item(placement_id))
    action_items.append(_inspect_item(placement_id))

    return MenuModel(
        target_id=placement_id,
        sections=(
            MenuSection(id="representations", label="Representations", items=(represent_as,)),
            MenuSection(id="actions", label="Actions", items=tuple(action_items)),
        ),
    )
