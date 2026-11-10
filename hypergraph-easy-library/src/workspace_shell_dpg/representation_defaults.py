# Concrete representation specs and registry defaults for the demo shell.

from __future__ import annotations

from typing import Any

from workspace_core.representations import RepresentationRegistry, RepresentationSpec


# Accept any object, used when a representation fits everything at all.
def _applies_to_everything(obj: Any) -> bool:
    return True


# Check that an object is a note that is meant to be kept on the canvas.
def _applies_to_durable_notes(obj: Any) -> bool:
    if getattr(obj, "kind", None) != "note":
        return False
    # Throwaway helpers are never kept, so they are not shown as virtual notes.
    return not bool(getattr(obj, "ephemeral", False))


# The plain card look that any object can fall back to.
FALLBACK_SPEC = RepresentationSpec(
    id="fallback",
    label="Card",
    applicable=_applies_to_everything,
    priority=0,
    is_fallback=True,
    view_kind="card",
)


# The note look that kept note objects can be drawn with.
VIRTUAL_NOTE_SPEC = RepresentationSpec(
    id="virtual_note",
    label="Virtual note",
    applicable=_applies_to_durable_notes,
    priority=10,
    view_kind="note",
    content_hint="note_text",
)


# Build a fresh registry that holds the representations the demo shell ships with.
def default_registry() -> RepresentationRegistry:
    registry = RepresentationRegistry()
    registry.register(FALLBACK_SPEC)
    registry.register(VIRTUAL_NOTE_SPEC)
    # Notes are drawn as virtual notes unless the user picks another representation.
    registry.set_context_default("note", "virtual_note")
    return registry
