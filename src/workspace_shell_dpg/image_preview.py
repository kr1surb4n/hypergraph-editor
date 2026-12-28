# Pure helpers that detect, decode, and fit image previews for file-backed cards.

from __future__ import annotations

import io
from pathlib import Path
from typing import Iterable

from PIL import Image, ImageDraw, ImageFont, ImageSequence

from workspace_shell_dpg.text_layout import load_note_font

# Lowercase file suffixes that are treated as image candidates for display.
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg", ".avif", ".tif", ".tiff", ".ico"}

# Endings of fonts, which are shown by a sample.
FONT_EXTENSIONS = {".ttf", ".otf", ".ttc", ".otc", ".woff", ".woff2"}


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


# What each of the 256 values of a byte is between 0 and 1. Looking it up is quicker than dividing millions of times.
_SHARES = [value / 255.0 for value in range(256)]


# Flatten RGBA image pixels into a list of channel values scaled to 0..1.
def _rgba_flat_0_1(image: Image.Image) -> list[float]:
    rgba = image.convert("RGBA")
    # Scale byte channels into floats so DearPyGUI textures can consume them directly.
    return list(map(_SHARES.__getitem__, rgba.tobytes()))


# The longest side with which an SVG is drawn, and the biggest file that is tried.
SVG_SIDE = 768
MOST_SVG_BYTES = 10_000_000


# Draw an SVG file as big as is useful, whatever size it asks for.
def _decode_svg(path: Path) -> tuple[list[float] | None, int | None, int | None, str | None]:
    try:
        import resvg_py
    except ImportError:
        return (None, None, None, "SVG renderer unavailable")
    try:
        if path.stat().st_size > MOST_SVG_BYTES:
            return (None, None, None, "This SVG is too big")
        source = path.read_text(encoding="utf-8", errors="replace")
        # With both sides given it keeps its shape and fits inside, so it can never fill the memory.
        with Image.open(io.BytesIO(resvg_py.svg_to_bytes(svg_string=source, width=SVG_SIDE, height=SVG_SIDE))) as image:
            return (_rgba_flat_0_1(image), *image.size, None)
    except (OSError, ValueError):
        return (None, None, None, "This SVG is damaged")


# What stands in the sample of a font, with the size of its letters.
_SAMPLE = (("Aa Bb Cc Gg Qq", 84), ("The quick brown fox jumps over the lazy dog", 34), ("Zażółć gęślą jaźń  0123456789 &?!€", 34))


# Draw a sample of a font.
def _decode_font(path: Path) -> tuple[list[float] | None, int | None, int | None, str | None]:
    try:
        fonts = [ImageFont.truetype(str(path), size) for _words, size in _SAMPLE]
        # Wide letters need a wider picture, but a strange font must not ask for a gigantic one.
        wide = max(font.getlength(words) for (words, _size), font in zip(_SAMPLE, fonts))
        image = Image.new("RGBA", (round(min(max(wide, 400), 1400)) + 40, 300), (0, 0, 0, 0))
        pen, light, y = ImageDraw.Draw(image), (228, 228, 235, 255), 58
        pen.text((20, 12), " ".join(part for part in fonts[0].getname() if part), fill=(160, 160, 170, 255), font=load_note_font(24))
        for (words, size), font in zip(_SAMPLE, fonts):
            pen.text((20, y), words, fill=light, font=font)
            y += size + 28
        return (_rgba_flat_0_1(image), *image.size, None)
    except (OSError, ValueError):
        return (None, None, None, "This font cannot be read")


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
        if path.suffix.lower() in FONT_EXTENSIONS:
            return _decode_font(path)
        # SVG is no picture yet; it has to be drawn first.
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
