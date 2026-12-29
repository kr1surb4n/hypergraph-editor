# Popup windows: menus, text questions and information.

from __future__ import annotations

from pathlib import Path
from typing import Callable

import dearpygui.dearpygui as dpg

from workspace_core.representations import ActionDescriptor
from workspace_shell_dpg.menu import MenuModel

MENU = "popup_menu"
DIALOG = "popup_dialog"
FILE_PICKER = "popup_file_picker"
ANSWER = "popup_answer"
PROBLEM = "popup_problem"
BOX = "popup_box"


# Widths of a menu and of the step its sub-entries are moved in.
MENU_W = 230
MENU_INDENT = 12
# How high one entry of a menu is, and the lists that are closed at first.
MENU_ROW = 27
CLOSED = {"color", "letters", "level", "open_with", "align", "draw_line", "draw_fill"}


class Dialogs:
    # Make entries that cannot be used look that way.
    def __init__(self) -> None:
        # What Enter does while a list is open.
        self._enter: Callable[[], None] | None = None
        with dpg.theme() as self._theme, dpg.theme_component(dpg.mvButton, enabled_state=False):
            dpg.add_theme_color(dpg.mvThemeCol_Text, (110, 114, 124))
            # A button that does nothing must not light up under the pointer either.
            for part in (dpg.mvThemeCol_Button, dpg.mvThemeCol_ButtonHovered, dpg.mvThemeCol_ButtonActive):
                dpg.add_theme_color(part, (40, 40, 43))

    # Say whether a dialog has the user's attention, so canvas keys must wait.
    @property
    def open(self) -> bool:
        return dpg.does_item_exist(DIALOG) or dpg.does_item_exist(FILE_PICKER)

    # Close one popup if it is there.
    def _close(self, tag: str) -> None:
        if dpg.does_item_exist(tag):
            dpg.delete_item(tag)

    # Say whether a menu is open.
    @property
    def menu_open(self) -> bool:
        return dpg.does_item_exist(MENU)

    # Close the menu.
    def close_menu(self) -> None:
        self._close(MENU)

    # The Enter key was pressed. Say whether a list took it.
    def enter(self) -> bool:
        if self._enter is None:
            return False
        self._enter()
        return True

    # Close whatever dialog is open.
    def close_dialog(self) -> None:
        self._enter = None
        self._close(FILE_PICKER)
        self._close(DIALOG)

    # Find a place near the pointer where a popup of this size fits on the window.
    def _place(self, width: float, height: float) -> tuple[int, int]:
        x, y = dpg.get_mouse_pos(local=False)
        return (
            int(max(0, min(x, dpg.get_viewport_client_width() - width))),
            int(max(0, min(y, dpg.get_viewport_client_height() - height))),
        )

    # Show a menu at the pointer and report the chosen action.
    def show_menu(self, menu: MenuModel, choose: Callable[[ActionDescriptor], None]) -> None:
        self.close_menu()

        # Add one entry as a button that closes the menu and runs its action.
        def add(item, indent: int = 0) -> None:
            # Close the menu and run the entry.
            def chosen() -> None:
                self.close_menu()
                choose(item.action)

            mark = "• " if item.checked else ""
            dpg.add_button(label=mark + item.label, enabled=item.enabled, callback=chosen, width=MENU_W - indent, indent=indent)

        # Lists that are not wanted often stay closed until somebody opens them, so that the menu stays short.
        def add_closed(item) -> None:
            # Open or close the list below its entry, and keep the menu inside the window.
            def turn() -> None:
                opened = not dpg.is_item_shown(below)
                dpg.configure_item(below, show=opened)
                left, top = dpg.get_item_pos(MENU)
                high = dpg.get_item_rect_size(MENU)[1] + len(item.items) * MENU_ROW
                dpg.set_item_pos(MENU, [left, max(0, min(top, dpg.get_viewport_client_height() - high))] if opened else [left, top])

            dpg.add_button(label=f"{item.label} …", callback=turn, width=MENU_W)
            with dpg.group(show=False) as below:
                for sub in item.items:
                    add(sub, indent=MENU_INDENT)

        rows = sum(1 + sum(1 + len(item.items) * (item.id not in CLOSED) for item in section.items) for section in menu.sections)
        # A menu that is higher than the window scrolls.
        most = max(100, dpg.get_viewport_client_height())
        place = self._place(MENU_W + 20, rows * MENU_ROW + 16)
        with dpg.window(
            tag=MENU, no_title_bar=True, no_resize=True, no_move=True, autosize=True, pos=place, max_size=(MENU_W + 40, most)
        ):
            for section in menu.sections:
                dpg.add_text(section.label, color=(150, 156, 170))
                for item in section.items:
                    if item.id in CLOSED:
                        add_closed(item)
                        continue
                    # An entry with sub-entries is a heading followed by its choices.
                    if item.items:
                        dpg.add_text(item.label)
                        for sub in item.items:
                            add(sub, indent=MENU_INDENT)
                    else:
                        add(item)
        dpg.bind_item_theme(MENU, self._theme)

    # Show some lines and a button to close them.
    def show_text(self, title: str, lines: list[str]) -> None:
        self.close_dialog()
        with dpg.window(tag=DIALOG, label=title, no_collapse=True, autosize=True, pos=self._place(420, 60 + 24 * len(lines)), on_close=self.close_dialog):
            for line in lines:
                dpg.add_text(line, wrap=560)
            dpg.add_button(label="Close", callback=lambda: self.close_dialog())

    # Ask before something serious. Only the named buttons do something; everything else means no.
    def ask_sure(
        self, title: str, lines: list[str], yes: str, accept: Callable[[], None], no: str = "Cancel", other: tuple[str, Callable[[], None]] | None = None
    ) -> None:
        self.close_dialog()

        # Close the question and go ahead.
        def go() -> None:
            self.close_dialog()
            accept()

        # Close the question and do the other thing.
        def go_other() -> None:
            self.close_dialog()
            other[1]()

        width, height = 520, 80 + 40 * len(lines)
        with dpg.window(tag=DIALOG, label=title, modal=True, no_close=True, no_collapse=True, width=width, height=height, pos=self._place(width, height)):
            for line in lines:
                dpg.add_text(line, wrap=500)
            with dpg.group(horizontal=True):
                dpg.add_button(label=no, callback=lambda: self.close_dialog())
                if other is not None:
                    dpg.add_button(label=other[0], callback=go_other)
                dpg.add_button(label=yes, callback=go)

    # Ask for a text. The keyboard is ready at once; a single line is also accepted with Enter.
    def ask_text(
        self,
        title: str,
        initial: str,
        accept: Callable[..., None],
        multiline: bool = False,
        browse_from: Path | None = None,
        browsed: Callable[[str], str] | None = None,
        suggestions: list[str] | None = None,
        yes: str = "Save",
        problem_with: Callable[[str], str | None] | None = None,
        box: tuple[str, bool] | None = None,
    ) -> None:
        self.close_dialog()

        # Take a suggested answer as it is.
        def take(_sender, _data, words: str) -> None:
            self.close_dialog()
            accept(words)

        # Hand over the answer and close.
        def save() -> None:
            text = dpg.get_value(ANSWER)
            # A mistake is said here, so that nothing has to be typed again.
            problem = problem_with(text) if problem_with is not None else None
            if problem is not None:
                dpg.configure_item(PROBLEM, default_value=problem, show=True)
                # Enter leaves the field, so go back into it.
                dpg.focus_item(ANSWER)
                return
            # With a box to tick, the answer has two parts.
            answer = (text,) if box is None else (text, dpg.get_value(BOX))
            self.close_dialog()
            accept(*answer)

        # Open a folder picker that fills in the answer.
        def browse() -> None:
            typed = dpg.get_value(ANSWER)
            ticked = None if box is None else (box[0], dpg.get_value(BOX))
            # The question takes every click as long as it is there, so it goes and is asked again afterwards.
            self.close_dialog()

            # Ask the question again with this answer in it.
            def again(answer: str) -> None:
                self._close(FILE_PICKER)
                rest = (accept, multiline, browse_from, browsed, suggestions, yes, problem_with, ticked)
                # The picker needs a moment to go away; a question asked at once would never appear.
                dpg.set_frame_callback(dpg.get_frame_count() + 2, lambda: self.ask_text(title, answer, *rest))

            # Put the chosen folder into the answer.
            def picked(_sender, data) -> None:
                # The picker also gives a list of selections, but names the folder twice in it.
                chosen = data.get("file_path_name")
                again(typed if not chosen else browsed(chosen) if browsed else chosen)

            dpg.add_file_dialog(
                tag=FILE_PICKER,
                label="Choose a folder",
                modal=True,
                directory_selector=True,
                default_path=str(browse_from),
                callback=picked,
                cancel_callback=lambda: again(typed),
                # Long paths need width; a small window gets a smaller browser.
                width=min(900, max(300, dpg.get_viewport_client_width() - 40)),
                height=min(560, max(200, dpg.get_viewport_client_height() - 40)),
            )

        width, height = (460, 340) if multiline else (520, 110 + 27 * len(suggestions or ()) + (60 if box else 0))
        with dpg.window(tag=DIALOG, label=title, modal=True, no_close=True, no_collapse=True, width=width, height=height, pos=self._place(width, height)):
            options = {"multiline": True, "height": 230} if multiline else {"on_enter": True, "callback": save}
            dpg.add_input_text(tag=ANSWER, default_value=initial, width=-1, **options)
            if box is not None:
                dpg.add_checkbox(label=box[0], default_value=box[1], tag=BOX)
            dpg.add_text("", tag=PROBLEM, show=False, wrap=width - 20, color=(240, 170, 120))
            with dpg.group(horizontal=True):
                dpg.add_button(label=yes, callback=save)
                if browse_from is not None:
                    dpg.add_button(label="Browse", callback=browse)
                dpg.add_button(label="Cancel", callback=lambda: self.close_dialog())
            for words in suggestions or ():
                dpg.add_button(label=words, user_data=words, callback=take, width=-1)
        dpg.focus_item(ANSWER)

    # Show a list that gets shorter while typing. A click on an entry reports its number.
    # Enter takes the first entry left. The words to search in can be more than what is shown.
    def show_list(self, title: str, entries: list[str], choose: Callable[[int], None], words: list[str] | None = None, wide: bool = False) -> None:
        self.close_dialog()
        searched = [text.lower() for text in words or entries]
        fitting = list(range(len(entries)))

        # Close the list and report the clicked entry.
        def chosen(_sender, _data, number: int) -> None:
            self.close_dialog()
            choose(number)

        # Keep only the entries that contain every typed word.
        def narrow(_sender, typed: str) -> None:
            wanted = typed.lower().split()
            fitting[:] = [number for number, text in enumerate(searched) if all(word in text for word in wanted)]
            for number, row in enumerate(rows):
                dpg.configure_item(row, show=False)
            for number in fitting:
                dpg.configure_item(rows[number], show=True)

        # Take the first entry that is still there.
        def first() -> None:
            if fitting:
                chosen(None, None, fitting[0])

        # An entry may go over several lines.
        lines = sum(1 + entry.count("\n") for entry in entries)
        width, height = 780 if wide else 620, min(520, 110 + 27 * len(entries) + 17 * (lines - len(entries)))
        with dpg.window(tag=DIALOG, label=title, no_collapse=True, width=width, height=height, pos=self._place(width, height), on_close=self.close_dialog):
            dpg.add_input_text(tag=ANSWER, hint="Type to search", width=-1, callback=narrow)
            with dpg.child_window(height=-30, border=False):
                rows = [dpg.add_button(label=entry, user_data=number, callback=chosen) for number, entry in enumerate(entries)]
            dpg.add_button(label="Close", callback=lambda: self.close_dialog())
        dpg.focus_item(ANSWER)
        self._enter = first
