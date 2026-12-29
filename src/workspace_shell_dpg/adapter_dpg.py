# The window: connects DearPyGUI's mouse, keys and buttons to one canvas session.

from __future__ import annotations

import os
import signal
import sys
import textwrap
import traceback
from collections.abc import Callable
from pathlib import Path

import dearpygui.dearpygui as dpg

from workspace_core.commands import Command
from workspace_core.representations import ActionDescriptor
from hypergraph_library import NotPossible
from hypergraph_library.python_changes import read_line
from hypergraph_library.gathered import Place
from hypergraph_library.marks import mark_of
from hypergraph_library.shared_names import Name, Use
from hypergraph_library import Kind
from hypergraph_library.model import word_key
from workspace_shell_dpg.class_cards import CLASS, OF_CODE
from workspace_shell_dpg.across import End
from workspace_shell_dpg.dialogs_dpg import Dialogs
from workspace_shell_dpg.drawing import View, draw_band, draw_canvas, draw_sketch
from workspace_shell_dpg.entry import resolve_folder
from workspace_shell_dpg.flight_dpg import FLIGHT_BAR, FlightControl
from workspace_shell_dpg.folder_scene import build_folder_scene
from workspace_shell_dpg.files import bad_name
from workspace_shell_dpg.hittest import select_only
from workspace_shell_dpg.interaction import CanvasInput, Request
from workspace_shell_dpg.menu import (
    color_command,
    new_file_command,
    note_to_file_command,
    add_canvas_link_command,
    add_command_command,
    look_command,
    add_drawing_command,
    style_command,
    add_note_command,
    build_canvas_menu,
    build_context_menu,
    build_relation_menu,
    build_list_menu,
    build_text_menu,
    build_writing_menu,
    NOTE_PLACEHOLDER,
    copy_file_command,
    link_here_command,
    link_to_card_command,
    group_command,
    label_command,
    leave_group_command,
    letters_command,
    level_command,
    make_folder_command,
    move_file_command,
    relate_command,
    remove_command,
    rename_file_command,
    set_note_text_command,
    set_portal_target_command,
    set_values_command,
    tidy_graph_command,
    to_edge_command,
    trash_file_command,
    ungroup_command,
)
from workspace_shell_dpg.monitors import MONITORS
from workspace_shell_dpg.piece_cards import PieceFile
from workspace_shell_dpg.navigation import breadcrumb_label, name_of_target, resolve_portal_target_folder
from workspace_shell_dpg.note_editor import NoteEditor
from workspace_shell_dpg.painter_dpg import Painter
from workspace_shell_dpg.persistence import load_shell_canvas
from workspace_shell_dpg.flow import is_pipe_word
from workspace_shell_dpg.kinds import COLORS, describe, is_color
from workspace_shell_dpg.sketches import DRAWING, FILLS, INK, LINES, SHAPES, WIDTHS, Sketch, sketch_of, unpacked
from workspace_shell_dpg.own_looks import EXAMPLE, HELP, Look, NotALook, keep_look, look_from, read_look, write_look
from workspace_shell_dpg.kind_dialog_dpg import ask_kind
from workspace_shell_dpg.rename_dialog_dpg import ask_new_name
from workspace_shell_dpg.relations import short_name
from workspace_shell_dpg.saved_views import SavedView, views_around
from workspace_shell_dpg.saved_views import describe as describe_view
from workspace_shell_dpg.scene import Scene, SceneCard, portal_target_display_text, portal_target_path
from workspace_shell_dpg.session import CanvasSession
from workspace_shell_dpg.materialize import file_name_for
from workspace_shell_dpg.scene_state import ARRIVED_REASON
from workspace_shell_dpg.sources import FILE_ID_PREFIX
from workspace_shell_dpg.sources import READ_ONLY_REASON, may_edit_source
from workspace_shell_dpg.text_editor import TextEditor
from workspace_shell_dpg.text_files import TextFile, looks_like_text, may_list
from workspace_shell_dpg.text_view import NORMAL_SIZE
from workspace_shell_dpg.typing_dpg import HiddenField, WindowClipboard, key_name
from workspace_shell_dpg.values import NotValues, read_values, write_values
from workspace_shell_dpg.view_dialog_dpg import ask_view
from workspace_shell_dpg.windows import Windows

DRAWLIST = "canvas_drawlist"
WINDOW = "main_window"
TRAIL = "breadcrumb_bar"
STATUS = "status_text"
# The buttons above the canvas, and those above a text that is edited.
CANVAS_BAR = "canvas_bar"
TEXT_BAR = "text_bar"
# The buttons above a note that is being written: what they say and what they do.
NOTE_BAR = "note_bar"
# The buttons for drawing, and the keys that take each tool: those of Excalidraw.
DRAW_BAR = "draw_bar"
TOOLS = {"choose": "Choose", **SHAPES, "pen": "Pen", "eraser": "Eraser"}
_CLIPBOARD_KEYS = {dpg.mvKey_C: "copy", dpg.mvKey_X: "cut", dpg.mvKey_V: "paste", dpg.mvKey_D: "double"}
_TOOL_KEYS = {
    dpg.mvKey_V: "choose", dpg.mvKey_R: "rectangle", dpg.mvKey_O: "ellipse", dpg.mvKey_D: "diamond", dpg.mvKey_L: "line", dpg.mvKey_A: "arrow",
    dpg.mvKey_P: "pen", dpg.mvKey_T: "text", dpg.mvKey_E: "eraser", dpg.mvKey_1: "choose", dpg.mvKey_2: "rectangle", dpg.mvKey_3: "diamond",
    dpg.mvKey_4: "ellipse", dpg.mvKey_5: "arrow", dpg.mvKey_6: "line", dpg.mvKey_7: "pen", dpg.mvKey_8: "text", dpg.mvKey_0: "eraser",
}  # fmt: skip
NOTE_BUTTONS = {
    "Done": "close", "Undo": "undo", "Redo": "redo", "Bold": "bold", "Italic": "italic", "Strike": "strike", "Code": "mono",
    "Heading": "heading", "List": "list", "Numbers": "numbers", "Tasks": "tasks", "Quote": "quote", "Link": "link",
}  # fmt: skip
# The buttons that lead to the other perspectives.
SWITCHES = {"graph": "graph_button", "list": "list_button", "table": "table_button"}
TITLE = "Hypergraph Workspace"

# Height kept free for the bar above the canvas and the status line below it.
BARS_H = 84

# The keys that lead to the perspectives.
# The keys that size letters, together with Ctrl: on the main keyboard and on the number pad.
# The key with = and + on it has no name in DearPyGUI, only this number.
_KEY_EQUAL = 602
_LETTER_KEYS = {
    _KEY_EQUAL: 1,
    dpg.mvKey_Add: 1,
    dpg.mvKey_Minus: -1,
    dpg.mvKey_Subtract: -1,
    dpg.mvKey_0: 0,
    dpg.mvKey_NumPad0: 0,
}
# DearPyGUI 2.3.1 has wrong numbers for these two keys (mvKey_Prior and mvKey_Next), so here are the ones it really sends.
_PAGE_UP, _PAGE_DOWN = 517, 518
_PERSPECTIVE_KEYS = {dpg.mvKey_C: "canvas", dpg.mvKey_G: "graph", dpg.mvKey_L: "list", dpg.mvKey_T: "table", dpg.mvKey_3: "3d"}


# Build the startup scene from the opened folder, merging its read-only listing with saved view state.
def initial_scene(folder: Path) -> Scene:
    return build_folder_scene(folder, load_shell_canvas(folder).scene)


# So many places are named when something is deleted.
MOST_USES = 8


class ShellWindow:
    # Build the window for one session.
    def __init__(self, session: CanvasSession):
        # Whether the list of findings opens by itself when it comes.
        self._waits_for_findings = False
        # What is done after so many more frames.
        self._soon: list[tuple[int, Callable[[], None]]] = []
        self.session = session
        self.pointer = CanvasInput(session)
        self.dialogs = Dialogs()
        self.needs_drawing = True
        self._shown_trail: list[str] = []
        self._shown_title = ""
        # The windows that were opened from this one.
        self.windows = Windows()
        # The text that is edited in place of the canvas, and how big its letters were last time.
        self.editor: TextEditor | None = None
        self._text_size = NORMAL_SIZE
        # Which files were switched to code or to plain text by hand.
        self._as_code: dict[Path, bool] = {}
        # Which files were seen as a nested list last time.
        self._as_list: set[Path] = set()
        # Flying through everything in 3D, also in place of the canvas.
        self.flying = FlightControl(self)
        with dpg.window(tag=WINDOW, no_scrollbar=True, no_scroll_with_mouse=True):
            with dpg.group(horizontal=True, tag=CANVAS_BAR):
                dpg.add_button(label="Open", callback=lambda: self.act(self.ask_folder))
                for name, tag in SWITCHES.items():
                    dpg.add_button(
                        label=name.capitalize(), tag=tag, user_data=name, callback=lambda _s, _a, to: self.act(lambda: self.switch_perspective(to))
                    )
                dpg.add_button(label="3D", callback=lambda: self.act(self.flying.switch))
                dpg.add_button(label="Draw", callback=lambda: self.act(self.begin_drawing))
                dpg.add_button(label="Views", callback=lambda: self.act(self.list_views))
                dpg.add_button(label="Undo", callback=lambda: self.act(session.undo))
                dpg.add_button(label="Redo", callback=lambda: self.act(session.redo))
                dpg.add_button(label="Fit", callback=lambda: self.act(self.fit))
                dpg.add_button(label="Reload", callback=lambda: self.act(session.reload))
                dpg.add_button(label="Find", callback=lambda: self.act(self.find_card))
                dpg.add_button(label="Up one", callback=lambda: self.change_level(1))
                dpg.add_button(label="Down one", callback=lambda: self.change_level(-1))
                dpg.add_button(label="Relate", callback=lambda: self.act(self.ask_relation))
                dpg.add_button(label="Relations", callback=lambda: self.act(self.list_relations))
                dpg.add_text("|", color=(110, 114, 126))
                dpg.add_group(horizontal=True, tag=TRAIL)
            with dpg.group(horizontal=True, tag=TEXT_BAR, show=False):
                for label, name in (("Save", "save"), ("Undo", "undo"), ("Redo", "redo"), ("Find", "find"), ("Code", "code"), ("List", "list"), ("Close", "close")):
                    dpg.add_button(label=label, tag=f"text_{name}", user_data=name, callback=lambda _s, _a, what: self.act(lambda: self.do_in_text(what)))
            self.flying.build()
            with dpg.group(horizontal=True, tag=DRAW_BAR, show=False):
                for name, label in TOOLS.items():
                    dpg.add_button(label=label, tag=f"tool_{name}", user_data=name, callback=lambda _s, _a, what: self.act(lambda: self.take_tool(what)))
                for label, ask in (("Colour…", self.ask_ink), ("Fill…", self.ask_fill), ("Line…", self.ask_line_style)):
                    dpg.add_button(label=label, user_data=ask, callback=lambda _s, _a, what: self.act(what))
                dpg.add_button(label="Done", callback=lambda: self.act(self.end_drawing))
            with dpg.group(horizontal=True, tag=NOTE_BAR, show=False):
                for label, name in NOTE_BUTTONS.items():
                    dpg.add_button(label=label, tag=f"note_{name}", user_data=name, callback=lambda _s, _a, what: self.act(lambda: self.do_in_text(what)))
            dpg.add_separator()
            dpg.add_drawlist(tag=DRAWLIST, width=1000, height=640)
            dpg.add_text("", tag=STATUS, color=(170, 176, 190))
            self.field = HiddenField()
        # Whether Enter is still down since it did something in a list.
        self._enter_is_held = False
        self.painter = Painter(DRAWLIST)
        self.painter.attach()
        with dpg.handler_registry():
            dpg.add_mouse_click_handler(callback=self.on_press)
            dpg.add_mouse_release_handler(callback=self.on_release)
            dpg.add_mouse_double_click_handler(button=0, callback=self.on_double_click)
            dpg.add_mouse_move_handler(callback=self.on_move)
            dpg.add_mouse_wheel_handler(callback=self.on_wheel)
            dpg.add_key_press_handler(callback=self.on_key)

    # Give the editor of the note that is being written on the canvas, or None.
    @property
    def note(self) -> NoteEditor | None:
        return self.editor if isinstance(self.editor, NoteEditor) else None

    # Run something and draw again afterwards.
    def act(self, action) -> None:
        action()
        self.needs_drawing = True

    # Give the size of the drawing area.
    def canvas_size(self) -> tuple[int, int]:
        return dpg.get_item_width(DRAWLIST), dpg.get_item_height(DRAWLIST)

    # Move the view so that every card is on screen.
    def fit(self) -> None:
        self.session.fit(*self.canvas_size())

    # Show the buttons that belong to what is in place of the canvas, or those of the canvas.
    def show_bar(self, bar: str | None) -> None:
        for name in (CANVAS_BAR, FLIGHT_BAR, DRAW_BAR):
            dpg.configure_item(name, show=name == (bar or CANVAS_BAR))

    # ---- drawing ----

    # Say whether the tools for drawing are shown.
    @property
    def draws(self) -> bool:
        return dpg.is_item_shown(DRAW_BAR)

    # Show the tools for drawing.
    def begin_drawing(self) -> None:
        if self.session.perspective != "canvas":
            self.session.set_perspective("canvas")
        self.show_bar(DRAW_BAR)

    # Put the tools away.
    def end_drawing(self) -> None:
        self.pointer.take_tool(None)
        if self.draws:
            self.show_bar(None)

    # Take one tool.
    def take_tool(self, name: str) -> None:
        self.pointer.take_tool(None if name == "choose" else name)

    # Change the look of the chosen drawings and of the next ones.
    def restyle(self, style: dict) -> None:
        self.pointer.style |= style
        chosen = [name for name in self.session.scene.selected_ids() if self.session.scene.card_by_id(name).kind == DRAWING]
        if chosen:
            self.session.run(style_command(chosen, style))

    # Ask for the colour of drawings.
    def ask_ink(self) -> None:
        names = [name for name, code in COLORS.items() if code]
        colors = [*(COLORS[name] for name in names), INK]
        self.dialogs.show_list("Which colour?", [*(name.capitalize() for name in names), "White"], lambda number: self.act(lambda: self.restyle({"color": colors[number]})))

    # Ask how shapes are filled.
    def ask_fill(self) -> None:
        self.dialogs.show_list("What is inside?", list(FILLS.values()), lambda number: self.act(lambda: self.restyle({"fill": list(FILLS)[number]})))

    # Ask how lines are drawn.
    def ask_line_style(self) -> None:
        styles = [(label, {"line": name}) for name, label in LINES.items()] + [(name, {"width": width}) for name, width in WIDTHS.items()]
        styles += [("Drawn by hand", {"rough": True}), ("Drawn cleanly", {"rough": False})]
        self.dialogs.show_list("What kind of line?", [label for label, _style in styles], lambda number: self.act(lambda: self.restyle(styles[number][1])))

    # Ask for a text that stands on the canvas by itself.
    def write_here(self, place: tuple[float, float]) -> None:
        # Put it there and choose it.
        def accept(text: str) -> None:
            command = add_drawing_command(*place, 1.0, 1.0, Sketch("text"), self.pointer.style.get("color"), text)
            if self.session.run(command).ok:
                select_only(self.session.scene, command.payload["placement_id"])

        self.dialogs.ask_text("Text on the canvas", "", lambda text: self.act(lambda: accept(text)), multiline=True, problem_with=lambda text: None if text.strip() else "Write something first")

    # Ask what is written in a drawing.
    def write_in(self, card: SceneCard) -> None:
        name = card.placement_id
        self.dialogs.ask_text("Words in the drawing", card.note_text, lambda text: self.act(lambda: self.session.run(style_command([name], {"text": text}))), multiline=True)

    # Copy, cut, paste or double the chosen cards.
    def with_clipboard(self, what: str) -> None:
        session, clipboard = self.session, WindowClipboard()
        chosen = session.scene.selected_ids()
        if what == "paste":
            place = self._at() if self._on_canvas() else tuple(side / 2 for side in self.canvas_size())
            session.paste(clipboard.get(), session.camera.screen_to_world(*place))
        elif what == "double":
            session.duplicate(chosen)
        elif (text := session.copy_cards(chosen)) is not None:
            clipboard.set(text)
            if what == "cut":
                # Only what was copied goes; files among it stay.
                copied = {one["placement_id"] for one in unpacked(text)}
                session.run(remove_command([name for name in session.scene.with_members(chosen) if name in copied]))

    # Go to another perspective, or back to the canvas when it is shown already.
    def switch_perspective(self, to: str) -> None:
        if to == "3d":
            self.flying.switch()
            return
        self.end_drawing()
        # A running drag ends first, or its preview would stay behind.
        self.pointer.cancel()
        self.session.set_perspective("canvas" if self.session.perspective == to else to)

    # Let the graph arrange itself again and show all of it.
    def tidy(self) -> None:
        if self.session.run(tidy_graph_command()).ok:
            self.fit()

    # Move the chosen cards up or down one level, or all the way.
    def change_level(self, by: int, all_the_way: bool = False) -> None:
        chosen = self.session.scene.selected_ids()
        if not chosen:
            self.session.message = "Select a card first"
            return
        command = to_edge_command(chosen, top=by > 0) if all_the_way else level_command(chosen, by)
        self.act(lambda: self.session.run(command))

    # Make the letters of the chosen things bigger or smaller, or give them their normal size.
    def size_letters(self, by: int) -> None:
        chosen = self.session.scene.selected_ids()
        if not chosen:
            self.act(lambda: setattr(self.session, "message", "Select something first, then size its letters"))
            return
        self.act(lambda: self.session.run(letters_command(chosen, by)))

    # ---- mouse ----

    # Give the pointer's place on the canvas, also while it is dragged outside of it.
    def _at(self) -> tuple[float, float]:
        x, y = dpg.get_mouse_pos(local=False)
        left, top = dpg.get_item_rect_min(DRAWLIST)
        return x - left, y - top

    # Give the pointer's place in the text that is edited.
    def _in_editor(self) -> tuple[float, float]:
        return self.note.from_screen(*self._at()) if self.note is not None else self._at()

    # Say whether the pointer is on the canvas itself and not on a popup above it.
    def _on_canvas(self) -> bool:
        return not self.dialogs.open and dpg.is_item_hovered(DRAWLIST)

    # A button went down.
    def on_press(self, _sender, button) -> None:
        if not self._on_canvas():
            return
        self.dialogs.close_menu()
        if self.flying.flight is not None:
            self.flying.press(button)
            return
        if self.note is not None and not self.note.covers(*self._at()):
            # A click beside the card ends the writing and counts for the canvas too. The middle button only moves the view.
            if button != dpg.mvMouseButton_Middle:
                self.act(self.finish_note)
        elif self.editor is not None:
            self.act(lambda: self.press_in_text(button))
            return
        adding = dpg.is_key_down(dpg.mvKey_LControl) or dpg.is_key_down(dpg.mvKey_RControl)
        band = dpg.is_key_down(dpg.mvKey_LShift) or dpg.is_key_down(dpg.mvKey_RShift)
        self.serve(self.pointer.press(button, *self._at(), adding=adding, band=band))

    # A button went up. This counts everywhere, so a drag can end outside the canvas.
    def on_release(self, _sender, button) -> None:
        if self.flying.flight is not None:
            self.act(self.flying.release)
            return
        if self.editor is not None:
            self.act(self.editor.release)
        if self.editor is not None and self.note is None:
            return
        self.act(lambda: self.pointer.release(button, *self._at()))
        # An arrow between two things needs a word.
        if self.pointer.wants_relation is not None:
            self.pointer.wants_relation = None
            self.act(self.ask_relation)

    # The pointer moved.
    def on_move(self) -> None:
        if self.flying.flight is not None:
            self.flying.move()
            return
        if (self.editor is None or (self.note is not None and self.pointer.busy)) and self.pointer.move(*self._at()):
            self.needs_drawing = True

    # The left button was pressed twice quickly.
    def on_double_click(self) -> None:
        if self.flying.flight is not None:
            if self._on_canvas():
                self.act(self.flying.double_click)
            return
        if self._on_canvas() and self.editor is not None:
            self.act(lambda: self.editor.double_click(*self._in_editor()))
        elif self._on_canvas():
            self.serve(self.pointer.double_click(*self._at()), self._at())

    # The wheel was turned.
    def on_wheel(self, _sender, amount) -> None:
        if self.flying.flight is not None:
            if self._on_canvas():
                self.act(lambda: self.flying.flight.wheel(amount > 0))
            return
        if self._on_canvas() and self.editor is not None and (self.note is None or self.note.covers(*self._at())):
            self.act(lambda: self.editor.wheel(up=amount > 0))
        elif self._on_canvas():
            control = dpg.is_key_down(dpg.mvKey_LControl) or dpg.is_key_down(dpg.mvKey_RControl)
            shift = dpg.is_key_down(dpg.mvKey_LShift) or dpg.is_key_down(dpg.mvKey_RShift)
            self.act(lambda: self.pointer.wheel(*self._at(), up=amount > 0, aside=shift, zoom=control))

    # ---- keys ----

    # Run a keyboard shortcut, unless the user is typing in a dialog.
    def on_key(self, _sender, key) -> None:
        session = self.session
        if self.editor is not None and not self.dialogs.open and not (key == dpg.mvKey_Escape and self.dialogs.menu_open):
            self.act(lambda: self.key_in_text(key))
            return
        if key == dpg.mvKey_Escape:
            busy = self.dialogs.open or self.dialogs.menu_open
            self.dialogs.close_menu()
            self.dialogs.close_dialog()
            if self.editor is not None:
                return
            if self.draws and not busy:
                # First the tool goes, then all of them.
                self.act(self.end_drawing if self.pointer.tool is None else lambda: self.take_tool("choose"))
                return
            if self.flying.flight is not None:
                if not busy:
                    self.act(lambda: self.flying.key(key, False))
                return
            if session.waiting:
                session.stop_waiting()
                session.message = "Nothing waits to be related any more"
            self.act(lambda: (self.pointer.cancel(), select_only(session.scene, None)))
            return
        if key in (dpg.mvKey_Return, dpg.mvKey_NumPadEnter) and self.dialogs.enter():
            return
        if self.dialogs.open:
            return
        control = dpg.is_key_down(dpg.mvKey_LControl) or dpg.is_key_down(dpg.mvKey_RControl)
        shift = dpg.is_key_down(dpg.mvKey_LShift) or dpg.is_key_down(dpg.mvKey_RShift)
        if self.flying.flight is not None:
            self.act(lambda: self.flying.key(key, control))
            return
        selected = session.scene.selected_ids()
        if control and key == dpg.mvKey_Z:
            self.act(session.redo if shift else session.undo)
        elif control and key in _CLIPBOARD_KEYS and session.perspective == "canvas":
            self.act(lambda: self.with_clipboard(_CLIPBOARD_KEYS[key]))
        elif self.draws and not control and key in _TOOL_KEYS:
            self.act(lambda: self.take_tool(_TOOL_KEYS[key]))
        elif key == dpg.mvKey_D and not control:
            self.act(self.begin_drawing)
        elif control and key == dpg.mvKey_Y:
            self.act(session.redo)
        elif control and shift and key == dpg.mvKey_G and selected:
            # The opposite of grouping: a group loses its frame, a card leaves its group.
            only = session.scene.card_by_id(selected[0]) if len(selected) == 1 else None
            is_group = only is not None and only.members is not None
            self.act(lambda: session.run(ungroup_command(selected[0]) if is_group else leave_group_command(selected)))
        elif control and key == dpg.mvKey_G and selected:
            self.act(lambda: session.run(group_command(selected)))
        elif key == dpg.mvKey_Delete and len(selected) == 1 and selected[0] in session.scene.unlocked:
            self.act(lambda: self.ask_trash_file(session.scene.card_by_id(selected[0])))
        elif key == dpg.mvKey_Delete and selected:
            self.act(lambda: session.run(remove_command(selected)))
        elif key in (dpg.mvKey_Close_Brace, dpg.mvKey_Open_Brace):
            self.change_level(1 if key == dpg.mvKey_Close_Brace else -1, all_the_way=shift)
        elif control and key in _LETTER_KEYS:
            self.size_letters(_LETTER_KEYS[key])
        elif control and key == dpg.mvKey_O:
            self.act(self.ask_folder)
        elif control and key == dpg.mvKey_F:
            self.act(self.find_card)
        elif key in _PERSPECTIVE_KEYS and not control:
            self.act(lambda: self.switch_perspective(_PERSPECTIVE_KEYS[key]))
        elif key == dpg.mvKey_V and not control:
            self.act(self.list_views)
        elif key in (dpg.mvKey_Up, dpg.mvKey_Down) and session.in_rows:
            self.act(lambda: session.step(1 if key == dpg.mvKey_Down else -1))
        elif key in (_PAGE_UP, _PAGE_DOWN) and len(selected) == 1:
            card = session.scene.card_by_id(selected[0])
            self.act(lambda: session.turn_page(card, 1 if key == _PAGE_DOWN else -1))
        elif key == dpg.mvKey_Spacebar and len(selected) == 1 and session.reel_of(session.scene.card_by_id(selected[0])) is not None:
            self.act(lambda: session.play_or_pause(session.scene.card_by_id(selected[0])))
        elif key == dpg.mvKey_R and not control:
            self.act(self.ask_relation)
        elif key == dpg.mvKey_F5:
            self.act(session.reload)
        elif key == dpg.mvKey_Home:
            self.act(self.fit)

    # ---- editing a text ----

    # Show the text of a file in place of the canvas. When nobody says whether as a list, it looks like last time.
    def edit_text(self, card: SceneCard, as_list: bool | None = None) -> None:
        self._show_text(self.session.open_text(card), as_list)

    # Show one piece of a file in place of the canvas.
    def edit_piece(self, card: SceneCard, number: int) -> None:
        self._show_text(self.session.open_piece(card, number), False)

    # Show the code of a class in place of the canvas.
    def edit_class(self, card: SceneCard) -> None:
        self._show_text(self.session.open_class(card), False)

    # Show the words from which an arrow comes: the code of a class, or the first piece of a card.
    def edit_what_says(self, card: SceneCard) -> None:
        if card.kind == CLASS:
            self.edit_class(card)
        else:
            self.edit_piece(card, 0)

    # Ask for the line of a member, the way it stands on the card.
    def change_member(self, card: SceneCard, member: str) -> None:
        session = self.session
        try:
            shown = session.code_changes().shown(session.class_of(card), member)
        except NotPossible as reason:
            session.message = str(reason)
            return

        # Say which other name was typed, or None. Only the name may differ then.
        def other_name(words: str) -> str | None:
            said = read_line(words)
            if said.name == member:
                return None
            if words.strip()[len(said.name) :].strip() != shown[len(member) :].strip():
                raise NotPossible("Change the name and the rest one after the other")
            return said.name

        # Say what is wrong with the line, or nothing.
        def problem(words: str) -> str | None:
            try:
                if other_name(words) is not None:
                    return None
            except NotPossible as reason:
                return str(reason)
            return session.class_problem(lambda changes, id: changes.change(id, member, words), card)

        # Write it, or ask about all places when the name is another one.
        def accept(words: str) -> None:
            new = other_name(words)
            if new is not None:
                # A question is only shown when a frame was drawn after the one before it closed.
                self._soon.append((1, lambda: self.rename_in_code(card, member, new)))
            else:
                session.change_class(lambda changes, id: changes.change(id, member, words), card, f"changed {member}")

        self.dialogs.ask_text(f"Change “{member}” in the code", shown, lambda words: self.act(lambda: accept(words)), problem_with=problem)

    # Ask for a new member of a class.
    def add_member(self, card: SceneCard, example: str, what: str) -> None:
        plan = lambda words: lambda changes, id: changes.add(id, words)
        accept = lambda words: self.act(lambda: self.session.change_class(plan(words), card, f"added {read_line(words).name}"))
        self.dialogs.ask_text(f"New {what} of “{card.label}”:  {example}", "" if what == "attribute" else "name()", accept, problem_with=lambda words: self.session.class_problem(plan(words), card))

    # Ask for the name of a new class in the file of this one.
    def new_class(self, card: SceneCard, extending: bool) -> None:
        plan = lambda words: lambda changes, id: changes.new_class(id.rpartition(":")[0], words, id if extending else None)
        accept = lambda words: self.act(lambda: self.session.change_class(plan(words), card, f"made the class {words.strip()}"))
        title = f"Name of a new class that extends “{card.label}”" if extending else "Name of the new class"
        self.dialogs.ask_text(title, "", accept, problem_with=lambda words: self.session.class_problem(plan(words), card))

    # Show all places of a class or a member and ask for another name.
    def rename_in_code(self, card: SceneCard, member: str | None, typed: str | None = None) -> None:
        session = self.session
        try:
            id, names = session.class_of(card), session.class_names
            name = names.of_member(id, member) if member is not None else names.of_class(id)
        except NotPossible as reason:
            session.message = str(reason)
            return
        accept = lambda *answer: self.act(lambda: session.rename_in_code(name, *answer))
        ask_new_name(self.dialogs, name, names.find(name), session.folder, lambda new: names.about_new(name, new), accept, typed)

    # Say what would go from the code and what still uses it, and ask.
    def delete_from_code(self, card: SceneCard, member: str | None) -> None:
        session = self.session
        plan = session.plan_deleting(card, member)
        if plan is None:
            return
        edit, uses = plan
        what = f"“{card.label}.{member}”" if member is not None else f"the class “{card.label}”"
        lines = [f"This changes {', '.join(one.source.name for one in edit.changes[:4])}{' and more' if len(edit.changes) > 4 else ''}. Ctrl+Z takes it back."]
        if uses:
            lines += [f"{len(uses)} place{'s' if len(uses) != 1 else ''} still use{'s' if len(uses) == 1 else ''} it and will not work any more:", *uses[:MOST_USES]]
            lines += [f"… and {len(uses) - MOST_USES} more"] if len(uses) > MOST_USES else []
        accept = lambda: self.act(lambda: session.do_in_code(edit, f"deleted {what}"))
        self.dialogs.ask_sure(f"Delete {what} from the project?", lines, "Delete", accept)

    # Show the whole file of a piece, with the piece chosen.
    def show_in_file(self, card: SceneCard, number: int) -> None:
        opened = self.session.open_file_of(card, number)
        if opened is None:
            return
        file, start = opened
        self._show_text(file, may_list(file.path))
        if start is not None and self.editor.list is not None:
            self.editor.settle(*self.canvas_size())
            self.editor.list.choose_at(start)
        elif start is not None:
            self.editor.buffer.go((file.text.count("\n", 0, start), 0))
            self.editor.view.show_cursor()

    # Show the chosen rows of the list on the canvas: on a new card, or on one that is there.
    def rows_on_canvas(self, onto: str | None) -> None:
        editor, session = self.editor, self.session
        found = editor.list.found
        file = os.path.relpath(editor.file.path, session.folder)
        places = [Place(file, mark_of(found, piece)) for piece in editor.list.chosen_tops()]
        if not places:
            editor.message = "Choose rows first"
            return
        result = session.show_pieces(places, editor.file.card) if onto is None else session.add_pieces(onto, places)
        editor.message, session.message = session.message or "It is on the canvas now", ""
        if result.ok and editor.buffer.changed:
            editor.message += ", and shows what is saved"

    # Follow or rename a name of the text. A key means the only name there is, or asks which one.
    def about_name(self, what: str) -> None:
        editor, (verb, _sign, number) = self.editor, what.partition(":")
        names = editor.names_here()
        where = verb.startswith("where")
        if not names:
            editor.message = "No class, id, variable or link to a file here"
        elif number or len(names) == 1:
            name = names[int(number or 0)]
            (self.show_uses if where else self.ask_rename)(self.session.names.known_as(editor.file.path, name))
        else:
            chosen = lambda place: self.act(lambda: self.about_name(f"{'where' if where else 'rename'}:{place}"))
            self.dialogs.show_list("Which name?", [name.shown for name in names], chosen)

    # List all places of a name. A click goes there.
    def show_uses(self, name: Name) -> None:
        session, uses = self.session, self.session.names.find(name)
        path = session.folder / name.words
        # What a link leads to comes before the other links.
        places = [(path, 1)] if name.kind == "file" and looks_like_text(path) else []
        entries = [f"{name.words} · the file itself"] if places else []
        places += [(one.path, one.line) for one in uses]
        entries += [f"{os.path.relpath(one.path, session.folder)} · line {one.line} · {one.words}" + ("" if one.sure else "   (only a word in a text)") for one in uses]
        if not places:
            self.editor.message = f"{name.shown or name.words} is in no saved file of this folder"
            return
        self.dialogs.show_list(f"Where is {name.shown}?", entries, lambda number: self.act(lambda: self.go_to_line(*places[number])))

    # Go to a line of a file in the editor.
    def go_to_line(self, path: Path, line: int) -> None:
        editor = self.editor
        if isinstance(editor.file, PieceFile) or editor.file.path != path:
            if editor.buffer.changed:
                editor.message = "Save first, then follow the name"
                return
            file = self.session.open_path(path)
            if file is None:
                editor.message, self.session.message = self.session.message, ""
                return
            self.close_text()
            self._show_text(file, None)
        self.editor.settle(*self.canvas_size())
        self.editor.go_to_line(line)

    # Ask for a new name for all places. What is not saved would get lost, so it is saved first.
    def ask_rename(self, name: Name) -> None:
        editor, session = self.editor, self.session
        if editor.buffer.changed:
            editor.message = "Save first, then rename"
            return
        if name.kind == "file":
            editor.message = "A file gets another name with “Rename file…” on its card"
            return

        # Rename, and say in the editor what happened.
        def accept(new: str, uses: list[Use]) -> None:
            session.rename_everywhere(name, new, uses)
            session.follow_text(editor)
            editor.message, session.message = session.message, ""

        ask_new_name(self.dialogs, name, session.names.find(name), session.folder, lambda new: session.names.about_new(name, new), lambda *answer: self.act(lambda: accept(*answer)))

    # Show a text that was opened. None means that it could not be read.
    def _show_text(self, file: TextFile | None, as_list: bool | None) -> None:
        if file is None:
            return
        self.pointer.cancel()
        self.editor = TextEditor(file, WindowClipboard(), self._text_size, self._as_code.get(file.path))
        if as_list or (as_list is None and file.path in self._as_list):
            self.editor.show_list()
        self._remember_look()
        self.end_drawing()
        dpg.hide_item(CANVAS_BAR)
        dpg.show_item(TEXT_BAR)
        self.field.start()

    # Show the text as code, or as plain text again, and remember that for this file.
    def switch_code(self) -> None:
        self.editor.set_code(not self.editor.code)
        self._as_code[self.editor.file.path] = self.editor.code
        self._remember_look()

    # Show the text as a nested list, or as words again.
    def switch_list(self) -> None:
        if self.editor.list is not None:
            self.editor.show_text()
        else:
            self.editor.show_list()
        self._remember_look()

    # Remember how the file is seen. The buttons say what they lead to, and hide when they mean nothing.
    def _remember_look(self) -> None:
        path, as_list = self.editor.file.path, self.editor.list is not None
        # How one piece is seen says nothing about its file.
        if not isinstance(self.editor.file, PieceFile):
            (self._as_list.add if as_list else self._as_list.discard)(path)
        dpg.set_item_label("text_code", "Plain" if self.editor.code else "Code")
        dpg.set_item_label("text_list", "Text" if as_list else "List")
        dpg.configure_item("text_code", show=not as_list)
        dpg.configure_item("text_list", show=may_list(path))

    # Go back to the canvas. Unsaved words need a decision first.
    def close_text(self, throw_away: bool = False) -> None:
        editor = self.editor
        if editor.buffer.changed and not throw_away:
            self.dialogs.ask_sure(
                "Not saved yet",
                [f"“{editor.file.title}” has changes that are not saved."],
                "Save and close",
                lambda: self.act(lambda: self.save_text(then_close=True)),
                no="Go on writing",
                other=("Throw away", lambda: self.act(lambda: self.close_text(throw_away=True))),
            )
            return
        self.session.drop_draft(editor)
        self._text_size = editor.view.size
        editor.close()
        self.editor = None
        self.field.stop()
        dpg.hide_item(TEXT_BAR)
        dpg.show_item(CANVAS_BAR)

    # Save the text, and ask when that is not simple.
    def save_text(self, then_close: bool = False, **how) -> None:
        editor, name = self.editor, self.editor.file.title
        outcome = self.session.save_text(editor, **how)
        questions = {
            "changed": ([f"Another program changed “{name}” since you opened it.", "Ctrl+Z on the canvas would bring its text back."], "Write mine over it", {"sure": True}),
            "gone": ([f"“{name}” is not there any more."], "Make it again", {"sure": True}),
            "letters": ([f"The old encoding of “{name}” ({editor.file.encoding}) does not know all letters you typed."], "Save as UTF-8", {"as_utf8": True}),
        }
        if outcome in questions:
            lines, yes, more = questions[outcome]
            again = {**how, **more}
            self.dialogs.ask_sure("Save?", lines, yes, lambda: self.act(lambda: self.save_text(then_close, **again)))
            return
        editor.message, self.session.message = self.session.message, ""
        if outcome == "saved" and then_close:
            self.close_text()
            self.session.message = f"Saved “{name}”. Ctrl+Z takes it back."

    # Do what a button or a menu entry of the text says.
    def do_in_text(self, what: str) -> None:
        editor = self.editor
        if editor is None:
            return
        # Letters typed just before belong in front of this.
        editor.type(self.field.take())
        # A row that is being typed is kept first, or it stays open with the reason.
        if what not in ("undo", "redo", "cut", "copy", "paste", "all") and not editor.finish_row():
            return
        if self.note is not None and what in ("save", "close"):
            self.save_note() if what == "save" else self.finish_note()
            return
        if self.note is not None and what in NOTE_BUTTONS.values() and what not in ("undo", "redo"):
            self.note.do(what)
            return
        if what in ("where_name", "rename_name") or what.startswith(("where:", "rename:")):
            self.about_name(what)
            return
        if what == "on_canvas" or what.startswith("onto:"):
            self.rows_on_canvas(what.removeprefix("onto:") if what != "on_canvas" else None)
            return
        {
            "save": self.save_text,
            "close": self.close_text,
            "undo": editor.step,
            "redo": lambda: editor.step(redo=True),
            "find": editor.open_search,
            "code": self.switch_code,
            "list": self.switch_list,
            "cut": editor.cut,
            "copy": editor.copy,
            "paste": editor.paste,
            "all": editor.select_all,
            "change_row": editor.change_row,
            "new_row": editor.new_row,
            "new_inside": lambda: editor.new_row(inside=True),
            "take_out": editor.take_out,
            **{f"move_{way}": lambda way=way: editor.move_rows(way) for way in ("up", "down", "in", "out")},
            "only_this": lambda: editor.list.only_this(),
            "fold_all": lambda: editor.list.fold_all(True),
            "unfold_all": lambda: editor.list.fold_all(False),
        }[what]()

    # A key was pressed in the text. Letters come through the hidden field instead.
    def key_in_text(self, key: int) -> None:
        control = dpg.is_key_down(dpg.mvKey_LControl) or dpg.is_key_down(dpg.mvKey_RControl)
        shift = dpg.is_key_down(dpg.mvKey_LShift) or dpg.is_key_down(dpg.mvKey_RShift)
        editor, name = self.editor, key_name(key, control)
        if control and key in _LETTER_KEYS:
            if self.note is not None:
                # The letters of a note belong to its card.
                self.session.run(letters_command([self.note.card.placement_id], _LETTER_KEYS[key]))
            else:
                editor.size_letters(_LETTER_KEYS[key])
            return
        # Without the search Enter is a letter like others, and so is Tab without Shift. With Ctrl it makes a new row in a list.
        alt = dpg.is_key_down(dpg.mvKey_LAlt) or dpg.is_key_down(dpg.mvKey_RAlt)
        new_row = name == "enter" and control and self.note is None and editor.list is not None
        if name is None or (name == "enter" and not editor.searching and not new_row) or (name == "tab" and not shift):
            return
        # The field pastes and cuts too, and that must not count as typed.
        if not control or new_row:
            editor.type(self.field.take())
        self.field.skip()
        self.session.message = ""
        wanted = editor.key(name, shift, control, alt) if self.note is None else editor.key(name, shift, control)
        if wanted is not None:
            self.do_in_text(wanted)

    # A button went down on the text.
    def press_in_text(self, button: int) -> None:
        editor = self.editor
        editor.type(self.field.take())
        if button == dpg.mvMouseButton_Left:
            shift = dpg.is_key_down(dpg.mvKey_LShift) or dpg.is_key_down(dpg.mvKey_RShift)
            control = dpg.is_key_down(dpg.mvKey_LControl) or dpg.is_key_down(dpg.mvKey_RControl)
            if self.note is not None:
                editor.press(*self._in_editor(), shift=shift)
            else:
                editor.press(*self._in_editor(), shift=shift, control=control)
        elif button == dpg.mvMouseButton_Right and self.note is None and editor.list is not None:
            # The menu is about the row under the pointer.
            if not editor.finish_row():
                return
            editor.list.follow()
            row = editor.list.row_at(self._in_editor()[1])
            if row is not None and row.number not in editor.list.chosen:
                editor.list.choose(row)
            elif row is not None:
                editor.list.current = row
            cards = None if isinstance(editor.file, PieceFile) else [(card.placement_id, card.label) for card in self.session.piece_cards()]
            self.dialogs.show_menu(build_list_menu(bool(editor.list.chosen), editor.file.writable, cards, editor.names_here()), lambda action: self.act(lambda: self.do_in_text(action.id)))
        elif button == dpg.mvMouseButton_Right:
            chosen = editor.buffer.selection() is not None
            menu = build_writing_menu(chosen) if self.note is not None else build_text_menu(chosen, editor.file.writable, editor.code, editor.names_here())
            self.dialogs.show_menu(menu, lambda action: self.act(lambda: self.do_in_text(action.id)))

    # Do what belongs to one frame while a text is edited.
    def _text_frame(self) -> None:
        editor = self.editor
        enter_down = dpg.is_key_down(dpg.mvKey_Return) or dpg.is_key_down(dpg.mvKey_NumPadEnter)
        self._enter_is_held = self._enter_is_held and enter_down
        if not self.dialogs.open:
            typed = self.field.take()
            if self.note is None and editor.list is not None:
                # Enter opens a row and also finishes it, so holding it must not do both.
                if self._enter_is_held:
                    typed = typed.lstrip("\n")
                self._enter_is_held = self._enter_is_held or (enter_down and typed.endswith("\n"))
            if typed:
                self.session.message = ""
                self.act(lambda: editor.type(typed))
            if not self.dialogs.menu_open:
                self.field.keep_focus()
        # Beyond the edge the text moves on while the pointer rests.
        if editor.dragging:
            self.act(lambda: editor.drag(*self._in_editor()))
        # Both must run, so no shortcut between them.
        follow = self.session.follow_note if self.note is not None else self.session.follow_text
        if any([editor.tick(), follow(editor)]):
            self.needs_drawing = True

    # Keep what is not saved, because the window closes.
    def close(self) -> None:
        if self.note is not None:
            self.finish_note()
        elif self.editor is not None:
            self.editor.type(self.field.take())
            self.editor.finish_row()
            self.session.keep_draft(self.editor)
            self.editor.close()

    # ---- menus and dialogs ----

    # Do what the canvas asked the window for.
    def serve(self, request: Request | None, at: tuple[float, float] | None = None) -> None:
        self.needs_drawing = True
        if request is None:
            return
        session = self.session
        if request.kind == "edit_note":
            self.edit_note(request.card, at)
        elif request.kind == "edit_text":
            self.edit_text(request.card)
        elif request.kind == "edit_piece":
            self.edit_piece(request.card, session.piece_at(request.card, request.place[1]))
        elif request.kind == "edit_class":
            # On a member its line is changed, everywhere else the code of the whole class.
            member = session.member_at(request.card, request.place[1])
            if member is None:
                self.edit_class(request.card)
            else:
                self.change_member(request.card, member)
        elif request.kind == "write_here":
            self.write_here(request.place)
        elif request.kind == "write_in":
            self.write_in(request.card)
        elif request.kind == "edit_command":
            self.ask_command(request.card)
        elif request.kind == "send_line":
            self.ask_line(request.card)
        elif request.kind == "follow_link":
            session.follow_link(request.card, *self.canvas_size())
        elif request.kind == "rename":
            self.ask_name(request.card)
        elif request.kind == "card_menu" and request.card.ends is not None:
            ends = [(name, short_name(session.scene.card_by_id(name))) for name in request.card.ends]
            menu = build_relation_menu(request.card, ends, session.script_state(request.card), session.connected_count(request.card), session.is_fixed(request.card))
            self.dialogs.show_menu(menu, lambda action: self.choose(action, request.card))
        elif request.kind == "canvas_menu":
            hidden = [
                card.placement_id
                for card in session.scene.cards
                # The window of a group speaks only of what is in the group.
                if card.hidden and (session.scene.focus is None or card.placement_id in session.scene.in_focus())
            ]
            # Rows do not show places, so new cards go where there is room.
            place = session.room_below() if session.in_rows else request.place
            menu = build_canvas_menu(*place, hidden_ids=hidden, perspective=session.perspective, running=session.running_count(), gone=session.gone_things(), found=bool(session.findings), relations=session.count_joined(), in_database=session.in_database, without_card=len(session.without_card))
            self.dialogs.show_menu(menu, lambda action: self.choose(action, None))
        elif request.kind == "card_menu":
            selected = session.scene.selected_ids()
            around = session.scene.groups_around().get(request.card.placement_id)
            chosen = [session.scene.card_by_id(name) for name in selected]
            menu = build_context_menu(
                request.card,
                session.registry,
                selected=selected,
                inside=request.inside,
                relations=len(session.relation_list(request.card)),
                unlocked=request.card.placement_id in session.scene.unlocked,
                group=session.shown(around).label if around is not None else None,
                chosen_groups=[(card.placement_id, session.shown(card).label) for card in chosen if card.members is not None],
                perspective=session.perspective,
                script=session.script_state(request.card),
                hears=session.hears(request.card),
                connected=session.connected_count(request.card),
                scripted=session.is_script(request.card),
                part=session.part_of(request.card),
                editable=session.can_edit(request.card),
                listable=session.can_list(request.card),
                gone=session.gone_things(request.card) if request.card.members is not None else None,
                waiting=session.waiting_name(),
                views=bool(session.views),
                fixed=session.is_fixed(request.card),
                piece=session.about_piece(request.card, request.place[1]),
                browsable=session.can_browse(request.card),
                programs=session.programs_for(request.card),
                playing=session.play_label(request.card),
                own_looks=session.looks_for(request.card),
                member=session.member_at(request.card, request.place[1]),
            )
            self.dialogs.show_menu(menu, lambda action: self.choose(action, request.card, request))

    # Run a chosen menu entry: requests are for the window, everything else is a command.
    def choose(self, action: ActionDescriptor, card: SceneCard | None, asked: Request | None = None) -> None:
        command: Command = action.build_command()
        requests = {
            "inspect": lambda: self.inspect(card),
            "edit_note": lambda: self.edit_note(card),
            "edit_text": lambda: self.edit_text(card, as_list=False),
            "edit_piece": lambda: self.edit_piece(card, command.payload["number"]),
            "piece_in_file": lambda: self.show_in_file(card, command.payload["number"]),
            "show_uml": lambda: self.session.show_uml(card),
            "show_joined": lambda: self.session.show_joined(card),
            "edit_class": lambda: self.edit_class(card),
            "stop_extending": lambda: self.session.stop_extending(card),
            "change_member": lambda: self.change_member(card, command.payload["member"]),
            "rename_member": lambda: self.rename_in_code(card, command.payload["member"]),
            "delete_member": lambda: self.delete_from_code(card, command.payload["member"]),
            "add_attribute": lambda: self.add_member(card, "name: type = value", "attribute"),
            "add_method": lambda: self.add_member(card, "name(parameter: type): result", "method"),
            "rename_class": lambda: self.rename_in_code(card, None),
            "new_subclass": lambda: self.new_class(card, True),
            "new_class": lambda: self.new_class(card, False),
            "delete_class": lambda: self.delete_from_code(card, None),
            "add_belonging": lambda: self.session.add_what_belongs(card, command.payload["number"]),
            "open_browser": lambda: self.session.open_in_browser(card),
            "open_list": lambda: self.edit_text(card, as_list=True),
            "edit_portal_target": lambda: self.ask_target(card),
            "rename": lambda: self.ask_name(card),
            "ask_canvas_link": lambda: self.ask_canvas_link((command.payload["x"], command.payload["y"])),
            "enter_portal": lambda: self.session.enter_card(card),
            "open_beside": lambda: self.open_beside(command.payload["to"]),
            "open_window": lambda: self.open_window(card),
            "enter_card": lambda: self.session.enter_card(card),
            "use_here": lambda: self.use_here(card, asked),
            "make_real_copy": lambda: self.session.make_real_copy(card),
            "go_to_source": lambda: self.session.go_to_source(card, *self.canvas_size()),
            "follow_link": lambda: self.session.follow_link(card, *self.canvas_size()),
            "ask_unix_link": lambda: self.ask_unix_link((command.payload["x"], command.payload["y"])),
            "draw": self.begin_drawing,
            "write_in": lambda: self.write_in(card),
            "use_look": lambda: self.use_look(card, look_from(command.payload["look"])),
            "ask_look": lambda: self.ask_look(card, look_from(command.payload.get("look"))),
            "run_look": lambda: self.session.run_look(card),
            "drop_look": lambda: keep_look(None, command.payload["name"]),
            "play": lambda: self.session.play_or_pause(card),
            "open_with": lambda: self.session.open_with(card, command.payload["program"]),
            "ask_color": lambda: self.ask_color(command.payload["placement_ids"]),
            "ask_new_file": lambda: self.ask_new_file((command.payload["x"], command.payload["y"])),
            "ask_new_folder": lambda: self.ask_new_file((command.payload["x"], command.payload["y"]), folder=True),
            "ask_note_to_file": lambda: self.ask_note_to_file(card),
            "ask_link_to_card": lambda: self.ask_link_to_card(card),
            "unlock": lambda: self.session.set_unlocked(card, True),
            "lock": lambda: self.session.set_unlocked(card, False),
            "ask_rename_file": lambda: self.ask_rename_file(card),
            "ask_move_file": lambda: self.ask_move_file(card),
            "ask_copy_file": lambda: self.ask_copy_file(card),
            "ask_trash_file": lambda: self.ask_trash_file(card),
            "run_script": lambda: self.session.run_script(card),
            "ask_command": lambda: self.ask_command(None, (command.payload["x"], command.payload["y"])),
            "show_library": lambda: self.show_library(card),
            "ask_monitor": lambda: self.ask_monitor((command.payload["x"], command.payload["y"])),
            "edit_command": lambda: self.ask_command(card),
            "send_line": lambda: self.ask_line(card),
            "end_input": lambda: self.session.end_input(card),
            "stop_script": lambda: self.session.stop_script(card),
            "ask_repeat": lambda: self.ask_repeat(card),
            "whole_output": lambda: self.show_output(card),
            "ask_values": lambda: self.ask_values(card),
            "ask_make_folder": lambda: self.ask_make_folder(card),
            "kind": lambda: self.ask_kind(card.arrow or Kind(card.label)),
            "kinds": self.list_kinds,
            "views": self.list_views,
            "open_with_view": lambda: self.ask_view_for(card),
            "relate": self.ask_relation,
            "relate_across": lambda: self.ask_across(self.session.ends_of(self.session.scene.selected_ids() or [card.placement_id])),
            "relate_inside": lambda: self.ask_across(self.session.ends_of([], (asked.inside, asked.inside_folder))),
            "go_away": lambda: self.session.follow_tag(card, *self.canvas_size(), command.payload["number"]),
            "relations": lambda: self.list_relations(card),
            "go_to_card": lambda: self.session.look_at_card(command.payload["placement_id"], *self.canvas_size()),
            "go_to_home": lambda: self.edit_what_says(self.session.scene.card_by_id(card.ends[0])) if OF_CODE in card.extra else self.session.go_home_of(card, *self.canvas_size()),
            "reload": self.session.reload,
            "stop_all": self.session.stop_everything,
            "fit": self.fit,
            "tidy": self.tidy,
            "perspective": lambda: self.switch_perspective(command.payload["to"]),
            "most_connected": self.list_most_connected,
            "show_things": self.show_things,
            "show_code": self.session.show_code,
            "analyse": self.analyse,
            "keep_library": lambda: self.session.keep_library_in(command.payload["to"]),
            "findings": self.list_findings,
            "ask_export": self.ask_export,
            "ask_import": self.ask_import,
        }
        if command.name in requests:
            self.act(requests[command.name])
            return
        # A portal opened beside its folder must not cover other cards.
        if action.id == "open_as_portal":
            place = command.payload
            place["x"], place["y"] = self.session.scene.free_spot(place["x"], place["y"], place["w"], place["h"])
        result = self.session.run(command)
        self.needs_drawing = True
        # A new card is chosen, and a new note is ready to be written.
        if result.ok and command.name in ("add_note", "add_portal"):
            select_only(self.session.scene, command.payload["placement_id"])
            if self.session.in_rows:
                self.session.look_at_card(command.payload["placement_id"], *self.canvas_size())
            if command.name == "add_note":
                self.edit_note(self.session.scene.card_by_id(command.payload["placement_id"]))

    # List the views. A click uses one; the first entries leave, change or make one.
    def list_views(self) -> None:
        session = self.session
        used = session.own_view
        entries = []
        if used is not None:
            entries.append((f"Everything (leave “{used.name}”)" if used.name else "Everything", session.leave_view))
            if used.key in session.views:
                entries.append((f"Change “{used.name}”…", lambda: self.ask_view(session.views[used.key])))
        entries.append(("New view of what is shown…", self.ask_view))
        entries += [(describe_view(view, session.folder), lambda view=view: session.use_view(view)) for view in session.views.values()]
        self.dialogs.show_list("Views", [shown for shown, _do in entries], lambda number: self.act(entries[number][1]))

    # Ask what a view shows, beginning with what the window shows now.
    def ask_view(self, old: SavedView | None = None) -> None:
        session = self.session
        ask_view(
            self.dialogs,
            session.view_now(old.name if old is not None else ""),
            old,
            session.folder,
            lambda view, everywhere: self.act(lambda: session.save_view(view, old, everywhere)),
            lambda view: self.act(lambda: session.try_view(view)),
            lambda: self.act(lambda: session.remove_view(old)),
        )

    # Ask with which view the folder behind a card opens in a window of its own.
    def ask_view_for(self, card: SceneCard) -> None:
        folder = self.session.folder_for_window(card)
        if folder is None:
            return
        views = list(views_around(folder).values())
        if not views:
            self.session.message = "No view can be used there yet. Press V to make one."
            return
        self.dialogs.show_list("Open with a view", [describe_view(view, folder) for view in views], lambda number: self.act(lambda: self.open_window(card, views[number])))

    # Open the folder behind a card in a window of its own, with a view when one is given.
    def open_window(self, card: SceneCard, view: SavedView | None = None) -> None:
        folder = self.session.folder_for_window(card)
        if folder is not None:
            group = card.placement_id if card.kind == "group" else None
            reason = self.windows.open(folder, group=group, view=view.name if view is not None else None)
            name = self.session.shown(card).label if group is not None else folder.name or folder
            # A warning about saving is more important than good news.
            self.session.message = reason or self.session.message or f"“{name}” opens in a new window"

    # Open this folder in a second window that shows another perspective.
    def open_beside(self, other: str) -> None:
        session = self.session
        # The new window reads the disk.
        session.message = ""
        session.flush()
        # Flying always shows everything, not one group.
        focus = session.scene.focus if other != "3d" else None
        session.message = self.windows.open(session.folder, other, focus) or session.message or f"The {other if other != '3d' else '3D picture'} opens in a new window"

    # Link the thing that was pointed at inside a portal, beside that portal.
    def use_here(self, portal: SceneCard, asked: Request) -> None:
        inside = asked.inside
        place = self.session.scene.free_spot(portal.x + portal.w + 40.0, portal.y, inside.w, inside.h)
        if self.session.use_here(inside, asked.inside_folder, place).ok:
            select_only(self.session.scene, self.session.scene.cards[-1].placement_id)

    # Begin to write in a note: on its card, or in a dialog where the card is not seen. A double-click says where.
    def edit_note(self, card: SceneCard, at: tuple[float, float] | None = None) -> None:
        # Say no before anything is typed, not after.
        if card.proxy is not None and not may_edit_source(card):
            self.session.message = READ_ONLY_REASON
            return
        if self.session.is_fixed(card):
            self.session.message = ARRIVED_REASON
            return

        if not self.session.in_rows and any(one.card.placement_id == card.placement_id for one in self.session.scene.layout()):
            self.write_on_card(card, at)
            return
        # The note may change in another window while the user types here.
        began_with = card.note_text
        accept = lambda text: self.act(lambda: self.session.write_note(card, began_with, text))
        self.dialogs.ask_text("Edit note", began_with, accept, multiline=True)

    # Write in a note directly on its card.
    def write_on_card(self, card: SceneCard, at: tuple[float, float] | None) -> None:
        session = self.session
        self.pointer.cancel()
        # The view may move, but the clicked place is still the same on the canvas.
        spot = session.camera.screen_to_world(*at) if at is not None else None
        session.come_near(card.placement_id, *self.canvas_size())
        self.editor = editor = session.write_on(card, WindowClipboard())
        self.end_drawing()
        dpg.hide_item(CANVAS_BAR)
        dpg.show_item(NOTE_BAR)
        self.field.start()
        # Drawing it once tells the editor where its words are.
        draw_canvas(session, *self.canvas_size())
        if card.note_text == NOTE_PLACEHOLDER:
            # The first letter takes the place of the words that every new note has.
            editor.buffer.select_all()
        elif spot is not None:
            editor.put_cursor(*session.camera.world_to_screen(*spot))
        else:
            editor.buffer.go(editor.buffer.end())
            editor.reveal()
        editor.view.show_cursor()

    # Save a note and go on writing.
    def save_note(self) -> None:
        if self.session.save_note(self.note):
            self.note.message = self.session.message or "Saved"
            self.session.message = ""

    # End the writing and save the note.
    def finish_note(self) -> None:
        editor = self.note
        editor.type(self.field.take())
        self.editor = None
        self.field.stop()
        dpg.hide_item(NOTE_BAR)
        dpg.show_item(CANVAS_BAR)
        if not self.session.finish_note(editor):
            self.session.message += " — Your words are kept: open the note again to see them."

    # Ask where a portal should lead.
    def ask_target(self, card: SceneCard) -> None:
        folder = self.session.folder
        self.dialogs.ask_text(
            "Set portal target (a folder, seen from this one)",
            portal_target_path(card) or "",
            lambda text: self.act(lambda: self.session.run(set_portal_target_command(card.placement_id, text))),
            browse_from=folder,
            browsed=lambda chosen: os.path.relpath(chosen, folder),
        )

    # Ask where a new link should lead, and put it on the canvas.
    def ask_canvas_link(self, place: tuple[float, float]) -> None:
        folder = self.session.folder

        # Say what is wrong with a path. One with ${values} can only be checked where the link lies.
        def problem(text: str) -> str | None:
            path = text.strip()
            fine = "${" in path or (path and resolve_portal_target_folder(folder, path).is_dir())
            return None if fine else f"Folder not found: {path or '(nothing was typed)'}"

        # Put the link there and choose it.
        def accept(text: str) -> None:
            path = text.strip()
            command = add_canvas_link_command(*place, path, name_of_target(folder, path))
            if self.session.run(command).ok:
                select_only(self.session.scene, command.payload["placement_id"])

        self.dialogs.ask_text(
            "Link to which canvas?  (a folder; .. is the folder above)",
            "",
            lambda text: self.act(lambda: accept(text)),
            browse_from=folder,
            browsed=lambda chosen: os.path.relpath(chosen, folder),
            suggestions=self._folders_to_offer(),
            yes="Add",
            problem_with=problem,
        )

    # List the folders on this canvas, and the one above, as places to put a file.
    def _folders_to_offer(self, card: SceneCard | None = None) -> list[str]:
        folders = [
            other.source_path
            for other in self.session.scene.cards
            if other.kind == "folder" and other.proxy is None and other.source_path and other is not card
        ]
        return ["..", *folders][:9]

    # Ask which folder to work in.
    def ask_folder(self) -> None:
        folder = self.session.folder
        self.dialogs.ask_text(
            "Open which folder?  (.. is the folder above)",
            str(folder),
            lambda text: self.act(lambda: self.session.open_folder(text)),
            browse_from=folder,
            suggestions=self._folders_to_offer(),
            yes="Open",
        )

    # Ask for a new name of the real file.
    def ask_rename_file(self, card: SceneCard) -> None:
        name = card.placement_id
        accept = lambda text: self.act(lambda: self.session.run(rename_file_command(name, text)))
        self.dialogs.ask_text(f"Rename “{card.source_path}” on disk", card.source_path, accept)

    # Ask for the folder a real file should move to.
    def ask_move_file(self, card: SceneCard) -> None:
        folder, name = self.session.folder, card.placement_id
        self.dialogs.ask_text(
            f"Move “{card.source_path}” to which folder?  (.. is the folder above)",
            "",
            lambda text: self.act(lambda: self.session.run(move_file_command(name, text))),
            browse_from=folder,
            browsed=lambda chosen: os.path.relpath(chosen, folder),
            suggestions=self._folders_to_offer(card),
        )

    # Ask where a copy of a real file should go.
    def ask_copy_file(self, card: SceneCard) -> None:
        folder, name = self.session.folder, card.placement_id
        stem, ending = os.path.splitext(card.source_path)
        self.dialogs.ask_text(
            f"Copy “{card.source_path}”: type a new name, or choose a folder",
            f"{stem} copy{ending}",
            lambda text: self.act(lambda: self.session.run(copy_file_command(name, text))),
            browse_from=folder,
            browsed=lambda chosen: os.path.relpath(chosen, folder),
            suggestions=self._folders_to_offer(card),
        )

    # Ask where a Unix link to a real file should go.
    def ask_link_to_card(self, card: SceneCard) -> None:
        folder, name = self.session.folder, card.placement_id
        stem, ending = os.path.splitext(card.source_path)
        self.dialogs.ask_text(
            f"Unix link to “{card.source_path}”: type a name, or choose a folder",
            f"{stem} link{ending}",
            lambda text: self.act(lambda: self.session.run(link_to_card_command(name, text))),
            browse_from=folder,
            browsed=lambda chosen: os.path.relpath(chosen, folder),
            suggestions=self._folders_to_offer(card),
            yes="Make link",
        )

    # Ask what a new Unix link in this folder should lead to.
    def ask_unix_link(self, place: tuple[float, float]) -> None:
        folder = self.session.folder

        # Say what is wrong with a path.
        def problem(text: str) -> str | None:
            path = text.strip()
            there = path and os.path.exists(folder / os.path.expanduser(path))
            return None if there else f"There is nothing at “{path}”" if path else "Type a file or a folder"

        self.dialogs.ask_text(
            "Unix link to which file or folder?",
            "",
            lambda text: self.act(lambda: self.session.run(link_here_command(*place, text))),
            browse_from=folder,
            browsed=lambda chosen: os.path.relpath(chosen, folder),
            suggestions=self._folders_to_offer(),
            yes="Make link",
            problem_with=problem,
        )

    # Ask for a colour that is not in the menu.
    def ask_color(self, names: list[str]) -> None:
        card = self.session.scene.find_card(names[0])
        problem = lambda text: None if is_color(text.strip()) else "Write # and six signs from 0 to f, such as #68a0f0"
        accept = lambda text: self.act(lambda: self.session.run(color_command(names, text.strip())))
        self.dialogs.ask_text("Which colour? # and two signs each for red, green and blue", card.extra.get("color") or "#68a0f0", accept, yes="Take it", problem_with=problem)

    # Say why a new file cannot have a name, or None when it can.
    def _taken_name(self, text: str) -> str | None:
        name = text.strip()
        taken = not bad_name(name) and os.path.lexists(self.session.folder / name)
        return f"There is already something called “{name}”" if taken else bad_name(name)

    # Ask for the name of a new file or folder. A new file is opened, because somebody wants to write in it.
    def ask_new_file(self, place: tuple[float, float], folder: bool = False) -> None:
        # Make it, and show the editor.
        def make(text: str) -> None:
            if self.session.run(new_file_command(*place, text, folder=folder)).ok and not folder:
                card = self.session.scene.find_card(f"{FILE_ID_PREFIX}{text.strip()}")
                if card is not None and self.session.can_edit(card):
                    self.edit_text(card)

        title = "What should the new folder be called?" if folder else "What should the new text file be called? For example notes.md or script.sh"
        self.dialogs.ask_text(title, "", lambda text: self.act(lambda: make(text)), yes="Make folder" if folder else "Make file", problem_with=self._taken_name)

    # Ask for the name of the file that a note becomes, and suggest one.
    def ask_note_to_file(self, card: SceneCard) -> None:
        taken = {path.name.casefold() for path in self.session.folder.iterdir()}
        accept = lambda text: self.act(lambda: self.session.run(note_to_file_command(card.placement_id, text)))
        self.dialogs.ask_text("What should the text file be called?", file_name_for(card.note_text or "", taken), accept, yes="Make file", problem_with=self._taken_name)

    # Ask before a real file goes to the trash, and say what goes with it.
    def ask_trash_file(self, card: SceneCard) -> None:
        name = card.placement_id
        what = "the folder and everything in it" if card.kind == "folder" else "the file"
        if card.leads_to is not None:
            what = "only the link, not what it leads to,"
        lines = [f"This moves {what} to the trash of your desktop: “{card.source_path}”"]
        joins = sum(1 for other in self.session.scene.cards if other.ends is not None and name in other.ends)
        if joins:
            lines.append(f"{joins} relation{'s' if joins != 1 else ''} on this canvas will lose an end or disappear.")
        lines.append("Ctrl+Z brings it back until you leave this canvas.")
        accept = lambda: self.act(lambda: self.session.run(trash_file_command(name)))
        self.dialogs.ask_sure("Move to trash?", lines, "Move to trash", accept)

    # Ask for a command, for a new card or for one that is there. Nothing runs yet.
    def ask_command(self, card: SceneCard | None, place: tuple[float, float] = (0.0, 0.0)) -> None:

        # Put the command on the canvas, or change the one that is there.
        def accept(text: str) -> None:
            words = text.strip()
            if card is None:
                command = add_command_command(*place, words)
                if self.session.run(command).ok:
                    select_only(self.session.scene, command.payload["placement_id"])
            elif words != card.note_text:
                self.session.run(set_note_text_command(card.placement_id, words))

        self.dialogs.ask_text(
            "Which command?  (it runs in this folder when you choose Run)",
            card.note_text if card is not None else "",
            lambda text: self.act(lambda: accept(text)),
            problem_with=lambda text: None if text.strip() else "Type a command, for example: df -h",
        )

    # Show the relations of the folder behind a card, beside that card.
    def show_library(self, card: SceneCard) -> None:
        folder = self.session.folder_for_window(card)
        if folder is not None:
            left, top, wide, _high = self.session.scene.bounds(card.placement_id)
            self.session.show_library(folder, (left + wide + 40.0, top))

    # Ask which monitor to put on the canvas. It runs at once.
    def ask_monitor(self, place: tuple[float, float]) -> None:

        # Put it there and choose it.
        def accept(number: int) -> None:
            card = self.session.add_monitor(MONITORS[number], place)
            if card is not None:
                select_only(self.session.scene, card.placement_id)

        self.dialogs.show_list("Add which monitor?", [one.name for one in MONITORS], lambda number: self.act(lambda: accept(number)))

    # Give a card a look of the user and run it.
    def use_look(self, card: SceneCard, look: Look | None) -> None:
        if look is not None and self.session.run(look_command(card.placement_id, look)).ok:
            self.session.run_look(card)

    # Ask what a look of the user is, for a new one or to change one.
    def ask_look(self, card: SceneCard, look: Look | None) -> None:
        # Say what is wrong with the typed lines, or None.
        def problem_with(text: str) -> str | None:
            try:
                read_look(text)
            except NotALook as reason:
                return str(reason)
            return None

        # Keep it for other cards too, and show it on this one.
        def accept(text: str) -> None:
            wanted = read_look(text)
            keep_look(wanted, look.name if look is not None else "")
            self.use_look(card, wanted)

        words = f"{HELP}\n\n{write_look(look) if look is not None else EXAMPLE}"
        self.dialogs.ask_text("A look of your own", words, lambda text: self.act(lambda: accept(text)), multiline=True, problem_with=problem_with, yes="Keep and run")

    # Ask for a line to send to a running program, and show what it said last.
    def ask_line(self, card: SceneCard) -> None:
        run = self.session.output_of(card)
        last = run.lines[-1][-50:] if run is not None and run.lines else short_name(card)
        accept = lambda text: self.act(lambda: self.session.send_line(card, text))
        self.dialogs.ask_text(f"Send a line to: {last}", "", accept, yes="Send")

    # Ask how often a script should run.
    def ask_repeat(self, card: SceneCard) -> None:
        keeper, count = self.session.timekeeper(card), self.session.connected_count(card)
        what = f"{count} connected cards" if count > 1 else f"“{short_name(card)}”"
        self.dialogs.ask_text(
            f"Run {what} every how many seconds?  (0 ends it)",
            f"{keeper.every:g}" if keeper is not None and keeper.every else "",
            lambda text: self.act(lambda: self.session.repeat_script(card, text)),
            suggestions=["5", "60", "600"],
            yes="Run",
        )

    # List what a script said or what passed through a pipe, the newest lines when there are very many.
    def show_output(self, card: SceneCard) -> None:
        said = self.session.what_was_said(card)
        if said is None or not said[1]:
            self.session.message = "It has not run yet" if said is None else "Nothing was said yet"
            return
        title, lines = said
        self.dialogs.show_list(title, lines[-1000:], lambda _number: None)

    # Ask how the folder should be called that a group turns into.
    def ask_make_folder(self, card: SceneCard) -> None:
        session, name = self.session, card.placement_id
        # Say what is locked before anything is typed, not after.
        reason = session.dispatcher.state.file_lock_reason(make_folder_command(name, ""))
        if reason is not None:
            session.message = reason
            return

        # Say what is wrong with a name, or None.
        def problem_with(text: str) -> str | None:
            wanted = text.strip()
            taken = not bad_name(wanted) and os.path.lexists(session.folder / wanted)
            return f"There is already something called “{wanted}”" if taken else bad_name(wanted)

        self.dialogs.ask_text(
            f"Turn “{session.shown(card).label}” into a real folder called",
            session.shown(card).label,
            lambda text, as_files: self.act(lambda: session.run(make_folder_command(name, text, as_files))),
            problem_with=problem_with,
            box=("Notes become text files", True),
            yes="Make folder",
        )

    # Ask for the values of a group, one per line.
    def ask_values(self, card: SceneCard) -> None:
        # Say what is wrong with the typed lines, or None.
        def problem_with(text: str) -> str | None:
            try:
                read_values(text)
            except NotValues as reason:
                return str(reason)
            return None

        accept = lambda text: self.act(lambda: self.session.run(set_values_command(card.placement_id, read_values(text))))
        title = f"Values in “{self.session.shown(card).label}”: name = value on each line"
        self.dialogs.ask_text(title, write_values(card.values), accept, multiline=True, problem_with=problem_with)

    # Ask how the chosen cards belong together. The card chosen first is the subject.
    def ask_relation(self) -> None:
        session = self.session
        chosen = session.scene.selected_ids()
        if not chosen:
            session.message = "Choose the other thing first, then press R" if session.waiting else "Choose a card first. Ctrl+click adds others."
            return
        # One card alone waits for something on another canvas.
        if session.waiting or len(chosen) == 1:
            self.ask_across(session.ends_of(chosen))
            return
        names = [short_name(session.scene.card_by_id(name)) for name in chosen]
        self.dialogs.ask_text(
            f"{names[0]}  —  … ?  →  {', '.join(names[1:])}",
            "",
            lambda text: self.act(lambda: session.run(relate_command(chosen, text))),
            suggestions=session.words_to_offer(chosen),
        )

    # Let things wait for the other end of a relation, or join them with what waits and ask for the word.
    def ask_across(self, ends: list[End] | None) -> None:
        session = self.session
        if not ends:
            return
        if not session.waiting:
            session.wait_for_other(ends)
            return
        others = [end for end in ends if end.address not in {one.address for one in session.waiting}]
        if not others:
            session.message = "This one waits already. Choose the other thing, here or on another canvas, and press R."
            return
        # Tell apart what is elsewhere.
        name = lambda end: end.name if end.folder == session.folder else f"{end.folder.name}/{end.name}"
        self.dialogs.ask_text(
            f"{', '.join(map(name, session.waiting))}  —  … ?  →  {', '.join(map(name, others))}",
            "",
            lambda text: self.act(lambda: session.relate_with_waiting(ends, text)),
            suggestions=[word for word in session.words_to_offer() if not is_pipe_word(word)],
        )

    # Ask how all arrows with one word look. One that has no folder yet is new.
    def ask_kind(self, kind: Kind) -> None:
        old = kind if kind.folder is not None else None
        ask_kind(
            self.dialogs,
            self.painter,
            kind,
            self.session.folder,
            lambda new, everywhere: self.act(lambda: self.session.save_kind(new, old, everywhere)),
            lambda: self.act(lambda: self.session.remove_kind(kind)),
            taken={one.key for one in self.session.kinds.values() if one.folder == self.session.folder},
        )

    # List the kinds of arrows that hold here. A click changes one, and the first entry makes a new one.
    def list_kinds(self) -> None:
        kinds = [Kind(""), *self.session.kinds.values()]
        entries = ["New kind…", *(describe(kind, self.session.folder) for kind in kinds[1:])]
        self.dialogs.show_list("Kinds of arrows", entries, lambda number: self.ask_kind(kinds[number]))

    # Search all cards by name, and notes by their words too.
    def find_card(self) -> None:
        session = self.session
        entries = session.card_list()
        if not entries:
            session.message = "There are no cards here"
            return
        self.dialogs.show_list(
            "Find a card",
            [shown for shown, _words, _place in entries],
            lambda number: self.act(lambda: session.jump_to(entries[number][2], *self.canvas_size())),
            words=[words for _shown, words, _place in entries],
        )

    # List all relations, or those of one card. A click shows the relation.
    def list_relations(self, card: SceneCard | None = None) -> None:
        session = self.session
        entries = session.relation_list(card)
        if not entries:
            session.message = "No relations yet. Choose two or more cards and press R."
            return
        self.dialogs.show_list(
            f"Relations of {short_name(card)}" if card is not None else "Relations",
            [entry.sentence(session.folder) for entry in entries],
            lambda number: self.act(lambda: session.show_relation(entries[number], *self.canvas_size())),
        )

    # List the things with the most relations. A click shows the thing.
    def list_most_connected(self) -> None:
        session = self.session
        entries = session.most_connected()
        if not entries:
            session.message = "No relations yet. Choose two or more cards and press R."
            return
        self.dialogs.show_list(
            "Most connected",
            [shown for shown, _name in entries],
            lambda number: self.act(lambda: session.jump_to(entries[number][1], *self.canvas_size())),
        )

    # Put what other programs wrote on the canvas and bring it into sight.
    def show_things(self) -> None:
        if self.session.show_things().ok:
            told = self.session.message
            self.session.look_at_cards(self.session.scene.selected_ids(), *self.canvas_size())
            self.session.message = told

    # Begin the analysis. Its answer opens as a list when it comes.
    def analyse(self) -> None:
        self._waits_for_findings = self.session.analyse()

    # List what the analysis found. A click leads to the things, and the last entry keeps the words on the canvas.
    def list_findings(self) -> None:
        session, findings = self.session, self.session.findings or []

        # Show the things of a sentence, or keep all sentences.
        def chosen(number: int) -> None:
            if number < len(findings):
                session.show_finding(findings[number], *self.canvas_size())
            else:
                x, y = session.room_below()
                session.run(add_note_command(x, y, w=520.0, h=60.0 + 40.0 * len(findings), label="What the analysis found", note_text="".join(f"- {one['words']}\n" for one in findings)))

        # Long sentences go on in the next line.
        entries = [textwrap.fill(one["words"], 95) for one in findings] + ["Keep it as a note"]
        self.dialogs.show_list("What stands out", entries, lambda number: self.act(lambda: chosen(number)), wide=True)

    # Ask for the name of the file to export to.
    def ask_export(self) -> None:
        self.dialogs.ask_text(
            "Export to a new file, for other hypergraph programs",
            f"{self.session.folder.name or 'canvas'}.hif.json",
            lambda text: self.act(lambda: self.session.export_hif(text)),
            yes="Export",
        )

    # Ask for the file to import, offering those that are here.
    def ask_import(self) -> None:
        # Ask the disk and not the cards, so a file that was written a moment ago is offered too.
        try:
            names = sorted(entry.name for entry in os.scandir(self.session.folder) if entry.is_file())
        except OSError:
            names = []
        self.dialogs.ask_text(
            "Import which file?  (HIF, made by a hypergraph program)",
            "",
            lambda text: self.act(lambda: self.session.import_hif(text)),
            suggestions=[name for name in names if name.lower().endswith(".json") and not name.startswith(".")][:9],
            yes="Import",
        )

    # Ask for a new name.
    def ask_name(self, card: SceneCard) -> None:
        # Say no before anything is typed, not after.
        if card.written_in is not None and card.across is None:
            self.session.message = f"This relation was written in “{Path(card.written_in).name}”. Go there to change it."
            return
        if self.session.is_fixed(card):
            self.session.message = ARRIVED_REASON
            return
        self.dialogs.ask_text(
            "Rename on this canvas" if card.ends is None else "How do they belong together?",
            card.label,
            lambda text: self.act(lambda: self.session.run(label_command(card.placement_id, text))),
        )

    # Show the facts about a card.
    def inspect(self, card: SceneCard) -> None:
        x, y, w, h = self.session.scene.bounds(card.placement_id)
        lines = [f"Placement: {card.placement_id}", f"Kind: {card.kind or 'n/a'}", f"Label: {card.label or 'n/a'}"]
        if card.source_path:
            lines.append(f"Source path: {card.source_path}")
        lines += [f"Representation: {card.representation_id}", f"Position: {x:g}, {y:g}", f"Size: {w:g} x {h:g}"]
        lines.append(f"Level: {self.session.scene.level(card.placement_id)}")
        if card.leads_to is not None:
            lines.append(f"Unix link to: {card.leads_to}" + (" (cannot be reached)" if card.missing else ""))
        if card.kind == "portal":
            lines.append(f"Target: {portal_target_display_text(card)}")
        if card.proxy is not None:
            lines.append(f"Linked from: {card.proxy['canvas']} ({card.proxy['element']})")
            lines.append("Editing the original: " + ("allowed" if may_edit_source(card) else "not allowed"))
        if card.origin:
            lines.append(f"Copied from: {card.origin.get('canvas')} ({card.origin.get('element')})")
        if card.members is not None:
            lines.append(f"Holds: {len(card.members)} cards")
            lines += [f"Value: {line}" for line in write_values(card.values).splitlines()]
        self.dialogs.show_text("Inspect", lines)

    # ---- every frame ----

    # Rebuild the trail when it changed. The last step is where we are, so it does nothing.
    def _show_trail(self) -> None:
        labels = [place.label for place in self.session.trail]
        if labels == self._shown_trail:
            return
        self._shown_trail = labels
        dpg.delete_item(TRAIL, children_only=True)
        for index, label in enumerate(labels):
            last = index == len(labels) - 1
            dpg.add_button(
                label=label, parent=TRAIL, enabled=not last, user_data=index, callback=lambda _s, _a, step: self.act(lambda: self.session.go_to(step))
            )
            if not last:
                dpg.add_text(">", parent=TRAIL)

    # Name the window after what it shows, so that several can be told apart.
    def _show_title(self) -> None:
        shown = self.session.perspective
        view = self.session.own_view
        how = f" · {view.name}" if view is not None and view.name else f" · {shown}" if shown != "canvas" else ""
        here = self.session.trail[-1]
        name = here.label if here.group is None else f"{breadcrumb_label(here.folder)} › {here.label}"
        if self.editor is not None and self.note is None:
            name, how = self.editor.file.title, ""
        if self.flying.flight is not None:
            how = " · 3D"
        title = f"{name}{how} — {TITLE}"
        if title != self._shown_title:
            self._shown_title = title
            dpg.set_viewport_title(title)

    # Say in front of the usual facts which view is used and how much it leaves out, so that nobody misses a card.
    def _status_with_view(self) -> str:
        session = self.session
        if self.flying.flight is not None:
            return session.message or self.flying.flight.status()
        status = self._status()
        if session.own_view is None or session.message or session.waiting or self.editor is not None:
            return status
        name, left_out = f"View “{session.own_view.name}”" if session.own_view.name else "A view", session.left_out()
        return f"{name} · {status}" + (f" · {left_out} not in this view" if left_out else "")

    # Say the last message, or the usual facts when there is none.
    def _status(self) -> str:
        session = self.session
        if self.editor is not None:
            note = "" if self.editor.message or not session.message else f" — {session.message}"
            return self.editor.status() + note
        if session.message:
            return session.message
        if session.waiting:
            return f"“{session.waiting_name()}” waits to be related. Go to the other thing, click it and press R. Esc stops."
        shown, selected = session.scene.layout(), session.scene.selected_ids()
        joins = sum(1 for placed in shown if placed.card.ends is not None)
        count = len(shown) - joins
        chosen = f" · {len(selected)} selected" if selected else ""
        zoom = f"zoom {round(session.camera.zoom * 100)}%"
        # What runs may be out of sight.
        running = session.running_count()
        busy = f" · {running} running" if running else ""
        if session.perspective != "canvas":
            if not shown and session.in_rows:
                return f"{session.perspective.capitalize()} · Nothing here yet. Right-click to add a note."
            if not shown:
                return "Graph · No relations here yet. C shows the canvas; choose two or more cards there and press R."
            things = f"{count} thing{'s' if count != 1 else ''} · {joins} relation{'s' if joins != 1 else ''}"
            # Rows have no zoom.
            return f"{session.perspective.capitalize()} · {things}{chosen}" + (f" · {zoom}" if not session.in_rows else "") + busy
        # One chosen card says how high it lies, and how big its letters are when that is not normal.
        if len(selected) == 1:
            chosen += f" · level {session.scene.level(selected[0])}"
            letters = session.scene.card_by_id(selected[0]).letters
            chosen += f" · letters {round(letters * 100)}%" if letters != 1.0 else ""
        if joins:
            chosen = f" · {joins} relation{'s' if joins != 1 else ''}{chosen}"
        waiting = len(session.without_card)
        chosen += f" · {waiting} thing{'s' if waiting != 1 else ''} without a card" if waiting else ""
        return f"{count} cards{chosen} · {zoom}{busy}"

    # Fit the drawing area into the window.
    def _follow_window_size(self) -> None:
        size = (max(100, dpg.get_viewport_client_width() - 16), max(100, dpg.get_viewport_client_height() - BARS_H))
        if size != self.canvas_size():
            dpg.configure_item(DRAWLIST, width=size[0], height=size[1])
            self.needs_drawing = True

    # Do everything that belongs to one frame.
    def frame(self) -> None:
        # What had to wait comes first, once a whole frame was drawn without it.
        ready, self._soon = [action for frames, action in self._soon if frames == 0], [(frames - 1, action) for frames, action in self._soon if frames]
        for action in ready:
            self.act(action)
        self._follow_window_size()
        if self.editor is not None:
            self._text_frame()
        if self.flying.flight is not None:
            self.flying.frame()
        if self.session.tick():
            self.needs_drawing = True
            # The answer shows itself, unless somebody is busy with something else by now.
            if self._waits_for_findings and self.session.findings is not None:
                self._waits_for_findings = False
                if self.editor is None and self.flying.flight is None and not self.dialogs.open and not self.dialogs.menu_open:
                    self.list_findings()
        # A running drag must not have its cards changed under the pointer. Saving can do that too.
        if not self.pointer.busy:
            if self.session.save_if_due():
                self.needs_drawing = True
            if self.session.watch():
                self.needs_drawing = True
        self._show_trail()
        self._show_title()
        for folder in self.windows.broken():
            self.session.message = f"The window of “{folder.name or folder}” ended with an error"
        if self.session.wants_fit:
            self.act(self.fit)
        # The tool in the hand is marked.
        if self.draws:
            for name, words in TOOLS.items():
                label = f"[{words}]" if (self.pointer.tool or "choose") == name else words
                if dpg.get_item_label(f"tool_{name}") != label:
                    dpg.set_item_label(f"tool_{name}", label)
        # The button of what is shown leads back to the canvas.
        for name, tag in SWITCHES.items():
            label = "Canvas" if self.session.perspective == name else name.capitalize()
            if dpg.get_item_label(tag) != label:
                dpg.set_item_label(tag, label)
        # Drawing once per frame keeps fast drags smooth, however many events arrive.
        if self.needs_drawing:
            self.needs_drawing = False
            self.session.settle(*self.canvas_size())
            if self.flying.flight is not None:
                shapes = self.flying.flight.draw(*self.canvas_size())
            elif self.editor is not None and self.note is None:
                self.editor.settle(*self.canvas_size())
                shapes = self.editor.draw()
            else:
                shapes = draw_canvas(self.session, *self.canvas_size(), held=self.pointer.held)
            if self.pointer.sketching is not None:
                placed, camera = self.pointer.sketching, self.session.camera
                draw_sketch(shapes, placed, sketch_of(placed.card), View(camera.pan_x, camera.pan_y, camera.zoom, (0.0, 0.0, *map(float, self.canvas_size()))))
            if self.pointer.band is not None:
                shapes += draw_band(self.pointer.band, *self.canvas_size())
            self.painter.paint(shapes, self.session.player.picture if self.session.player is not None else None)
        elif self.session.new_picture and self.session.player is not None:
            # A new picture of a film needs nothing else to be drawn.
            self.painter.show_film(self.session.player.picture)
        self.session.new_picture = False
        status = self._status_with_view()
        if dpg.get_value(STATUS) != status:
            dpg.set_value(STATUS, status)


# Run the callbacks that arrived since the last frame, one by one, on this thread.
def _run_callbacks(window: ShellWindow) -> None:
    for job in dpg.get_callback_queue() or []:
        try:
            dpg.run_callbacks([job])
        except Exception as error:
            # One broken button must not take the canvas down with it.
            traceback.print_exc(file=sys.stderr)
            window.session.message = f"Something went wrong: {error}"
            window.needs_drawing = True


# Open a folder in a window and stay until it is closed.
def main(cli_arg: str | None = None, perspective: str = "canvas", group: str | None = None, view: str | None = None) -> int:
    folder = resolve_folder(cli_arg, os.environ, Path.cwd())
    if not folder.is_dir():
        print(f"Folder not found: {folder}", file=sys.stderr)
        return 1
    session = CanvasSession(folder)
    flying = perspective == "3d"
    if perspective != session.perspective and not flying:
        # Switching clears the line at the bottom, but a problem with the saved canvas must stay visible.
        problem = session.message
        session.set_perspective(perspective)
        session.message = problem
    if group is not None:
        session.enter_group(group)
    if view is not None:
        wanted, problem = session.views.get(word_key(view)), session.message
        if wanted is not None:
            session.use_view(wanted)
        session.message = problem or ("" if wanted is not None else f"There is no view “{view}” for this folder. Here is everything.")

    dpg.create_context()
    # Callbacks run between frames on this thread, so nothing changes while it is drawn.
    dpg.configure_app(manual_callback_management=True)
    dpg.create_viewport(title=TITLE, width=1024, height=768)
    window = ShellWindow(session)
    if flying:
        window.act(window.flying.switch)
    dpg.setup_dearpygui()
    dpg.show_viewport()
    dpg.set_primary_window(WINDOW, True)
    # A polite request to stop still saves the last change.
    signal.signal(signal.SIGTERM, lambda _number, _frame: dpg.stop_dearpygui())
    try:
        while dpg.is_dearpygui_running():
            _run_callbacks(window)
            window.frame()
            dpg.render_dearpygui_frame()
    finally:
        window.close()
        session.close()
        # A save that failed at the very end is the user's last chance to hear about it.
        if session.message.startswith("Not saved"):
            print(session.message, file=sys.stderr)
        dpg.destroy_context()
    return 0
