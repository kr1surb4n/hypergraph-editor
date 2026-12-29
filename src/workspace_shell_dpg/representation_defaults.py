# Concrete representation specs and registry defaults for the demo shell.

from __future__ import annotations

from typing import Any

from workspace_core.representations import RepresentationRegistry, RepresentationSpec
from workspace_shell_dpg.class_cards import CLASS
from workspace_shell_dpg.image_preview import is_image_candidate
from workspace_shell_dpg.piece_cards import PIECES
from workspace_shell_dpg.runner import PROGRAMS
from workspace_shell_dpg.scene import RUN_LOOKS
from workspace_shell_dpg.views import RENDERED, WITH_SOURCE
from workspace_shell_dpg.web_pages import PAGES


# Accept any object, used when a representation fits everything at all.
def _applies_to_everything(obj: Any) -> bool:
    return True


# Check that an object is a note that is meant to be kept on the canvas.
def _applies_to_durable_notes(obj: Any) -> bool:
    if getattr(obj, "kind", None) != "note":
        return False
    # Throwaway helpers are never kept, so they are not shown as virtual notes.
    return not bool(getattr(obj, "ephemeral", False))


# Check that an object is a file or folder that lives in the opened folder.
def _applies_to_file_backed(obj: Any) -> bool:
    # Only cards with a non-empty source path point at a real file or folder on disk.
    if not getattr(obj, "source_path", None):
        return False
    return getattr(obj, "kind", None) in ("file", "folder")


# Check that an object is a file, whose bytes can always be shown.
def _applies_to_real_files(obj: Any) -> bool:
    return getattr(obj, "kind", None) == "file" and _applies_to_file_backed(obj)


# Check that an object is a file whose preview is something else than its text.
def _applies_to_files_with_source(obj: Any) -> bool:
    return _applies_to_real_files(obj) and obj.source_path.lower().endswith(WITH_SOURCE)


# Check that an object is a page for a browser.
def _applies_to_pages(obj: Any) -> bool:
    return _applies_to_real_files(obj) and obj.source_path.lower().endswith(PAGES)


# Check that an object is a file-backed image file that can be shown as an image.
def _applies_to_image_files(obj: Any) -> bool:
    # Only file cards with a source path can point at an image on disk.
    if getattr(obj, "kind", None) != "file" or not getattr(obj, "source_path", None):
        return False
    # Accept only supported image candidates so Image is not offered for other files.
    return is_image_candidate(getattr(obj, "source_path", None), getattr(obj, "kind", None))


# Check that an object is a script. One without a known ending counts once it was run.
def _applies_to_scripts(obj: Any) -> bool:
    # A command that was typed is there for its output.
    if getattr(obj, "kind", None) == "command":
        return True
    if getattr(obj, "kind", None) != "file" or not getattr(obj, "source_path", None):
        return False
    return obj.source_path.lower().endswith(tuple(PROGRAMS)) or getattr(obj, "representation_id", None) in RUN_LOOKS


# Check that an object can be a meter. A note can when it is the screen of a pipe, which only the menu knows.
def _applies_to_meters(obj: Any) -> bool:
    return _applies_to_scripts(obj) or _applies_to_durable_notes(obj)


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


# The look that shows a file or folder together with its path inside the opened folder.
PATH_NAME_SPEC = RepresentationSpec(
    id="path_name",
    label="Path/name",
    applicable=_applies_to_file_backed,
    priority=10,
    view_kind="path_name",
)


# The look that previews the content of a file-backed file or folder card.
PREVIEW_SPEC = RepresentationSpec(
    id="preview",
    label="Preview",
    applicable=_applies_to_file_backed,
    priority=10,
    view_kind="preview",
    content_hint="source_path",
)


# The look that shows an HTML file as a browser does.
RENDERED_SPEC = RepresentationSpec(
    id=RENDERED,
    label="As a page",
    applicable=_applies_to_pages,
    priority=9,
    is_fallback=False,
    view_kind="preview",
    content_hint="source_path",
)


# The looks that show a file more plainly than its preview does.
SOURCE_SPEC = RepresentationSpec(
    id="text",
    label="Source text",
    applicable=_applies_to_files_with_source,
    priority=9,
    is_fallback=False,
    view_kind="preview",
    content_hint="source_path",
)
BYTES_SPEC = RepresentationSpec(
    id="bytes",
    label="Bytes",
    applicable=_applies_to_real_files,
    priority=8,
    is_fallback=False,
    view_kind="preview",
    content_hint="source_path",
)


# The look that shows a file-backed image file as a picture in the card.
IMAGE_SPEC = RepresentationSpec(
    id="image",
    label="Image",
    applicable=_applies_to_image_files,
    priority=10,
    is_fallback=False,
    view_kind="image",
    content_hint="source_path",
)


# The look that shows human-friendly file and folder properties for a file-backed card.
PROPERTIES_SPEC = RepresentationSpec(
    id="properties",
    label="Properties",
    applicable=_applies_to_file_backed,
    priority=10,
    is_fallback=False,
    view_kind="properties",
    content_hint="source_path",
)


# The look that shows raw file and folder properties for a file-backed card.
PROPERTIES_RAW_SPEC = RepresentationSpec(
    id="properties_raw",
    label="Properties (raw)",
    applicable=_applies_to_file_backed,
    priority=10,
    is_fallback=False,
    view_kind="properties",
    content_hint="source_path",
)


# The look that shows what a script said last.
OUTPUT_SPEC = RepresentationSpec(
    id="output",
    label="Latest output",
    applicable=_applies_to_scripts,
    priority=10,
    is_fallback=False,
    view_kind="output",
    content_hint="source_path",
)


# The look of a card with pieces of files.
PIECES_SPEC = RepresentationSpec(id=PIECES, label="Pieces of files", applicable=lambda obj: getattr(obj, "kind", None) == PIECES, priority=10, is_fallback=False, view_kind="pieces")


# The look of a class of Python as UML draws it.
CLASS_SPEC = RepresentationSpec(id=CLASS, label="Class", applicable=lambda obj: getattr(obj, "kind", None) == CLASS, priority=10, is_fallback=False, view_kind="class")


# The looks that show the numbers in what a program said.
METER_SPECS = tuple(
    RepresentationSpec(id=name, label=label, applicable=_applies_to_meters, priority=5, is_fallback=False, view_kind="meter")
    for name, label in (("number", "Big number"), ("bars", "Bars"), ("curve", "Line over time"))
)


# Build a fresh registry that holds the representations the demo shell ships with.
def default_registry() -> RepresentationRegistry:
    registry = RepresentationRegistry()
    registry.register(FALLBACK_SPEC)
    registry.register(VIRTUAL_NOTE_SPEC)
    registry.register(PATH_NAME_SPEC)
    registry.register(PIECES_SPEC)
    registry.register(CLASS_SPEC)
    registry.register(PREVIEW_SPEC)
    registry.register(IMAGE_SPEC)
    # Register Properties looks so file-backed cards can show their metadata in the menu.
    registry.register(PROPERTIES_SPEC)
    registry.register(PROPERTIES_RAW_SPEC)
    registry.register(RENDERED_SPEC)
    registry.register(SOURCE_SPEC)
    registry.register(BYTES_SPEC)
    registry.register(OUTPUT_SPEC)
    for spec in METER_SPECS:
        registry.register(spec)
    # Notes are drawn as virtual notes unless the user picks another representation.
    registry.set_context_default("note", "virtual_note")
    # File-backed file and folder cards are drawn with their path/name by default.
    registry.set_context_default("file", "path_name")
    registry.set_context_default("folder", "path_name")
    return registry
