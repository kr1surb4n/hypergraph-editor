# Asks for another name for something that several files share, and in which places it is changed.

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

import dearpygui.dearpygui as dpg

from hypergraph_library.shared_names import Name, Use
from workspace_shell_dpg.dialogs_dpg import ANSWER, DIALOG, Dialogs

ABOUT = "rename_about"
WIDTH, HEIGHT = 640, 460
# So many places are listed; the others go along with the sure ones.
MOST_LISTED = 200


# Show all places with ticks. "about" says what speaks against a new name; "accept" gets the name and the chosen places.
def ask_new_name(dialogs: Dialogs, name: Name, uses: list[Use], folder: Path, about: Callable[[str], str], accept: Callable[[str, list[Use]], None], typed: str | None = None) -> None:
    dialogs.close_dialog()
    listed, rest = uses[:MOST_LISTED], [one for one in uses[MOST_LISTED:] if one.sure]

    # Say at once when something speaks against the name.
    def check(_sender, typed: str) -> None:
        dpg.set_value(ABOUT, about(typed) if typed.strip() else "")

    # Hand over the name and the places with a tick.
    def save() -> None:
        new, chosen = dpg.get_value(ANSWER), [one for one, box in zip(listed, boxes) if dpg.get_value(box)] + rest
        if not new.strip() or not chosen:
            dpg.set_value(ABOUT, "Type a name" if chosen else "Tick at least one place")
            return
        dialogs.close_dialog()
        accept(new, chosen)

    with dpg.window(tag=DIALOG, label=f"Rename {name.shown} everywhere", modal=True, no_close=True, no_collapse=True, width=WIDTH, height=HEIGHT, pos=dialogs._place(WIDTH, HEIGHT)):
        dpg.add_input_text(tag=ANSWER, default_value=typed or name.words, width=-1, on_enter=False, callback=check)
        dpg.add_text(about(typed) if typed else "", tag=ABOUT, wrap=WIDTH - 20, color=(240, 170, 120))
        files = len({one.path for one in uses})
        unsure = " Without a tick: the name is only a word in some text there." if any(not one.sure for one in uses) else ""
        dpg.add_text(f"{len(uses)} place{'s' if len(uses) != 1 else ''} in {files} file{'s' if files != 1 else ''}.{unsure}", wrap=WIDTH - 20, color=(150, 156, 170))
        with dpg.child_window(height=-34, border=False):
            boxes = [dpg.add_checkbox(label=f"{os.path.relpath(one.path, folder)} · line {one.line} · {one.words}", default_value=one.sure) for one in listed]
            if len(uses) > len(listed):
                dpg.add_text(f"… and {len(rest)} more sure places, which go along")
        with dpg.group(horizontal=True):
            dpg.add_button(label="Rename", callback=save)
            dpg.add_button(label="Cancel", callback=lambda: dialogs.close_dialog())
    dpg.focus_item(ANSWER)
