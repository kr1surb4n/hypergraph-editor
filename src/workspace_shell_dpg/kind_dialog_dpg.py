# The dialog in which a kind of arrow is described: its line, head, colour, roles and filter, with a sample that follows.

from __future__ import annotations

from pathlib import Path
from typing import Callable

import dearpygui.dearpygui as dpg

from hypergraph_library import Kind
from hypergraph_library.model import word_key
from workspace_shell_dpg.dialogs_dpg import ANSWER, BOX, DIALOG, PROBLEM, Dialogs
from workspace_shell_dpg.drawing import sample_of
from workspace_shell_dpg.kinds import COLORS, HEADS, LINES, color_of, filter_from, kind_problem, place_name
from workspace_shell_dpg.painter_dpg import Painter

SAMPLE, COLOR, ROLES, FILTER = "kind_sample", "kind_color", "kind_roles", "kind_filter"
WIDTH, SAMPLE_H = 660, 84
# Where the fields begin, to the right of their names.
FIELD_X = 90


# Ask how arrows with one word look. The word of a kind that is there already stays as it is.
def ask_kind(
    dialogs: Dialogs, painter: Painter, kind: Kind, folder: Path, accept: Callable[[Kind, bool], None], remove: Callable[[], None], taken: set[str]
) -> None:
    dialogs.close_dialog()
    known = kind.folder is not None
    chosen = {"line": kind.line, "head": kind.head}

    # Put together what is chosen and typed right now.
    def now() -> Kind:
        roles = [role.strip() for role in dpg.get_value(ROLES).split(",")]
        # Commas at the end say nothing.
        while roles and not roles[-1]:
            roles.pop()
        word = kind.word if known else " ".join(dpg.get_value(ANSWER).split())
        return Kind(word, chosen["line"], chosen["head"], dpg.get_value(COLOR).strip(), tuple(roles), filter_from(dpg.get_value(FILTER)))

    # Draw the sample again after every change.
    def follow() -> None:
        painter.paint_sample(SAMPLE, sample_of(now(), WIDTH - 20, SAMPLE_H))

    # Hand the kind over, or say what is wrong with it.
    def save() -> None:
        described = now()
        everywhere = not known and dpg.get_value(BOX)
        problem = kind_problem(described)
        if problem is None and not known and not everywhere and word_key(described.word) in taken:
            problem = f"There is already a kind “{described.word}” here. Choose it in the list to change it."
        if problem is not None:
            dpg.configure_item(PROBLEM, default_value=problem, show=True)
            return
        dialogs.close_dialog()
        accept(described, everywhere)

    # Close the dialog and take the kind away.
    def drop() -> None:
        dialogs.close_dialog()
        remove()

    # Offer some words in a row, of which one is chosen. The chosen one has a dot.
    def choices(title: str, words: tuple[str, ...], key: str) -> None:
        # Show which one is chosen.
        def mark() -> None:
            for word, button in buttons.items():
                dpg.configure_item(button, label=("• " if word == chosen[key] else "") + word)

        # Choose one of them.
        def choose(_sender, _data, word: str) -> None:
            chosen[key] = word
            mark()
            follow()

        with dpg.group(horizontal=True, xoffset=FIELD_X):
            dpg.add_text(title)
            with dpg.group(horizontal=True):
                buttons = {word: dpg.add_button(label=word, user_data=word, callback=choose) for word in words}
        mark()

    # Add a line for typing, with its name before it.
    def field(title: str, tag: str, value: str, hint: str, **options) -> None:
        with dpg.group(horizontal=True, xoffset=FIELD_X):
            dpg.add_text(title)
            dpg.add_input_text(tag=tag, default_value=value, hint=hint, width=-1, callback=follow, **options)

    # Take a colour by its name.
    def take_color(_sender, _data, code: str) -> None:
        dpg.set_value(COLOR, code)
        follow()

    height = 380
    where = f"kept in {place_name(kind.folder)}" if known and kind.folder != Path.home().resolve() else "used everywhere" if known else "new"
    title = f"Kind of arrow “{kind.word}” ({where})" if known else "New kind of arrow"
    with dpg.window(tag=DIALOG, label=title, modal=True, no_close=True, no_collapse=True, width=WIDTH, height=height, pos=dialogs._place(WIDTH, height)):
        if known:
            with dpg.group(horizontal=True, xoffset=FIELD_X):
                dpg.add_text("Word")
                dpg.add_text(kind.word)
        else:
            field("Word", ANSWER, kind.word, "what stands on the arrow, such as: part of")
        choices("Line", LINES, "line")
        choices("Head", HEADS, "head")
        with dpg.group(horizontal=True, xoffset=FIELD_X):
            dpg.add_text("Colour")
            with dpg.group(horizontal=True):
                for name, code in COLORS.items():
                    button = dpg.add_button(label=name, user_data=code, callback=take_color)
                    _tint(button, color_of(Kind("", color=code)))
        field("", COLOR, kind.color, "or your own, such as #68a0f0")
        field("Roles", ROLES, ", ".join(kind.roles), "of the ends, the first card first, such as: part, whole")
        field("Filter", FILTER, kind.filter, "a command that everything passes through, such as: | sort")
        if not known:
            dpg.add_checkbox(label=f"Use it everywhere, not only in “{folder.name or folder}” and below", tag=BOX)
        with dpg.drawlist(width=WIDTH - 20, height=SAMPLE_H, tag=SAMPLE):
            pass
        dpg.add_text("", tag=PROBLEM, show=False, wrap=WIDTH - 20, color=(240, 170, 120))
        with dpg.group(horizontal=True):
            dpg.add_button(label="Save", callback=save)
            if known:
                dpg.add_button(label="Remove this kind", callback=drop)
            dpg.add_button(label="Cancel", callback=lambda: dialogs.close_dialog())
    follow()
    dpg.focus_item(ROLES if known else ANSWER)


# The themes that give buttons coloured letters, made once for each colour.
_tints: dict[tuple[int, int, int, int], int] = {}


# Write a button in a colour, so that the colour can be seen before it is chosen.
def _tint(button: int, color: tuple[int, int, int, int] | None) -> None:
    if color is None:
        return
    if color not in _tints or not dpg.does_item_exist(_tints[color]):
        with dpg.theme() as theme, dpg.theme_component(dpg.mvButton):
            dpg.add_theme_color(dpg.mvThemeCol_Text, color)
        _tints[color] = theme
    dpg.bind_item_theme(button, _tints[color])
