# Notices what changed in a folder by comparing two looks at it. Looking never writes anything.

from __future__ import annotations

import os
import stat
from dataclasses import dataclass, field
from pathlib import Path

from workspace_shell_dpg.persistence import DOC_NAME, SIDECAR_DIR

# What tells one version of a file from another: slot on the disk, time of writing, size.
Stamp = tuple[int, int, int]


# Describe one file closely enough to notice a change, or None when it is not there.
def stamp(path: Path) -> Stamp | None:
    try:
        info = os.stat(path)
    except OSError:
        return None
    return (info.st_ino, info.st_mtime_ns, info.st_size)


# Describe the saved canvas of a folder.
def canvas_stamp(folder: Path) -> Stamp | None:
    return stamp(Path(folder) / SIDECAR_DIR / DOC_NAME)


@dataclass(frozen=True)
class FolderLook:
    # What was in a folder at one moment: which things, and which version of each.
    readable: bool = True
    names: frozenset[tuple[str, bool, int]] = frozenset()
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
                except OSError:
                    # It went away while we looked.
                    continue
                is_folder = stat.S_ISDIR(info.st_mode)
                if is_folder or stat.S_ISREG(info.st_mode):
                    names.add((entry.name, is_folder, info.st_ino))
                    versions[entry.name] = (info.st_ino, info.st_mtime_ns, info.st_size)
    except OSError:
        return FolderLook(readable=False)
    return FolderLook(True, frozenset(names), versions, canvas_stamp(folder))
