# The dialog in which a view is described: its form, what it shows, which columns, and the colours of kinds.

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Callable

import dearpygui.dearpygui as dpg

from workspace_shell_dpg.dialogs_dpg import ANSWER, BOX, DIALOG, PROBLEM, Dialogs
from workspace_shell_dpg.fields_dpg import choices, field, line
from workspace_shell_dpg.kinds import COLORS, place_name
from workspace_shell_dpg.rows import COLUMNS, columns_of
from workspace_shell_dpg.saved_views import FORMS, KINDS, LETTERS, THINGS, SavedView, view_problem

NAMES, RELATIONS = "view_names", "view_relations"
WIDTH, HEIGHT = 730, 390
# How the kinds are called when there are many of them.
_MANY = {"file": "files", "folder": "folders", "note": "notes", "drawing": "drawings", "command": "commands", "pieces": "pieces of files", "class": "classes", "group": "groups", "portal": "portals", "link": "canvas links", "relation": "relations"}


# Ask what a view shows. An old one is changed where it is kept; a new one is kept everywhere unless the tick is taken away.
def ask_view(
    dialogs: Dialogs, view: SavedView, old: SavedView | None, folder: Path,
    save: Callable[[SavedView, bool], None], use: Callable[[SavedView], None], remove: Callable[[], None],
) -> None:  # fmt: skip
    dialogs.close_dialog()
    chosen = {"form": view.form, "letters": view.letters}
    # Without a choice of its own a view has the usual columns of its form.
    usual = {key for key, _title, _share in columns_of(view.form if view.form in COLUMNS else "table", view)}
    names_of_colors = {code: name for name, code in COLORS.items()}
    colors = dict(view.colors)

    # Put together what is chosen and typed right now.
    def now() -> SavedView:
        kinds = tuple(kind for kind in KINDS if dpg.get_value(f"view_{kind}"))
        columns = {key for key, _title, _share in COLUMNS["table"] if key == "name" or dpg.get_value(f"view_column_{key}")}
        # Columns that nobody changed stay the usual ones, also in another form.
        said = view.columns if columns == usual else tuple(key for key, _title, _share in COLUMNS["table"] if key in columns)
        tints = {kind: dpg.get_value(f"view_color_{kind}") for kind in THINGS}
        # A colour that has no name in the list stays when it was not touched.
        picked = tuple((kind, COLORS.get(name, colors.get(kind, ""))) for kind, name in tints.items() if name != "usual")
        return replace(
            view, name=" ".join(dpg.get_value(ANSWER).split()), form=chosen["form"], letters=chosen["letters"],
            # All kinds, also those a later version adds.
            kinds=() if kinds == KINDS else kinds or (KINDS[-1],),
            names=dpg.get_value(NAMES).strip(), relations=dpg.get_value(RELATIONS).strip(), columns=said, colors=picked, folder=None,
        )  # fmt: skip

    # Hand the view over, or say what is wrong with it.
    def finish(accept: Callable[[SavedView], None], nameless: bool = False) -> None:
        described = now()
        problem = view_problem(replace(described, name=described.name or "x") if nameless else described)
        if problem is not None:
            dpg.configure_item(PROBLEM, default_value=problem, show=True)
            return
        everywhere = old is None and dpg.get_value(BOX)
        dialogs.close_dialog()
        accept(described, everywhere) if accept is save else accept(described)

    # Close the dialog and take the view away.
    def drop() -> None:
        dialogs.close_dialog()
        remove()

    title = "New view" if old is None else f"View “{old.name}” ({'used everywhere' if old.folder == Path.home().resolve() else f'kept in {place_name(old.folder)}'})"
    with dpg.window(tag=DIALOG, label=title, modal=True, no_close=True, no_collapse=True, width=WIDTH, height=HEIGHT, pos=dialogs._place(WIDTH, HEIGHT)):
        field("Name", ANSWER, view.name, "such as: Python files")
        choices("Form", {form: form for form in FORMS}, chosen, "form")
        # Every kind has its tick, and beside it the colour it gets.
        for start in range(0, len(KINDS), 3):
            with line("Show" if start == 0 else ""):
                for kind in KINDS[start : start + 3]:
                    with dpg.group(horizontal=True, xoffset=115, width=80):
                        dpg.add_checkbox(label=_MANY[kind], tag=f"view_{kind}", default_value=not view.kinds or kind in view.kinds)
                        if kind in THINGS:
                            code = colors.get(kind, "")
                            dpg.add_combo(list(COLORS), tag=f"view_color_{kind}", default_value=names_of_colors.get(code, code))
        field("Names", NAMES, view.names, "all, or for example: *.py, plan")
        field("Relations", RELATIONS, view.relations, "all, or words such as: implements, calls")
        with line("Columns"):
            for key, name, _share in COLUMNS["table"][1:]:
                dpg.add_checkbox(label=name, tag=f"view_column_{key}", default_value=key in usual)
        choices("Letters", {size: f"{round(size * 100)}%" for size in LETTERS}, chosen, "letters")
        dpg.add_text("Columns and letters are for the list and the table.", color=(150, 156, 170))
        if old is None:
            dpg.add_checkbox(label=f"Use it in every folder, not only in “{folder.name or folder}” and below", tag=BOX, default_value=True)
        dpg.add_text("", tag=PROBLEM, show=False, wrap=WIDTH - 20, color=(240, 170, 120))
        with dpg.group(horizontal=True):
            dpg.add_button(label="Save", callback=lambda: finish(save))
            dpg.add_button(label="Try", callback=lambda: finish(use, nameless=True))
            if old is not None:
                dpg.add_button(label="Remove this view", callback=drop)
            dpg.add_button(label="Cancel", callback=lambda: dialogs.close_dialog())
    dpg.focus_item(ANSWER)
