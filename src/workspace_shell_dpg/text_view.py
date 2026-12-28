# How a text looks while it is edited: rows, scrolling, and which letter is where. Knows no window.

from __future__ import annotations

from functools import lru_cache
from typing import Iterator

from workspace_shell_dpg.code_colours import Piece
from workspace_shell_dpg.drawing import PAGE_COLORS, Box, Color, Words
from workspace_shell_dpg.text_buffer import Spot, TextBuffer
from workspace_shell_dpg.text_layout import line_pitch, text_width

# The normal size of the letters, and how far it can be changed.
NORMAL_SIZE = 14.0
SIZES = (8.0, 40.0)

# The room at the left and right of the text, and above it.
LEFT, RIGHT, ABOVE = 14.0, 18.0, 6.0
BAR_W = 8.0

# A tab leads to the next of these columns.
TAB = 4

PAPER: Color = (30, 32, 38, 255)
CHOSEN: Color = (62, 84, 122, 255)
FOUND: Color = (92, 82, 44, 255)
CURSOR: Color = (255, 216, 110, 255)
BAR: Color = (90, 95, 108, 255)


# Say how many columns a sign takes. Letters of this font are equally wide, but not every sign is in it.
@lru_cache(maxsize=None)
def _width_of(sign: str) -> float:
    return 1.0 if sign < " " or sign == "\x7f" else text_width(sign, 100.0, "mono") / text_width("0", 100.0, "mono")


# Say where every letter of a row begins, and where the row ends, in columns.
def _edges(text: str) -> list[float]:
    if text.isascii() and "\t" not in text:
        return [float(number) for number in range(len(text) + 1)]
    edges, x = [0.0], 0.0
    for sign in text:
        x = (x // TAB + 1) * TAB if sign == "\t" else x + _width_of(sign)
        edges.append(x)
    return edges


# Cut a line into rows that fit so many columns: at spaces, or anywhere in a word that is too long.
@lru_cache(maxsize=2048)
def wrap(text: str, columns: float) -> tuple[tuple[int, int], ...]:
    rows, start, size = [], 0, len(text)
    plain = text.isascii() and "\t" not in text
    while True:
        # Find how much fits.
        if plain:
            end = min(size, start + max(1, int(columns)))
        else:
            end, x = start, 0.0
            while end < size:
                x = (x // TAB + 1) * TAB if text[end] == "\t" else x + _width_of(text[end])
                if x > columns and end > start:
                    break
                end += 1
        if end >= size:
            return (*rows, (start, size))
        # The space after a word may stand a little over the edge.
        space = text.rfind(" ", start, end + 1)
        if space >= start:
            end = space + 1
        rows.append((start, end))
        start = end
        if start >= size:
            return tuple(rows)


# Give signs that cannot be seen a mark.
def _seen(text: str) -> str:
    return text if text.isprintable() else "".join(sign if sign.isprintable() else "·" for sign in text)


class TextView:
    # Look at a text. The room above is kept free for the search.
    def __init__(self, buffer: TextBuffer, size: float = NORMAL_SIZE):
        self.buffer = buffer
        self.size = size
        self.above = 0.0
        # Whether the lines have numbers.
        self.numbers = False
        self.width = self.height = 100.0
        # The first row that is seen: its line, and which row of that line.
        self.top: tuple[int, int] = (0, 0)
        # Up and down keep to this column, also over shorter rows.
        self._column: float | None = None
        self._measure()

    # Work out how big a letter is.
    def _measure(self) -> None:
        self.letter_w = text_width("0", self.size, "mono")
        self.row_h = line_pitch(self.size)

    # Say where the text begins. Line numbers need room, and more of it in a long text.
    @property
    def left(self) -> float:
        return LEFT + (max(3, len(str(len(self.buffer.lines)))) + 1.5) * self.letter_w if self.numbers else LEFT

    # Say how many letters fit into a row.
    @property
    def columns(self) -> float:
        return max(8.0, (self.width - self.left - RIGHT) / self.letter_w)

    # Take note of the size of the window. Say whether it is new.
    def settle(self, width: float, height: float) -> bool:
        if (width, height) == (self.width, self.height):
            return False
        self.width, self.height = width, height
        self._measure()
        self._keep_top()
        return True

    # Change the size of the letters, and keep the cursor in sight.
    def resize_letters(self, size: float) -> None:
        self.size = max(SIZES[0], min(SIZES[1], size))
        self._measure()
        self._keep_top()
        self.show_cursor()

    # Say how many whole rows fit.
    @property
    def rows_seen(self) -> int:
        return max(1, int((self.height - self._first_y() - 2.0) / self.row_h))

    # Say where the first row begins.
    def _first_y(self) -> float:
        return ABOVE + self.above

    # ---- rows ----

    # Cut one line into rows.
    def _rows_of(self, line: int) -> tuple[tuple[int, int], ...]:
        return wrap(self.buffer.lines[line], self.columns)

    # Say in which row a place is. The end of a row that goes on belongs to the next one.
    def row_of(self, spot: Spot) -> tuple[int, int]:
        rows = self._rows_of(spot[0])
        low, high = 0, len(rows) - 1
        # Long lines have many rows, so halve the choice each time.
        while low < high:
            middle = (low + high + 1) // 2
            low, high = (middle, high) if rows[middle][0] <= spot[1] else (low, middle - 1)
        return (spot[0], low)

    # Go some rows down or up from a row, and stop at the ends.
    def _walk(self, row: tuple[int, int], by: int) -> tuple[int, int]:
        line, part = row
        while by > 0:
            left = len(self._rows_of(line)) - 1 - part
            if by <= left:
                return (line, part + by)
            if line + 1 >= len(self.buffer.lines):
                return (line, part + left)
            by, line, part = by - left - 1, line + 1, 0
        while by < 0:
            if -by <= part:
                return (line, part + by)
            if line == 0:
                return (0, 0)
            by, line = by + part + 1, line - 1
            part = len(self._rows_of(line)) - 1
        return (line, part)

    # Give the rows that are seen: line, beginning, end, and the height on the screen.
    def visible(self) -> Iterator[tuple[int, int, int, float]]:
        (line, part), y = self.top, self._first_y()
        for _row in range(self.rows_seen):
            rows = self._rows_of(line)
            yield (line, *rows[part], y)
            y += self.row_h
            part += 1
            if part >= len(rows):
                line, part = line + 1, 0
                if line >= len(self.buffer.lines):
                    return

    # ---- scrolling ----

    # Name the last row.
    def _last_row(self) -> tuple[int, int]:
        line = len(self.buffer.lines) - 1
        return (line, len(self._rows_of(line)) - 1)

    # Keep the first row inside the text, and the window full as far as possible.
    def _keep_top(self) -> None:
        line = max(0, min(self.top[0], len(self.buffer.lines) - 1))
        part = min(self.top[1], len(self._rows_of(line)) - 1) if line == self.top[0] else 0
        self.top = min((line, part), self._walk(self._last_row(), 1 - self.rows_seen))

    # Move the view by some rows.
    def scroll(self, by: int) -> None:
        self.top = self._walk(self.top, by)
        self._keep_top()

    # Move the view so that the cursor is seen.
    def show_cursor(self) -> None:
        self._keep_top()
        row = self.row_of(self.buffer.cursor)
        if row < self.top:
            self.top = row
        elif row > self._walk(self.top, self.rows_seen - 1):
            self.top = self._walk(row, 1 - self.rows_seen)

    # Say where the bar at the side begins and how high it is, or None when everything is seen.
    def bar(self) -> tuple[float, float] | None:
        last = self._walk(self._last_row(), 1 - self.rows_seen)
        if last == (0, 0):
            return None
        room = self.height - self.above
        # Count lines, and the rows of one line as parts of it. Counting all rows would take long in a big file.
        place, end = ((row[0] + row[1] / len(self._rows_of(row[0]))) for row in (self.top, last))
        high = max(24.0, room * max(0.02, 1.0 - end / len(self.buffer.lines)))
        return (self.above + (room - high) * min(1.0, place / end), high)

    # Move the view to where the bar was pulled.
    def pull_bar(self, y: float) -> None:
        bar = self.bar()
        if bar is None:
            return
        last = self._walk(self._last_row(), 1 - self.rows_seen)
        share = max(0.0, min(1.0, (y - self.above - bar[1] / 2) / max(1.0, self.height - self.above - bar[1])))
        whole = share * (last[0] + last[1] / len(self._rows_of(last[0])))
        line = min(int(whole), len(self.buffer.lines) - 1)
        self.top = (line, int((whole - line) * len(self._rows_of(line))))
        self._keep_top()

    # ---- places ----

    # Say where a place of the text is on the screen, or None when it is out of sight.
    def place_of(self, spot: Spot) -> tuple[float, float] | None:
        line, part = self.row_of(spot)
        wanted = self._rows_of(line)[part]
        for number, start, end, y in self.visible():
            if (number, start, end) == (line, *wanted):
                return (self.left + _edges(self.buffer.lines[line][start:end])[spot[1] - start] * self.letter_w, y)
        return None

    # Find the place in a row that is nearest to a column.
    def _spot_in(self, line: int, start: int, end: int, column: float) -> Spot:
        text = self.buffer.lines[line]
        edges = _edges(text[start:end])
        number = min(range(len(edges)), key=lambda place: abs(edges[place] - column))
        # The end of a row that goes on belongs to the next one.
        if start + number == end and end < len(text):
            number -= 1
        return (line, start + number)

    # Find the place of the text at a point of the window.
    def spot_at(self, x: float, y: float) -> Spot:
        chosen = None
        for row in self.visible():
            if chosen is None or y >= row[3]:
                chosen = row
        return self._spot_in(*chosen[:3], (x - self.left) / self.letter_w)

    # Move the cursor some rows up or down.
    def move_rows(self, by: int, select: bool = False) -> None:
        line, part = here = self.row_of(self.buffer.cursor)
        start, end = self._rows_of(line)[part]
        if self._column is None:
            self._column = _edges(self.buffer.lines[line][start:end])[self.buffer.cursor[1] - start]
        there, column = self._walk(here, by), self._column
        # Beyond the first and the last row are the ends of the text.
        if there == here:
            spot = (0, 0) if by < 0 else self.buffer.end()
        else:
            spot = self._spot_in(there[0], *self._rows_of(there[0])[there[1]], column)
        self.buffer.go(spot, select)
        self._column = column

    # Move the cursor to the beginning or the end of its row.
    def move_to_edge(self, by: int, select: bool = False) -> None:
        line, part = self.row_of(self.buffer.cursor)
        start, end = self._rows_of(line)[part]
        last = end if end == len(self.buffer.lines[line]) else end - 1
        self.buffer.go((line, start if by < 0 else last), select)

    # Forget the column of up and down, because the cursor moved in another way.
    def forget_column(self) -> None:
        self._column = None

    # ---- drawing ----

    # Cut a part of a row into pieces of one colour. Give where each begins and what it is.
    @staticmethod
    def _pieces(first: int, last: int, colours: list[Piece]) -> Iterator[tuple[int, int, str]]:
        for start, end, style in colours:
            start, end = max(start, first), min(end, last)
            if start >= end:
                continue
            if start > first:
                yield (first, start, "text")
            yield (start, end, style)
            first = end
        if first < last:
            yield (first, last, "text")

    # Say on which line number a point is, or None when it is on the text.
    def number_at(self, x: float, y: float) -> int | None:
        return self.spot_at(x, y)[0] if self.numbers and x < self.left - self.letter_w / 2 else None

    # Draw the text, what is selected, what was found, and the cursor. Without colours every word looks the same.
    def draw(self, found: list[tuple[int, int, int]], colours: list[list[Piece]] | None = None) -> list:
        ops: list = [Box(0.0, 0.0, self.width, self.height, PAPER, PAPER)]
        chosen, rows, beginning = self.buffer.selection(), list(self.visible()), self.left
        marks: dict[int, list[tuple[int, int]]] = {}
        for line, start, end in found:
            if rows[0][0] <= line <= rows[-1][0]:
                marks.setdefault(line, []).append((start, end))
        for line, start, end, y in rows:
            text = self.buffer.lines[line]
            edges = _edges(text[start:end])

            # Colour the letters of this row from one column of the line to another.
            def colour(first: int, last: int, color: Color, longer: float = 0.0) -> None:
                left, right = edges[max(first, start) - start], edges[min(last, end) - start] + longer
                ops.append(Box(beginning + left * self.letter_w, y, beginning + right * self.letter_w, y + self.row_h, color, color))

            for first, last in marks.get(line, ()):
                if first < end and last > start:
                    colour(first, last, FOUND)
            if chosen is not None and chosen[0] < (line, end + (end == len(text))) and chosen[1] > (line, start):
                first = chosen[0][1] if chosen[0][0] == line else 0
                # A selected line break is seen as a little more colour behind the line.
                over = chosen[1][0] > line
                colour(first, len(text) if over else chosen[1][1], CHOSEN, 0.5 if over and end == len(text) else 0.0)
            # After a tab the words stand at a place of their own.
            place = start
            for part in text[start:end].split("\t"):
                for first, last, style in self._pieces(place, place + len(part), colours[line] if colours is not None else []):
                    if text[first:last].strip():
                        ops.append(Words(beginning + edges[first - start] * self.letter_w, y, _seen(text[first:last]), self.size, PAGE_COLORS[style], "mono"))
                place += len(part) + 1
            # A line that goes on in the next row has only one number.
            if self.numbers and start == 0:
                number, style = str(line + 1), "text" if line == self.buffer.cursor[0] else "dim"
                x = beginning - (len(number) + 1.5) * self.letter_w
                ops.append(Words(x, y, number, self.size, PAGE_COLORS[style], "mono"))
        cursor = self.place_of(self.buffer.cursor)
        if cursor is not None:
            ops.append(Box(cursor[0] - 1.0, cursor[1], cursor[0] + 1.0, cursor[1] + self.row_h, CURSOR, CURSOR))
        bar = self.bar()
        if bar is not None:
            ops.append(Box(self.width - BAR_W - 2.0, bar[0], self.width - 2.0, bar[0] + bar[1], BAR, BAR))
        return ops
