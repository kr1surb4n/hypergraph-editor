# Pure helpers for resolving portal destinations and building navigation breadcrumbs.

from __future__ import annotations

import os
from pathlib import Path
from typing import Any


# Build the absolute folder path for a portal target relative to the current canvas folder.
def resolve_portal_target_folder(canvas_folder: str | Path, target_path: str) -> Path:
    # Join the relative target path to the canvas folder so ".." segments stay meaningful.
    # ~ at the beginning is the home folder.
    return (Path(canvas_folder) / os.path.expanduser(target_path)).resolve()


# Return the portal target path string when the portal metadata contains a path target.
def portal_target_path_value(portal: Any) -> str | None:
    # Read target metadata defensively so missing or malformed values do not crash navigation.
    if not isinstance(portal, dict):
        return None
    target = portal.get("target")
    if not isinstance(target, dict):
        return None
    path = target.get("path")
    # Only string path targets can be entered as folder canvases.
    if isinstance(path, str):
        return path
    return None


# Name a link after the folder it leads to.
def name_of_target(canvas_folder: str | Path, target_path: str) -> str:
    # The last word of a path with ${values} stands for itself; only the values are not known here.
    return breadcrumb_label(resolve_portal_target_folder(canvas_folder, target_path))


# Build a readable label for one navigation breadcrumb from a folder path.
def breadcrumb_label(folder: str | Path) -> str:
    # Use the folder name so breadcrumbs stay compact; fall back to the full path for roots.
    path = Path(folder)
    name = path.name
    if name:
        return name
    return str(path)
