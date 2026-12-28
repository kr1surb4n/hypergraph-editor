# What keys, typed letters and the mouse do while a text is edited. Knows no window; the clipboard is handed in.

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Protocol

from hypergraph_library.arranging import Arranged, CannotArrange
from hypergraph_library.pieces import NoPieces
from hypergraph_library.choosing import content
from hypergraph_library.pieces import language_of
from hypergraph_library.shared_names import Name, names_in
from workspace_shell_dpg.code_colours import lexer_for
from workspace_shell_dpg.colouring import Colouring
from workspace_shell_dpg.drawing import BRIGHT, INDENT, WARN, Box, Color, Words
from workspace_shell_dpg.indenting import CLOSING, after_enter, indent_of, moved, one_step_less, to_next_step, unit_of
from workspace_shell_dpg.piece_list import PieceList, Row
from workspace_shell_dpg.text_buffer import TextBuffer
from workspace_shell_dpg.text_files import NO_LIST, TextFile, may_list
from workspace_shell_dpg.text_view import BAR_W, LEFT, NORMAL_SIZE, TextView
from workspace_shell_dpg.views import MARKDOWN

# The strip in which the searched words stand.
SEARCH_H = 28.0
SEARCH_BOX: Color = (48, 51, 60, 255)

# One turn of the wheel moves so many rows, and one step of the letters is so big.
WHEEL_ROWS = 3
LETTER_STEP = 1.15

HOW_TO_TYPE = "Press Enter to change this row, Ctrl+Enter for a new one"
MAY_NOT = "This file may not be changed. You can read, search and copy."


class Clipboard(Protocol):
    # Give what was copied last.
    def get(self) -> str: ...

    # Keep something for pasting.
    def set(self, text: str) -> None: ...


class TextEditor:
    # Edit one file. Unsaved words from last time are put into it as one step.
    # It is shown as code or as plain text; when nobody says which, its name and its first line decide.
    def __init__(self, file: TextFile, clip: Clipboard, size: float = NORMAL_SIZE, code: bool | None = None):
        self.file = file
        self.clip = clip
        self.buffer = TextBuffer(file.text)
        self.view = TextView(self.buffer, size)
        self.message = "" if file.writable else MAY_NOT
        # The words that are searched, whether the strip for them is open, and where the search began.
        self.words = ""
        self.searching = False
        self._began = (0, 0)
        self._began_row = 0
        # The chosen row on which the mouse went down.
        self._pressed_row: Row | None = None
        self._pulled = False
        # Whether the mouse is pulling a selection or the bar at the side.
        self.dragging = False
        self._pulling = False
        # What the session keeps about drafts and about changes by others.
        self.drafted = 0
        self.next_draft: float | None = None
        self.told: object = None
        # The same text as a nested list, while it is seen that way.
        self.list: PieceList | None = None
        if file.draft is not None and file.draft != file.text:
            self.buffer.become(file.draft)
            self.message = "Here is your unsaved text from last time. Ctrl+S saves it, Ctrl+Z shows the file as it is."
        self.code = False
        self.colours: Colouring | None = None
        # The language, or None when it is not known.
        self._lexer = lexer_for(file.path.name, file.text[:16384])
        self.unit = unit_of(file.path.name, self.buffer.lines)
        known = self._lexer is not None and not file.path.name.lower().endswith(MARKDOWN)
        self.set_code(known if code is None else code)

    # ---- a nested list ----

    # Show the text as a nested list, at the row of the cursor. Say whether that works.
    def show_list(self) -> bool:
        if not may_list(self.file.path):
            self.message = NO_LIST
            return False
        try:
            self.list = PieceList(self.file.path, self.buffer, self.view)
        except NoPieces as reason:
            self.message = str(reason)
            return False
        self.close_search()
        line, column = self.buffer.cursor
        if (line, column) != (0, 0):
            # Room at the beginning of the line belongs to its first word.
            column = max(column, len(indent_of(self.buffer.lines[line])))
            self.list.go_to(sum(len(one) + 1 for one in self.buffer.lines[:line]) + column)
        return True

    # Show the words again, with the cursor at the row that was used last.
    def show_text(self) -> None:
        if not self.finish_row():
            return
        self.close_search()
        shown, self.list = self.list, None
        if shown is not None and shown.current is not None:
            shown.follow()
        if shown is not None and shown.current is not None:
            line = shown.current.piece.line - 1
            begin = self.buffer.text().rfind("\n", 0, shown.current.piece.start) + 1
            self.buffer.go((line, shown.current.piece.start - begin))
        self._moved()

    # Do what a key means in the list. The keys that both looks share come before this.
    def _key_in_list(self, name: str, shift: bool, control: bool) -> None:
        shown = self.list
        if name in ("backspace", "delete"):
            self.take_out()
        elif name in ("up", "down", "pageup", "pagedown"):
            rows = 1 if name in ("up", "down") else max(1, shown.rows_seen - 1)
            shown.move(rows if name in ("down", "pagedown") else -rows, shift)
        elif name in ("home", "end"):
            shown.move(len(shown.seen) if name == "end" else -len(shown.seen), shift)
        elif name == "right":
            shown.go_in()
        elif name == "left":
            shown.go_out()

    # Do something with the list, and say in words when it makes no sense. Say whether it worked.
    def _try(self, action: Callable[[], object]) -> bool:
        if not self._may_change():
            return False
        self.list.follow()
        try:
            action()
        except (CannotArrange, NoPieces) as reason:
            self.message = str(reason)
            return False
        return True

    # Take over a changed text as one step, and choose what is new in it.
    def _take_over(self, new: Arranged) -> None:
        self.list.line = None
        self.buffer.become(new.text)
        self.list.follow()
        self.list.choose_between(new.start, new.end)

    # Begin to type in the row that was used last.
    def change_row(self) -> None:
        if self.finish_row():
            self._try(self.list.type_in_row)

    # Begin to type a new row, below the one that was used last or in it.
    def new_row(self, inside: bool = False) -> None:
        if self.finish_row():
            self._try(lambda: self.list.type_new_row(inside))

    # Keep what was typed in a row. Say no when it cannot be kept; then the line stays open.
    def finish_row(self) -> bool:
        if self.list is None or self.list.line is None:
            return True

        # Put the typed words into the text, unless nothing was typed.
        def keep() -> None:
            new = self.list.typed_text() if self.list.line is not None else None
            if new is not None:
                self._take_over(new)
            self.list.line = None

        return self._try(keep)

    # Enter was typed: take the suggestion that was picked, keep the row, or begin with one.
    def _enter_in_list(self) -> None:
        line = self.list.line
        if line is None:
            self.change_row()
        elif not (line.picked and self.list.take_offered()):
            self.finish_row()

    # Take the chosen rows out. The next row is chosen then.
    def take_out(self) -> None:
        # Change the text and choose what stands there now.
        def act() -> None:
            text, first = self.list.text_without(), min(self.list.chosen)
            self.buffer.become(text)
            self.list.follow()
            self.list.choose_near(first)

        self._try(act)

    # Move the chosen rows "up", "down", "in" or "out".
    def move_rows(self, way: str) -> None:
        if self.finish_row():
            self._try(lambda: self._take_over(self.list.text_moved(way)))

    # The left button went down on the list.
    def _press_list(self, x: float, y: float, shift: bool, control: bool) -> None:
        shown = self.list
        row, line = shown.row_at(y), shown.line
        if line is not None and shown.line_y() <= y < shown.line_y() + shown.row_h:
            line.press(x, self.view.letter_w, shift)
            return
        if not self.finish_row() or row is None:
            return
        # Keeping what was typed may have made new rows.
        row = next((one for one in shown.rows if one.key == row.key), None) or shown.row_at(y)
        if row is None:
            return
        sign = shown.sign_x(row)
        if row.size and sign - 4.0 <= x < sign + INDENT - 2.0:
            shown.fold(row, row.key not in shown.folded)
            return
        if row.number in shown.chosen and not shift and not control:
            # Chosen rows can be pulled. Without pulling this is an ordinary click.
            self._pressed_row = row
            shown.current = row
            self.dragging = True
            return
        shown.choose(row, adding=control, up_to=shift)
        self.dragging = not control

    # Take note of the size of the window.
    def settle(self, width: float, height: float) -> None:
        if self.view.settle(width, height) and self.list is not None:
            self.list.show()

    # Choose everything.
    def select_all(self) -> None:
        if self.list is not None:
            self.list.choose_all()
        else:
            self.buffer.select_all()

    # ---- code or plain text ----

    # Show the text as code, with colours and line numbers, or as plain text.
    def set_code(self, code: bool) -> None:
        self.close()
        self.code = self.view.numbers = code
        if code and self._lexer is not None and self._lexer.aliases:
            self.colours = Colouring(self.buffer, self._lexer.aliases[0])
        self.view.show_cursor()

    # Do what goes on by itself. Say whether to draw again.
    def tick(self) -> bool:
        return self.colours is not None and self.colours.step()

    # End what was started for this text.
    def close(self) -> None:
        if self.colours is not None:
            self.colours.close()
            self.colours = None

    # Say in which language the text is seen, and how it is indented.
    def _about_code(self) -> list[str]:
        if not self.code:
            return []
        step = "tabs" if self.unit == "\t" else f"{len(self.unit)} spaces"
        if self.colours is None:
            return ["no colours for this kind of file", step]
        return [self._lexer.name, step, *([self.colours.problem] if self.colours.problem else [])]

    # Go to a line, counted from 1, or to the row that stands there.
    def go_to_line(self, line: int) -> None:
        if self.list is not None:
            self.list.follow()
            rows = [row for row in self.list.rows if row.piece.line <= line]
            if rows:
                self.list.choose_at(rows[-1].piece.start)
            return
        self.buffer.go((min(line, len(self.buffer.lines)) - 1, 0))
        self.view.show_cursor()

    # List the names under the cursor that other files may share, or those of the chosen row without what is in it.
    def names_here(self) -> list[Name]:
        text, language = self.buffer.text(), language_of(self.file.path) or ""
        if self.list is None:
            line, column = self.buffer.cursor
            place = sum(len(one) + 1 for one in self.buffer.lines[:line]) + column
            return names_in(text, language, place, place)
        self.list.follow()
        row = self.list.current
        if row is None:
            return []
        piece = row.piece
        # The place where the inside begins is not part of the row any more.
        ends = [piece.end, *(first - 1 for first, _last in [piece.spans.get("inside", (piece.end + 1, 0))]), *(one.start - 1 for one in content(piece))]
        return names_in(text, language, piece.start, max(piece.start, min(ends)))

    # Say what stands in the line below the text.
    def status(self) -> str:
        if self.list is not None:
            self.list.follow()
            self.message, self.list.message = self.message or self.list.message, ""
            parts = [self.file.title, *self.list.about(), "unsaved" if self.buffer.changed else "saved"]
            return " · ".join(parts) + (f" — {self.message}" if self.message else "")
        line, column = self.buffer.cursor
        chosen = self.buffer.selected()
        parts = [self.file.title, f"line {line + 1} of {len(self.buffer.lines)}, column {column + 1}"]
        parts += [f"{len(chosen)} selected"] if chosen else []
        parts += ["unsaved" if self.buffer.changed else "saved", *self._about_code()]
        return " · ".join(parts) + (f" — {self.message}" if self.message else "")

    # ---- typing ----

    # Say no when the file may not be changed.
    def _may_change(self) -> bool:
        if not self.file.writable:
            self.message = MAY_NOT
        return self.file.writable

    # Take typed letters, for the search or for the text.
    def type(self, text: str) -> None:
        if not text:
            return
        self.message = ""
        if self.searching:
            # Enter means the next place, and that comes as a key.
            self.words += "".join(sign for sign in text if sign.isprintable())
            self._search_from_beginning()
        elif self.list is not None:
            self.list.follow()
            # Enter and Tab arrive among the letters, so everything happens in the order in which it was typed.
            for part in re.findall(r"\n|\t|[^\n\t]+", text):
                if part == "\n":
                    self._enter_in_list()
                elif self.list.line is None:
                    self.message = self.message or HOW_TO_TYPE
                elif part == "\t":
                    self.list.take_offered()
                else:
                    self.list.line.type(part)
        elif self._may_change():
            # One by one, so that undo goes word by word.
            for sign in text if len(text) < 200 else [text]:
                if not (self.code and self._type_code(sign)):
                    self.buffer.insert(sign)
            self._moved()

    # Give what stands before the cursor in its line.
    def _before(self) -> str:
        line, column = min(self.buffer.selection() or (self.buffer.cursor,))
        return self.buffer.lines[line][:column]

    # Help with the signs that have to do with indenting. Say whether that was done.
    def _type_code(self, sign: str) -> bool:
        before = self._before()
        if sign == "\n":
            self.buffer.insert("\n" + after_enter(before, self.unit, self.file.path.name))
        elif sign == "\t":
            chosen = self.buffer.selection()
            if chosen is not None and chosen[0][0] != chosen[1][0]:
                self.move_lines(1)
            else:
                self.buffer.insert(to_next_step(before, self.unit))
        elif len(sign) == 1 and sign in CLOSING and before and not before.strip() and self.buffer.selection() is None:
            # As the first sign of a line it stands one step further out.
            self._less_before(before)
            self.buffer.insert(sign)
        else:
            return False
        return True

    # Take one step of space away before the cursor.
    def _less_before(self, before: str) -> None:
        line = self.buffer.cursor[0]
        self.buffer.anchor = (line, len(one_step_less(before, self.unit)))
        self.buffer.delete(-1)

    # Move the selected lines, or the one with the cursor, a step in or out.
    def move_lines(self, by: int) -> None:
        start, end = self.buffer.selection() or (self.buffer.cursor, self.buffer.cursor)
        # A line of which nothing is selected stays.
        last = end[0] - 1 if end[1] == 0 and end[0] > start[0] else end[0]
        self.buffer.replace_lines(start[0], [moved(line, self.unit, by) for line in self.buffer.lines[start[0] : last + 1]])

    # Go to the first letter of a line, or to its very beginning when the cursor is there already.
    def _smart_home(self, select: bool) -> bool:
        line, column = self.buffer.cursor
        first = len(indent_of(self.buffer.lines[line]))
        # Further rows of a long line have their own beginning.
        if self.view.row_of((line, column)) != self.view.row_of((line, first)):
            return False
        self.buffer.go((line, first if column != first else 0), select)
        return True

    # Bring the cursor into sight after it moved.
    def _moved(self) -> None:
        self.view.forget_column()
        self.view.show_cursor()

    # ---- keys ----

    # Do what a key means. Give "save" or "close" when that is something for the window.
    def key(self, name: str, shift: bool = False, control: bool = False, alt: bool = False) -> str | None:
        self.message = ""
        if self.list is not None and not self.searching:
            self.list.follow()
            if control and name == "enter":
                self.new_row(inside=shift)
                return None
            if alt and name in ("up", "down", "left", "right"):
                self.move_rows({"right": "in", "left": "out"}.get(name, name))
                return None
            if self.list.line is not None and self._key_in_line(name, shift, control):
                return None
        if name == "escape":
            if not self.searching:
                return "close"
            self.close_search()
        elif name == "f3" or (name == "enter" and self.searching):
            self.search_next(-1 if shift else 1)
        elif control and name == "s":
            return "save"
        elif name in ("f2", "f12"):
            return "rename_name" if name == "f2" else "where_name"
        elif control and name == "f":
            self.open_search()
        elif control and name == "z":
            self.step(redo=shift)
        elif control and name == "y":
            self.step(redo=True)
        elif control and name == "a":
            self.select_all()
        elif control and name == "c":
            self.copy()
        elif control and name == "x":
            self.cut()
        elif control and name == "v":
            self.paste()
        elif name == "backspace" and self.searching:
            self.words = "" if control else self.words[:-1]
            self._search_from_beginning()
        elif self.list is not None:
            self.list.follow()
            self._key_in_list(name, shift, control)
        elif name in ("backspace", "delete"):
            before = self._before()
            if not self._may_change():
                pass
            elif self.code and name == "backspace" and not control and self.buffer.selection() is None and before and not before.strip():
                self._less_before(before)
            else:
                self.buffer.delete(-1 if name == "backspace" else 1, words=control)
            self._moved()
        elif name == "tab" and shift and self.code and not self.searching:
            # Without Shift a tab is typed like a letter.
            if self._may_change():
                self.move_lines(-1)
                self._moved()
        elif name in ("left", "right"):
            self.buffer.move(1 if name == "right" else -1, words=control, select=shift)
            self._moved()
        elif name in ("home", "end"):
            by = 1 if name == "end" else -1
            if control:
                self.buffer.go(self.buffer.end() if by > 0 else (0, 0), shift)
            elif not (self.code and by < 0 and self._smart_home(shift)):
                self.view.move_to_edge(by, shift)
            self._moved()
        elif name in ("up", "down", "pageup", "pagedown"):
            rows = 1 if name in ("up", "down") else max(1, self.view.rows_seen - 1)
            self.view.move_rows(rows if name in ("down", "pagedown") else -rows, shift)
            self.view.show_cursor()
        return None

    # Do what a key means while a row is typed. Say whether it meant something there.
    def _key_in_line(self, name: str, shift: bool, control: bool) -> bool:
        line = self.list.line
        if name == "escape":
            self.list.line = None
        elif control and name in ("c", "x"):
            if line.buffer.selected():
                self.clip.set(line.buffer.selected())
                if name == "x":
                    line.buffer.delete(-1)
        elif control and name == "v":
            line.type(self.clip.get())
        elif control and name in ("s", "f"):
            # These are for the whole file, so the row has to be kept first.
            return not self.finish_row()
        else:
            line.key(name, shift, control)
        return True

    # Take a step back, or make it again.
    def step(self, redo: bool = False) -> None:
        if self.list is not None and self.list.line is not None:
            self.list.line.key("y" if redo else "z", False, True)
            return
        if not (self.buffer.redo() if redo else self.buffer.undo()):
            self.message = f"Nothing to {'redo' if redo else 'undo'}"
        self._moved()

    # Copy the selection. Say whether there was one.
    def copy(self) -> bool:
        if self.list is not None:
            return self._copy_rows()
        chosen = self.buffer.selected()
        if not chosen:
            self.message = "Nothing is selected"
            return False
        # Other programs get the line breaks of the text, not marks.
        self.clip.set(chosen)
        return True

    # Copy the chosen rows, moved to the left edge. Say whether there were any.
    def _copy_rows(self) -> bool:
        self.list.follow()
        words, count = self.list.text(), len(self.list.chosen)
        if not count:
            self.message = "Nothing is chosen. Click a row first."
            return False
        self.clip.set(words)
        self.message = f"Copied {count} row{'s' if count != 1 else ''}"
        return True

    # Copy the selection and take it out.
    def cut(self) -> None:
        if self._may_change() and self.copy():
            if self.list is not None:
                self.take_out()
                return
            self.buffer.delete(-1)
            self._moved()

    # Put in what was copied. In the search only its first line makes sense.
    def paste(self) -> None:
        text = self.clip.get().replace("\r\n", "\n").replace("\r", "\n").replace("\0", "")
        if self.searching:
            self.type(text.split("\n")[0])
        elif self.list is not None:
            if self.finish_row():
                self._try(lambda: self._take_over(self.list.text_with(text)))
        elif text and self._may_change():
            self.buffer.insert(text)
            self._moved()

    # Make the letters bigger or smaller; no steps means the normal size.
    def size_letters(self, by: int) -> None:
        self.view.resize_letters(self.view.size * LETTER_STEP**by if by else NORMAL_SIZE)
        if self.list is not None:
            self.list.show()

    # ---- searching ----

    # Open the strip for the search. A few selected words are what is meant.
    def open_search(self) -> None:
        if self.list is not None:
            self.searching, self.list.above = True, SEARCH_H
            self._began_row = self.list.current.number if self.list.current is not None else 0
            self._search_from_beginning()
            return
        chosen = self.buffer.selection()
        if chosen is not None and chosen[0][0] == chosen[1][0]:
            self.words = self.buffer.selected()
        self._began = chosen[0] if chosen is not None else self.buffer.cursor
        self.searching = True
        self.view.above = SEARCH_H
        self._search_from_beginning()

    # Close the strip, and stay at what was found.
    def close_search(self) -> None:
        self.searching = False
        self.view.above = 0.0
        if self.list is not None:
            self.list.above = 0.0
        self.view.show_cursor()

    # Show the first place at or after where the search began.
    def _search_from_beginning(self) -> None:
        if self.list is not None:
            self.list.follow()
            rows = self.list.find(self.words)
            if rows:
                self.list.show_found(next((number for number in rows if number >= self._began_row), rows[0]))
            return
        self.buffer.go(self._began)
        found = self.buffer.find(self.words)
        if found:
            self._show_found(next((one for one in found if one[:2] >= self._began), found[0]))
        else:
            self._moved()

    # Go to the next or the previous place, and round at the ends.
    def search_next(self, by: int) -> None:
        if self.list is not None:
            self._next_row(by)
            return
        found = self.buffer.find(self.words)
        if not found:
            self.message = f"“{self.words}” is not found" if self.words else "Nothing is searched. Press Ctrl+F."
            return
        chosen = self.buffer.selection()
        here = chosen[0] if chosen is not None else self.buffer.cursor
        if by > 0:
            # A place right at a cursor without a selection was not visited yet.
            ahead = [one for one in found if one[:2] > here or (chosen is None and one[:2] == here)]
            self._show_found(ahead[0] if ahead else found[0])
        else:
            behind = [one for one in found if one[:2] < here]
            self._show_found(behind[-1] if behind else found[-1])
        # Typing more words goes on from here.
        self._began = self.buffer.selection()[0]

    # Go to the next or the previous row with the words, and round at the ends.
    def _next_row(self, by: int) -> None:
        self.list.follow()
        rows = self.list.find(self.words)
        if not rows:
            self.message = f"“{self.words}” is not found" if self.words else "Nothing is searched. Press Ctrl+F."
            return
        here = self.list.current.number if self.list.current is not None else -1
        ahead = [number for number in (rows if by > 0 else rows[::-1]) if (number - here) * by > 0]
        self.list.show_found(ahead[0] if ahead else rows[0 if by > 0 else -1])
        self._began_row = self.list.current.number

    # Select a found place and bring it into sight.
    def _show_found(self, place: tuple[int, int, int]) -> None:
        line, start, end = place
        self.buffer.go((line, start))
        self.buffer.go((line, end), select=True)
        self._moved()

    # Say which of the found places is chosen, and how many there are.
    def _count(self) -> str:
        found = self.list.find(self.words) if self.list is not None else self.buffer.find(self.words)
        if not self.words:
            return ""
        if not found:
            return "not found"
        if self.list is not None:
            here = self.list.current.number if self.list.current is not None else -1
            return f"{found.index(here) + 1} of {len(found)}" if here in found else f"{len(found)} found"
        chosen = self.buffer.selection()
        number = next((number for number, one in enumerate(found, 1) if chosen == ((one[0], one[1]), (one[0], one[2]))), None)
        return f"{number} of {len(found)}" if number is not None else f"{len(found)} found"

    # ---- mouse ----

    # The left button went down: put the cursor there, or take the bar at the side.
    def press(self, x: float, y: float, shift: bool = False, control: bool = False) -> None:
        self.message = ""
        shown = self.list or self.view
        if self.list is not None:
            self.list.follow()
        if y < shown.above:
            return
        if x >= self.view.width - BAR_W - 6.0 and shown.bar() is not None:
            self._pulling = self.dragging = True
            shown.pull_bar(y)
            return
        if self.list is not None:
            self._press_list(x, y, shift, control)
            return
        number = self.view.number_at(x, y)
        if number is not None:
            # A click on a line number takes the whole line.
            self.buffer.go((number, 0), shift)
            self.buffer.go((number + 1, 0) if number + 1 < len(self.buffer.lines) else self.buffer.end(), select=True)
            self.view.forget_column()
            return
        self.buffer.go(self.view.spot_at(x, y), shift)
        self.view.forget_column()
        self.dragging = True

    # The pointer moved while the button was down.
    def drag(self, x: float, y: float) -> None:
        if not self.dragging:
            return
        shown = self.list or self.view
        if self._pulling:
            shown.pull_bar(y)
            return
        # Beyond the edge the text moves along.
        if y < shown.above or y > self.view.height:
            shown.scroll(-1 if y < shown.above else 1)
        if self._pressed_row is not None:
            if self.list.row_at(y) is not self._pressed_row and self._may_change():
                self._pulled = True
            if self._pulled:
                self.list.aim(y)
            return
        if self.list is not None:
            row = self.list.row_at(max(shown.above + 7.0, min(y, self.view.height - 3.0)))
            if row is not None and row is not self.list.current:
                self.list.choose(row, up_to=True)
            return
        spot = self.view.spot_at(x, y)
        if spot != self.buffer.cursor:
            self.buffer.go(spot, select=True)

    # The button went up.
    def release(self) -> None:
        row, pulled = self._pressed_row, self._pulled
        self._pressed_row, self._pulled = None, False
        self.dragging = self._pulling = False
        if self.list is None or row is None:
            return
        if not pulled:
            self.list.choose(row)
        elif self.list.target is not None:
            self._try(lambda: self._take_over(self.list.text_dropped()))

    # Two quick clicks take a word. In the list they fold a row or unfold it.
    def double_click(self, x: float, y: float) -> None:
        if self.list is not None:
            row = self.list.row_at(y)
            if row is not None and not self._pulling and x >= self.list.sign_x(row) + INDENT - 2.0:
                self.list.fold(row, row.key not in self.list.folded)
            # The button is still down, and chosen rows may be pulled now.
            return
        if y >= self.view.above and not self._pulling:
            self.buffer.select_word(self.view.spot_at(x, y))
        self.release()

    # The wheel was turned.
    def wheel(self, up: bool) -> None:
        (self.list or self.view).scroll(-WHEEL_ROWS if up else WHEEL_ROWS)

    # ---- drawing ----

    # Draw the text and, when it is open, the search.
    def draw(self) -> list:
        if self.list is not None:
            self.list.follow()
            self.message, self.list.message = self.message or self.list.message, ""
            ops = self.list.draw(set(self.list.find(self.words)) if self.searching else set())
        else:
            ops = self.view.draw(self.buffer.find(self.words) if self.searching else [], self.colours.lines if self.colours is not None else None)
        if self.searching:
            count = self._count()
            ops.append(Box(0.0, 0.0, self.view.width, SEARCH_H, SEARCH_BOX, SEARCH_BOX))
            ops.append(Words(LEFT, 5.0, f"Find: {self.words}▏  {count}", NORMAL_SIZE, WARN if count == "not found" else BRIGHT))
        return ops
