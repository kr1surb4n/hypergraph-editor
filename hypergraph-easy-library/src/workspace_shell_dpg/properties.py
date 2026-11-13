# Pure helpers that read filesystem metadata and format friendly or raw property lines for cards.

from __future__ import annotations

import mimetypes
import time
from pathlib import Path


# Build the on-disk path for a card source inside the opened folder.
def _resolve_source_path(folder: Path | str, source_path: str | None) -> Path | None:
    # Treat a missing or empty source path as unavailable.
    if not source_path:
        return None
    # Join the relative source path to the folder so metadata reads use the opened location.
    return Path(folder) / source_path


# Format a file size in bytes as a stable human-readable 1024-based string.
def _format_human_size(size_bytes: int) -> str:
    # Keep byte values as integers for the smallest unit.
    if size_bytes < 1024:
        return f"{size_bytes} B"
    value = float(size_bytes)
    # Step through larger units until the value fits or the largest unit is reached.
    for unit in ("KB", "MB", "GB", "TB"):
        value /= 1024.0
        if value < 1024.0 or unit == "TB":
            # Use one decimal place for units above bytes to keep formatting stable.
            return f"{value:.1f} {unit}"
    return f"{value:.1f} TB"


# Format a modification time as a readable local timestamp string.
def _format_friendly_modified(st_mtime: float) -> str:
    # Convert the numeric timestamp to local time in a fixed readable format.
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(st_mtime))


# Guess the MIME type for a file path, returning None when it cannot be determined.
def _guess_mime_type(source_path: str, path: Path) -> str | None:
    # Prefer the provided source path name and fall back to the resolved path name.
    mime_type, _ = mimetypes.guess_type(source_path or path.name)
    return mime_type


# Decide whether the target should be treated as a folder for property display.
def _is_folder_target(kind: str, path: Path) -> bool:
    # Treat explicit folder kinds as folders and otherwise trust the filesystem type.
    if kind == "folder":
        return True
    return path.is_dir()


# Build the display lines for file properties in friendly or raw mode.
def _file_lines(source_path: str, path: Path, stat_result, mode: str) -> list[str]:
    mime_type = _guess_mime_type(source_path, path)
    if mode == "raw":
        # Show raw field values so the user can inspect exact metadata.
        return [
            f"Path: {source_path}",
            "Kind: file",
            f"Type: {mime_type or 'unknown'}",
            f"Size: {stat_result.st_size} bytes",
            f"Modified: {stat_result.st_mtime}",
        ]

    # Show readable field values for everyday inspection.
    kind_line = f"Kind: File ({mime_type})" if mime_type else "Kind: File"
    return [
        f"Path: {source_path}",
        kind_line,
        f"Size: {_format_human_size(stat_result.st_size)}",
        f"Modified: {_format_friendly_modified(stat_result.st_mtime)}",
    ]


# Build the display lines for folder properties in friendly or raw mode.
def _folder_lines(source_path: str, stat_result, mode: str) -> list[str]:
    if mode == "raw":
        # Show raw folder field values with a dash because folder content size is not computed.
        return [
            f"Path: {source_path}",
            "Kind: folder",
            "Type: directory",
            "Size: —",
            f"Modified: {stat_result.st_mtime}",
        ]

    # Show readable folder field values with a dash for the non-meaningful folder size.
    return [
        f"Path: {source_path}",
        "Kind: Folder",
        "Size: —",
        f"Modified: {_format_friendly_modified(stat_result.st_mtime)}",
    ]


# Produce property display lines for a file-backed card, or clear fallback lines on failure.
def properties_lines_for_card(
    folder: Path | str,
    source_path: str | None,
    kind: str,
    mode: str = "friendly",
) -> list[str]:
    # Normalize the mode so unknown values fall back to the friendly view.
    normalized_mode = "raw" if mode == "raw" else "friendly"
    path = _resolve_source_path(folder, source_path)
    # A missing source path cannot be inspected for metadata.
    if path is None:
        return ["Cannot read properties", "missing source path"]

    try:
        # Read filesystem metadata without reading file contents.
        stat_result = path.stat()
        if _is_folder_target(kind, path):
            return _folder_lines(str(source_path), stat_result, normalized_mode)
        return _file_lines(str(source_path), path, stat_result, normalized_mode)
    except OSError:
        # Missing paths and stat failures must not crash property rendering.
        return ["Cannot read properties"]
    except Exception:
        # Any unexpected metadata problem is reported as unreadable properties.
        return ["Cannot read properties"]
