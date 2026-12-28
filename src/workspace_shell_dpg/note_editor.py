# Writing in a note, directly on its card: lists that go on, bold words, boxes to tick. Knows no window.

from __future__ import annotations

import re
import time
from pathlib import Path

from workspace_shell_dpg.drawing import BODY_SIZE
from workspace_shell_dpg.indenting import indent_of, moved
from workspace_shell_dpg.note_lines import Beginning, beginning_of, states_of
from workspace_shell_dpg.note_view import NoteView
from workspace_shell_dpg.persistence import SIDECAR_DIR
from workspace_shell_dpg.scene import SceneCard
from workspace_shell_dpg.text_buffer import Spot
from workspace_shell_dpg.text_editor import Clipboard, TextEditor
from workspace_shell_dpg.text_files import TextFile

# So long after a click signs stay hidden, in seconds, or the words would move away before a second click.
WAIT_AFTER_CLICK = 0.4

# The signs around words.
_MARKS = {"bold": "**", "italic": "*", "strike": "~~", "mono": "`"}
# Words that have a sign already, for each sign.
_MARKED = {
    "**": re.compile(r"\*\*(?=\S)(?P<words>.+?)(?<=\S)\*\*(?!\*)"),
    "*": re.compile(r"(?<!\*)(?P<sign>\*|\*{3})(?=[^\s*])(?P<words>[^*]+?)(?<=\S)(?P=sign)(?!\*)"),
    "~~": re.compile(r"~~(?=\S)(?P<words>.+?)(?<=\S)~~"),
    "`": re.compile(r"(?<!`)`(?P<words>[^`]+)`(?!`)"),
}
# The kinds of beginnings that a button gives to lines.
_BEGINNINGS = ("heading", "list", "numbers", "tasks", "quote")
_KEYS = {"b": "bold", "i": "italic", "k": "link"}
_ADDRESS = re.compile(r"(?:https?://|mailto:|www\.)\S+$")


# Name the place under which the unsaved words of a note are kept.
def note_place(folder: Path, placement_id: str) -> Path:
    return folder / SIDECAR_DIR / f"note {placement_id}"


# Say whether signs at both sides of some words contain a mark.
def _has(sign: str, before: str, after: str) -> bool:
    if sign == "*":
        # One star or three; two are bold.
        return before.count("*") % 2 == 1 and after.count("*") % 2 == 1
    return sign in before and sign in after


class NoteEditor(TextEditor):
    # Write in one note. Unsaved words from last time are put into it as one step.
    def __init__(self, card: SceneCard, folder: Path, clip: Clipboard, draft: str | None = None):
        file = TextFile(note_place(folder, card.placement_id), card.note_text, card=card.placement_id, draft=draft)
        super().__init__(file, clip, code=False)
        self.card = card
        # What the note said when the writing began.
        self.began_with = card.note_text
        self.view = NoteView(self.buffer, BODY_SIZE)
        if self.buffer.changed:
            self.message = "Here are your unsaved words from last time. Ctrl+Z shows the note as it was."
        # Where the words and the card are on the screen: corner and zoom, and a box. The drawing says it.
        self.place: tuple[float, float, float] | None = None
        self.frame: tuple[float, float, float, float] | None = None
        # When the signs at the cursor may show after a click.
        self._show_at: float | None = None

    # Say what stands in the line at the bottom.
    def status(self) -> str:
        chosen = self.buffer.selected()
        parts = ["Writing a note", *([f"{len(chosen)} selected"] if chosen else []), "unsaved" if self.buffer.changed else "saved"]
        return " · ".join([*parts, "Esc or a click beside the card ends it"]) + (f" — {self.message}" if self.message else "")

    # ---- places ----

    # Turn a point of the canvas window into one of the note.
    def from_screen(self, x: float, y: float) -> tuple[float, float]:
        left, top, zoom = self.place or (0.0, 0.0, 1.0)
        return ((x - left) / zoom, (y - top) / zoom)

    # Say where a place of the note is in the canvas window, or None when it is out of sight.
    def on_screen(self, spot: Spot) -> tuple[float, float] | None:
        found = self.view.place_of(spot)
        if found is None or self.place is None:
            return None
        left, top, zoom = self.place
        return (left + found[0] * zoom, top + found[1] * zoom)

    # Say whether a point of the canvas window is on the card.
    def covers(self, x: float, y: float) -> bool:
        return self.frame is not None and self.frame[0] <= x <= self.frame[2] and self.frame[1] <= y <= self.frame[3]

    # Show the signs at the cursor. While something is selected they stay hidden.
    def reveal(self) -> None:
        self._show_at = None
        self.view.opened = self.buffer.cursor if self.buffer.selection() is None else None

    # Bring the cursor into sight after it moved.
    def _moved(self) -> None:
        self.reveal()
        super()._moved()

    # Do what goes on by itself. Say whether to draw again.
    def tick(self) -> bool:
        if self._show_at is None or self.dragging or time.monotonic() < self._show_at:
            return False
        self.reveal()
        return True

    # ---- typing ----

    # Take typed letters.
    def type(self, text: str) -> None:
        if not text:
            return
        self.message = ""
        for sign in text if len(text) < 200 else [text]:
            if sign == "\n":
                self._enter()
            elif sign == "\t":
                self._step_lines(1)
            else:
                self.buffer.insert(sign)
        self._moved()

    # Say how the line with the cursor begins. Code has no such beginnings.
    def _begins(self, line: int) -> Beginning:
        return beginning_of(self.buffer.lines[line]) if self._is_text(line) else Beginning()

    # Say whether a line is Markdown and not code.
    def _is_text(self, line: int) -> bool:
        return states_of(self.buffer.lines[: line + 1])[line] == "text"

    # Begin a new line. Lists and quotes go on, and an empty item ends them.
    def _enter(self) -> None:
        start, end = self.buffer.selection() or (self.buffer.cursor, self.buffer.cursor)
        line, column = start
        text, begins = self.buffer.lines[line], self._begins(line)
        if not self._is_text(line):
            self.buffer.insert("\n" + indent_of(text[:column]))
            return
        if begins.kind in ("", "heading") or column < begins.end:
            self.buffer.insert("\n")
            return
        if start == end and not text[begins.end :].strip():
            self._less_beginning(line, begins)
            return
        if begins.kind == "quote":
            self.buffer.insert("\n" + text[: begins.end])
            return
        if begins.kind != "numbers":
            self.buffer.insert(f"\n{begins.space}{begins.mark} " + ("[ ] " if begins.kind == "tasks" else ""))
            return
        # The items below count on, in the same step.
        new, last = f"{begins.space}{begins.number + 1}{begins.mark[-1]} ", end[0]
        below = self.buffer.lines[end[0]][end[1] :]
        for number, counted in self._items_after(end[0], begins):
            below += "\n" + "\n".join([*self.buffer.lines[last + 1 : number], counted])
            last = number
        stop = (last, len(self.buffer.lines[last]))
        self.buffer.replace(start, stop, f"\n{new}{below}")
        self.buffer.go((line + 1, len(new)))

    # Give the items that follow in a numbered list, each with its number one higher.
    def _items_after(self, line: int, begins: Beginning) -> list[tuple[int, str]]:
        found, wanted = [], begins.number + 1
        for number in range(line + 1, len(self.buffer.lines)):
            text = self.buffer.lines[number]
            this = beginning_of(text)
            if this.kind == "numbers" and this.space == begins.space and this.number == wanted:
                wanted += 1
                found.append((number, f"{this.space}{wanted}{this.mark[-1]}{text[len(this.space) + len(this.mark) :]}"))
            elif not text.strip() or len(indent_of(text)) <= len(begins.space):
                break
        return found

    # Take the beginning of a line away. An inner item first goes one level out.
    def _less_beginning(self, line: int, begins: Beginning) -> None:
        text = self.buffer.lines[line]
        self.buffer.replace_lines(line, [moved(text, "  ", -1) if begins.space else text[begins.end :]])

    # Give the numbers of the lines that are selected, or of the one with the cursor.
    def _lines(self) -> range:
        start, end = self.buffer.selection() or (self.buffer.cursor, self.buffer.cursor)
        # A line of which nothing is selected stays.
        return range(start[0], end[0] + (0 if end[1] == 0 and end[0] > start[0] else 1))

    # Move items a level in or out. In other lines Tab makes some space.
    def _step_lines(self, by: int) -> None:
        lines = self._lines()
        first = self._begins(lines[0])
        if first.space or first.mark or len(lines) > 1 or by < 0:
            # What belongs to a number begins below its words.
            unit = "   " if first.kind == "numbers" else "  "
            self.buffer.replace_lines(lines[0], [moved(self.buffer.lines[line], unit, by) for line in lines])
        else:
            self.buffer.insert("    ")

    # ---- keys ----

    # Do what a key means. Give "save" or "close" when that is something for the window.
    def key(self, name: str, shift: bool = False, control: bool = False) -> str | None:
        line, column = self.buffer.cursor
        chosen, begins = self.buffer.selection(), self._begins(line)
        if name == "f3" or (control and name == "f"):
            # A note is short enough to be read.
            return None
        if control and name in _KEYS:
            self.do(_KEYS[name])
            return None
        wanted = None
        if name == "tab":
            if shift:
                self._step_lines(-1)
        elif name == "backspace" and not control and chosen is None and column == begins.end > 0:
            self._less_beginning(line, begins)
        elif name == "home" and not control and column > begins.end > 0 and self.view.in_first_row(self.buffer.cursor):
            self.buffer.go((line, begins.end), shift)
        else:
            wanted = super().key(name, shift, control)
        if name not in ("up", "down", "pageup", "pagedown"):
            self.view.forget_column()
        self.reveal()
        self.view.show_cursor()
        return wanted

    # Do what a button or a menu entry says.
    def do(self, what: str) -> None:
        self.message = ""
        if what in _BEGINNINGS:
            self._begin(what)
        elif what == "link":
            self._link()
        elif what == "mono" and len(self._lines()) > 1:
            lines = self._lines()
            inside = [self.buffer.lines[line] for line in lines]
            self.buffer.replace((lines[0], 0), (lines[-1], len(inside[-1])), "\n".join(["```", *inside, "```"]))
        else:
            self._mark(_MARKS[what])
        self._moved()

    # Give the lines another beginning, or take it away when all have it. Headings go through their first three sizes.
    def _begin(self, what: str) -> None:
        lines, alone = self._lines(), self.buffer.selection() is None
        old = {line: beginning_of(self.buffer.lines[line]) for line in lines if len(lines) == 1 or self.buffer.lines[line].strip()}
        if not old:
            return
        size = (next(iter(old.values())).number + 1) % 4 if next(iter(old.values())).kind == "heading" else 1
        off = size == 0 if what == "heading" else all(begins.kind == what for begins in old.values())
        new = []
        for line in lines:
            text = self.buffer.lines[line]
            if line in old:
                number = len([one for one in old if one < line]) + 1
                sign = {"heading": "#" * size, "list": "-", "numbers": f"{number}.", "tasks": "- [ ]", "quote": ">"}[what]
                space = old[line].space if what in ("list", "numbers", "tasks") else ""
                text = text[old[line].end :] if off else f"{space}{sign} {text[old[line].end :]}"
            new.append(text)
        self.buffer.replace_lines(lines[0], new)
        if alone:
            # The cursor belongs to the words.
            line, column = self.buffer.cursor
            self.buffer.go((line, max(column, beginning_of(self.buffer.lines[line]).end)))

    # Give the words at the cursor: all that share the sign already, or one word, or nothing.
    def _words_here(self, sign: str) -> tuple[int, int, int]:
        line, column = self.buffer.cursor
        text = self.buffer.lines[line]
        for pattern in (_MARKED[sign], re.compile(r"[*~`]*(?P<words>\w+)[*~`]*")):
            for one in pattern.finditer(text):
                if one.start() <= column <= one.end():
                    return self._without_signs(line, *one.span("words"))
        return (line, column, column)

    # Leave out the signs at both ends of some words.
    def _without_signs(self, line: int, start: int, end: int) -> tuple[int, int, int]:
        text = self.buffer.lines[line]
        while start < end and text[start] in "*~`":
            start += 1
        while start < end and text[end - 1] in "*~`":
            end -= 1
        return (line, start, end)

    # Give the parts of the text that get a sign: the selected words of each line, or the words at the cursor.
    def _parts(self, sign: str) -> list[tuple[int, int, int]]:
        chosen = self.buffer.selection()
        if chosen is None:
            return [self._words_here(sign)]
        (first, left), (last, right) = chosen
        parts = []
        for line in range(first, last + 1):
            text = self.buffer.lines[line]
            start = max(left if line == first else 0, beginning_of(text).end)
            end = right if line == last else len(text)
            # Signs do not work beside a space.
            while start < end and text[start].isspace():
                start += 1
            while start < end and text[end - 1].isspace():
                end -= 1
            # Signs that were selected too count as signs around the words.
            part = self._without_signs(line, start, end)
            if part[1] < part[2]:
                parts.append(part)
        return parts

    # Put a sign around words, or take it away when all of them have it.
    def _mark(self, sign: str) -> None:
        parts, chosen, column = self._parts(sign), self.buffer.selection(), self.buffer.cursor[1]
        around = {}
        for line, start, end in parts:
            text = self.buffer.lines[line]
            around[line] = (re.search(r"[*~`]*$", text[:start])[0], re.match(r"[*~`]*", text[end:])[0])
        if not parts:
            return
        off = all(_has(sign, *signs) for signs in around.values())
        new, places = list(self.buffer.lines[parts[0][0] : parts[-1][0] + 1]), []
        for line, start, end in parts:
            text, (before, after) = self.buffer.lines[line], around[line]
            head, words, tail = text[: start - len(before)], text[start:end], text[end + len(after) :]
            if off:
                place = before.rindex(sign)
                before, after = before[:place] + before[place + len(sign) :], after.replace(sign, "", 1)
            elif not _has(sign, before, after):
                # Inside of code signs mean nothing, so they go around it.
                before, after = (sign + before, after + sign) if "`" in before else (before + sign, sign + after)
            new[line - parts[0][0]] = head + before + words + after + tail
            places.append((line, len(head + before), len(head + before + words)))
        self.buffer.replace((parts[0][0], 0), (parts[-1][0], len(self.buffer.lines[parts[-1][0]])), "\n".join(new))
        if chosen is None:
            line, start, end = places[0]
            self.buffer.go((line, max(start, min(end, start + column - parts[0][1]))))
        else:
            self.buffer.go(places[0][:2])
            self.buffer.go((places[-1][0], places[-1][2]), select=True)

    # Make a link of the selected words. The cursor goes to where something is missing.
    def _link(self) -> None:
        chosen, words = self.buffer.selection(), self.buffer.selected()
        if "\n" in words:
            self.message = "Select words in one line for a link"
            return
        line, column = chosen[0] if chosen is not None else self.buffer.cursor
        is_address = _ADDRESS.match(words) is not None
        self.buffer.insert(f"[]({words})" if is_address else f"[{words}]()")
        self.buffer.go((line, column + 1 if is_address or not words else column + len(words) + 3))

    # ---- mouse ----

    # Put the cursor at a point of the canvas window, when the writing begins there.
    def put_cursor(self, x: float, y: float) -> None:
        self.buffer.go(self.view.spot_at(*self.from_screen(x, y)))
        self._show_at = time.monotonic() + WAIT_AFTER_CLICK

    # The left button went down: tick a box, or put the cursor there.
    def press(self, x: float, y: float, shift: bool = False) -> None:
        self.message, self._show_at = "", None
        x, y = x, max(0.0, y)
        row = self.view.row_at(y)
        begins = row.styled.begins
        in_row = y <= row.y - self.view.rows()[self.view.top].y + row.h
        if begins.kind == "tasks" and not row.styled.opened and row.start == 0 and in_row and row.edges[0] <= x < row.edges[begins.end] - 2.0:
            cursor = self.buffer.cursor
            self.buffer.replace((row.line, begins.tick), (row.line, begins.tick + 1), " " if begins.done else "x")
            self.buffer.go(cursor)
            return
        super().press(x, y, shift)

    # The button went up.
    def release(self) -> None:
        if self.dragging:
            self._show_at = time.monotonic() + WAIT_AFTER_CLICK
        super().release()
