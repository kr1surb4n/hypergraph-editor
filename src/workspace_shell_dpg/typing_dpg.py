# Catches what is typed while a text is edited: letters through a hidden field, other keys by their names.

from __future__ import annotations

import dearpygui.dearpygui as dpg

# Two fields take turns, because one that is in use cannot be emptied.
_FIELDS = ("typing_a", "typing_b")

# A field that holds more than this is changed for the other one.
_FULL = 400

# The keys that do something in a text. DearPyGUI 2.3.1 has wrong numbers for PgUp and PgDn, so all are written as they are really sent.
KEY_NAMES = {
    513: "left", 514: "right", 515: "up", 516: "down", 517: "pageup", 518: "pagedown", 519: "home", 520: "end",
    512: "tab", 522: "delete", 523: "backspace", 525: "enter", 627: "enter", 526: "escape", 574: "f3", 573: "f2", 583: "f12",
}  # fmt: skip
# Letters that mean something together with Ctrl.
_LETTERS = {getattr(dpg, f"mvKey_{letter}"): letter.lower() for letter in "ABCFIKSVXYZ"}


# Name a key, or give None when it means nothing here. Letters without Ctrl arrive through the field.
def key_name(key: int, control: bool) -> str | None:
    return KEY_NAMES.get(key) or (_LETTERS.get(key) if control else None)


# Find what was typed into a field, from its content before and now.
def _typed(before: str, now: str) -> str:
    first = 0
    while first < min(len(before), len(now)) and before[first] == now[first]:
        first += 1
    last = 0
    while last < min(len(before), len(now)) - first and before[-1 - last] == now[-1 - last]:
        last += 1
    return now[first : len(now) - last]


class HiddenField:
    # Put both fields into the window that is being built. Nothing of them can be seen.
    def __init__(self) -> None:
        self._seen = dict.fromkeys(_FIELDS, "")
        self._turn = 0
        self._on = False
        with dpg.theme() as unseen, dpg.theme_component(dpg.mvInputText):
            for part in (dpg.mvThemeCol_Text, dpg.mvThemeCol_FrameBg, dpg.mvThemeCol_Border, dpg.mvThemeCol_TextSelectedBg):
                dpg.add_theme_color(part, (0, 0, 0, 0))
        for number, name in enumerate(_FIELDS):
            # The field takes Enter and Tab too, so everything arrives in the order in which it was typed.
            dpg.add_input_text(tag=name, multiline=True, tab_input=True, width=1, height=1, pos=(1 + 3 * number, 1), show=False)
            dpg.bind_item_theme(name, unseen)

    # Begin to listen.
    def start(self) -> None:
        self._on = True
        for name in _FIELDS:
            dpg.set_value(name, "")
            self._seen[name] = ""
            dpg.show_item(name)
        dpg.focus_item(_FIELDS[self._turn])

    # Listen no more.
    def stop(self) -> None:
        self._on = False
        for name in _FIELDS:
            dpg.hide_item(name)

    # Give the letters that were typed since the last time.
    def take(self) -> str:
        text = ""
        for name in _FIELDS if self._on else ():
            now = dpg.get_value(name)
            if now != self._seen[name]:
                text += _typed(self._seen[name], now)
                self._seen[name] = now
        if len(self._seen[_FIELDS[self._turn]]) > _FULL:
            self._change_turns()
        return text

    # Forget what the field did with a key such as Ctrl+V, and go on with an empty one.
    def skip(self) -> None:
        for name in _FIELDS:
            self._seen[name] = dpg.get_value(name)
        if self._seen[_FIELDS[self._turn]]:
            self._change_turns()

    # Go on with the other field. Until it is ready the old one still catches everything.
    def _change_turns(self) -> None:
        other = _FIELDS[1 - self._turn]
        if dpg.is_item_active(other):
            return
        dpg.set_value(other, "")
        self._seen[other] = ""
        self._turn = 1 - self._turn
        dpg.focus_item(other)

    # Take the keyboard back after a click or a dialog.
    def keep_focus(self) -> None:
        # Taking it while a mouse button is held would undo the click on a button of the bar.
        if any(dpg.is_mouse_button_down(button) for button in (dpg.mvMouseButton_Left, dpg.mvMouseButton_Right, dpg.mvMouseButton_Middle)):
            return
        # After Esc a field still counts as focused, but it does not listen any more.
        if self._on and not dpg.is_item_active(_FIELDS[self._turn]):
            dpg.focus_item(_FIELDS[self._turn])


class WindowClipboard:
    # Give what was copied last, here or in another program.
    def get(self) -> str:
        return dpg.get_clipboard_text() or ""

    # Keep something for pasting.
    def set(self, text: str) -> None:
        dpg.set_clipboard_text(text)
