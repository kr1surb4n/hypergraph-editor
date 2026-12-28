# Notices what changed in a folder by comparing two looks at it. Looking never writes anything.

from __future__ import annotations

import os
import stat
from dataclasses import dataclass, field
from pathlib import Path

from hypergraph_library.store import DATABASE_NAME, LIBRARY_NAME, SIDECAR_DIR, stamp_of
from workspace_shell_dpg.listing import can_be_shown, read_link
from workspace_shell_dpg.persistence import DOC_NAME

# What tells one version of a file from another: slot on the disk, time of writing, size.
# For a Unix link the same three of what it leads to follow.
Stamp = tuple[int, ...]


# Describe one file closely enough to notice a change, or None when it is not there.
def stamp(path: Path) -> Stamp | None:
    try:
        info = os.stat(path)
    except OSError:
        return None
    return (info.st_ino, info.st_mtime_ns, info.st_size)


# Describe the files of a saved canvas, or None when none is there.
def canvas_stamp(folder: Path) -> Stamp | None:
    parts = [stamp_of(Path(folder) / SIDECAR_DIR / name) for name in (DOC_NAME, LIBRARY_NAME, DATABASE_NAME)]
    return None if parts == [None] * 3 else tuple(number for part in parts for number in part or (0, 0, 0))


@dataclass(frozen=True)
class FolderLook:
    # What was in a folder at one moment: which things, and which version of each.
    readable: bool = True
    names: frozenset[tuple] = frozenset()
    versions: dict[str, Stamp] = field(default_factory=dict)
    canvas: Stamp | None = None


# Look at a folder, leaving out what the canvas does not show either.
def look_at_folder(folder: Path) -> FolderLook:
    names, versions = set(), {}
    try:
        with os.scandir(folder) as entries:
            for entry in entries:
                if entry.name.startswith("."):
                    continue
                try:
                    info = entry.stat(follow_symlinks=False)
                    linked = read_link(entry.path) if stat.S_ISLNK(info.st_mode) else None
                except OSError:
                    # It went away while we looked.
                    continue
                version = (info.st_ino, info.st_mtime_ns, info.st_size)
                if linked is not None:
                    text, there = linked
                    if there is not None and not can_be_shown(there.st_mode):
                        continue
                    is_folder = there is not None and stat.S_ISDIR(there.st_mode)
                    # A link that breaks or works again is news, though it has the same name.
                    names.add((entry.name, is_folder, info.st_ino, text, there is not None))
                    behind = (there.st_ino, there.st_mtime_ns, there.st_size) if there is not None else ()
                    versions[entry.name] = (*version, *behind)
                elif can_be_shown(info.st_mode):
                    names.add((entry.name, stat.S_ISDIR(info.st_mode), info.st_ino))
                    versions[entry.name] = version
    except OSError:
        return FolderLook(readable=False)
    return FolderLook(True, frozenset(names), versions, canvas_stamp(folder))
