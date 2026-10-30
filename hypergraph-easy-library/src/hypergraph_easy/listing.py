"""Reading what a folder shows, in a way that can never loop."""

import stat
from dataclasses import dataclass
from pathlib import Path


# Name one direct child of a folder.
@dataclass
class Entry:
    rel_path: str
    is_dir: bool
    is_symlink: bool = False
    hidden: bool = False


# List the direct children of a folder, sorted by name.
def list_entries(folder: Path) -> list[Entry]:
    try:
        children = list(folder.iterdir())
    except (PermissionError, FileNotFoundError):
        # A folder we cannot read, or one that vanished, simply shows nothing.
        return []

    entries: list[Entry] = []
    for path in children:
        # Never follow a link: a link can point back at this folder and loop forever.
        if path.is_symlink():
            continue
        try:
            mode = path.lstat().st_mode
        except OSError:
            continue
        is_dir = stat.S_ISDIR(mode)
        # The sidecar is ours to read, not something to draw.
        if is_dir and path.name == ".canvas":
            continue
        # Only files and folders are part of the world we show.
        if not is_dir and not stat.S_ISREG(mode):
            continue
        entries.append(
            Entry(rel_path=path.name, is_dir=is_dir, hidden=path.name.startswith("."))
        )

    entries.sort(key=lambda entry: entry.rel_path)
    return entries
