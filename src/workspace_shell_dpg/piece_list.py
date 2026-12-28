# Shows a file as lists in lists: rows that fold, and the rows that are chosen. Knows no window.

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from hypergraph_library.choosing import content, words_of
from hypergraph_library.pieces import Piece, Pieces, pieces_of
from workspace_shell_dpg.drawing import CHOSEN, CURSOR, INDENT, PAGE_COLORS, STRIPE, Box, Line, Words
from workspace_shell_dpg.text_buffer import TextBuffer
from workspace_shell_dpg.text_layout import text_width
from workspace_shell_dpg.text_view import ABOVE, BAR, BAR_W, FOUND, LEFT, PAPER, RIGHT, SIZES, TextView, wrap

# A long file opens with so many rows at most, and a row says no more letters than this.
FIRST_ROWS = 300
MOST_SAID = 300


@dataclass(eq=False)
class Row:
    # A piece with a row of its own. Its number counts all rows, also folded ones.
    piece: Piece
    number: int
    depth: int
    outer: Row | None
    # This stays the same when the text around the piece changes.
    key: int
    # The words with their colours.
    parts: list[tuple[str, str]]
    # What is shown in this row and has none of its own.
    along: list[Piece] = field(default_factory=list)
    # The number of the first row after everything that is in this one.
    after: int = 0

    # Give the words of the row.
    @property
    def words(self) -> str:
        return " ".join(words for words, _style in self.parts)

    # Say how many rows are in it, at any depth.
    @property
    def size(self) -> int:
        return self.after - self.number - 1


# Bring words into one line. What is far behind is out of sight anyway.
def _one_line(text: str) -> str:
    return " ".join(text[: 4 * MOST_SAID].split())[:MOST_SAID]


# Say what stands in the row of a piece, and which of the pieces in it need no row of their own.
def _say(found: Pieces, piece: Piece) -> tuple[list[tuple[str, str]], list[Piece]]:
    # Give the words at a place that the piece knows by name.
    def at(name: str) -> str:
        first, last = piece.spans.get(name, (0, 0))
        return _one_line(found.text[first:last])

    inside = content(piece)
    if piece.kind == "element":
        attributes = " ".join(_one_line(found.text_of(one)) for one in piece.children if one.kind == "attribute")
        # Words alone in an element stand in its row.
        only = inside if len(inside) == 1 and inside[0].kind == "text" and "\n" not in found.text_of(inside[0]) else []
        parts = [(at("name") or piece.name, "name"), (attributes, "dim"), (_one_line(found.text_of(only[0])) if only else "", "text")]
        return [part for part in parts if part[0]], only
    if piece.kind in ("pair", "item"):
        name = at("name").strip("\"'") + ":" if piece.kind == "pair" else "–"
        value = "" if inside else at("value")
        return [(name, "name"), *([(value, "string")] if value else [])], []
    if piece.kind == "declaration":
        return [(at("name") + ":", "name"), (at("value"), "string")], []
    if piece.kind in ("text", "comment"):
        return [(_one_line(found.text_of(piece)), piece.kind)], []
    return [(piece.name if inside else _one_line(found.text_of(piece)), "keyword")], []


class PieceList:
    # Show the text of a buffer as a list. The view knows the size of the window and of the letters.
    def __init__(self, path: Path, buffer: TextBuffer, view: TextView):
        self.path = path
        self.buffer = buffer
        self.view = view
        self.above = 0.0
        self.top = 0
        self.folded: set[int] = set()
        # The numbers of the chosen rows, the row that was used last, and where choosing up to somewhere begins.
        self.chosen: set[int] = set()
        self.current: Row | None = None
        self._anchor: Row | None = None
        # Whether the file as a whole is meant.
        self._everything = False
        self._read()
        self._fold_long()
        self._see()

    # ---- rows ----

    # Take the text apart and make its rows.
    def _read(self) -> None:
        self.version = self.buffer.version
        self.found = pieces_of(self.path, self.buffer.text())
        self.rows: list[Row] = []
        waiting: list[tuple[Piece, Row | None]] = [(one, None) for one in reversed(self.found.roots)]
        same: dict[tuple, int] = {}
        while waiting:
            piece, outer = waiting.pop()
            about = (outer.key if outer is not None else 0, piece.kind, piece.name)
            same[about] = same.get(about, 0) + 1
            parts, along = _say(self.found, piece)
            row = Row(piece, len(self.rows), outer.depth + 1 if outer is not None else 0, outer, hash((*about, same[about])), parts, along)
            self.rows.append(row)
            waiting += [(one, row) for one in reversed(content(piece)) if one not in along]
        # The last row in something says where that ends.
        for row in reversed(self.rows):
            row.after = max(row.after, row.number + 1)
            if row.outer is not None:
                row.outer.after = max(row.outer.after, row.after)

    # Fold what is deep in a long file.
    def _fold_long(self) -> None:
        deepest = max((row.depth for row in self.rows), default=0)
        counts = [0] * (deepest + 1)
        for row in self.rows:
            counts[row.depth] += 1
        open_levels, count = 0, counts[0]
        while open_levels < deepest and count + counts[open_levels + 1] <= FIRST_ROWS:
            open_levels += 1
            count += counts[open_levels]
        self.folded = {row.key for row in self.rows if row.size and row.depth >= open_levels}

    # Find out which rows are not folded away.
    def _see(self) -> None:
        self.seen: list[Row] = []
        number = 0
        while number < len(self.rows):
            row = self.rows[number]
            self.seen.append(row)
            number = row.after if row.key in self.folded else number + 1
        self._numbers = [row.number for row in self.seen]
        self._keep_top()

    # Read the text again when it was changed. What was folded and chosen stays so.
    def follow(self) -> None:
        if self.version == self.buffer.version:
            return
        chosen = {self.rows[number].key for number in self.chosen}
        old, anchor = self.current, self._anchor
        self._read()
        known = {row.key: row for row in self.rows}
        self.chosen = {row.number for row in self.rows if row.key in chosen}
        self.current = known.get(old.key) if old is not None else None
        self._anchor = known.get(anchor.key) if anchor is not None else None
        self._see()

    # Say at which place among the seen rows a row is. A folded one counts as the row in which it is.
    def _place(self, row: Row) -> int:
        return bisect_right(self._numbers, row.number) - 1

    # Unfold everything around a row.
    def _open_to(self, row: Row) -> None:
        outer, hidden = row.outer, False
        while outer is not None:
            hidden = hidden or outer.key in self.folded
            self.folded.discard(outer.key)
            outer = outer.outer
        if hidden:
            self._see()

    # Fold a row, or unfold it.
    def fold(self, row: Row, folded: bool) -> None:
        if row.size:
            (self.folded.add if folded else self.folded.discard)(row.key)
            self._see()
            # The row that was used last must not get out of sight.
            if self.current is not None and self.current.number not in self._numbers[self._place(self.current) :][:1]:
                self.current = self._anchor = self.seen[self._place(self.current)]

    # Fold or unfold all rows.
    def fold_all(self, folded: bool) -> None:
        self.folded = {row.key for row in self.rows if row.size} if folded else set()
        self._see()
        if self.current is not None:
            self.current = self._anchor = self.seen[self._place(self.current)]
            self.show()

    # ---- choosing ----

    # Choose a row with everything in it. Adding takes it out again when it is chosen already.
    def choose(self, row: Row, adding: bool = False, up_to: bool = False) -> None:
        inside = range(row.number, row.after)
        self._everything = False
        if up_to and self._anchor is not None:
            first, last = sorted((self._place(self._anchor), self._place(row)))
            self.chosen = {number for one in self.seen[first : last + 1] for number in range(one.number, one.after)}
        elif adding:
            (self.chosen.difference_update if row.number in self.chosen else self.chosen.update)(inside)
            self._anchor = row
        else:
            self.chosen = set(inside)
            self._anchor = row
        self.current = row
        self.show()

    # Choose the whole file.
    def choose_all(self) -> None:
        self.chosen = set(range(len(self.rows)))
        self._everything = True

    # Leave out what is in the row that was used last.
    def only_this(self) -> None:
        if self.current is not None:
            self.chosen = {self.current.number}
            self._everything = False

    # List the words of all chosen rows, also of folded ones.
    def chosen_words(self) -> list[str]:
        return [self.rows[number].words for number in sorted(self.chosen)]

    # Give the text of what is chosen.
    def text(self) -> str:
        if self._everything:
            return self.found.text.strip("\n")
        rows = [self.rows[number] for number in self.chosen]
        return words_of(self.found, [*(row.piece for row in rows), *(piece for row in rows for piece in row.along)])

    # Go some rows up or down.
    def move(self, by: int, up_to: bool = False) -> None:
        if self.seen:
            here = self._place(self.current) if self.current is not None else (-1 if by > 0 else len(self.seen))
            self.choose(self.seen[max(0, min(len(self.seen) - 1, here + by))], up_to=up_to)

    # Unfold a row, or go into it when it is open already.
    def go_in(self) -> None:
        if self.current is None:
            self.move(1)
        row = self.current
        if row is None:
            return
        if row.size and row.key in self.folded:
            self.fold(row, False)
        elif row.size:
            self.move(1)

    # Fold a row, or go to the one around it when nothing can be folded.
    def go_out(self) -> None:
        row = self.current
        if row is None:
            return
        if row.size and row.key not in self.folded:
            self.fold(row, True)
        elif row.outer is not None:
            self.choose(row.outer)

    # Go to the row at a place of the text.
    def go_to(self, place: int) -> None:
        # Room at the beginning of a line belongs to what comes next.
        number = bisect_right([row.piece.start for row in self.rows], place) - 1
        row = self.rows[max(0, number)] if self.rows else None
        while row is not None and row.outer is not None and row.piece.end < place:
            row = row.outer
        if row is not None:
            self._open_to(row)
            self.choose(row)

    # ---- searching ----

    # List the numbers of the rows with these words.
    def find(self, words: str) -> list[int]:
        words = words.casefold()
        return [row.number for row in self.rows if words in row.words.casefold()] if words else []

    # Go to a row that was found, and open what is around it.
    def show_found(self, number: int) -> None:
        row = self.rows[number]
        self._open_to(row)
        self.choose(row)

    # ---- places ----

    # Say how high a row is.
    @property
    def row_h(self) -> float:
        return self.view.row_h

    # Say how many whole rows fit.
    @property
    def rows_seen(self) -> int:
        return max(1, int((self.view.height - ABOVE - self.above - 2.0) / self.row_h))

    # Say where a seen row begins, counted from above.
    def y_of(self, place: int) -> float:
        return ABOVE + self.above + (place - self.top) * self.row_h

    # Say how far rows are moved in, at this size of letters.
    @property
    def _step(self) -> float:
        return INDENT * self.view.size / 14.0

    # Say where the sign for folding stands in a row.
    def sign_x(self, row: Row) -> float:
        return LEFT + row.depth * self._step

    # Find the row at a height, or None.
    def row_at(self, y: float) -> Row | None:
        place = self.top + int((y - ABOVE - self.above) // self.row_h)
        return self.seen[place] if self.above <= y and 0 <= place < len(self.seen) else None

    # Do not scroll beyond the ends.
    def _keep_top(self) -> None:
        self.top = max(0, min(self.top, len(self.seen) - self.rows_seen))

    # Move the view by some rows.
    def scroll(self, by: int) -> None:
        self.top += by
        self._keep_top()

    # Bring the row that was used last into sight.
    def show(self) -> None:
        if self.current is not None:
            place = self._place(self.current)
            self.top = max(min(self.top, place), place - self.rows_seen + 1)
            self._keep_top()

    # Say where the bar at the side begins and how high it is, or None when everything is seen.
    def bar(self) -> tuple[float, float] | None:
        last = len(self.seen) - self.rows_seen
        if last <= 0:
            return None
        room = self.view.height - self.above
        high = max(24.0, room * self.rows_seen / len(self.seen))
        return (self.above + (room - high) * self.top / last, high)

    # Move the view to where the bar was pulled.
    def pull_bar(self, y: float) -> None:
        bar = self.bar()
        if bar is not None:
            share = (y - self.above - bar[1] / 2) / max(1.0, self.view.height - self.above - bar[1])
            self.top = round(share * (len(self.seen) - self.rows_seen))
            self._keep_top()

    # ---- drawing ----

    # Say in the line below what is seen and chosen.
    def about(self) -> list[str]:
        here = f"row {self._place(self.current) + 1} of {len(self.seen)}" if self.current is not None else f"{len(self.seen)} rows"
        chosen = [f"{len(self.chosen)} chosen"] if self.chosen else []
        lines = ", ".join(str(line) for line in self.found.broken[:3])
        return [here, *chosen, *([f"not understood: line {lines}"] if lines else [])]

    # Draw the seen rows, what is chosen, and what was found.
    def draw(self, marked: set[int]) -> list:
        view = self.view
        ops: list = [Box(0.0, 0.0, view.width, view.height, PAPER, PAPER)]
        # One more row than fits is cut at the edge.
        for place in range(self.top, min(len(self.seen), self.top + self.rows_seen + 1)):
            row, y = self.seen[place], self.y_of(place)
            bottom = min(y + self.row_h, view.height)
            if bottom <= y:
                break
            ground = CHOSEN if row.number in self.chosen else FOUND if row.number in marked else STRIPE if place % 2 else None
            if ground is not None:
                ops.append(Box(0.0, y, view.width, bottom, ground, ground))
            if row is self.current:
                ops.append(Box(0.0, y, 3.0, bottom, CURSOR, CURSOR))
            # Thin lines lead down from everything that is around this row.
            for depth in range(row.depth):
                x = LEFT + (depth + 0.3) * self._step
                if x < view.width:
                    ops.append(Line(x, y, x, bottom, PAGE_COLORS["shade"], 1.0))
            ops += self._words(row, y)
        bar = self.bar()
        if bar is not None:
            ops.append(Box(view.width - BAR_W - 2.0, bar[0], view.width - 2.0, bar[0] + bar[1], BAR, BAR))
        return ops

    # Write the sign for folding and the words of a row, as far as there is room.
    def _words(self, row: Row, y: float) -> Iterator[Words]:
        size, folded = self.view.size, row.key in self.folded
        x, end = self.sign_x(row), self.view.width - RIGHT
        if x + self._step > end:
            return
        if row.size:
            yield Words(x, y, "+" if folded else "-", size, PAGE_COLORS["dim"], "mono")
        x += self._step
        count = [(f"· {row.size}", "dim")] if row.size and folded else []
        for words, style in [*row.parts, *count]:
            columns = (end - x) / self.view.letter_w
            if columns < 2:
                return
            if text_width(words, size, "mono") > end - x:
                # Leave room for the sign that says that there is more.
                words = words[: wrap(words.replace(" ", "\u00a0"), columns - 1)[0][1]] + "…"
            yield Words(x, y, words, size, PAGE_COLORS[style], "mono")
            x += text_width(words, size, "mono") + self.view.letter_w
