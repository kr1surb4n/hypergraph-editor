# A text that is being edited: its lines, the cursor, the selection, and every step back. Knows no file and no window.

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Callable

# A place in the text: the number of the line and of the letter, both counted from 0.
Spot = tuple[int, int]

# So many steps can be taken back.
MOST_STEPS = 2000

# What counts as one word: letters and digits, or signs that stand together.
_WORD = re.compile(r"\w+|[^\w\s]+")


# Say whether a sign belongs to the letter before it, as an accent does.
def _hangs_on(sign: str) -> bool:
    return unicodedata.combining(sign) != 0 or sign in "\u200d\ufe0e\ufe0f"


# Find the end of a text that begins at a place.
def _end_of(start: Spot, text: str) -> Spot:
    breaks = text.count("\n")
    if not breaks:
        return (start[0], start[1] + len(text))
    return (start[0] + breaks, len(text) - text.rfind("\n") - 1)


@dataclass
class _Step:
    # One change: what stood at a place before, what stands there now, and where the cursor was.
    number: int
    kind: str
    start: Spot
    removed: str
    inserted: str
    cursor: Spot
    anchor: Spot | None


class TextBuffer:
    # Begin with a text that counts as saved.
    def __init__(self, text: str = ""):
        self.lines = text.split("\n")
        self.cursor: Spot = (0, 0)
        # The other end of the selection, or None.
        self.anchor: Spot | None = None
        # Grows with every change, so that others know when to look again.
        self.version = 0
        # Who wants to know what changes: from where, to where, and where the new words end.
        self.watchers: list[Callable[[Spot, Spot, Spot], None]] = []
        self._undo: list[_Step] = []
        self._redo: list[_Step] = []
        self._numbers = 0
        # The state below the oldest step that is remembered, and the one that was saved.
        self._bottom = self._saved = 0
        self._open = False
        self._found: tuple[int, str, list[tuple[int, int, int]]] = (-1, "", [])

    # Give the whole text.
    def text(self) -> str:
        return "\n".join(self.lines)

    # ---- unsaved or not ----

    # Name the state of the text by the last step that led to it.
    def _state(self) -> int:
        return self._undo[-1].number if self._undo else self._bottom

    # Say whether the text differs from what was saved.
    @property
    def changed(self) -> bool:
        return self._state() != self._saved

    # Note that this is what was saved.
    def mark_saved(self) -> None:
        self._saved = self._state()
        self._open = False

    # ---- the selection ----

    # Give the beginning and the end of the selection, or None.
    def selection(self) -> tuple[Spot, Spot] | None:
        if self.anchor is None or self.anchor == self.cursor:
            return None
        return (min(self.anchor, self.cursor), max(self.anchor, self.cursor))

    # Give the text between two places.
    def between(self, start: Spot, end: Spot) -> str:
        if start[0] == end[0]:
            return self.lines[start[0]][start[1] : end[1]]
        return "\n".join([self.lines[start[0]][start[1] :], *self.lines[start[0] + 1 : end[0]], self.lines[end[0]][: end[1]]])

    # Give the selected text.
    def selected(self) -> str:
        chosen = self.selection()
        return self.between(*chosen) if chosen is not None else ""

    # Select everything.
    def select_all(self) -> None:
        self.anchor, self.cursor = (0, 0), self.end()

    # Select the word, the signs or the space at a place.
    def select_word(self, spot: Spot) -> None:
        line, column = spot
        text = self.lines[line]
        for match in re.finditer(r"\w+|[^\w\s]+|\s+", text):
            if match.start() <= column < match.end() or (column == len(text) == match.end()):
                self.anchor, self.cursor = (line, match.start()), (line, match.end())
                break
        self._open = False

    # ---- moving ----

    # Give the very last place.
    def end(self) -> Spot:
        return (len(self.lines) - 1, len(self.lines[-1]))

    # Put a place inside the text.
    def inside(self, spot: Spot) -> Spot:
        line = max(0, min(spot[0], len(self.lines) - 1))
        return (line, max(0, min(spot[1], len(self.lines[line]))))

    # Put the cursor somewhere, and take the selection along or drop it.
    def go(self, spot: Spot, select: bool = False) -> None:
        if select and self.anchor is None:
            self.anchor = self.cursor
        elif not select:
            self.anchor = None
        self.cursor = self.inside(spot)
        # What is typed at another place is another step.
        self._open = False

    # Find the next place in a direction: a letter or a word further.
    def next_spot(self, spot: Spot, by: int, words: bool = False) -> Spot:
        line, column = spot
        text = self.lines[line]
        if by > 0:
            if column >= len(text):
                return (line + 1, 0) if line + 1 < len(self.lines) else spot
            if words:
                match = _WORD.search(text, column)
                return (line, match.end() if match else len(text))
            column += 1
            while column < len(text) and _hangs_on(text[column]):
                column += 1
            return (line, column)
        if column == 0:
            return (line - 1, len(self.lines[line - 1])) if line else spot
        if words:
            # The space before the cursor goes along with the word before it.
            before = text[:column].rstrip()
            start = len(before)
            while start and (before[start - 1].isalnum() or before[start - 1] == "_") == (before[-1].isalnum() or before[-1] == "_") and not before[start - 1].isspace():
                start -= 1
            return (line, start)
        column -= 1
        while column and _hangs_on(text[column]):
            column -= 1
        return (line, column)

    # Move the cursor by a letter or a word. An arrow without Shift leads out of a selection first.
    def move(self, by: int, words: bool = False, select: bool = False) -> None:
        chosen = self.selection()
        if chosen is not None and not select and not words:
            self.go(chosen[1 if by > 0 else 0])
            return
        self.go(self.next_spot(self.cursor, by, words), select)

    # ---- changing ----

    # Put a text in the place of another one, without remembering it.
    def _put(self, start: Spot, end: Spot, text: str) -> None:
        before, after = self.lines[start[0]][: start[1]], self.lines[end[0]][end[1] :]
        self.lines[start[0] : end[0] + 1] = (before + text + after).split("\n")
        self.version += 1
        for tell in self.watchers:
            tell(start, end, _end_of(start, text))

    # Change a part of the text and remember how it was. Small changes of one kind that follow each other are one step.
    def _change(self, kind: str, start: Spot, end: Spot, text: str) -> None:
        removed = self.between(start, end)
        if removed == text:
            return
        step = _Step(0, kind, start, removed, text, self.cursor, self.anchor)
        self._put(start, end, text)
        self.cursor, self.anchor = _end_of(start, text), None
        self._redo.clear()
        self._numbers += 1
        last = self._undo[-1] if self._undo and self._open else None
        if last is None or not self._joined(last, step):
            self._undo.append(step)
            last = step
            while len(self._undo) > MOST_STEPS:
                self._bottom = self._undo.pop(0).number
        last.number = self._numbers
        # What was pasted is finished; only single letters grow together.
        self._open = len(text) + len(removed) == 1 or last is not step

    # Join a change to the last one when both belong to one word. Say whether it was done.
    def _joined(self, last: _Step, step: _Step) -> bool:
        if last.kind != step.kind or len(step.inserted) + len(step.removed) != 1 or "\n" in step.inserted + step.removed:
            return False
        if step.kind == "type" and _end_of(last.start, last.inserted) == step.start:
            if last.inserted[-1:].isspace() and not step.inserted.isspace():
                return False
            last.inserted += step.inserted
            return True
        if step.kind == "back" and last.start == (step.start[0], step.start[1] + 1):
            if last.removed[:1].isspace() and not step.removed.isspace():
                return False
            last.start, last.removed = step.start, step.removed + last.removed
            return True
        if step.kind == "ahead" and last.start == step.start:
            last.removed += step.removed
            return True
        return False

    # Type or paste a text over the selection.
    def insert(self, text: str) -> None:
        start, end = self.selection() or (self.cursor, self.cursor)
        self._change("type", start, end, text)

    # Delete the selection, or a letter or word before (-1) or after (1) the cursor.
    def delete(self, by: int, words: bool = False) -> None:
        chosen = self.selection()
        if chosen is not None:
            self._change("cut", *chosen, "")
            return
        # Backspace takes an accent and its letter together, like the arrows.
        other = self.next_spot(self.cursor, by, words)
        self._change("back" if by < 0 else "ahead", min(self.cursor, other), max(self.cursor, other), "")

    # Put a text in the place of another one as one step, wherever the cursor is.
    def replace(self, start: Spot, end: Spot, text: str) -> None:
        self._change("other", start, end, text)
        self._open = False

    # Give some whole lines other words as one step. The selection moves along with the ends of the lines.
    def replace_lines(self, first: int, new: list[str]) -> None:
        last = first + len(new) - 1
        grown = {number: len(line) - len(self.lines[number]) for number, line in enumerate(new, first)}
        ends = [
            None if spot is None else (spot[0], max(0, spot[1] + grown.get(spot[0], 0)) if spot[1] else 0) for spot in (self.cursor, self.anchor)
        ]
        self._change("other", (first, 0), (last, len(self.lines[last])), "\n".join(new))
        self.cursor, self.anchor = self.inside(ends[0]), ends[1] and self.inside(ends[1])
        self._open = False

    # Take over another version of the whole text as one step, and leave the cursor where it was as well as possible.
    def become(self, text: str) -> None:
        lines, here = text.split("\n"), self.cursor
        first = 0
        while first < min(len(lines), len(self.lines)) - 1 and lines[first] == self.lines[first]:
            first += 1
        last = 0
        while last < min(len(lines), len(self.lines)) - 1 - first and lines[-1 - last] == self.lines[-1 - last]:
            last += 1
        end = len(self.lines) - 1 - last
        new = "\n".join(lines[first : len(lines) - last])
        if new != self.between((first, 0), (end, len(self.lines[end]))):
            # A cursor below the change moves with its line.
            moved = len(lines) - len(self.lines) if here[0] > end else 0
            self._change("other", (first, 0), (end, len(self.lines[end])), new)
            self.cursor = self.inside((here[0] + moved, here[1]))
        self._open = False

    # Take the last step back. Say whether there was one.
    def undo(self) -> bool:
        if not self._undo:
            return False
        step = self._undo.pop()
        self._put(step.start, _end_of(step.start, step.inserted), step.removed)
        self.cursor, self.anchor = step.cursor, step.anchor
        self._redo.append(step)
        self._open = False
        return True

    # Make the last step again. Say whether there was one.
    def redo(self) -> bool:
        if not self._redo:
            return False
        step = self._redo.pop()
        self._put(step.start, _end_of(step.start, step.removed), step.inserted)
        self.cursor, self.anchor = _end_of(step.start, step.inserted), None
        self._undo.append(step)
        self._open = False
        return True

    # ---- searching ----

    # Find all places of some words: line, beginning and end. Capital letters count only when some are asked for.
    def find(self, words: str) -> list[tuple[int, int, int]]:
        if self._found[:2] != (self.version, words):
            pattern = re.compile(re.escape(words), re.NOFLAG if words != words.lower() else re.IGNORECASE) if words else None
            found = [
                (number, match.start(), match.end())
                for number, line in enumerate(self.lines if pattern is not None else ())
                for match in pattern.finditer(line)
            ]
            self._found = (self.version, words, found)
        return self._found[2]
