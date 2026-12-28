# The parts that bigger dialogs are made of: a name, and beside it something to type in, to choose from or to tick.

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

import dearpygui.dearpygui as dpg

# Where the fields begin, to the right of their names.
FIELD_X = 90


# Begin a line of a dialog with its name.
@contextmanager
def line(title: str) -> Iterator[None]:
    with dpg.group(horizontal=True, xoffset=FIELD_X):
        dpg.add_text(title)
        with dpg.group(horizontal=True):
            yield


# Add a line for typing.
def field(title: str, tag: str, value: str, hint: str, changed: Callable[[], None] | None = None) -> None:
    with dpg.group(horizontal=True, xoffset=FIELD_X):
        dpg.add_text(title)
        dpg.add_input_text(tag=tag, default_value=value, hint=hint, width=-1, callback=changed)


# Offer some words in a line, of which one is chosen. The chosen one has a dot. The choice is written under a key.
def choices(title: str, words: dict[Any, str], chosen: dict[str, Any], key: str, changed: Callable[[], None] | None = None) -> None:
    # Show which one is chosen.
    def mark() -> None:
        for value, button in buttons.items():
            dpg.configure_item(button, label=("• " if value == chosen[key] else "") + words[value])

    # Choose one of them.
    def choose(_sender, _data, value: Any) -> None:
        chosen[key] = value
        mark()
        if changed is not None:
            changed()

    with line(title):
        buttons = {value: dpg.add_button(label=word, user_data=value, callback=choose) for value, word in words.items()}
    mark()
