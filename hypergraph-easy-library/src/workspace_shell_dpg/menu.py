# Toolkit-neutral menu model that the shell turns into a context menu popup.

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from workspace_core.commands import Command, CommandScope
from workspace_core.representations import (
    ActionDescriptor,
    RepresentationContext,
    RepresentationRegistry,
    RepresentationSpec,
)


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
    action_items.append(_inspect_item(placement_id))

    return MenuModel(
        target_id=placement_id,
        sections=(
            MenuSection(id="representations", label="Representations", items=(represent_as,)),
            MenuSection(id="actions", label="Actions", items=tuple(action_items)),
        ),
    )
