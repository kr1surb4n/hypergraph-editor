# A page is what a file looks like: rows of coloured words, tables and bytes. This lays it out for a card of any size.
# It knows nothing about files and nothing about the window.

from __future__ import annotations

import math
import re
from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator

from workspace_shell_dpg.text_layout import line_pitch, shorten, text_width

# The widest that a column of a table gets, and the room between two columns.
WIDEST_COLUMN, COLUMN_GAP = 260.0, 16.0

# So big are the steps in which long texts get wider with their card.
WRAP_STEP = 24.0

# No letter is wider than so many times the size.
WIDEST_LETTER = 2.1

# No line is taller than this.
TALLEST = 80.0

# So many layouts of one page are remembered, one for each size of a card.
MOST_LAYOUTS = 8

_NUMBER = re.compile(r"[-+]?[\d\s.,]*\d[\d.,]*\s?(%|[KMGT]?B)?")


@dataclass(frozen=True)
class Span:
    # Words that look the same: a name for their colour, and one of the fonts "plain", "bold", "soft" and "mono".
    text: str
    style: str = "text"
    font: str = "plain"


@dataclass(frozen=True)
class Row:
    # Words that belong together and wrap. The size counts from the normal one.
    spans: tuple[Span, ...]
    size: float = 1.0
    indent: float = 0.0
    # How far the second and all other lines are moved in.
    hang: float = 0.0
    # Room above it.
    above: float = 0.0
    # Whether it lies on a darker ground, as code between other words does.
    shaded: bool = False


@dataclass(frozen=True)
class Rule:
    # A line from side to side.
    above: float = 6.0


@dataclass(frozen=True)
class Grid:
    # A table. All its rows have the same number of cells.
    rows: tuple[tuple[str, ...], ...]
    header: bool = True
    above: float = 0.0


@dataclass(frozen=True)
class Dump:
    # Bytes as numbers and letters.
    data: bytes
    above: float = 0.0


@dataclass(frozen=True)
class Table:
    # A table that is too long to be read at once: its columns, how wide they are, and how many rows it has.
    columns: tuple[str, ...]
    widths: tuple[float, ...]
    count: int


@dataclass(frozen=True)
class Reel:
    # What there is to play in a file: how long it takes in seconds (0 when nobody knows), and whether there are pictures and sound.
    length: float
    film: bool
    sound: bool


# Two pages are the same only when they are one, so that a layout can be remembered cheaply.
@dataclass(eq=False)
class Page:
    blocks: tuple[Row | Rule | Grid | Dump, ...] = ()
    # Whether the file is to be shown as a picture instead.
    picture: bool = False
    # A picture that was made of the file and lies below the rows.
    image: Path | None = None
    # A long picture of the file, cut into strips from top to bottom, and how wide and high it is altogether.
    strips: tuple[Path, ...] = ()
    size: tuple[int, int] = (0, 0)
    # Which part of the file this is, how many there are, and what they are called.
    part: int = 1
    parts: int = 1
    part_name: str = "page"
    # What plays in it, for films and sounds.
    reel: Reel | None = None
    # A long table whose rows are read in portions when they are seen.
    table: Table | None = None
    _layouts: dict[tuple[float, float, float], tuple] = field(default_factory=dict, repr=False)


# Build a row of one kind of words.
def say(words: str, style: str = "dim", above: float = 0.0) -> Row:
    return Row((Span(words, style),), above=above)


@dataclass(frozen=True)
class Text:
    # Some words at their place.
    x: float
    y: float
    text: str
    size: float
    style: str
    font: str


@dataclass(frozen=True)
class Patch:
    # A plain box at its place.
    x: float
    y: float
    w: float
    h: float
    style: str


# Place everything on a page that fits into a width and a height, and remember the answer.
def lay_out(page: Page, width: float, height: float, size: float) -> tuple[Text | Patch, ...]:
    key = (width, height, size)
    if key not in page._layouts:
        if len(page._layouts) >= MOST_LAYOUTS:
            page._layouts.clear()
        page._layouts[key] = tuple(_shapes(page, width, height, size))
    return page._layouts[key]


@dataclass(frozen=True)
class Laid:
    # A whole page: its shapes from top to bottom, where each of them stands, and how big everything is.
    shapes: tuple[Text | Patch, ...]
    tops: tuple[float, ...]
    wide: float
    high: float

    # Give the shapes between two heights. A shape above the first one may still reach into it.
    def between(self, top: float, bottom: float) -> tuple[Text | Patch, ...]:
        return self.shapes[bisect_left(self.tops, top - TALLEST) : bisect_right(self.tops, bottom)]


# Place a whole page: long lines of code and wide tables go on at the side, all other words wrap.
def lay_out_whole(page: Page, width: float, size: float) -> Laid:
    # While a card is pulled wider the words go on in steps, so that a long text is not wrapped anew for every pixel.
    width = max(size, width // WRAP_STEP * WRAP_STEP) if width >= WRAP_STEP else width
    key = (width, math.inf, size)
    if key not in page._layouts:
        if len(page._layouts) >= MOST_LAYOUTS:
            page._layouts.clear()
        shapes = sorted(_shapes(page, width, math.inf, size), key=lambda one: one.y)
        # Only what begins far to the right or has many letters can reach the farthest. The rest need not be measured.
        wide = 0.0
        for one in shapes:
            if isinstance(one, Patch):
                wide = max(wide, one.x + one.w)
            elif one.x + len(one.text) * one.size * WIDEST_LETTER > wide:
                wide = max(wide, one.x + text_width(one.text, one.size, one.font))
        high = max((one.y + (one.h if isinstance(one, Patch) else line_pitch(one.size)) for one in shapes), default=0.0)
        page._layouts[key] = Laid(tuple(shapes), tuple(one.y for one in shapes), wide, high)
    return page._layouts[key]


# Give the shapes of a page from top to bottom, as long as there is room.
def _shapes(page: Page, width: float, height: float, size: float) -> Iterator[Text | Patch]:
    y = 0.0
    draw = {Row: _row, Grid: _grid, Dump: _dump}
    for place, block in enumerate(page.blocks):
        # At the top there is nothing to keep a distance from.
        y += block.above * size / 13.0 if place else 0.0
        if y >= height:
            return
        if isinstance(block, Rule):
            yield Patch(0.0, y, width, 1.0, "rule")
            y += 7.0
            continue
        y = yield from draw[type(block)](block, y, width, height, size)


# Place one row of words. Gives the shapes, and in the end the height at which the next one starts.
def _row(row: Row, y: float, width: float, height: float, size: float) -> Iterator[Text | Patch]:
    size *= row.size
    pitch = line_pitch(size)
    if height == math.inf and row.spans and all(span.font == "mono" for span in row.spans) and not row.shaded:
        # Code that scrolls keeps its lines.
        width = math.inf
    for number, line in enumerate(_wrapped(row, max(size, width - row.indent), size)):
        if y + pitch > height + 2:
            return height
        x = row.indent + (row.hang if number else 0.0)
        if row.shaded:
            yield Patch(row.indent - 3.0, y, width - row.indent + 3.0, pitch, "shade")
        for span in line:
            if span.text.strip():
                yield Text(x, y, span.text, size, span.style, span.font)
            x += text_width(span.text, size, span.font)
        y += pitch
    return y


# Break a row into lines that fit, one after another, because mostly only the first ones are seen.
def _wrapped(row: Row, width: float, size: float) -> Iterator[list[Span]]:
    line: list[Span] = []
    room = width
    # Most rows fit as they are, and need not be taken apart.
    if width == math.inf or sum(text_width(span.text, size, span.font) for span in row.spans) <= width:
        yield _joined(list(row.spans))
        return
    for span in row.spans:
        # Take words and the spaces between them one by one.
        for piece in re.findall(r"\s+|\S+", span.text):
            wide = text_width(piece, size, span.font)
            if wide > room and line and not piece.isspace():
                yield _joined(line)
                line, room = [], width - row.hang
            # A word that is wider than a whole line is cut.
            while wide > room and len(piece) > 1 and not piece.isspace():
                count = _fitting(piece, room, size, span.font)
                line.append(Span(piece[:count], span.style, span.font))
                yield _joined(line)
                line, room, piece = [], width - row.hang, piece[count:]
                wide = text_width(piece, size, span.font)
            line.append(Span(piece, span.style, span.font))
            room -= wide
    yield _joined(line)


# Say how many letters fit into a width, at least one.
def _fitting(text: str, width: float, size: float, font: str) -> int:
    low, high = 1, len(text)
    while low < high:
        middle = (low + high + 1) // 2
        low, high = (middle, high) if text_width(text[:middle], size, font) <= width else (low, middle - 1)
    return low


# Join neighbours that look the same, so that there is less to draw.
def _joined(line: list[Span]) -> list[Span]:
    found: list[Span] = []
    for span in line:
        if found and (found[-1].style, found[-1].font) == (span.style, span.font):
            found[-1] = Span(found[-1].text + span.text, span.style, span.font)
        else:
            found.append(span)
    return found


# Place a table. Columns that do not fit are counted at the right side.
def _grid(grid: Grid, y: float, width: float, height: float, size: float) -> Iterator[Text | Patch]:
    pitch = line_pitch(size) + 2.0
    # What cannot be seen need not be measured.
    whole = height == math.inf
    rows = grid.rows if whole else grid.rows[: int(max(0.0, height - y) // pitch) + 1]
    if whole:
        width = math.inf
    if not rows or not rows[0]:
        return y
    count = len(rows[0])
    body = rows[1:] if grid.header else rows
    columns, x = [], 0.0
    for number in range(count):
        cells = [row[number] for row in rows]
        # In a long table only the longest cells can be the widest, so the others need no measuring.
        measured = list(enumerate(cells)) if len(cells) <= 200 else [(0, cells[0]), *sorted(enumerate(cells[1:], 1), key=lambda one: -len(one[1]))[:100]]
        widest = max(text_width(cell[:80], size, "bold" if grid.header and not place else "plain") for place, cell in measured)
        wide = min(WIDEST_COLUMN, max(widest, size))
        # The first column is always shown, and the others only where their beginning is worth it.
        note = f"+{count - number} more"
        kept = 0.0 if number == count - 1 else text_width(note, size) + COLUMN_GAP
        if number and x + min(wide, 60.0) + kept > width:
            yield Text(max(0.0, width - text_width(note, size)), y, note, size, "dim", "plain")
            break
        wide = min(wide, max(1.0, width - x - kept))
        filled = [row[number] for row in body if row[number]]
        # When the widest cell fits, all others do, and need no measuring.
        columns.append((number, x, wide, bool(filled) and all(_NUMBER.fullmatch(cell) for cell in filled), 80 if whole and widest <= wide else 0))
        x += wide + COLUMN_GAP
    for place, row in enumerate(rows):
        if y + pitch > height + 2:
            return height
        title = grid.header and not place
        for number, left, wide, is_number, sure in columns:
            # The end of a long cell is cut; one that is nearly as wide as its column is not.
            text = row[number] if 0 < len(row[number]) <= sure or text_width(row[number][:80], size, "bold" if title else "plain") <= wide + 0.01 and len(row[number]) <= 80 else shorten(row[number][:200], wide, size)
            font = "bold" if title and text == row[number] else "plain"
            shift = wide - text_width(text, size, font) if is_number else 0.0
            if text:
                yield Text(left + shift, y, text, size, "text", font)
        y += pitch
        if title:
            yield Patch(0.0, y - 2.0, min(width, x - COLUMN_GAP), 1.0, "rule")
    return y


# Place bytes: where they are, their numbers, and their letters. A wider card has more of them in a row.
def _dump(dump: Dump, y: float, width: float, height: float, size: float) -> Iterator[Text | Patch]:
    letter, pitch = text_width("0", size, "mono"), line_pitch(size)
    count = next((count for count in (16, 8) if (4 * count + 9) * letter <= width), 4)
    for start in range(0, len(dump.data), count):
        if y + pitch > height + 2:
            return height
        part = dump.data[start : start + count]
        yield Text(0.0, y, f"{start:06x}", size, "dim", "mono")
        yield Text(8 * letter, y, part.hex(" "), size, "text", "mono")
        letters = "".join(chr(one) if 32 <= one < 127 else "·" for one in part)
        yield Text((9 + 3 * count) * letter, y, letters, size, "string", "mono")
        y += pitch
    return y
