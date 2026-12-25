# Pure helpers that detect, decode, and fit image previews for file-backed cards.

from __future__ import annotations

import io
from pathlib import Path
from typing import Iterable

from PIL import Image, ImageSequence

# Lowercase file suffixes that are treated as image candidates for display.
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg"}


# Return True when a file-backed card points at a supported image file.
def is_image_candidate(source_path: str | None, kind: str | None = None) -> bool:
    # Folders and missing paths are never treated as image candidates.
    if kind == "folder" or not source_path:
        return False
    # Match supported image types by lowercase file suffix.
    suffix = Path(source_path).suffix.lower()
    return suffix in IMAGE_EXTENSIONS


# Build the on-disk path for a card source inside the opened folder.
def _resolve_source_path(folder: Path | str, source_path: str | None) -> Path | None:
    if not source_path:
        return None
    # Join the relative source path to the folder so decoding reads from the opened location.
    return Path(folder) / source_path


# The longest side a picture is loaded with. More would only fill memory, not the screen.
MAX_IMAGE_SIDE = 1024


# Shrink a big picture so its longest side fits the limit; small ones stay as they are.
def _shrunk(image: Image.Image) -> Image.Image:
    if max(image.size) <= MAX_IMAGE_SIDE:
        return image
    small = image.convert("RGBA")
    small.thumbnail((MAX_IMAGE_SIDE, MAX_IMAGE_SIDE))
    return small


# Flatten RGBA image pixels into a list of channel values scaled to 0..1.
def _rgba_flat_0_1(image: Image.Image) -> list[float]:
    rgba = image.convert("RGBA")
    # Scale byte channels into floats so DearPyGUI textures can consume them directly.
    return [value / 255.0 for value in rgba.tobytes()]


# Try to rasterize an SVG file into an RGBA image using an available renderer.
def _decode_svg(path: Path) -> tuple[list[float] | None, int | None, int | None, str | None]:
    try:
        # Import the optional SVG renderer only when needed so there is no hard dependency.
        import cairosvg  # type: ignore
    except Exception:
        # Report clearly when no supported SVG renderer is available in the environment.
        return (None, None, None, "SVG renderer unavailable")
    try:
        # Rasterize the SVG bytes into PNG bytes, then decode them with Pillow.
        png_bytes = cairosvg.svg2png(url=str(path))
        with Image.open(io.BytesIO(png_bytes)) as opened:
            image = _shrunk(opened)
            width, height = image.size
            return (_rgba_flat_0_1(image), width, height, None)
    except Exception:
        # Any SVG rasterization or decode failure becomes a clear non-crashing fallback.
        return (None, None, None, "SVG renderer unavailable")


# Decode a raster image file into RGBA pixels, using the first frame for animated images.
def _decode_raster(path: Path) -> tuple[list[float] | None, int | None, int | None, str | None]:
    try:
        # Open the image file so Pillow can read and normalize its pixel data.
        with Image.open(path) as image:
            frames: Iterable[Image.Image] = ImageSequence.Iterator(image)
            # Seek to the first frame so animated or multi-frame images show a static first frame.
            try:
                first = next(iter(frames))
            except StopIteration:
                first = image
            first = _shrunk(first)
            width, height = first.size
            return (_rgba_flat_0_1(first), width, height, None)
    except (OSError, Image.DecompressionBombError, ValueError):
        # Corrupt, unsupported, or unreadable raster data must not crash decoding.
        return (None, None, None, "Decode error")


# Decode a card's image source into RGBA pixels and size, or return a clear fallback reason.
def decode_image_for_card(
    folder: Path | str, source_path: str | None, kind: str
) -> tuple[list[float] | None, int | None, int | None, str | None]:
    # Folder cards and non-file kinds cannot be decoded as image files.
    if kind == "folder":
        return (None, None, None, "Cannot read file")
    path = _resolve_source_path(folder, source_path)
    # A missing source path cannot be decoded.
    if path is None:
        return (None, None, None, "Cannot read file")
    try:
        # Missing or unreadable files must produce a clear fallback instead of raising.
        if not path.exists() or path.is_dir():
            return (None, None, None, "Cannot read file")
        # SVG files use best-effort rasterization because no renderer is guaranteed.
        if path.suffix.lower() == ".svg":
            return _decode_svg(path)
        # Supported raster formats are decoded through Pillow.
        if path.suffix.lower() in IMAGE_EXTENSIONS:
            return _decode_raster(path)
        # Unknown extensions are reported as unsupported images.
        return (None, None, None, "Unsupported image format")
    except Exception:
        # Any unexpected problem must degrade to a safe fallback result.
        return (None, None, None, "Cannot read file")


# Compute cover-fit UVs that fill the target by cropping the image around its center.
def cover_uv(
    image_w: int, image_h: int, target_w: float | int, target_h: float | int
) -> tuple[float, float, float, float] | None:
    # Degenerate image or target sizes cannot produce a valid crop.
    if image_w <= 0 or image_h <= 0 or target_w <= 0 or target_h <= 0:
        return None
    # Scale the image so it fully covers the target while preserving aspect ratio.
    scale = max(target_w / image_w, target_h / image_h)
    scaled_w = image_w * scale
    scaled_h = image_h * scale
    # Crop the extra width or height evenly from both sides to keep the image centered.
    crop_w = (scaled_w - target_w) / 2.0
    crop_h = (scaled_h - target_h) / 2.0
    # Convert the centered crop in pixels to UV coordinates in the 0..1 image space.
    u0 = crop_w / scaled_w
    v0 = crop_h / scaled_h
    u1 = 1.0 - u0
    v1 = 1.0 - v0
    return (u0, v0, u1, v1)


# Build clear in-card fallback lines for an image that cannot be displayed.
def image_fallback_lines(reason: str | None = None) -> list[str]:
    # Always include a clear header so the card explains why the image is not shown.
    lines = ["Cannot display image"]
    # Append the specific reason when one is available.
    if reason:
        lines.append(reason)
    return lines
