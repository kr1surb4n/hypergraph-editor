# Pure Pillow-based text measurement, wrapping and height clipping for note cards.

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PIL import ImageFont

# Font files we try in order before falling back to Pillow's built-in font.
_NOTE_FONT_PATHS = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
    r"C:\Windows\Fonts\arial.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
)


# The other fonts: letters of equal width, bold and slanted ones. Without its file each is shown in the ordinary font.
_OTHER_FONTS = {
    "mono": ("DejaVuSansMono.ttf", "consola.ttf", "Menlo.ttc"),
    "bold": ("DejaVuSans-Bold.ttf", "arialbd.ttf"),
    "soft": ("DejaVuSans-Oblique.ttf", "ariali.ttf"),
}
FONTS = ("plain", *_OTHER_FONTS)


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


# Signs that begin a new paragraph. The measuring of Pillow fails on them, so each counts as a space.
_PARAGRAPHS = dict.fromkeys(map(ord, "\n\r\x1c\x1d\x1e\x85\u2029"), " ")


# Return the pixel width of one line of text using whichever measurement the font supports.
def _text_width(font, text: str) -> float:
    try:
        return float(font.getlength(text))
    except RuntimeError:
        return float(font.getlength(text.translate(_PARAGRAPHS)))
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


# Cut one word that is wider than a whole line into pieces that fit.
def _break_word(word: str, max_width_px: float, font) -> list[str]:
    pieces, current = [], ""
    for letter in word:
        # Always keep at least one letter per line, even when nothing really fits.
        if current and _text_width(font, current + letter) > max_width_px:
            pieces.append(current)
            current = ""
        current += letter
    return [*pieces, current]


# Wrap one paragraph, which has no newlines, into lines that fit the pixel width.
def _wrap_paragraph(paragraph: str, max_width_px: float, font) -> list[str]:
    # Keep an empty paragraph as an empty line so blank lines in notes survive wrapping.
    if not paragraph.strip():
        return [""]
    paragraph = paragraph.expandtabs(4).rstrip()
    # A line that fits is kept as it is, so indented code keeps its shape.
    if _text_width(font, paragraph) <= max_width_px:
        return [paragraph]
    indent = paragraph[: len(paragraph) - len(paragraph.lstrip())]
    lines: list[str] = []
    current = ""
    for number, word in enumerate(paragraph.split()):
        candidate = f"{current} {word}" if number else indent + word
        # Add the word to this line when it still fits, otherwise start a new line.
        if _text_width(font, candidate) <= max_width_px:
            current = candidate
            continue
        if current:
            lines.append(current)
        *full, current = _break_word(word, max_width_px, font)
        lines.extend(full)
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


# The size at which letters are really measured; every other size is scaled from it.
_REFERENCE_SIZE = 64


# Load each font once at the reference size.
@lru_cache(maxsize=None)
def _reference_font(font: str = "plain"):
    plain = load_note_font(_REFERENCE_SIZE)
    path = getattr(plain, "path", None)
    # The other fonts lie beside the ordinary one.
    for name in _OTHER_FONTS.get(font, ()) if isinstance(path, str) else ():
        try:
            return ImageFont.truetype(str(Path(path).with_name(name)), _REFERENCE_SIZE)
        except OSError:
            continue
    return plain


# Find the font file that is really in use, so the window can draw with the same one.
def font_file(font: str = "plain") -> str | None:
    path = getattr(_reference_font(font), "path", None)
    return path if isinstance(path, str) else None


# Say how much taller a whole line of a font is than the size of its letters. The window counts sizes by whole lines.
# Measured at a big size, because rounded measures of a small one made all words 2 % wider than they were laid out.
def line_factor(font: str = "plain") -> float:
    path = font_file(font)
    return sum(ImageFont.truetype(path, 2048).getmetrics()) / 2048 if path is not None else 1.0


class ScaledFont:
    # A font of any size whose widths grow exactly with the size, so zooming never moves a line break.
    def __init__(self, size: float):
        self.size = size

    # Measure a text at this size.
    def getlength(self, text: str) -> float:
        return text_width(text, self.size)

    # Give the height above and below the line at this size.
    def getmetrics(self) -> tuple[int, int]:
        ascent, descent = _reference_font().getmetrics()
        return (round(ascent * self.size / _REFERENCE_SIZE), round(descent * self.size / _REFERENCE_SIZE))


# Remember how wide short texts are, because the same words are drawn again and again.
@lru_cache(maxsize=16384)
def _known_width(text: str, font: str) -> float:
    return _text_width(_reference_font(font), text)


# Measure a text at a size without loading that size.
def text_width(text: str, size: float, font: str = "plain") -> float:
    width = _known_width(text, font) if len(text) <= 200 else _text_width(_reference_font(font), text)
    return width * size / _REFERENCE_SIZE


# Wrap and clip a text, remembering the answer because the same card is drawn many times.
@lru_cache(maxsize=4096)
def layout_lines(text: str, width: float, height: float, size: float) -> tuple[str, ...]:
    return tuple(layout_note_text(text, max(1.0, width), height, ScaledFont(size), line_spacing=2))


# Give the distance from one line to the next at a size.
def line_pitch(size: float) -> float:
    return sum(ScaledFont(size).getmetrics()) + 2


# Cut a text that is too wide and mark the cut with an ellipsis.
@lru_cache(maxsize=4096)
def shorten(text: str, width: float, size: float) -> str:
    text = text.replace("\n", " ")
    if text_width(text, size) <= width:
        return text
    while text and text_width(text + "…", size) > width:
        text = text[:-1]
    return text + "…" if text else ""
