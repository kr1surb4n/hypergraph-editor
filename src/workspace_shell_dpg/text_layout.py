# Pure Pillow-based text measurement, wrapping and height clipping for note cards.

from __future__ import annotations

from PIL import ImageFont

# Font files we try in order before falling back to Pillow's built-in font.
_NOTE_FONT_PATHS = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
    r"C:\Windows\Fonts\arial.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
)


# Load a readable font for note text, falling back to Pillow's built-in font when files are missing.
def load_note_font(size: int = 14) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    for path in _NOTE_FONT_PATHS:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            # Try the next known font location.
            continue
    # Pillow 10.1 and newer can size the built-in font; older versions only take no arguments.
    try:
        return ImageFont.load_default(size=size)
    except (TypeError, OSError):
        return ImageFont.load_default()


# Return the pixel width of one line of text using whichever measurement the font supports.
def _text_width(font, text: str) -> float:
    try:
        return float(font.getlength(text))
    except (AttributeError, OSError, TypeError):
        pass
    try:
        left, _, right, _ = font.getbbox(text)
        return float(right - left)
    except (AttributeError, OSError, TypeError):
        pass
    try:
        return float(font.getsize(text)[0])
    except (AttributeError, OSError, TypeError):
        # Last resort: count characters so wrapping stays deterministic and never crashes.
        return float(len(text))


# Return the pixel height of one line of text using the font's own metrics.
def _line_height(font) -> int:
    try:
        ascent, descent = font.getmetrics()
        return int(ascent + descent)
    except (AttributeError, OSError, TypeError):
        pass
    try:
        _, top, _, bottom = font.getbbox("Ag")
        return int(bottom - top)
    except (AttributeError, OSError, TypeError):
        pass
    try:
        return int(font.getsize("Ag")[1])
    except (AttributeError, OSError, TypeError):
        size = getattr(font, "size", 0)
        return int(size) if isinstance(size, int) and size > 0 else 12


# Wrap one paragraph, which has no newlines, into lines that fit the pixel width.
def _wrap_paragraph(paragraph: str, max_width_px: int, font) -> list[str]:
    words = paragraph.split()
    # Keep an empty paragraph as an empty line so blank lines in notes survive wrapping.
    if not words:
        return [""]
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        # Add the word to this line when it still fits, otherwise start a new line.
        if _text_width(font, candidate) <= max_width_px:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


# Wrap note text to a pixel width, keeping explicit newlines and optionally limiting the line count.
def wrap_note_text(text: str, max_width_px: int, font, max_lines: int | None = None) -> list[str]:
    lines: list[str] = []
    for paragraph in text.split("\n"):
        # Stop as soon as the caller's line budget is used up.
        if max_lines is not None and len(lines) >= max_lines:
            break
        lines.extend(_wrap_paragraph(paragraph, max_width_px, font))
    if max_lines is not None:
        lines = lines[: max(0, max_lines)]
    return lines


# Wrap note text by width and keep only the lines whose height fits the card.
def layout_note_text(
    text: str,
    max_width_px: int,
    max_height_px: int,
    font,
    line_spacing: int = 4,
) -> list[str]:
    if max_height_px <= 0:
        return []
    # Negative spacing would make the height math meaningless, so treat it as no spacing.
    line_spacing = max(0, line_spacing)
    line_height = _line_height(font)
    visible: list[str] = []
    used_height = 0
    for line in wrap_note_text(text, max_width_px, font):
        # Each line after the first also takes the spacing that sits above it.
        step = line_height + line_spacing if visible else line_height
        if used_height + step > max_height_px:
            break
        visible.append(line)
        used_height += step
    return visible
