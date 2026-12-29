# Shows a file as lists in lists: rows that fold, and the rows that are chosen. Knows no window.

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from hypergraph_library.arranging import Arranged, CannotArrange, change, holds, inserted, moved, own_words, pasted, together, typed, without
from hypergraph_library.blocks import CODE, language_in, language_of_row
from hypergraph_library.languages import NAMES
from hypergraph_library.choosing import VALUES, content, words_of
from hypergraph_library.code_words import suggest_code, taken_code
from hypergraph_library.html_words import suggest, taken
from hypergraph_library.pieces import Piece, Pieces, pieces_of
from workspace_shell_dpg.code_colours import coloured_lines
from workspace_shell_dpg.drawing import CHOSEN, CURSOR, INDENT, NOTHING, PAGE_COLORS, STRIPE, Box, Color, Line, Words
from workspace_shell_dpg.row_line import RowLine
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


# The bands beside blocks: definitions, styles, conditions and loops, everything else.
_BANDS: dict[str, Color] = {
    "class": (150, 110, 190, 255), "function": (84, 130, 196, 255), "rule": (84, 130, 196, 255), "at-rule": (150, 110, 190, 255),
    "if": (196, 150, 70, 255), "loop": (92, 160, 104, 255), "other": (96, 104, 122, 255),
}  # fmt: skip


# Give the colour of the band beside a block, or None for a row that is no block of code.
def _band(row: Row) -> Color | None:
    if "head" not in row.piece.spans:
        return None
    word = row.words.split(" ")[0].strip("({:")
    return _BANDS.get(row.piece.kind) or _BANDS["loop" if word in ("for", "while", "until", "do", "loop", "async") else "if" if word in ("if", "elif", "else", "match", "switch", "case", "default", "#if", "#ifdef", "#ifndef", "#else") else "other"]


# Colour a row of code. The words of a language are the same everywhere, so this is remembered.
@lru_cache(maxsize=4096)
def _coloured(words: str, language: str) -> tuple[tuple[str, str], ...]:
    return coloured_lines(words, NAMES[language])[0]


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
    if piece.kind in VALUES:
        name = at("name").strip("\"'") + ":" if piece.kind == "pair" else "–"
        value = "" if inside else at("value")
        return [(name, "name"), *([(value, "string")] if value else [])], []
    if piece.kind == "declaration":
        return [(at("name") + ":", "name"), (at("value"), "string")], []
    language = language_of_row(found, piece)
    if language in CODE and piece.kind != "comment":
        # Code is coloured when it is drawn, because most rows are never seen.
        words = at("head") if "head" in piece.spans else _one_line(found.text_of(piece))
        return [(words, language)], []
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
        # The line in which a row is typed, and what has to be said about it.
        self.line: RowLine | None = None
        self.message = ""
        # Where pulled rows would go: the row they are over, and "before", "behind" or "into" it.
        self.target: tuple[Row, str] | None = None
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
        self.target = None
        self._everything = False
        if self.line is not None:
            # A line stays only while the row it speaks about is still there.
            before = [self.line.row, self.line.outer]
            self.line.row, self.line.outer = (known.get(one.key) if one is not None else None for one in before)
            if [one is None for one in before] != [one is None for one in (self.line.row, self.line.outer)]:
                self.line, self.message = None, "The row in which you typed is not there any more"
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

    # ---- changing ----

    # List the rows beside each other in a row, or the outermost ones.
    def _inside(self, outer: Row | None) -> list[Row]:
        first, end, found = (outer.number + 1, outer.after, []) if outer is not None else (0, len(self.rows), [])
        while first < end:
            found.append(self.rows[first])
            first = self.rows[first].after
        return found

    # Say in which language the open line is written.
    def _line_language(self) -> str:
        return language_in(self.found, self.line.outer.piece if self.line is not None and self.line.outer is not None else None)

    # Suggest words for what is typed. YAML and JSON have no words of their own.
    def _offer(self, words: str, column: int) -> list[str]:
        language = self._line_language()
        return suggest(words, column, self.found) if language == "html" else suggest_code(words, column, self.found, language) if language in CODE else []

    # Begin to type in the row that was used last.
    def type_in_row(self) -> None:
        row = self.current
        if row is None:
            raise CannotArrange("Choose a row first")
        self.line = RowLine(own_words(self.found, row.piece), row, row.outer, 0, self._offer)
        self.show()

    # Begin to type a new row: behind the one that was used last, or as the last one in it.
    def type_new_row(self, inside: bool = False) -> None:
        row = self.current
        outer = row if inside else row.outer if row is not None else None
        kind = holds(self.found, outer.piece if outer is not None else None)
        # Words alone in an element have no row, but the new one comes behind them.
        beside = self._inside(outer)
        index = beside.index(row) + 1 if row is not None and not inside else len(content(outer.piece)) if outer is not None else len(beside)
        if outer is not None and outer.key in self.folded:
            self.fold(outer, False)
        # It begins with the same tag as its neighbour.
        like = row if not inside else next((one for one in reversed(beside) if one.piece.kind == "element"), None)
        words = ""
        if kind == "any" and not (like is not None and like.piece.kind == "text"):
            words = f"<{like.parts[0][0]}>" if like is not None and like.piece.kind == "element" else "<"
        if kind == "code" and inside and outer is not None:
            # A new row in a block stands before its branches.
            index = next((number for number, one in enumerate(content(outer.piece)) if one.kind == "branch"), index)
        self.line = RowLine(words, None, outer, index, self._offer)
        self.line.inside = inside
        self.show()

    # Take the marked suggestion. Say whether there was one.
    def take_offered(self) -> bool:
        if self.line is None:
            return False
        language = self._line_language()
        return self.line.take(taken if language == "html" else lambda words, column, word: taken_code(words, column, word, language))

    # Give the text with the typed row, or None when nothing was typed.
    def typed_text(self) -> Arranged | None:
        line = self.line
        if line.words.strip() == line.began.strip() or (line.row is None and not line.words.strip()):
            return None
        if line.row is not None:
            return change(self.found, line.row.piece, line.words)
        outer = line.outer.piece if line.outer is not None else None
        unit, beside = typed(self.found, outer, line.words), content(outer) if outer is not None else []
        if unit.kind not in ("branch", "any") and 0 < line.index <= len(beside) and beside[line.index - 1].kind == "branch" and not line.inside:
            raise CannotArrange("Behind a branch only another branch fits, such as else")
        return inserted(self.found, [unit], outer, line.index)

    # Give everything that belongs to the chosen rows.
    def _pieces(self) -> list[Piece]:
        rows = [self.rows[number] for number in sorted(self.chosen)]
        return [*(row.piece for row in rows), *(piece for row in rows for piece in (*row.along, *(one for one in row.piece.children if one.kind == "attribute")))]

    # Give the text without the chosen rows.
    def text_without(self) -> str:
        if not self.chosen:
            raise CannotArrange("Nothing is chosen. Click a row first.")
        return without(self.found, self._pieces())

    # Give the text with copied words behind the row that was used last.
    def text_with(self, words: str) -> Arranged:
        row = self.current
        outer = row.outer if row is not None else None
        piece = outer.piece if outer is not None else None
        index = self._inside(outer).index(row) + 1 if row is not None else len(self.rows)
        return inserted(self.found, pasted(self.found, piece, words), piece, index)

    # List the chosen rows that are in no other chosen one.
    def _tops(self) -> list[Row]:
        tops: list[Row] = []
        for number in sorted(self.chosen):
            row = self.rows[number].outer
            while row is not None and row.number not in self.chosen:
                row = row.outer
            if row is None:
                tops.append(self.rows[number])
        return tops

    # Move the chosen rows into a row, or among the outermost ones, before the one with this number.
    def _moved(self, outer: Row | None, index: int) -> Arranged:
        return moved(self.found, self._pieces(), outer.piece if outer is not None else None, index)

    # Move the chosen rows "up", "down", "in" or "out".
    def text_moved(self, way: str) -> Arranged:
        tops = self._tops()
        if not tops:
            raise CannotArrange("Nothing is chosen. Click a row first.")
        outer = tops[0].outer
        if any(row.outer is not outer for row in tops):
            raise CannotArrange("Choose rows that are beside each other")
        beside = self._inside(outer)
        # Comments that belong to a row go along with it, and are stepped over with it.
        pieces = {id(row.piece): number for number, row in enumerate(beside)}
        group = lambda row: sorted(pieces[id(one)] for one in together(self.found, row.piece) if id(one) in pieces)
        first, last = group(tops[0])[0], group(tops[-1])[-1]
        if way == "out":
            if outer is None:
                raise CannotArrange("These rows are not in another one")
            return self._moved(outer.outer, self._inside(outer.outer).index(outer) + 1)
        if way == "down":
            if last + 1 == len(beside):
                raise CannotArrange("This is the last row here")
            # A comment belongs to what stands below it.
            behind = next((number for number in range(last + 1, len(beside)) if beside[number].piece.kind != "comment" and last + 1 in group(beside[number])), last + 1)
            return self._moved(outer, group(beside[behind])[-1] + 1)
        if first == 0:
            raise CannotArrange("This is the first row here" if way == "up" else "There is no row above into which this one could go")
        # A comment behind the row before belongs to that one.
        before = next((number for number in range(first - 1, -1, -1) if first - 1 in group(beside[number]) and beside[number].piece.kind != "comment"), first - 1)
        if way == "in":
            return self._moved(beside[before], len(content(beside[before].piece)))
        return self._moved(outer, group(beside[before])[0])

    # Find out where rows would go that are pulled to a height.
    def aim(self, y: float) -> None:
        row = self.row_at(y)
        self.target = None
        if row is None or row.number in self.chosen:
            return
        part = (y - self.y_of(self._place(row))) / self.row_h
        try:
            holds(self.found, row.piece)
            able = True
        except CannotArrange:
            able = False
        if able and 0.3 <= part <= 0.7:
            self.target = (row, "into")
        else:
            self.target = (row, "before" if part < 0.5 else "behind")

    # Move the pulled rows to where they were aimed at.
    def text_dropped(self) -> Arranged:
        row, how = self.target
        self.target = None
        if how == "into" or (how == "behind" and row.piece.kind == "branch" and not (row.size and row.key not in self.folded)):
            return self._moved(row, len(content(row.piece)))
        if how == "behind" and row.size and row.key not in self.folded:
            # Right below an open row is its inside.
            return self._moved(row, 0)
        return self._moved(row.outer, self._inside(row.outer).index(row) + (how == "behind"))

    # Choose the rows between two places of the text, after something was put there.
    def choose_between(self, start: int, end: int) -> None:
        found = [row for row in self.rows if row.piece.start >= start and row.piece.end <= end]
        if found:
            self._open_to(found[0])
            self.chosen = {row.number for row in found}
            self.current = self._anchor = found[0]
            self.show()

    # Choose the row that stands now where another one was.
    def choose_near(self, number: int) -> None:
        self.chosen = set()
        self.current = self._anchor = None
        if self.rows:
            self.choose(self.seen[self._place(self.rows[min(number, len(self.rows) - 1)])])

    # List the chosen pieces that lie in no other chosen one.
    def chosen_tops(self) -> list[Piece]:
        self.follow()
        return [row.piece for row in self._tops()]

    # Choose the row of the piece that begins at a place in the text, and unfold what is around it.
    def choose_at(self, start: int) -> None:
        self.follow()
        row = next((row for row in self.rows if row.piece.start == start), None)
        if row is None:
            return
        around = row.outer
        while around is not None:
            self.folded.discard(around.key)
            around = around.outer
        self.show()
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

    # Say before which of the seen rows a new one is typed, or None.
    def _new_place(self) -> int | None:
        if self.line is None or self.line.row is not None:
            return None
        beside = self._inside(self.line.outer)
        if self.line.index < len(beside):
            return self._place(beside[self.line.index])
        end = self.line.outer.after if self.line.outer is not None else len(self.rows)
        return bisect_right(self._numbers, end - 1)

    # Say where a seen row begins, counted from above. A new row pushes the others down.
    def y_of(self, place: int) -> float:
        new = self._new_place()
        return ABOVE + self.above + (place - self.top + (new is not None and place >= new)) * self.row_h

    # Say where the line begins in which a row is typed.
    def line_y(self) -> float:
        new = self._new_place()
        return ABOVE + self.above + ((self._place(self.line.row) if new is None else new) - self.top) * self.row_h

    # Say how far rows are moved in, at this size of letters.
    @property
    def _step(self) -> float:
        return INDENT * self.view.size / 14.0

    # Say where the sign for folding stands in a row.
    def sign_x(self, row: Row) -> float:
        return LEFT + row.depth * self._step

    # Find the row at a height, or None.
    def row_at(self, y: float) -> Row | None:
        place, new = self.top + int((y - ABOVE - self.above) // self.row_h), self._new_place()
        if new is not None and place >= new:
            if place == new:
                return None
            place -= 1
        return self.seen[place] if self.above <= y and 0 <= place < len(self.seen) else None

    # Do not scroll beyond the ends.
    def _keep_top(self) -> None:
        rows = len(self.seen) + (self.line is not None and self.line.row is None)
        self.top = max(0, min(self.top, rows - self.rows_seen))

    # Move the view by some rows.
    def scroll(self, by: int) -> None:
        self.top += by
        self._keep_top()

    # Bring the row that was used last into sight.
    def show(self) -> None:
        new = self._new_place()
        if self.current is not None or new is not None:
            place = new if new is not None else self._place(self.current)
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
        if self.line is not None:
            return ["Changing a row: Enter keeps it, Esc does not" if self.line.row is not None else "A new row: Enter keeps it, Esc does not"]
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
            # Thin lines lead down from everything that is around this row, and bands from blocks of code.
            around: Row | None = row if _band(row) is not None else row.outer
            while around is not None:
                x, band = LEFT + (around.depth + 0.3) * self._step, _band(around)
                if x < view.width and band is not None:
                    ops.append(Box(x - 11.0, y + (1.0 if around is row else 0.0), x - 8.0, bottom, band, band))
                elif x < view.width:
                    ops.append(Line(x, y, x, bottom, PAGE_COLORS["shade"], 1.0))
                around = around.outer
            if self.line is None or self.line.row is not row:
                ops += self._words(row, y)
        if self.target is not None:
            ops += self._draw_target()
        if self.line is not None:
            ops += self._draw_line()
        bar = self.bar()
        if bar is not None:
            ops.append(Box(view.width - BAR_W - 2.0, bar[0], view.width - 2.0, bar[0] + bar[1], BAR, BAR))
        return ops

    # Show where pulled rows would go: a line between rows, or a frame around one.
    def _draw_target(self) -> list:
        row, how = self.target
        x, y = self.sign_x(row), self.y_of(self._place(row))
        if how == "into":
            return [Box(x - 2.0, y, self.view.width - RIGHT, y + self.row_h, NOTHING, CURSOR, 1.5)]
        if how == "behind":
            y += self.row_h
            x += self._step if row.size and row.key not in self.folded else 0.0
        return [Box(x, y - 1.0, self.view.width - RIGHT, y + 1.0, CURSOR, CURSOR)]

    # Draw the line in which a row is typed, and what is suggested for it.
    def _draw_line(self) -> list:
        line, view, y = self.line, self.view, self.line_y()
        outer = line.row.depth if line.row is not None else line.outer.depth + 1 if line.outer is not None else 0
        x, end = LEFT + (outer + 1) * self._step, view.width - RIGHT
        # In a very narrow window the line begins at the left.
        x = x if end - x > 12 * view.letter_w else LEFT
        if not self.above <= y <= view.height - self.row_h:
            return []
        ops = [Box(0.0, y, view.width, y + self.row_h, PAPER, PAPER)] if line.row is None else []
        ops += line.draw(x, y, end, self.row_h, view.size, view.letter_w)
        return ops + line.draw_offered(y, self.row_h, view.size, view.letter_w, view.width, view.height)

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
        # Pieces of code stand without room between them.
        parts = [(part, colour, 0.0) for words, style in row.parts if style in CODE for part, colour in _coloured(words, style)]
        parts = parts or [(words, style, self.view.letter_w) for words, style in row.parts]
        if parts and count:
            parts = [*parts[:-1], (*parts[-1][:2], self.view.letter_w)]
        for words, style, room in [*parts, *((*one, 0.0) for one in count)]:
            columns = (end - x) / self.view.letter_w
            if columns < 2:
                return
            if text_width(words, size, "mono") > end - x:
                # Leave room for the sign that says that there is more.
                words = words[: wrap(words.replace(" ", "\u00a0"), columns - 1)[0][1]] + "…"
            if words.strip():
                yield Words(x, y, words, size, PAGE_COLORS[style], "mono")
            x += text_width(words, size, "mono") + room
