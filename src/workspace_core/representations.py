# Toolkit-neutral contracts for pluggable representations, their actions, and the registry that resolves them.

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from workspace_core.commands import Command, CommandScope


# Accept every object, used when a representation applies to anything at all.
def _applies_to_everything(obj: Any) -> bool:
    return True


@dataclass(frozen=True)
class RepresentationContext:
    # Carry the target object, its kind, and its placement for applicability checks.
    obj: Any = None
    kind: str | None = None
    placement_id: str | None = None

    # Return the kind of the target, falling back to the kind attribute of the object itself.
    def resolved_kind(self) -> str | None:
        if self.kind is not None:
            return self.kind
        return getattr(self.obj, "kind", None)


# Split a target into the object an applicability check sees and the kind used for context defaults.
def _split_target(target: Any) -> tuple[Any, str | None]:
    if isinstance(target, RepresentationContext):
        return target.obj, target.resolved_kind()
    return target, getattr(target, "kind", None)


@dataclass(frozen=True)
class ActionDescriptor:
    # Describe one user action of a representation and how the action builds its command.
    id: str
    label: str
    command_factory: Callable[..., Command]
    enabled: Callable[[Any], bool] | None = None

    # Report whether the action may run for the given target.
    def is_enabled(self, target: Any) -> bool:
        if self.enabled is None:
            return True
        obj, _kind = _split_target(target)
        return bool(self.enabled(obj))

    # Build the command that the action dispatches.
    def build_command(self, *args: Any, **kwargs: Any) -> Command:
        return self.command_factory(*args, **kwargs)


@dataclass(frozen=True)
class RepresentationSpec:
    # Describe one representation: how it is labeled, when it applies, and what the shell needs to draw it.
    id: str
    label: str
    applicable: Callable[[Any], bool] = _applies_to_everything
    priority: int = 0
    is_fallback: bool = False
    view_kind: str = "card"
    content_hint: str | None = None
    actions: tuple[ActionDescriptor, ...] = ()

    # Report whether this representation can be used for the given target.
    def applies_to(self, target: Any) -> bool:
        obj, _kind = _split_target(target)
        return bool(self.applicable(obj))


# Build the view-local, reversible command that switches one placement to a representation.
def set_representation_command(placement_id: Any, representation_id: str) -> Command:
    return Command(
        name="set_representation",
        scope=CommandScope.VIEW_LOCAL,
        reversible=True,
        payload={"placement_id": placement_id, "representation_id": representation_id},
    )


class RepresentationRegistry:
    # Hold registered representation specs and resolve them deterministically for a target.

    # Start with an empty registry.
    def __init__(self) -> None:
        self._specs: dict[str, RepresentationSpec] = {}
        self._context_defaults: dict[str, str] = {}

    # Register a representation spec, replacing an earlier spec that used the same id.
    def register(self, spec: RepresentationSpec) -> RepresentationSpec:
        if not spec.id:
            raise ValueError("a representation spec needs a non-empty id")
        self._specs[spec.id] = spec
        return spec

    # Look up a registered representation by id and report unknown ids clearly.
    def get(self, representation_id: str) -> RepresentationSpec:
        try:
            return self._specs[representation_id]
        except KeyError:
            raise KeyError(f"unknown representation id: {representation_id!r}") from None

    # List every registered representation in registration order.
    def specs(self) -> list[RepresentationSpec]:
        return list(self._specs.values())

    # Map a context key, for example an object kind, to the representation chosen for it by default.
    def set_context_default(self, context_key: str, representation_id: str) -> None:
        self._context_defaults[context_key] = representation_id

    # List the representations that apply to the target, most preferred one first.
    def applicable_for(self, target: Any) -> list[RepresentationSpec]:
        obj, _kind = _split_target(target)
        applicable = [spec for spec in self._specs.values() if spec.applies_to(obj)]
        # Sort by descending priority and keep registration order for equal priorities.
        return sorted(applicable, key=lambda spec: -spec.priority)

    # Resolve the representation to use for a target: explicit choice, then context default, then priority, then fallback.
    def resolve_default(self, target: Any, explicit_id: str | None = None) -> RepresentationSpec | None:
        obj, kind = _split_target(target)

        # An explicit choice wins, but only when it names an applicable representation.
        if explicit_id is not None:
            spec = self.get(explicit_id)
            if not spec.applies_to(obj):
                raise ValueError(f"representation {explicit_id!r} does not apply to this target")
            return spec

        # A context default beats the plain priority ranking but loses to an explicit choice.
        if kind is not None:
            mapped_id = self._context_defaults.get(kind)
            if mapped_id is not None:
                spec = self.get(mapped_id)
                if spec.applies_to(obj):
                    return spec

        # Among the applicable representations the highest priority wins, with the fallback kept as a last resort.
        applicable = self.applicable_for(obj)
        preferred = [spec for spec in applicable if not spec.is_fallback]
        fallbacks = [spec for spec in applicable if spec.is_fallback]
        if preferred:
            return preferred[0]
        if fallbacks:
            return fallbacks[0]
        return None

    # Build the view-local, reversible command that switches one placement to a representation.
    def set_representation_command(self, placement_id: Any, representation_id: str) -> Command:
        return set_representation_command(placement_id, representation_id)

    # Build the action descriptor used by the "Represent as" menu entries.
    def represent_as_action(
        self, placement_id: Any, representation_id: str, label: str | None = None
    ) -> ActionDescriptor:
        spec = self.get(representation_id)

        # Build the command when the entry is clicked.
        def build_command(**_kwargs: Any) -> Command:
            return self.set_representation_command(placement_id, representation_id)

        return ActionDescriptor(
            id=f"represent_as:{representation_id}",
            label=label if label is not None else f"Represent as {spec.label}",
            command_factory=build_command,
        )
