# Lays the words of a note out on its card, for looking and for writing. Knows no window.

from __future__ import annotations

from dataclasses import dataclass, replace
from functools import lru_cache
from typing import Iterator

from workspace_shell_dpg.note_lines import Styled, states_of, style_line
from workspace_shell_dpg.text_buffer import Spot, TextBuffer
from workspace_shell_dpg.text_layout import line_pitch, text_width

# How far one level of a list is moved in, in letter sizes.
_STEP = 1.1


@dataclass(frozen=True)
class Run:
    # Words that look the same, and where they begin.
    x: float
    text: str
    style: str
    font: str


@dataclass(frozen=True)
class Row:
    # One row on the card: which part of which line it shows, its place, and where every letter of the text begins.
    line: int
    start: int
    end: int
    y: float
    h: float
    size: float
    runs: tuple[Run, ...]
    edges: tuple[float, ...]
    styled: Styled


# Say what is drawn for a sign: a tab is some spaces, and what cannot be seen gets a mark.
def _drawn(sign: str) -> str:
    return "    " if sign == "\t" else sign if sign.isprintable() else "·"


# Say how wide a sign is, in letter sizes.
@lru_cache(maxsize=None)
def _wide(sign: str, font: str) -> float:
    return text_width(_drawn(sign), 100.0, font) / 100.0


# Lay one line out. Its rows begin at the height 0.
@lru_cache(maxsize=8192)
def _rows_of(text: str, state: str, column: int | None, width: float, size: float) -> tuple[Row, ...]:
    styled = style_line(text, state, column)
    size *= styled.size
    # Give every letter of the text its width. What is seen in place of others counts for the first one.
    wide: list[float] = []
    for piece in styled.pieces:
        if piece.shown == text[piece.start : piece.end]:
            wide += [_wide(sign, piece.font) * size for sign in piece.shown]
        else:
            wide += [sum(_wide(sign, piece.font) for sign in piece.shown) * size, *[0.0] * (piece.end - piece.start - 1)]
    first = styled.begins.end
    left = styled.indent * _STEP * size
    # Further rows of an item stand below its words.
    hang = left + (sum(wide[:first]) if styled.begins.kind != "heading" else 0.0)
    rows, start, high = [], 0, line_pitch(size)
    while True:
        x = hang if rows else left
        end, right = start, x
        while end < len(text) and (right + wide[end] <= width or end == start or not wide[end]):
            right += wide[end]
            end += 1
        if end < len(text):
            # The space after a word may stand a little over the edge.
            space = text.rfind(" ", max(start, first), end + 1)
            end = space + 1 if space >= start else end
        edges = [x]
        for one in wide[start:end]:
            edges.append(edges[-1] + one)
        rows.append(Row(0, start, end, len(rows) * high, high, size, tuple(_runs(styled, text, start, end, edges)), tuple(edges), styled))
        start = end
        if start >= len(text):
            return tuple(rows)


# Give the words of one row.
def _runs(styled: Styled, text: str, start: int, end: int, edges: list[float]) -> Iterator[Run]:
    for piece in styled.pieces:
        first, last = max(piece.start, start), min(piece.end, end)
        if first >= last:
            continue
        as_written = piece.shown == text[piece.start : piece.end]
        # What is shown in place of something else belongs to the row in which that begins.
        shown = text[first:last] if as_written else piece.shown if first == piece.start else ""
        if shown.strip():
            yield Run(edges[first - start], "".join(map(_drawn, shown)), piece.style, piece.font)


# Lay all lines out below each other. The signs at an opened place are shown.
def _all_rows(lines: list[str], width: float, size: float, opened: Spot | None) -> tuple[Row, ...]:
    rows, y = [], 0.0
    for number, (line, state) in enumerate(zip(lines, states_of(lines))):
        column = opened[1] if opened is not None and opened[0] == number else None
        for row in _rows_of(line, state, column, max(size, width), size):
            rows.append(replace(row, line=number, y=y))
            y += row.h
    return tuple(rows)


# Lay a note out for looking, and remember the answer because the same note is drawn many times.
@lru_cache(maxsize=512)
def lay_out_note(text: str, width: float, size: float) -> tuple[Row, ...]:
    return _all_rows(text.split("\n"), width, size, None)


class NoteView:
    # Look at a note that is being written. Sizes and places count from the corner of its words.
    def __init__(self, buffer: TextBuffer, size: float):
        self.buffer = buffer
        self.size = size
        self.width = self.height = 100.0
        # These belong to texts in the whole window; a note has no search and no line numbers.
        self.above, self.numbers = 0.0, False
        # The first row that is seen.
        self.top = 0
        # Where signs are shown as they are written.
        self.opened: Spot | None = None
        # Up and down keep to this place, also over shorter rows.
        self._column: float | None = None
        self._known: tuple = ()
        self._rows: tuple[Row, ...] = ()

    # Give all rows.
    def rows(self) -> tuple[Row, ...]:
        key = (self.buffer.version, self.opened, self.width)
        if key != self._known:
            self._known, self._rows = key, _all_rows(self.buffer.lines, self.width, self.size, self.opened)
        return self._rows

    # Take note of the size of the card. Say whether it is new.
    def settle(self, width: float, height: float) -> bool:
        if (width, height) == (self.width, self.height):
            return False
        self.width, self.height = width, height
        self.show_cursor()
        return True

    # ---- scrolling ----

    # Say how many rows are seen from one on. The first always counts, also on a very low card.
    def _count_from(self, first: int) -> int:
        rows = self.rows()
        count = 1
        while first + count < len(rows) and rows[first + count].y + rows[first + count].h - rows[first].y <= self.height + 2.0:
            count += 1
        return count

    # Find the first row from which on everything down to a row is seen.
    def _first_for(self, last: int) -> int:
        rows, first = self.rows(), last
        while first > 0 and rows[last].y + rows[last].h - rows[first - 1].y <= self.height + 2.0:
            first -= 1
        return first

    # Keep the first row inside the note, and the card full as far as possible.
    def _keep_top(self) -> None:
        self.top = max(0, min(self.top, self._first_for(len(self.rows()) - 1)))

    # Say how many rows are seen.
    @property
    def rows_seen(self) -> int:
        self._keep_top()
        return self._count_from(self.top)

    # Give the rows that are seen, with their height on the card.
    def visible(self) -> list[tuple[Row, float]]:
        self._keep_top()
        rows = self.rows()
        return [(row, row.y - rows[self.top].y) for row in rows[self.top : self.top + self._count_from(self.top)]]

    # Move the view by some rows.
    def scroll(self, by: int) -> None:
        self.top += by
        self._keep_top()

    # Move the view so that the cursor is seen.
    def show_cursor(self) -> None:
        self._keep_top()
        row = self._row_with(self.buffer.cursor)
        self.top = min(self.top, row) if row <= self.top else max(self.top, self._first_for(row))

    # Say which part of the note is seen, as two numbers from 0 to 1, or None when all of it is.
    def part_seen(self) -> tuple[float, float] | None:
        self._keep_top()
        rows, count = self.rows(), self._count_from(self.top)
        if count >= len(rows):
            return None
        whole, last = rows[-1].y + rows[-1].h, rows[self.top + count - 1]
        return (rows[self.top].y / whole, (last.y + last.h) / whole)

    # A note has no bar that can be pulled.
    def bar(self) -> None:
        return None

    # A note has no line numbers.
    def number_at(self, _x: float, _y: float) -> None:
        return None

    # ---- places ----

    # Say whether a place is in the first row of its line.
    def in_first_row(self, spot: Spot) -> bool:
        return self.rows()[self._row_with(spot)].start == 0

    # Find the row in which a place is. The end of a row that goes on belongs to the next one.
    def _row_with(self, spot: Spot) -> int:
        rows = self.rows()
        low, high = 0, len(rows) - 1
        # The rows are in order, so halve the choice each time.
        while low < high:
            middle = (low + high + 1) // 2
            low, high = (middle, high) if (rows[middle].line, rows[middle].start) <= spot else (low, middle - 1)
        return low

    # Say where a place of the note is, or None when it is out of sight.
    def place_of(self, spot: Spot) -> tuple[float, float] | None:
        wanted = self.rows()[self._row_with(spot)]
        return next(((row.edges[spot[1] - row.start], y) for row, y in self.visible() if row is wanted), None)

    # Find the row at a height. Below the last one it is the last one.
    def row_at(self, y: float) -> Row:
        rows = self.visible()
        return next((row for row, top in reversed(rows) if y >= top), rows[0][0])

    # Find the place in a row that is nearest to a point. Behind hidden signs counts more than before them.
    def _spot_in(self, row: Row, x: float) -> Spot:
        number = min(range(len(row.edges)), key=lambda place: (abs(row.edges[place] - x), -place))
        # The end of a row that goes on belongs to the next one.
        if number and row.start + number == row.end and row.end < len(self.buffer.lines[row.line]):
            number -= 1
        return (row.line, row.start + number)

    # Find the place of the note at a point.
    def spot_at(self, x: float, y: float) -> Spot:
        return self._spot_in(self.row_at(y), x)

    # Move the cursor some rows up or down.
    def move_rows(self, by: int, select: bool = False) -> None:
        rows, here = self.rows(), self._row_with(self.buffer.cursor)
        row = rows[here]
        if self._column is None:
            self._column = row.edges[self.buffer.cursor[1] - row.start]
        there, column = max(0, min(len(rows) - 1, here + by)), self._column
        # Beyond the first and the last row are the ends of the note.
        if there == here:
            spot = (0, 0) if by < 0 else self.buffer.end()
        else:
            spot = self._spot_in(rows[there], column)
        self.buffer.go(spot, select)
        self._column = column

    # Move the cursor to the beginning or the end of its row.
    def move_to_edge(self, by: int, select: bool = False) -> None:
        row = self.rows()[self._row_with(self.buffer.cursor)]
        last = row.end if row.end == len(self.buffer.lines[row.line]) else row.end - 1
        self.buffer.go((row.line, row.start if by < 0 else last), select)

    # Forget the place of up and down, because the cursor moved in another way.
    def forget_column(self) -> None:
        self._column = None
