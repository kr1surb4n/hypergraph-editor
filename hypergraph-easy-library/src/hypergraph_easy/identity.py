"""Keeping an element's identity when its file is renamed or removed."""

from pathlib import Path

from .canvas import Canvas
from .listing import list_entries


# Describe a file the way the system knows it, even after a rename.
def fingerprint(folder: Path, rel_path: str) -> str | None:
    try:
        info = (Path(folder) / rel_path).stat()
    except OSError:
        return None
    return f"{info.st_dev}:{info.st_ino}"


# Remember the system identity of everything that has a file behind it.
def stamp(canvas: Canvas) -> None:
    for element in canvas.elements.values():
        if not element.uri or element.uri.startswith("free:"):
            continue
        mark = fingerprint(canvas.folder, element.uri)
        if mark is not None:
            element.data["_fingerprint"] = mark


# Reattach elements whose file was renamed, and mark the ones that are gone.
def repair(canvas: Canvas) -> list[str]:
    here = Path(canvas.folder)
    # Index what the folder holds right now by system identity.
    index: dict[str, str] = {}
    for entry in list_entries(here):
        mark = fingerprint(here, entry.rel_path)
        if mark is not None:
            index[mark] = entry.rel_path

    changed: list[str] = []
    for element in canvas.elements.values():
        if not element.uri or element.uri.startswith("free:"):
            continue
        if (here / element.uri).exists():
            continue
        # The old path is gone; the same file may simply live under a new name.
        mark = element.data.get("_fingerprint")
        new_path = index.get(mark) if mark else None
        if new_path is not None and new_path != element.uri:
            element.uri = new_path
            element.missing = False
            changed.append(element.id)
        else:
            element.missing = True
    return changed
