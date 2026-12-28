# What keys, typed letters and the mouse do while a text is edited. Knows no window; the clipboard is handed in.

from __future__ import annotations

from typing import Protocol

from workspace_shell_dpg.drawing import BRIGHT, WARN, Box, Color, Words
from workspace_shell_dpg.text_buffer import TextBuffer
from workspace_shell_dpg.text_files import TextFile
from workspace_shell_dpg.text_view import BAR_W, LEFT, NORMAL_SIZE, TextView

# The strip in which the searched words stand.
SEARCH_H = 28.0
SEARCH_BOX: Color = (48, 51, 60, 255)

# One turn of the wheel moves so many rows, and one step of the letters is so big.
WHEEL_ROWS = 3
LETTER_STEP = 1.15

MAY_NOT = "This file may not be changed. You can read, search and copy."


class Clipboard(Protocol):
    # Give what was copied last.
    def get(self) -> str: ...

    # Keep something for pasting.
    def set(self, text: str) -> None: ...


class TextEditor:
    # Edit one file. Unsaved words from last time are put into it as one step.
    def __init__(self, file: TextFile, clip: Clipboard, size: float = NORMAL_SIZE):
        self.file = file
        self.clip = clip
        self.buffer = TextBuffer(file.text)
        self.view = TextView(self.buffer, size)
        self.message = "" if file.writable else MAY_NOT
        # The words that are searched, whether the strip for them is open, and where the search began.
        self.words = ""
        self.searching = False
        self._began = (0, 0)
        # Whether the mouse is pulling a selection or the bar at the side.
        self.dragging = False
        self._pulling = False
        # What the session keeps about drafts and about changes by others.
        self.drafted = 0
        self.next_draft: float | None = None
        self.told: object = None
        if file.draft is not None and file.draft != file.text:
            self.buffer.become(file.draft)
            self.message = "Here is your unsaved text from last time. Ctrl+S saves it, Ctrl+Z shows the file as it is."

    # Say what stands in the line below the text.
    def status(self) -> str:
        line, column = self.buffer.cursor
        chosen = self.buffer.selected()
        parts = [self.file.path.name, f"line {line + 1} of {len(self.buffer.lines)}, column {column + 1}"]
        parts += [f"{len(chosen)} selected"] if chosen else []
        parts += ["unsaved" if self.buffer.changed else "saved"]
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
        elif self._may_change():
            # One by one, so that undo goes word by word.
            for sign in text if len(text) < 200 else [text]:
                self.buffer.insert(sign)
            self._moved()

    # Bring the cursor into sight after it moved.
    def _moved(self) -> None:
        self.view.forget_column()
        self.view.show_cursor()

    # ---- keys ----

    # Do what a key means. Give "save" or "close" when that is something for the window.
    def key(self, name: str, shift: bool = False, control: bool = False) -> str | None:
        self.message = ""
        if name == "escape":
            if not self.searching:
                return "close"
            self.close_search()
        elif name == "f3" or (name == "enter" and self.searching):
            self.search_next(-1 if shift else 1)
        elif control and name == "s":
            return "save"
        elif control and name == "f":
            self.open_search()
        elif control and name == "z":
            self.step(redo=shift)
        elif control and name == "y":
            self.step(redo=True)
        elif control and name == "a":
            self.buffer.select_all()
        elif control and name == "c":
            self.copy()
        elif control and name == "x":
            self.cut()
        elif control and name == "v":
            self.paste()
        elif name == "backspace" and self.searching:
            self.words = "" if control else self.words[:-1]
            self._search_from_beginning()
        elif name in ("backspace", "delete"):
            if self._may_change():
                self.buffer.delete(-1 if name == "backspace" else 1, words=control)
                self._moved()
        elif name in ("left", "right"):
            self.buffer.move(1 if name == "right" else -1, words=control, select=shift)
            self._moved()
        elif name in ("home", "end"):
            by = 1 if name == "end" else -1
            if control:
                self.buffer.go(self.buffer.end() if by > 0 else (0, 0), shift)
            else:
                self.view.move_to_edge(by, shift)
            self._moved()
        elif name in ("up", "down", "pageup", "pagedown"):
            rows = 1 if name in ("up", "down") else max(1, self.view.rows_seen - 1)
            self.view.move_rows(rows if name in ("down", "pagedown") else -rows, shift)
            self.view.show_cursor()
        return None

    # Take a step back, or make it again.
    def step(self, redo: bool = False) -> None:
        if not (self.buffer.redo() if redo else self.buffer.undo()):
            self.message = f"Nothing to {'redo' if redo else 'undo'}"
        self._moved()

    # Copy the selection. Say whether there was one.
    def copy(self) -> bool:
        chosen = self.buffer.selected()
        if not chosen:
            self.message = "Nothing is selected"
            return False
        # Other programs get the line breaks of the text, not marks.
        self.clip.set(chosen)
        return True

    # Copy the selection and take it out.
    def cut(self) -> None:
        if self._may_change() and self.copy():
            self.buffer.delete(-1)
            self._moved()

    # Put in what was copied. In the search only its first line makes sense.
    def paste(self) -> None:
        text = self.clip.get().replace("\r\n", "\n").replace("\r", "\n").replace("\0", "")
        if self.searching:
            self.type(text.split("\n")[0])
        elif text and self._may_change():
            self.buffer.insert(text)
            self._moved()

    # Make the letters bigger or smaller; no steps means the normal size.
    def size_letters(self, by: int) -> None:
        self.view.resize_letters(self.view.size * LETTER_STEP**by if by else NORMAL_SIZE)

    # ---- searching ----

    # Open the strip for the search. A few selected words are what is meant.
    def open_search(self) -> None:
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
        self.view.show_cursor()

    # Show the first place at or after where the search began.
    def _search_from_beginning(self) -> None:
        self.buffer.go(self._began)
        found = self.buffer.find(self.words)
        if found:
            self._show_found(next((one for one in found if one[:2] >= self._began), found[0]))
        else:
            self._moved()

    # Go to the next or the previous place, and round at the ends.
    def search_next(self, by: int) -> None:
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

    # Select a found place and bring it into sight.
    def _show_found(self, place: tuple[int, int, int]) -> None:
        line, start, end = place
        self.buffer.go((line, start))
        self.buffer.go((line, end), select=True)
        self._moved()

    # Say which of the found places is chosen, and how many there are.
    def _count(self) -> str:
        found = self.buffer.find(self.words)
        if not self.words:
            return ""
        if not found:
            return "not found"
        chosen = self.buffer.selection()
        number = next((number for number, one in enumerate(found, 1) if chosen == ((one[0], one[1]), (one[0], one[2]))), None)
        return f"{number} of {len(found)}" if number is not None else f"{len(found)} found"

    # ---- mouse ----

    # The left button went down: put the cursor there, or take the bar at the side.
    def press(self, x: float, y: float, shift: bool = False) -> None:
        self.message = ""
        if y < self.view.above:
            return
        if x >= self.view.width - BAR_W - 6.0 and self.view.bar() is not None:
            self._pulling = self.dragging = True
            self.view.pull_bar(y)
            return
        self.buffer.go(self.view.spot_at(x, y), shift)
        self.view.forget_column()
        self.dragging = True

    # The pointer moved while the button was down.
    def drag(self, x: float, y: float) -> None:
        if not self.dragging:
            return
        if self._pulling:
            self.view.pull_bar(y)
            return
        # Beyond the edge the text moves along.
        if y < self.view.above or y > self.view.height:
            self.view.scroll(-1 if y < self.view.above else 1)
        spot = self.view.spot_at(x, y)
        if spot != self.buffer.cursor:
            self.buffer.go(spot, select=True)

    # The button went up.
    def release(self) -> None:
        self.dragging = self._pulling = False

    # Two quick clicks take a word.
    def double_click(self, x: float, y: float) -> None:
        if y >= self.view.above and not self._pulling:
            self.buffer.select_word(self.view.spot_at(x, y))
        self.release()

    # The wheel was turned.
    def wheel(self, up: bool) -> None:
        self.view.scroll(-WHEEL_ROWS if up else WHEEL_ROWS)

    # ---- drawing ----

    # Draw the text and, when it is open, the search.
    def draw(self) -> list:
        ops = self.view.draw(self.buffer.find(self.words) if self.searching else [])
        if self.searching:
            count = self._count()
            ops.append(Box(0.0, 0.0, self.view.width, SEARCH_H, SEARCH_BOX, SEARCH_BOX))
            ops.append(Words(LEFT, 5.0, f"Find: {self.words}▏  {count}", NORMAL_SIZE, WARN if count == "not found" else BRIGHT))
        return ops
