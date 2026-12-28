# The line in which one row of a nested list is typed, with words to choose from. Knows no window.

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from workspace_shell_dpg.drawing import BRIGHT, CHOSEN, CURSOR, DIM, Box, Color, Words
from workspace_shell_dpg.text_buffer import TextBuffer
from workspace_shell_dpg.text_layout import text_width

if TYPE_CHECKING:
    from workspace_shell_dpg.piece_list import Row

# How many suggestions are seen at once.
MOST_OFFERED = 8

FIELD: Color = (20, 22, 27, 255)
OFFER: Color = (48, 51, 60, 255)


class RowLine:
    # Type in a row, or in a new one: then "row" is None, and it stands in "outer" before the row with this number.
    # The words to choose from are asked for anew after each change.
    def __init__(self, words: str, row: Row | None, outer: Row | None, index: int, offer: Callable[[str, int], list[str]]):
        self.buffer = TextBuffer(words)
        self.buffer.go(self.buffer.end())
        self.row = row
        self.outer = outer
        self.index = index
        # Whether a new row was asked for in "outer" and not beside another row.
        self.inside = False
        self.began = words
        self._offer = offer
        # Which suggestion is marked, and whether that was done with the arrows.
        self.marked = 0
        self.picked = False
        self.taken_last = ""
        self._known: tuple[tuple[int, int], list[str]] | None = None
        # The first column that is seen, and where the words begin on the screen.
        self._first = 0
        self.x = 0.0

    # Give what is typed so far.
    @property
    def words(self) -> str:
        return self.buffer.lines[0]

    # Say at which letter the cursor is.
    @property
    def column(self) -> int:
        return self.buffer.cursor[1]

    # List the words that fit at the cursor.
    def words_offered(self) -> list[str]:
        now = (self.buffer.version, self.column)
        if self._known is None or self._known[0] != now:
            self._known = (now, self._offer(self.words, self.column) if self.buffer.selection() is None else [])
            self.marked, self.picked = 0, False
        return self._known[1]

    # Take typed or copied letters. A row is one line.
    def type(self, text: str) -> None:
        text = "".join(sign if sign.isprintable() else " " for sign in text)
        if text:
            self.buffer.insert(text)

    # Take the marked suggestion with the words that "put" makes of it. Say whether there was one.
    def take(self, put: Callable[[str, int, str], tuple[str, int]]) -> bool:
        offered = self.words_offered()
        if not offered:
            return False
        self.taken_last = offered[self.marked]
        words, column = put(self.words, self.column, self.taken_last)
        self.buffer.replace((0, 0), (0, len(self.words)), words)
        self.buffer.go((0, column))
        return True

    # Mark the next or the previous suggestion.
    def pick(self, by: int) -> None:
        offered = self.words_offered()
        if offered:
            self.marked, self.picked = (self.marked + by) % len(offered), True

    # Do what a key means while typing in one line.
    def key(self, name: str, shift: bool, control: bool) -> None:
        buffer = self.buffer
        if name in ("up", "down"):
            self.pick(1 if name == "down" else -1)
        elif name in ("left", "right"):
            buffer.move(1 if name == "right" else -1, words=control, select=shift)
        elif name in ("home", "end"):
            buffer.go((0, 0) if name == "home" else buffer.end(), shift)
        elif name in ("backspace", "delete"):
            buffer.delete(-1 if name == "backspace" else 1, words=control)
        elif control and name == "a":
            buffer.select_all()
        elif control and name in ("z", "y"):
            (buffer.redo if shift or name == "y" else buffer.undo)()

    # Put the cursor where the mouse is.
    def press(self, x: float, letter_w: float, shift: bool = False) -> None:
        self.buffer.go((0, max(0, self._first + round((x - self.x) / letter_w))), shift)

    # Draw the line between two edges, with its cursor.
    def draw(self, x: float, y: float, end: float, high: float, size: float, letter_w: float) -> list:
        self.x = x
        columns = max(4, int((end - x) / letter_w) - 1)
        # The cursor stays in sight in a line that is longer than its room.
        self._first = max(min(self._first, self.column), self.column - columns)
        seen = self.words[self._first : self._first + columns]
        ops: list = [Box(x - 4.0, y, end, y + high, FIELD, CURSOR)]

        # Say where a letter stands.
        def at(column: int) -> float:
            return x + text_width(seen[: max(0, column - self._first)], size, "mono")

        chosen = self.buffer.selection()
        if chosen is not None:
            ops.append(Box(at(chosen[0][1]), y + 1.0, at(chosen[1][1]), y + high - 1.0, CHOSEN, CHOSEN))
        if seen:
            ops.append(Words(x, y, seen, size, BRIGHT, "mono"))
        ops.append(Box(at(self.column) - 1.0, y + 1.0, at(self.column) + 1.0, y + high - 1.0, CURSOR, CURSOR))
        return ops

    # Draw the suggestions below the line, or above it when there is no room.
    def draw_offered(self, y: float, high: float, size: float, letter_w: float, width: float, height: float) -> list:
        offered = self.words_offered()
        first = max(0, self.marked - MOST_OFFERED + 1)
        seen = offered[first : first + MOST_OFFERED]
        if not seen:
            return []
        wide = max(text_width(one, size, "mono") for one in seen) + 2 * letter_w
        hint = "Tab takes it" + (f" · {len(offered) - len(seen)} more" if len(offered) > len(seen) else "")
        wide = max(wide, text_width(hint, size * 0.8, "mono") + 2 * letter_w)
        tall = (len(seen) + 1) * high
        top = y + high if y + high + tall <= height else max(0.0, y - tall)
        left = max(0.0, min(self.x + (self.column - self._first) * letter_w, width - wide))
        ops: list = [Box(left, top, min(width, left + wide), min(height, top + tall), OFFER, DIM)]
        for number, one in enumerate(seen):
            place = top + number * high
            if first + number == self.marked:
                ops.append(Box(left + 1.0, place + 1.0, min(width, left + wide) - 1.0, place + high, CHOSEN, CHOSEN))
            ops.append(Words(left + letter_w, place, one, size, BRIGHT, "mono"))
        ops.append(Words(left + letter_w, top + len(seen) * high, hint, size * 0.8, DIM, "mono"))
        return ops
