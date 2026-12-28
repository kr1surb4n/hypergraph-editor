"""Reading what a folder shows, in a way that can never loop."""

import os
import stat
from dataclasses import dataclass
from pathlib import Path


# Name one direct child of a folder.
@dataclass
class Entry:
    rel_path: str
    is_dir: bool
    hidden: bool = False
    # For a Unix link: what is written in it, and whether something can be reached there.
    leads_to: str | None = None
    reached: bool = True


# Read a Unix link: what is written in it, and what is there. That is None when nothing can be reached.
def read_link(path: Path | str) -> tuple[str, os.stat_result | None]:
    text = os.readlink(path)
    try:
        return text, os.stat(path)
    except OSError:
        # Nothing is there, we may not look, or links lead round in circles.
        return text, None


# Say whether a thing can be shown: only files and folders, because reading a pipe or a device could stop us.
def can_be_shown(mode: int) -> bool:
    return stat.S_ISDIR(mode) or stat.S_ISREG(mode)


# List the direct children of a folder, sorted by name.
def list_entries(folder: Path) -> list[Entry]:
    try:
        children = list(folder.iterdir())
    except (PermissionError, FileNotFoundError):
        # A folder we cannot read, or one that vanished, simply shows nothing.
        return []

    entries: list[Entry] = []
    for path in children:
        leads_to, reached = None, True
        try:
            mode = path.lstat().st_mode
            # A link is shown as what it leads to. We look only at that thing itself, so a circle cannot catch us.
            if stat.S_ISLNK(mode):
                leads_to, there = read_link(path)
                reached = there is not None
                mode = there.st_mode if reached else stat.S_IFREG
        except OSError:
            continue
        is_dir = stat.S_ISDIR(mode)
        # The sidecar is ours to read, not something to draw.
        if is_dir and path.name == ".canvas":
            continue
        # Only files and folders are part of the world we show.
        if not can_be_shown(mode):
            continue
        entries.append(Entry(path.name, is_dir, path.name.startswith("."), leads_to, reached))

    entries.sort(key=lambda entry: entry.rel_path)
    return entries
