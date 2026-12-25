# Pure helpers that classify files and produce capped text preview or fallback lines for cards.

from __future__ import annotations

import mimetypes
from pathlib import Path

# Application MIME types that should be treated as readable text even without a text/* prefix.
_TEXTY_APPLICATION_MIMES = {
    "application/json",
    "application/xml",
    "application/javascript",
    "application/x-javascript",
    "application/x-yaml",
    "application/yaml",
    "application/toml",
    "application/sql",
    "application/csv",
    "application/x-sh",
    "application/x-httpd-php",
    "application/xhtml+xml",
    "image/svg+xml",
}

# Marker appended when preview content is cut by the byte or line cap.
_TRUNCATED_MARKER = "… (truncated)"

# Default read limits for in-card previews, kept explicit so caches and callers agree.
DEFAULT_PREVIEW_MAX_BYTES = 16384
DEFAULT_PREVIEW_MAX_LINES = 200


# Build the on-disk path for a card source inside the opened folder.
def _resolve_source_path(folder: Path | str, source_path: str | None) -> Path | None:
    if not source_path:
        return None
    # Join the relative source path to the folder so previews read from the opened location.
    return Path(folder) / source_path


# Return True when the guessed MIME type should be rendered as text.
def _is_text_mime(mime_type: str | None) -> bool:
    if mime_type is None:
        return False
    # Any text/* MIME is readable text.
    if mime_type.startswith("text/"):
        return True
    # A small set of application types is also commonly edited and read as text.
    return mime_type in _TEXTY_APPLICATION_MIMES


# Return fallback lines for a folder card using its display name.
def _folder_fallback(source_path: str | None) -> list[str]:
    name = Path(source_path).name if source_path else "folder"
    # Show the folder identity and make clear that folder contents are not rendered as text.
    return [f"Folder: {name}", "no text preview"]


# Return fallback lines when the file cannot be read as a text preview.
def _unreadable_fallback(mime_type: str | None = None, reason: str | None = None) -> list[str]:
    lines = ["Cannot read file"]
    # Include the MIME type or a short reason so the user knows why preview is unavailable.
    if mime_type:
        lines.append(f"MIME: {mime_type}")
    elif reason:
        lines.append(reason)
    return lines


# Read a prefix of the file as bytes and report whether more unread bytes remain.
def _read_capped_bytes(path: Path, max_bytes: int) -> tuple[bytes, bool]:
    with path.open("rb") as handle:
        data = handle.read(max_bytes)
        # Peek one extra byte to detect that the file continues past the byte cap.
        more = handle.read(1)
    return data, bool(more)


# Turn capped file bytes into preview lines, applying the line cap and truncation marker.
def _lines_from_text_bytes(data: bytes, byte_truncated: bool, max_lines: int) -> list[str]:
    # Decode as UTF-8 and replace invalid sequences so preview never raises on bad bytes.
    text = data.decode("utf-8", errors="replace")
    raw_lines = text.splitlines()
    truncated = byte_truncated
    # Keep only the allowed number of lines and mark truncation when more content exists.
    if len(raw_lines) > max_lines:
        raw_lines = raw_lines[:max_lines]
        truncated = True
    if truncated:
        raw_lines.append(_TRUNCATED_MARKER)
    return raw_lines


# Produce in-card preview lines for a file-backed or folder card, or clear fallbacks.
def preview_lines_for_card(
    folder: Path | str,
    source_path: str | None,
    kind: str,
    max_bytes: int = DEFAULT_PREVIEW_MAX_BYTES,
    max_lines: int = DEFAULT_PREVIEW_MAX_LINES,
) -> list[str]:
    # Folder cards are never read as files; show a folder fallback instead.
    if kind == "folder":
        return _folder_fallback(source_path)

    path = _resolve_source_path(folder, source_path)
    # A missing source path cannot be previewed as a readable file.
    if path is None:
        return _unreadable_fallback(reason="missing source path")

    try:
        # Directories reached as file cards are not text and must not be read as bytes.
        if path.is_dir():
            return _folder_fallback(source_path)

        mime_type, _ = mimetypes.guess_type(str(path))
        data, byte_truncated = _read_capped_bytes(path, max_bytes)

        # Known text-like MIME types are rendered directly as capped text.
        if _is_text_mime(mime_type):
            return _lines_from_text_bytes(data, byte_truncated, max_lines)

        # Unknown MIME types are sniffed: NUL bytes mean binary, otherwise try UTF-8 text.
        if mime_type is None:
            if b"\x00" in data:
                return _unreadable_fallback(reason="binary content")
            try:
                data.decode("utf-8")
            except UnicodeDecodeError:
                return _unreadable_fallback(mime_type="unknown")
            return _lines_from_text_bytes(data, byte_truncated, max_lines)

        # Non-text MIME types get a clear fallback instead of garbled output.
        return _unreadable_fallback(mime_type=mime_type)
    except OSError:
        # Missing or unreadable files must not crash rendering.
        return _unreadable_fallback()
    except Exception:
        # Any unexpected read or decode problem is reported as an unreadable preview.
        return _unreadable_fallback()


# Build a cache key for a preview source that changes when the file content or limits change.
def preview_cache_key(
    folder: Path | str,
    source_path: str | None,
    max_bytes: int = DEFAULT_PREVIEW_MAX_BYTES,
    max_lines: int = DEFAULT_PREVIEW_MAX_LINES,
) -> tuple[str, int | None, int | None, int, int]:
    path = _resolve_source_path(folder, source_path)
    resolved = str(path) if path is not None else ""
    # Read file identity from disk so the key changes when the file is modified or replaced.
    try:
        stat = path.stat() if path is not None else None
    except OSError:
        stat = None
    if stat is None:
        return (resolved, None, None, max_bytes, max_lines)
    return (resolved, getattr(stat, "st_mtime_ns", int(stat.st_mtime * 1_000_000_000)), stat.st_size, max_bytes, max_lines)


# Return preview lines for a card, reusing a cached result when the file has not changed.
def cached_preview_lines_for_card(
    cache: dict,
    folder: Path | str,
    source_path: str | None,
    kind: str,
    max_bytes: int = DEFAULT_PREVIEW_MAX_BYTES,
    max_lines: int = DEFAULT_PREVIEW_MAX_LINES,
) -> list[str]:
    key = preview_cache_key(folder, source_path, max_bytes=max_bytes, max_lines=max_lines)
    # Reuse the cached lines when the source file and limits are unchanged.
    if key in cache:
        return cache[key]
    lines = preview_lines_for_card(folder, source_path, kind, max_bytes=max_bytes, max_lines=max_lines)
    cache[key] = lines
    return lines
