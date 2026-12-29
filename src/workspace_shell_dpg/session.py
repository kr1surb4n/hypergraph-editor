# One open canvas: its folder, cards, history, camera, trail and saving. No window code here.

from __future__ import annotations

import math
import os
import time
import uuid
import webbrowser
from collections import Counter
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import TYPE_CHECKING, Callable, Hashable

from workspace_core.commands import Command, CommandResult, CommandScope
from workspace_core.dispatcher import Dispatcher
from workspace_core.history import History
from workspace_core.representations import set_representation_command
from hypergraph_library import Damaged, Kind, Library, Thing
from hypergraph_library.code_links import FROM_CODE, LANGUAGES, USES
from hypergraph_library.gathered import Gathered
from hypergraph_library.gathered import Place as SomePlace
from hypergraph_library.joined import Joined
from hypergraph_library.marks import mark_of
from hypergraph_library.model import NotPossible, word_key
from hypergraph_library.pieces import pieces_of
from hypergraph_library.patches import Edit
from hypergraph_library.python_changes import PythonChanges
from hypergraph_library.program_classes import ProjectClasses
from hypergraph_library.python_names import PythonName, PythonNames
from hypergraph_library.shared_names import Name, SharedNames, Use, names_in
from hypergraph_library.store import DATABASE_NAME, SIDECAR_DIR, stamp_of
from hypergraph_library.whole import Whole, folder_and_id
from workspace_shell_dpg.analysing import Asking, whole_from
from workspace_shell_dpg.across import FAR, End, begin_waiting, end_waiting, read_waiting, tell
from workspace_shell_dpg.camera import Camera
from workspace_shell_dpg.canvas_state import ShellCanvasData
from workspace_shell_dpg import desktop
from workspace_shell_dpg.desktop import Program
from workspace_shell_dpg.own_looks import OWN, Answers, Look, look_of, read_looks
from workspace_shell_dpg.page import Reel
from workspace_shell_dpg.playing import BIG, SMALL, Player, control_at, lay_controls, share_of
from workspace_shell_dpg.class_cards import CLASS, GONE, MOST_CLASSES, class_id, code_relations, diagram_in, diagram_of, follow_code, has_classes, info_of, is_python, member_at, source_of
from workspace_shell_dpg.folder_scene import build_folder_scene
from workspace_shell_dpg.graph import arrange
from workspace_shell_dpg.joined_cards import MOST_CARDS, MOST_PIECES, card_for, has_joined, joined_relations, joined_to, places_for, subject_of
from workspace_shell_dpg.hif import NotUsable, export_document, read_document, read_text, write_new_file
from workspace_shell_dpg.hittest import select_many, select_only
from workspace_shell_dpg.materialize import real_files
from workspace_shell_dpg.arrivals import Arrivals, Told, lines_of
from workspace_shell_dpg.kinds import dress, kinds_around, place_name
from workspace_shell_dpg.persistence import card_to_dict
from workspace_shell_dpg.scene_state import COPIED
from workspace_shell_dpg.sketches import packed, unpacked
from workspace_shell_dpg.menu import paste_command, PIECES_H, PIECES_W, add_pieces_command, set_pieces_command, add_command_command, add_link_command, add_note_command, add_things_command, remove_command, relate_across_command, relate_command, repeat_command, set_kind_command, set_view_command, set_note_text_command, show_library_command, set_part_command, write_text_command
from workspace_shell_dpg.flow import PIPE, NotAFlow, connected, filter_of, flow_of, is_pipe, is_pipe_word, pipe_words, pipes_of
from workspace_shell_dpg.meters import Value, values_in
from workspace_shell_dpg.monitors import Monitor
from workspace_shell_dpg.names import relation_size
from workspace_shell_dpg.navigation import breadcrumb_label, portal_target_path_value, resolve_portal_target_folder
from workspace_shell_dpg.persistence import CanvasFile, canvas_from, document_of, read_canvas
from workspace_shell_dpg.piece_cards import MOST_BELONGING, PIECES, PieceFile, belonging_piece, name_of, piece_step, places_of, records_of
from workspace_shell_dpg.piece_cards import open_piece as read_piece
from workspace_shell_dpg.relations import (
    COMMON_WORDS,
    Statement,
    address_of,
    folders_above,
    inherited_id,
    inherited_relations,
    name_of_end,
    short_name,
    statements_above,
    statements_in,
)
from workspace_shell_dpg.representation_defaults import default_registry
from workspace_shell_dpg.rows import HEADER_H, ROWS, columns_of, row_height
from workspace_shell_dpg.saved_views import SavedView, view_problem, views_around, views_stamps
from workspace_shell_dpg.runner import MOST_PAST, Job, Run, Runner, command_line, command_of
from workspace_shell_dpg.scene import ARRIVED, GROUP_PAD, GROUP_TITLE_H, PLUG, RUN_LOOKS, Scene, SceneCard, WRITTEN, gone_in, has_arrived, part_wanted
from workspace_shell_dpg.scrolling import Scrolled
from workspace_shell_dpg.scene_state import UNTOUCHING, SceneState
from workspace_shell_dpg.sending import is_fixed, lines_out, look, note_changes
from workspace_shell_dpg.serving import BROWSABLE, PageServer
from workspace_shell_dpg.views import RENDERED
from workspace_shell_dpg.web_pages import PAGES as WEB_PAGES
from workspace_shell_dpg.sharing import make_groups_sound, merge_documents
from workspace_shell_dpg.sources import FILE_ID_PREFIX, refresh_links, source_folder, text_to_copy
from workspace_shell_dpg.text_files import FilesStep, NotText, TextFile, digest, looks_like_text, may_list, open_text, read_draft, remove_draft, text_step, write_draft
from workspace_shell_dpg.values import filled, values_around
from workspace_shell_dpg.shelf import Shelf
from workspace_shell_dpg.watch import FolderLook, Stamp, canvas_stamp, look_at_folder, stamp

if TYPE_CHECKING:
    # Drawing needs the session, and the editor needs drawing, so these names are only for reading.
    from workspace_shell_dpg.note_editor import NoteEditor
    from workspace_shell_dpg.text_editor import Clipboard, TextEditor

# Height of the card of a monitor.
MONITOR_H = 170.0

# While lines keep arriving, the canvas is changed only so often, in seconds.
ARRIVE_EVERY = 0.5

# An unsaved text is kept as a draft so often, in seconds.
DRAFT_EVERY = 2.0

# How long the canvas rests after a change before it is saved, in seconds.
SAVE_DELAY = 0.4

# How often the disk is looked at, in seconds. A look that takes long makes the next one wait this many times longer.
WATCH_EVERY = 0.5
WATCH_REST = 20

# How often to look whether another window changed this very canvas. This costs almost nothing.
CANVAS_EVERY = 0.1

# How many portals deep one can look before having to enter.
MAX_LOOK_DEPTH = 3

# Limits of the zoom, shared by the canvas and the inside of portals.
MIN_ZOOM, MAX_ZOOM = 0.2, 5.0

# Words that are smaller than this part of their normal size are brought nearer before one writes in them.
READABLE = 0.7


# Write a number with its word, such as "1 note" or "2 notes".
def _count(number: int, word: str) -> str:
    return f"{number} {word}{'' if number == 1 else 's'}"


# So many letters of what is pasted become a note.
MOST_PASTED = 200_000


@dataclass
class Place:
    # One step of the trail: a folder and the name shown for it.
    folder: Path
    label: str
    # The group whose inside is shown, or None for the whole canvas of the folder.
    group: str | None = None


@dataclass
class Look:
    # What a portal shows: the other canvas, or a status that says why there is none.
    scene: Scene | None
    folder: Path | None
    status: str = ""
    # The folders passed on the way here, used to notice loops.
    chain: tuple[Path, ...] = field(default_factory=tuple)

# So many arrows are made from code. With more, nobody could follow them.
MOST_ARROWS = 400
# So many things of other programs come onto the canvas in one step.
MOST_AT_ONCE = 300


@dataclass
class _Plug:
    # A group or a portal while lines arrive: the run they come from, what they say, and the canvas that gets them.
    run: Run
    arrivals: Arrivals
    canvas: CanvasSession
    # What of the user's changes went out already, or None when there is no way out.
    sent: dict | None = None
    # When the canvas may be changed again.
    next_look: float = 0.0


class CanvasSession:
    # Open a folder as a canvas.
    def __init__(self, folder: str | Path, clock: Callable[[], float] = time.monotonic):
        self.clock = clock
        self.registry = default_registry()
        # The last thing worth telling the user, shown at the bottom of the window.
        self.message = ""
        # The part of it that tells what happened on the disk.
        self._news = ""
        # Grows whenever another canvas is on screen, so running gestures can notice.
        self.generation = 0
        # Every folder and group keeps its own place and zoom, once for each perspective and view.
        self._cameras: dict[tuple[Path, str, str | None, str | None], Camera] = {}
        # How this window shows its cards: "canvas", "graph", "list" or "table".
        self.perspective = "canvas"
        # The column by which the table is sorted, and whether it is turned round.
        self.sorting = ("name", False)
        # The view that says what this window shows, or None for everything.
        self.own_view: SavedView | None = None
        # The size of the drawing area, as the window last told it.
        self.view = (1000.0, 640.0)
        # Asks the window to bring everything on screen, because only the window knows its size.
        self.wants_fit = False
        self.runner = Runner(clock)
        # What was read of files. It stays when another canvas is opened.
        self.shelf = Shelf()
        self.answers = Answers()
        # The pieces of files that cards show, and where each stands on its card, counted from the top of the card.
        self.gathered = Gathered()
        self.piece_areas: dict[str, list[tuple[float, float]]] = {}
        # Shows this folder to the web browser, once somebody asked for that.
        self.pages: PageServer | None = None
        # What plays now or was paused, the card that it belongs to, how loud things play, and whether a new picture came.
        self.player: Player | None = None
        self._plays: tuple[str, str | None] | None = None
        self.volume = 80
        self.new_picture = False
        # The control that is held with the mouse: the card, which one, and how far along.
        self.held_control: tuple[str, str, float] | None = None
        # The note that is being written on its card.
        self.writing: NoteEditor | None = None
        # The things, here or elsewhere, that wait for the other end of a relation.
        self.waiting: list[End] = read_waiting()
        self._open(Path(folder).resolve())
        self.trail = [Place(self.folder, breadcrumb_label(self.folder))]

    # Load one folder and forget everything that belonged to the previous one.
    def _open(self, folder: Path) -> None:
        self.folder = folder
        self.generation += 1
        # Where one is inside the cards that scroll.
        self.scrolled: dict[str, Scrolled] = {}
        self._looks: dict[Path, Scene] = {}
        self.gathered.forget()
        # The names that the pages, styles and scripts here share. They are read when somebody asks.
        self.names = SharedNames(folder)
        # The Python classes that diagrams here, or seen through portals, show.
        self._classes: dict[Path, ProjectClasses] = {}
        # Up to which version of the code the diagrams were brought.
        self._followed: dict[Path, int] = {}
        self._class_changes: PythonChanges | None = None
        # What programs wrote here, and for which version of the library's files that was found.
        self._written: tuple[tuple, list[Thing]] | None = None
        # Questions about the canvas that was left need no answer any more.
        for asked in (getattr(self, "_analysing", None), getattr(self, "_placing", None), getattr(self, "_linking", None)):
            if asked is not None:
                asked.stop()
        # The code that is being read for arrows.
        self._linking: Asking | None = None
        # What stands out among the relations: the question that is worked on, the last answer, and the folder it is about.
        self._analysing: Asking | None = None
        self.findings: list[dict[str, Any]] | None = None
        self.findings_of: Path | None = None
        # The same for the places in space.
        self._placing: Asking | None = None
        self.places_of: Path | None = None
        # What belongs to the code of each folder, and up to which version the arrows know it.
        self._joined_code: dict[Path, Joined] = {}
        self._followed_joins: dict[Path, int] = {}
        self.piece_areas.clear()
        if self.pages is not None and self.pages.folder != folder:
            self._end_pages()
        self.stop_playing()
        self.answers.stop()
        # Which looks were started here, with the command that each had then, and what they showed last.
        self._live_looks: set[tuple[str, str]] = set()
        self._last_answers: dict[tuple[str, str], Path] = {}
        # Programs belong to the canvas that was left. The next one starts nothing by itself, whatever it says.
        self.runner.stop_all()
        # The scripts somebody started here that run again, and when.
        self._repeating: dict[str, tuple[float, Hashable]] = {}
        # The groups and portals at which lines arrive right now.
        self._plugs: dict[str, _Plug] = {}
        # Look before reading, so a change in between is noticed rather than missed.
        self._start_watching()
        self.shelf.forget_waiting()
        self._file = CanvasFile(folder)
        self._data = self._file.load()
        self._data.scene = build_folder_scene(folder, self._data.scene)
        self.scene = self._data.scene
        refresh_links(folder, self.scene)
        # The canvas as it was when this window last agreed with the disk. Every difference to it was made here.
        self._agreed = document_of(folder, self._data)
        # Relations written in the folders above show here when all their ends are here.
        self._above_stamps = self._stamps_above()
        self._above = statements_above(folder)
        self.kinds = kinds_around(folder)
        self._views_stamps, self.views = views_stamps(folder), views_around(folder)
        # The code may have changed while nobody looked. That is no change of this canvas by the user.
        if has_classes(self.scene):
            follow_code(self.scene, self.classes_in(folder))
        self._show_inherited()
        self._joined = self._has_joins()
        if self._file.problem:
            self.message = self._file.problem
        self.history = History()
        self.dispatcher = Dispatcher(SceneState(self.scene, folder), history=self.history)
        self._use_perspective()
        self._changed_at: float | None = None

    # Show the cards in the perspective of this window, with the view it had last time.
    def _use_perspective(self) -> None:
        self.scene.perspective = self.perspective
        self.scene.sorting, self.scene.view = self.sorting, self.own_view
        self._read_facts()
        key = (self.folder, self.perspective, self.scene.focus, self.own_view.key if self.own_view is not None else None)
        # A graph arranges itself, and a group or what a view shows can lie anywhere, so bring them on screen at the first look.
        self.wants_fit = (self.perspective == "graph" or self.scene.focus is not None or self.own_view is not None) and key not in self._cameras
        self.camera = self._cameras.setdefault(key, Camera())

    # Switch to another perspective of the same cards.
    def set_perspective(self, perspective: str) -> None:
        self.perspective = perspective
        self.generation += 1
        self.message = ""
        self._use_perspective()
        self._choose_only_visible()

    # ---- views ----

    # Show what a view says, in the way it says.
    def use_view(self, view: SavedView) -> None:
        self.own_view, self.sorting = view, view.sorting
        self.set_perspective(view.form)

    # Show everything again. The form stays.
    def leave_view(self) -> None:
        self.own_view = None
        self.set_perspective(self.perspective)

    # Describe what this window shows now as a view.
    def view_now(self, name: str = "") -> SavedView:
        return replace(self.own_view or SavedView(name), name=name, form=self.perspective, sorting=self.sorting, folder=None)

    # Use a view that has no name yet, and say why when it makes no sense.
    def try_view(self, view: SavedView) -> bool:
        self.message = view_problem(replace(view, name=view.name or "x")) or ""
        if self.message:
            return False
        self.use_view(view)
        return True

    # Keep a view and use it. One that is there already stays in its folder.
    def save_view(self, view: SavedView, old: SavedView | None = None, everywhere: bool = False) -> bool:
        home = old.folder if old is not None else Path.home().resolve() if everywhere else self.folder
        if not self.run(set_view_command(view, home, old)).ok:
            return False
        self.use_view(replace(view, folder=home))
        where = "in every folder" if home == Path.home().resolve() else f"in “{place_name(home)}” and below"
        self.message = f"The view “{view.name}” can be used {where}. Ctrl+Z takes it back."
        return True

    # Take a view away. What it showed is not touched.
    def remove_view(self, view: SavedView) -> bool:
        used = self.own_view is not None and self.own_view.key == view.key
        if not self.run(set_view_command(None, view.folder, view)).ok:
            return False
        if used:
            self.leave_view()
        self.message = f"The view “{view.name}” is gone. Ctrl+Z takes it back."
        return True

    # Read the saved views again. When the one in use was changed as it is saved, the window follows.
    def _read_views(self) -> None:
        before, self.views = self.views, views_around(self.folder)
        self._views_stamps = views_stamps(self.folder)
        now = self.own_view
        if now is not None and now == before.get(now.key) and now != self.views.get(now.key):
            # One that is gone goes on without its name, so that nothing jumps on the screen.
            self.own_view = self.scene.view = self.views.get(now.key) or replace(now, name="", folder=None)
            self._read_facts()
            self._choose_only_visible()

    # Notice when another window saves a view.
    def _watch_views(self) -> bool:
        if views_stamps(self.folder) == self._views_stamps:
            return False
        self._read_views()
        return True

    # Count the things that the view leaves out.
    def left_out(self) -> int:
        fits, inside = self.scene.in_view(), self.scene.in_focus()
        if fits is None:
            return 0
        things = [card.placement_id for card in self.scene.cards if card.ends is None and not card.hidden]
        return sum(name not in fits and (inside is None or name in inside) for name in things)

    # ---- rows ----

    # Say whether this window shows a list or a table.
    @property
    def in_rows(self) -> bool:
        return self.perspective in ROWS

    # Ask the disk for sizes and dates while rows show them or are sorted by them. Say whether anything is new.
    def _read_facts(self) -> bool:
        asked = {key for key, _title, _share in columns_of(self.perspective, self.own_view)} if self.in_rows else set()
        if self.perspective == "table":
            asked.add(self.sorting[0])
        if not asked & {"size", "changed"}:
            return False
        facts = {}
        for card in self.scene.cards:
            path = self._file_behind(card)
            try:
                about = path.stat() if path is not None else None
            except (OSError, ValueError):
                continue
            if about is not None:
                # The size of a folder says nothing about what is in it.
                facts[card.placement_id] = (None if card.kind == "folder" else about.st_size, about.st_mtime)
        changed, self.scene.facts = facts != self.scene.facts, facts
        return changed

    # Find the real file or folder of a card, also through a link.
    def _file_behind(self, card: SceneCard) -> Path | None:
        if card.kind not in ("file", "folder"):
            return None
        if card.proxy is not None:
            element = str(card.proxy["element"])
            return source_folder(self.folder, card.proxy) / element.removeprefix(FILE_ID_PREFIX)
        return self.folder / card.source_path if card.source_path else None

    # Take note of the size of the window, and keep rows between its top and bottom.
    def settle(self, width: float, height: float) -> None:
        self.view = (width, height)
        if self.in_rows:
            lowest = height - HEADER_H - len(self.scene.layout()) * row_height(self.scene)
            self.camera.pan_y = max(min(0.0, lowest), min(0.0, self.camera.pan_y))
            self.camera.pan_x, self.camera.zoom = 0.0, 1.0

    # Move the rows up or down on screen.
    def scroll(self, by: float) -> None:
        self.camera.pan_y += by
        self.settle(*self.view)

    # Sort the table by a column, or turn it round when it is sorted by that one already.
    def sort_by(self, column: str) -> None:
        self.sorting = self.scene.sorting = (column, self.sorting == (column, False))
        self._read_facts()

    # Choose the row that is this many rows further down.
    def step(self, by: int) -> None:
        names, picked = [placed.card.placement_id for placed in self.scene.layout()], self.scene.picked
        if not names:
            return
        # Without a chosen row, start outside, at the end one comes from.
        now = names.index(picked[-1]) if picked and picked[-1] in names else (-1 if by > 0 else len(names))
        self.message = ""
        select_only(self.scene, names[max(0, min(len(names) - 1, now + by))])
        self._scroll_to(self.scene.picked[-1])

    # Choose all rows from the one that was chosen first to this one.
    def choose_up_to(self, placement_id: str) -> None:
        names, picked = [placed.card.placement_id for placed in self.scene.layout()], self.scene.picked
        start = names.index(picked[0]) if picked and picked[0] in names else names.index(placement_id)
        end = names.index(placement_id)
        select_many(self.scene, names[start : end + 1] if start <= end else names[end : start + 1][::-1])

    # Scroll just as far as needed to see a row.
    def _scroll_to(self, placement_id: str) -> None:
        for placed in self.scene.layout():
            if placed.card.placement_id == placement_id:
                self.camera.pan_y = max(self.camera.pan_y, HEADER_H - placed.y)
                self.camera.pan_y = min(self.camera.pan_y, max(HEADER_H, self.view[1] - placed.h) - placed.y)
                self.settle(*self.view)

    # Find a free place on the canvas below everything, for a card that is made where places are not shown.
    def room_below(self) -> tuple[float, float]:
        with self.scene.seen_as("canvas", self.scene.focus):
            shown = self.scene.layout()
        left = min((placed.x for placed in shown), default=50.0)
        top = max((placed.y + placed.h + 40.0 for placed in shown), default=50.0)
        return self.scene.free_spot(left, top, 200.0, 120.0)

    # Drop chosen cards that cannot be seen, or Delete would remove them unnoticed.
    def _choose_only_visible(self) -> None:
        seen = {placed.card.placement_id for placed in self.scene.layout()}
        select_many(self.scene, [name for name in self.scene.selected_ids() if name in seen])

    # Work out which relations from above fit what is on this canvas now.
    def _show_inherited(self) -> None:
        chosen = {card.placement_id for card in self.scene.inherited if card.selected}
        self.scene.inherited = inherited_relations(self.folder, self.scene, self._above) + self._code_relations(self.folder, self.scene)
        for card in self.scene.inherited:
            card.selected = card.placement_id in chosen
        dress(self.scene, self.kinds)

    # Know the classes of a folder. Each folder is read only when a diagram asks for it.
    def classes_in(self, folder: Path) -> ProjectClasses:
        if folder not in self._classes:
            self._classes[folder] = ProjectClasses(folder)
            self._followed[folder] = 0
        return self._classes[folder]

    # Know the tests, fixtures and documents of a folder. They are read only when a card asks for them.
    def joined_in(self, folder: Path) -> Joined:
        if folder not in self._joined_code:
            names = self.class_names if folder == self.folder else PythonNames(self.classes_in(folder).python)
            self._joined_code[folder] = Joined(names)
            self._followed_joins[folder] = 0
        return self._joined_code[folder]

    # Show the tests, fixtures and documents of some code beside its card. What is here already stays as it is.
    def show_joined(self, card: SceneCard) -> CommandResult:
        subject = subject_of(card)
        if subject is None:
            return self._refuse("Only Python files and classes have tests and documents to show")
        joined = self.joined_in(self.folder)
        joined.news()
        joins = joined.about(*subject)
        if not joins:
            return self._refuse(f"No test and no document speaks of “{card.label}”")
        mine = [one for one in self.scene.cards if joined_to(one) == card.placement_id]
        shown = {self.gathered.look(self.folder, place).place for one in mine for place in places_of(one)}
        found = places_for(self.folder, joins)
        new = {file: [place for place in places if place not in shown] for file, places in found.items()}
        new = {file: places for file, places in new.items() if places}
        if not new:
            return self._refuse(f"Everything that belongs to “{card.label}” is here already")
        more, fresh, left = {}, [], 0
        with self.scene.seen_as("canvas"):
            x, y, w, _h = self.scene.bounds(card.placement_id)
            taken: list[SceneCard] = []
            for file, places in new.items():
                old = next((one for one in mine if places_of(one) and places_of(one)[0].file == file), None)
                room = MOST_PIECES - (len(places_of(old)) if old is not None else 0)
                if old is None and len(fresh) == MOST_CARDS:
                    room = 0
                left += len(places) - len(places[: max(0, room)])
                if room <= 0:
                    continue
                if old is not None:
                    more[old.placement_id] = records_of([*places_of(old), *places[:room]])
                    continue
                # They stand in a column beside the code, wherever there is room for each.
                top = max([y, *(one.y + one.h + 30.0 for one in taken)])
                one = card_for(places[:room], card.placement_id, *self.scene.free_spot(x + w + 140.0, top, PIECES_W, PIECES_H), PIECES_W, PIECES_H)
                taken.append(one)
                fresh.append(one)
        if not more and not fresh:
            return self._refuse(f"The cards beside “{card.label}” are full; {left} more belong to it")
        result = self.run(add_things_command(fresh, more))
        if result.ok:
            parts = [f"{left} more did not fit"] if left else []
            untested = joined.untested(subject[0]) if not subject[1] else []
            if untested:
                parts.append(f"no test uses {', '.join(untested[:5])}{' and more' if len(untested) > 5 else ''}")
            count = sum(len(places) for places in new.values()) - left
            self.message = " · ".join([f"{_count(count, 'piece')} belong{'s' if count == 1 else ''} to “{card.label}”", *parts])
        return result

    # Make the arrows that the code asks for between the class cards of a canvas.
    def _code_relations(self, folder: Path, scene: Scene) -> list[SceneCard]:
        found = code_relations(scene, self.classes_in(folder)) if has_classes(scene) else []
        return found + joined_relations(scene, self.joined_in(folder), lambda place: self.gathered.look(folder, place)) if has_joined(scene) else found

    # Let the class diagrams follow the code. Say whether to draw again.
    def _watch_classes(self) -> bool:
        news = []
        for folder, classes in self._classes.items():
            classes.news()
            if classes.version != self._followed[folder]:
                self._followed[folder] = classes.version
                news.append(folder)
        for folder, joined in self._joined_code.items():
            joined.news()
            if joined.version != self._followed_joins[folder]:
                self._followed_joins[folder] = joined.version
                news += [folder] if folder not in news else []
        if not news:
            return False
        if self.folder in news and (has_classes(self.scene) or has_joined(self.scene)):
            # It is no step of the user, so there is nothing to take back.
            if follow_code(self.scene, self.classes_in(self.folder)):
                self._changed_by_arrivals()
            else:
                self._show_inherited()
        if any(folder != self.folder for folder in news):
            self._looks.clear()
        return True

    # Show the classes of a Python file or of a folder as a diagram beside its card.
    def show_uml(self, card: SceneCard) -> CommandResult:
        source = source_of(card)
        if source is None:
            return self._refuse("Only files in Python, C, C++, Java and Rust and folders have classes to show")
        classes = self.classes_in(self.folder)
        found = classes.of(source)
        if not found:
            return self._refuse(f"“{card.label}” has no classes" if source not in classes.broken else f"“{card.label}” cannot be read as Python right now")
        if len(found) > MOST_CLASSES:
            return self._refuse(f"“{card.label}” has {len(found)} classes; a diagram can show {MOST_CLASSES}. Choose a file or a smaller folder.")
        with self.scene.seen_as("canvas"):
            x, y, w, _h = self.scene.bounds(card.placement_id)
            cards = diagram_of(source, f"Classes of {card.label}", found, 0.0, 0.0)
            wide, high = (max(one.x + one.w for one in cards), max(one.y + one.h for one in cards))
            # The frame of the group needs some room around the cards.
            x, y = self.scene.free_spot(x + w + 60.0, y, wide + 2 * GROUP_PAD, high + GROUP_TITLE_H + 2 * GROUP_PAD)
        for one in cards:
            one.x, one.y = one.x + x + GROUP_PAD, one.y + y + GROUP_TITLE_H + GROUP_PAD
        return self.run(add_things_command(cards))

    # Follow the names of the classes on this canvas through all Python files.
    @property
    def class_names(self) -> PythonNames:
        return self.code_changes().names

    # Prepare changes of the Python files of this canvas.
    def code_changes(self) -> PythonChanges:
        classes = self.classes_in(self.folder).python
        if self._class_changes is None or self._class_changes.classes is not classes:
            self._class_changes = PythonChanges(classes)
        return self._class_changes

    # Say which class a card shows, or stop when it is gone.
    def class_of(self, card: SceneCard) -> str:
        info = info_of(card, self.classes_in(self.folder))
        if info is None:
            raise NotPossible(f"“{card.label}” is {GONE}")
        if not is_python(card):
            raise NotPossible("Only classes in Python can be changed from their card. Edit its code leads to the text.")
        return info.id

    # Say which member of a class stands at a height of the canvas.
    def member_at(self, card: SceneCard, y: float) -> str | None:
        info = info_of(card, self.classes_in(self.folder)) if card.kind == CLASS and card.proxy is None else None
        if info is None or self.perspective != "canvas":
            return None
        return member_at(info, y - self.scene.bounds(card.placement_id)[1])

    # Say what is wrong with a change of a class before it is made, or nothing.
    def class_problem(self, plan: Callable[[PythonChanges, str], Any], card: SceneCard) -> str | None:
        try:
            plan(self.code_changes(), self.class_of(card))
        except NotPossible as reason:
            return str(reason)
        return None

    # Change the code of a class. Say whether it worked.
    def change_class(self, plan: Callable[[PythonChanges, str], Edit], card: SceneCard, about: str) -> bool:
        try:
            edit = plan(self.code_changes(), self.class_of(card))
        except NotPossible as reason:
            return self._refuse(str(reason)).ok
        return self.do_in_code(edit, about)

    # Write changes of Python files as one step, and let the diagrams follow at once.
    def do_in_code(self, edit: Edit, about: str) -> bool:
        if not edit.changes:
            self.message = "Nothing is different"
            return True
        unsaved = next((one.source.name for one in edit.changes if read_draft(self.folder, one.source) is not None), None)
        if unsaved is not None:
            return self._refuse(f"“{unsaved}” has unsaved words. Open it and save or drop them first.").ok
        if not self.run(write_text_command("", "", FilesStep(edit, about))).ok:
            return False
        self._watch_classes()
        if not self.message.startswith("Not saved"):
            files = ", ".join(one.source.name for one in edit.changes[:3]) + (f" and {len(edit.changes) - 3} more" if len(edit.changes) > 3 else "")
            self.message = f"{about[:1].upper()}{about[1:]} in {files}. Ctrl+Z takes it back."
        return True

    # Give a class or a member another name in the chosen places.
    def rename_in_code(self, name: PythonName, new: str, uses: list[Use]) -> bool:
        try:
            edit = self.class_names.rename(name, new, uses)
        except NotPossible as reason:
            return self._refuse(str(reason)).ok
        return self.do_in_code(edit, f"renamed {name.words} to {new.strip()} in {_count(len(uses), 'place')}")

    # Prepare to delete a class or one of its members from the code. Say also which places still use it.
    def plan_deleting(self, card: SceneCard, member: str | None) -> tuple[Edit, list[str]] | None:
        try:
            id, changes = self.class_of(card), self.code_changes()
            edit, uses = changes.delete_member(id, member) if member is not None else changes.delete_class(id)
        except NotPossible as reason:
            self._refuse(str(reason))
            return None
        return edit, [f"{os.path.relpath(one.path, self.folder)} · line {one.line} · {one.words}" for one in uses]

    # Take the base away that an arrow leads to.
    def stop_extending(self, arrow: SceneCard) -> bool:
        one, other = (self.scene.card_by_id(name) for name in arrow.ends)
        try:
            base = self.class_of(other)
        except NotPossible as reason:
            return self._refuse(str(reason)).ok
        return self.change_class(lambda changes, id: changes.leave(id, base), one, f"let {one.label} not extend {other.label}")

    # When a relation between two classes says "extends", it belongs into the code. None means that it is an ordinary one.
    def _extend_in_code(self, command: Command) -> CommandResult | None:
        ends = command.payload.get("ends") or ()
        if command.name != "add_relation" or str(command.payload.get("label")).strip().lower() != "extends" or len(ends) != 2:
            return None
        one, other = (self.scene.find_card(name) for name in ends)
        if one is None or other is None or class_id(one) is None or class_id(other) is None:
            return None
        try:
            base = self.class_of(other)
        except NotPossible as reason:
            return self._refuse(str(reason))
        done = self.change_class(lambda changes, id: changes.extend(id, base), one, f"let {one.label} extend {other.label}")
        return CommandResult(ok=done, reason=None if done else self.message)

    # Open the code of a class alone.
    def open_class(self, card: SceneCard) -> PieceFile | TextFile | None:
        self.message = ""
        info = info_of(card, self.classes_in(self.folder))
        try:
            if info is None:
                raise NotText(f"“{card.label}” is {GONE}")
            whole = open_text(self.folder / info.file)
            if info.about == "file":
                # The functions of a file have no code but the file itself.
                return self.open_path(whole.path)
            found = pieces_of(whole.path, whole.text)
            # The place of a class is where its name stands; decorators may be above it.
            piece = next((one for one in found.all() if one.kind == "class" and one.name == info.name.rpartition(".")[2] and one.line <= info.line <= one.line + found.text_of(one).count("\n")), None)
            if piece is None:
                raise NotText(f"“{card.label}” is {GONE}")
            file = read_piece(self.folder, card.placement_id, 0, SomePlace(info.file, mark_of(found, piece)))
        except NotText as reason:
            self.message = str(reason)
            return None
        file.draft = read_draft(self.folder, file.draft_path)
        return file

    # Say whether anything here is tied to other canvases or could show on them.
    def _has_joins(self) -> bool:
        return any(card.proxy is not None or card.ends is not None for card in self.scene.cards)

    # ---- changing ----

    # Run one command. A refusal leaves its reason in the message.
    def run(self, command: Command) -> CommandResult:
        if command.scope == CommandScope.FILESYSTEM:
            return self._change_file(command)
        in_code = self._extend_in_code(command)
        if in_code is not None:
            return in_code
        there = {card.placement_id for card in self.scene.cards} if self.own_view is not None else set()
        result = self._after(self._step(lambda: self.dispatcher.dispatch(command)))
        if result.ok and command.name == "show_classes" and follow_code(self.scene, self.classes_in(self.folder)):
            self._changed_by_arrivals()
        if result.ok and self.own_view is not None:
            fits = self.scene.in_view()
            if fits is not None and any(card.placement_id not in there | fits for card in self.scene.cards):
                self.message = "It is made, but this view does not show it. Press V and choose Everything to see it."
        return result

    # Run a command that changes a real file, save at once, and say what happened.
    def _change_file(self, command: Command) -> CommandResult:
        card = self.scene.find_card(command.payload.get("placement_id"))
        name = card.source_path if card is not None else None
        # What is copied or linked to stays as it is, and a text that is saved stays where it is.
        untouched = command.name in UNTOUCHING
        making = command.name == "make_folder" and card is not None
        cards = real_files(self.scene, card.placement_id) if making else [card] if name else []
        changed = [self.folder / one.source_path for one in cards]
        # Without its card a running script could not be stopped any more.
        busy = [one.label for one in cards if self.is_script(one) and self.script_state(one) == "running"]
        if not untouched and busy:
            return self._refuse(f"“{busy[0]}” is running. Stop it first, then its file can be changed.")
        # A folder we came through is the way back, so it must not move away.
        if not untouched and any(path in (p.folder, *p.folder.parents) for p in self.trail for path in changed):
            return self._refuse("The trail at the top leads through this folder, so it cannot be changed now")
        result = self._after(self.dispatcher.dispatch(command), files_may_differ=True)
        if result.ok:
            self.flush()
            done = {"rename_file": "Renamed", "move_file": "Moved", "trash_file": "In the trash:", "copy_file": "Copied", "make_folder": "Made the folder", "make_link": "Made a link to", "make_file": "Made", "write_text": "Saved"}
            name = str(command.payload["name"]).strip() if making else name or str(command.payload.get("path") or "").strip()
            self.message = self.message or f"{done[command.name]} “{name}”. Ctrl+Z takes it back."
        return result

    # Allow or forbid changing the real file behind a card, until this canvas is left or read again.
    def set_unlocked(self, card: SceneCard, unlocked: bool) -> None:
        if unlocked:
            self.scene.unlocked.add(card.placement_id)
            self.message = f"“{card.label}” can be changed now. It locks itself when you leave or reload this canvas."
        else:
            self.scene.unlocked.discard(card.placement_id)
            self.message = f"“{card.label}” is locked"

    # Take a step, and note what it changed on cards whose program wants to hear of it.
    def _step(self, take: Callable[[], CommandResult]) -> CommandResult:
        before = look(self.scene)
        result = take()
        if result.ok:
            note_changes(before, self.scene, {name: plug.sent for name, plug in self._plugs.items() if plug.sent is not None})
        return result

    # Take back the last step.
    def undo(self) -> CommandResult:
        diagrams = {card.placement_id: card.members for card in self.scene.cards if diagram_in(card) is not None}
        result = self._step(self.dispatcher.undo)
        # When the making of a diagram is taken back, the cards that came later by themselves go too.
        index = self.scene.index()
        late = {name for group, members in diagrams.items() if group not in index for name in members if name in index and class_id(index[name]) is not None}
        if late:
            self.scene.cards[:] = [card for card in self.scene.cards if card.placement_id not in late]
        return self._after_replay(result)

    # Bring back the last undone step.
    def redo(self) -> CommandResult:
        return self._after_replay(self._step(self.dispatcher.redo))

    # An old step may remember a card whose file is gone by now, so compare with the disk.
    def _after_replay(self, result: CommandResult) -> CommandResult:
        if result.ok:
            self._take_over_folder()
            # So may a class be, whose code has changed since.
            if has_classes(self.scene):
                self.classes_in(self.folder).news()
                follow_code(self.scene, self.classes_in(self.folder))
        return self._after(result, files_may_differ=True)

    # Note that something changed, or why it did not.
    def _after(self, result: CommandResult, files_may_differ: bool = False) -> CommandResult:
        if result.ok:
            self._changed_at = self.clock()
            self.message = ""
            self._catch_up()
            if self._above or self.scene.far or self.scene.inherited or has_classes(self.scene) or has_joined(self.scene):
                self._show_inherited()
            else:
                dress(self.scene, self.kinds)
            self._follow_group()
            self._read_facts()
            # In the graph a thing disappears with its last relation, and in a group when it is taken out.
            if self.perspective != "canvas" or self.scene.focus is not None:
                self._choose_only_visible()
            # A step with a link or a relation may have changed what portals show, also when it took the last one away.
            joined = self._has_joins()
            # So may a change of real files, and taking one back.
            if joined or self._joined or files_may_differ:
                self._looks.clear()
            self._joined = joined
        else:
            self.message = result.reason or "That did not work"
        return result

    # Take over what a step did outside this canvas: relations in a library, and files that others know by name.
    def _catch_up(self) -> None:
        state = self.dispatcher.state
        if state.renamed_files:
            renames, state.renamed_files = state.renamed_files, {}
            self._tell_others(renames)
        if state.library_changed:
            state.library_changed = False
            # The library that changed may be that of this very canvas.
            self._watch_own_canvas()
            self._read_above()
            self._read_views()
            self._looks.clear()

    # Read again which relations are written in the folders above, and which kinds hold here.
    def _read_above(self) -> None:
        self._above_stamps = self._stamps_above()
        self._above = statements_above(self.folder)
        self.kinds = kinds_around(self.folder)

    # Tell the libraries above what the things of this canvas are called now, when relations there join them.
    def _tell_others(self, renames: dict[str, str]) -> None:
        homes = {entry.folder for entry in self._above if entry.across for end in entry.ends if end[0] == self.folder}
        if not homes:
            return
        names = {card.placement_id: short_name(self.shown(card)) for card in self.scene.cards if card.ends is None}
        if any([tell(home, self.folder, renames, names) for home in homes]):
            self._read_above()

    # Say why something was not done.
    def _refuse(self, reason: str) -> CommandResult:
        self.message = reason
        return CommandResult(ok=False, reason=reason)

    # ---- watching the disk ----

    # Remember how everything looks now.
    def _start_watching(self) -> None:
        self._disk = look_at_folder(self.folder)
        # A new list of files that was seen only once so far.
        self._unsure: frozenset | None = None
        # The other folders that are shown or linked here.
        self._others: dict[Path, FolderLook] = {}
        self._foreign_canvas: Stamp | None = None
        self._next_look = self.clock() + WATCH_EVERY
        self._next_canvas_look = self.clock() + CANVAS_EVERY

    # Look at the disk when it is time to, and take over what changed. Say whether to draw again.
    def watch(self) -> bool:
        news = [False]
        # Two windows side by side should feel like one, so this look comes more often.
        if self.clock() >= self._next_canvas_look:
            self._next_canvas_look = self.clock() + CANVAS_EVERY
            news += [self._watch_own_canvas(), self._watch_waiting()]
        if self.clock() < self._next_look:
            return any(news)
        started = time.perf_counter()
        # Each part must run, so no shortcut between them.
        news += [self._watch_folder(), self._watch_others(), self._watch_above(), self._watch_views(), self._read_facts(), self.gathered.news(), self._watch_classes()]
        self._next_look = self.clock() + max(WATCH_EVERY, WATCH_REST * (time.perf_counter() - started))
        return any(news)

    # Follow the files of this folder.
    def _watch_folder(self) -> bool:
        now = look_at_folder(self.folder)
        if (now.readable, now.names) != (self._disk.readable, self._disk.names):
            # Programs save by swapping files, so believe a new list only when it stays.
            if self._unsure != now.names:
                self._unsure = now.names
                return False
            self._unsure, self._disk = None, now
            self._announce(*self._take_over_folder())
            if not now.readable:
                self.message = "This folder cannot be read right now. Its cards come back when it does."
            self._show_inherited()
            return True
        self._unsure = None
        if now.versions == self._disk.versions:
            return False
        self._disk = now
        # Same files with new contents: remember their new version, by which a later rename is recognised.
        for card in self.scene.cards:
            version = now.versions.get(card.source_path or "") if card.proxy is None else None
            if version is not None:
                card.file_id = f"{version[0]}:{version[1]}"
        # Old previews are never asked for again.
        self.shelf.tidy()
        return True

    # Compare the cards with the files that are there. Give back what came, what went and what was renamed.
    def _take_over_folder(self) -> tuple[list[str], list[str], dict[str, str]]:
        renames: dict[str, str] = {}
        before = document_of(self.folder, self._data)
        # Cards of vanished files are asked too, because their file may be back.
        known = Scene(cards=[*self.scene.cards, *self.scene.parked])
        fresh = build_folder_scene(self.folder, known, renames=renames)
        state = self.dispatcher.state
        if renames:
            self.history.translate(lambda change: state.renamed_change(change, renames))
        came, gone = state.take_over(fresh, renames)
        if renames:
            self._tell_others(renames)
        # Nobody arranged this by hand, so it must not look like a change made here.
        self._agreed, _clashes = merge_documents(before, self._agreed, document_of(self.folder, self._data))
        return came, gone, renames

    # Say in the status line what happened outside.
    def _announce(self, came: list[str], gone: list[str], renames: dict[str, str]) -> None:
        parts = []
        for title, names in (("New here", came), ("Gone", gone), ("Renamed", [*renames.values()])):
            short = [name.removeprefix(FILE_ID_PREFIX) for name in names]
            if short:
                more = f" and {len(short) - 3} more" if len(short) > 3 else ""
                parts.append(f"{title}: {', '.join(short[:3])}{more}")
        if parts:
            # The answer to what somebody just did stays in front. Only older news goes.
            answer = self.message.removesuffix(self._news).removesuffix(" · ") if self._news else self.message
            self._news = " · ".join(parts)
            self.message = f"{answer} · {self._news}" if answer else self._news

    # Follow the folders seen through portals and those that links lead to.
    def _watch_others(self) -> bool:
        wanted = set(self._looks) | {source_folder(self.folder, card.proxy) for card in self.scene.cards if card.proxy is not None}
        changed = False
        for folder in wanted:
            now = look_at_folder(folder)
            changed = changed or self._others.get(folder, now) != now
            self._others[folder] = now
        for folder in set(self._others) - wanted:
            del self._others[folder]
        if changed:
            self._looks.clear()
            refresh_links(self.folder, self.scene)
        return changed

    # Describe the saved canvases of the folders above.
    def _stamps_above(self) -> list[Stamp | None]:
        return [canvas_stamp(folder) for folder in folders_above(self.folder)]

    # Follow the relations written in the folders above.
    def _watch_above(self) -> bool:
        now = self._stamps_above()
        if now == self._above_stamps:
            return False
        self._read_above()
        self._show_inherited()
        # A canvas seen through a portal may show it too.
        self._looks.clear()
        return True

    # Notice when another window or program writes the canvas that is open here.
    def _watch_own_canvas(self) -> bool:
        foreign = self._file.changed_by_others()
        if foreign is None or foreign == self._foreign_canvas:
            return False
        self._foreign_canvas = foreign
        try:
            return self._join_others()
        except OSError as error:
            self.message = f"Changes of another window could not be read: {error.strerror or error}"
            return True

    # Bring what others saved together with what was changed here. Say whether there was anything.
    def _join_others(self) -> bool:
        content = self._file.others_version()
        if content is None:
            return False
        try:
            theirs = read_canvas(self.folder, content)
        except (ValueError, TypeError, AttributeError) as error:
            # Saving will keep the unreadable version aside.
            self.message = f"Another program changed this canvas, and it cannot be read ({error}). Yours goes on."
            return True
        # Compare like with like: both sides know the files that are here and the words behind the links.
        theirs.scene = build_folder_scene(self.folder, theirs.scene)
        refresh_links(self.folder, theirs.scene)
        their_document = document_of(self.folder, theirs)
        merged, clashes = merge_documents(self._agreed, document_of(self.folder, self._data), their_document)
        # Nobody's words get lost, also when only one version can be shown.
        kept = self._file.keep_aside() if clashes else []
        # Mostly only the other side changed something, and then its version is ready to be shown.
        if merged != their_document:
            theirs = canvas_from(self.folder, merged)
            theirs.scene = build_folder_scene(self.folder, theirs.scene)
        self._show_merged(theirs)
        self._agreed = their_document
        self._file.took_over(content)
        if kept:
            self.message = f"Two windows changed the same words. Yours are shown, the other version is in {' and '.join(path.name for path in kept)}"
        return True

    # Put a merged canvas on the screen, keeping undo, selection and view.
    def _show_merged(self, data: ShellCanvasData) -> None:
        fresh = data.scene
        make_groups_sound(fresh)
        # A file that the other window renamed is still the same file.
        here, there = self.scene.index(), fresh.index()
        lost = {card.file_id: name for name, card in here.items() if card.file_id and name not in there}
        renames = {lost[card.file_id]: name for name, card in there.items() if name not in here and card.file_id in lost}
        state = self.dispatcher.state
        if renames:
            self.history.translate(lambda change: state.renamed_change(change, renames))
        state.take_over(fresh, renames)
        data.scene = self.scene
        self._data = data
        refresh_links(self.folder, self.scene)
        # The library that was read may say something new about kinds.
        self.kinds = kinds_around(self.folder)
        self._show_inherited()
        self._looks.clear()
        self._joined = self._has_joins()
        self._follow_group()
        if self.perspective != "canvas" or self.scene.focus is not None:
            self._choose_only_visible()

    # ---- notes ----

    # Begin to write in a note, directly on its card.
    def write_on(self, card: SceneCard, clip: Clipboard) -> NoteEditor:
        # The editor needs the drawing, and the drawing needs this module.
        from workspace_shell_dpg.note_editor import NoteEditor, note_place

        select_only(self.scene, card.placement_id)
        self.scene.writing_on = card.placement_id
        self.writing = NoteEditor(card, self.folder, clip, read_draft(self.folder, note_place(self.folder, card.placement_id)))
        return self.writing

    # Save the words of a note that is being written, and go on. Say whether it worked.
    def save_note(self, editor: NoteEditor) -> bool:
        text = editor.buffer.text()
        card = self.write_note(editor.card, editor.began_with, text)
        if card is None:
            # The words wait for the next time the note is opened.
            self.keep_draft(editor)
            return False
        editor.card, editor.began_with = card, text
        editor.buffer.mark_saved()
        self.drop_draft(editor)
        return True

    # End the writing and save. Say whether it worked.
    def finish_note(self, editor: NoteEditor) -> bool:
        self.writing = self.scene.writing_on = None
        return self.save_note(editor)

    # Keep a draft of a note now and then.
    def follow_note(self, editor: NoteEditor) -> bool:
        self._draft_now_and_then(editor)
        return False

    # Bring a card near enough to read it, and all of it on the screen. A card that is fine already stays.
    def come_near(self, placement_id: str, width: float, height: float, margin: float = 8.0) -> None:
        placed = next((one for one in self.scene.layout() if one.card.placement_id == placement_id), None)
        if placed is None or self.in_rows:
            return
        camera = self.camera
        if camera.zoom * placed.card.letters < READABLE:
            camera.zoom = min(MAX_ZOOM, 1.0 / placed.card.letters)
            camera.pan_x = width / 2 - (placed.x + placed.w / 2) * camera.zoom
            camera.pan_y = height / 2 - (placed.y + placed.h / 2) * camera.zoom
        left, top = camera.world_to_screen(placed.x, placed.y)
        right, bottom = camera.world_to_screen(placed.x + placed.w, placed.y + placed.h)
        # The upper left corner counts more when the card is bigger than the window.
        camera.pan_x += max(margin - left, min(0.0, width - margin - right))
        camera.pan_y += max(margin - top, min(0.0, height - margin - bottom))

    # Take the words typed into a note that said something when the typing began. Give the note, or None when it was refused.
    def write_note(self, card: SceneCard, began_with: str, text: str) -> SceneCard | None:
        if text == began_with:
            return card
        now = self.scene.find_card(card.placement_id)
        if now is None:
            # Another window removed the note meanwhile, but what was typed must not vanish.
            add = add_note_command(card.x, card.y, w=card.w, h=card.h, label=card.label, note_text=text)
            with self.scene.seen_as("canvas"):
                done = self.run(add)
            if not done.ok:
                return None
            self.message = "This note was removed in another window. Your words are in a new note on the canvas."
            return self.scene.card_by_id(add.payload["placement_id"])
        changed = now.note_text not in (began_with, text)
        if not self.run(set_note_text_command(now.placement_id, text, linked=now.proxy is not None)).ok:
            return None
        if changed:
            self.message = "This note was changed in another window meanwhile. Yours is shown; Ctrl+Z shows the other version."
        return self.scene.card_by_id(now.placement_id)

    # ---- scripts ----

    # Say whether a card is a script or a command that can be run here.
    def is_script(self, card: SceneCard) -> bool:
        if card.kind == "command":
            return bool(card.note_text.strip())
        path = self._file_behind(card)
        return path is not None and card.proxy is None and command_of(path) is not None

    # Give the card whose flow is meant: for a pipe the one that sends, otherwise the card itself.
    def _in_flow(self, card: SceneCard) -> SceneCard:
        sender = self.scene.find_card(card.ends[0]) if is_pipe(card) else None
        return sender or card

    # Say whether a script or a flow is "ready", "repeating" or "running", or give None for a card that is in none.
    def script_state(self, card: SceneCard) -> str | None:
        card = self._in_flow(card)
        run = self.output_of(card)
        # Cards that were started together are stopped together, so all of them count as running.
        if run is not None and run.flowing:
            return "running"
        names, pipes = connected(pipes_of(self.scene), card.placement_id)
        if not pipes and not self.is_script(card):
            return None
        return "repeating" if names & self._repeating.keys() else "ready"

    # Count the cards that run together with a card, itself included.
    def connected_count(self, card: SceneCard) -> int:
        return len(connected(pipes_of(self.scene), self._in_flow(card).placement_id)[0])

    # Name what a card runs. A command with other words is another command, so it never shows the old output.
    def _run_key(self, card: SceneCard, folder: Path | None = None) -> Hashable:
        folder = folder or self.folder
        if card.kind == "command":
            return (folder, card.placement_id, card.note_text)
        # The same for a filter. The words of a note may change, because they are not run.
        if card.ends is not None:
            return (folder, card.placement_id, pipe_words(card))
        if card.kind in ("note", "group", "portal"):
            return (folder, card.placement_id)
        # Seen through a portal, the path is counted from the folder behind it.
        return folder / (card.source_path or "") if folder != self.folder else self._file_behind(card)

    # Give the last run of a card on the canvas of a folder, or None.
    def output_at(self, card: SceneCard, folder: Path) -> Run | None:
        return self.runner.runs.get(self._run_key(card, folder))

    # Give the last run of a card's script, or None.
    def output_of(self, card: SceneCard) -> Run | None:
        return self.output_at(card, self.folder)

    # Give what arrived last at a note that is the screen of a pipe, or None for other notes.
    def screen_of(self, card: SceneCard, folder: Path) -> Run | None:
        run = self.output_at(card, folder)
        if run is None or not run.fed:
            return None
        scene = self.scene if folder == self.folder else self.canvas_of(folder)
        return run if any(card.placement_id in pipe.ends[1:] for pipe in pipes_of(scene)) else None

    # Give the run whose words pass through a pipe, or None when it did not take part in one.
    def passing(self, pipe: SceneCard, folder: Path) -> Run | None:
        scene = self.scene if folder == self.folder else self.canvas_of(folder)
        # What passes is what the filter lets through, or without one what the sender says.
        source = pipe if filter_of(pipe) else scene.find_card(pipe.ends[0])
        run = self.output_at(source, folder) if source is not None else None
        if run is None:
            return None
        readers = [self.output_at(card, folder) for card in map(scene.find_card, pipe.ends[1:]) if card is not None]
        # An arrow that was drawn after the start carried nothing.
        return run if any(reader is not None and reader.fed and reader in run.mates for reader in readers) else None

    # Give the numbers that a run said over time: one for each line, or for each run when it is repeated.
    def numbers_of(self, run: Run) -> list[Value]:
        run = run.shown
        lines = [*run.past, *run.lines[-1:]] if run.repeats else run.lines
        return values_in(lines[-MOST_PAST:])

    # Put a ready-made monitor on the canvas and start it. Give its card, or None when that did not work.
    def add_monitor(self, monitor: Monitor, place: tuple[float, float]) -> SceneCard | None:
        command = add_command_command(*place, monitor.command)
        command.payload |= {"label": monitor.name, "representation_id": monitor.look, "every": monitor.every, "h": MONITOR_H}
        if not self.run(command).ok:
            return None
        card = self.scene.card_by_id(command.payload["placement_id"])
        # Whoever asks for a monitor wants to see something, so this counts as pressing Run.
        self.run_script(card)
        return card

    # Show the relations of a folder here and keep them up to date; what is changed on them goes back. Say whether that worked.
    def show_library(self, folder: Path, place: tuple[float, float]) -> bool:
        path = os.path.relpath(folder, self.folder)
        command = show_library_command(path, folder.name or str(folder), *place)
        if not self.run(command).ok:
            return False
        # As with a monitor, whoever asks for it wants to see something.
        return self.run_script(self.scene.card_by_id(command.payload["watch"]["placement_id"]))

    # Say whether the words of a card belong to a program that does not hear of changes.
    def is_fixed(self, card: SceneCard) -> bool:
        return is_fixed(self.scene, card)

    # Give a title and the latest lines of what a card said or what passed through a pipe, or None when it never ran.
    def what_was_said(self, card: SceneCard) -> tuple[str, list[str]] | None:
        run = self.passing(card, self.folder) if is_pipe(card) else self.output_of(card)
        if run is None:
            return None
        run = run.shown
        # The reason why a filter failed is among what it said, not among what passed.
        passed = is_pipe(card) and not (filter_of(card) and run.failed and run.complained)
        return f"{short_name(card)} · {run.status}", run.passed_lines if passed else run.lines

    # Count the cards that run or wait for their next turn. Filters are no cards.
    def running_count(self) -> int:
        busy = {name for keeper in self._repeating for name in connected(pipes_of(self.scene), keeper)[0]}
        if any(run.running for run in self.runner.runs.values()):
            for card in self.scene.cards:
                run = self.output_of(card) if card.ends is None else None
                if run is not None and run.running:
                    busy.add(card.placement_id)
        return len(busy)

    # Ask everything that runs here to end, and repeat nothing.
    def stop_everything(self) -> None:
        self._repeating.clear()
        self.runner.stop_all()

    # Say whether a line can be sent to what a card runs.
    def hears(self, card: SceneCard) -> bool:
        run = self.output_of(card)
        return run is not None and run.hears

    # Send a line of text to what a card runs.
    def send_line(self, card: SceneCard, text: str) -> bool:
        run = self.output_of(card)
        reason = run.send(text) if run is not None else "It is not running"
        self.message = reason or ""
        return reason is None

    # Tell what a card runs that no more input will come.
    def end_input(self, card: SceneCard) -> None:
        run = self.output_of(card)
        if run is not None:
            run.end_input()

    # Give a card as it reads at its place, with the values of the groups around it.
    def shown(self, card: SceneCard) -> SceneCard:
        return filled(self.scene, card)

    # Run a card's script and all that is connected because the user asked for it, and show what they say on the cards.
    def run_script(self, card: SceneCard) -> bool:
        if self.script_state(card) is None:
            self.message = "Only scripts and commands on this canvas can be run"
            return False
        card = self._in_flow(card)
        names = self._start(card)
        if not names:
            return False
        # Notes, files and arrows keep their looks.
        cards = [one for one in map(self.scene.card_by_id, names) if one.ends is None]
        for one in cards:
            if one.representation_id not in RUN_LOOKS and self.is_script(one):
                self.run(set_representation_command(one.placement_id, "output"))
        # The status line counts what runs, so nothing else has to be said.
        self.message = ""
        return True

    # Start a card and everything connected to it by pipes. Give the names of all, or none when it did not work.
    def _start(self, card: SceneCard, again: bool = False) -> tuple[str, ...]:
        try:
            flow = flow_of(self.scene, card.placement_id, self._problem_in_flow)
        except NotAFlow as error:
            self.message = str(error)
            return ()
        cards = {name: self.scene.card_by_id(name) for name in flow.names}
        repeats = [one for one in (card, *cards.values()) if one.every is not None]
        # Nobody may be there to answer something that repeats.
        fed = {name for others in flow.readers.values() for name in others}
        jobs = [self._job(one, takes_input=not repeats, fed=name in fed) for name, one in cards.items()]
        if None in jobs:
            self.message = f"“{short_name(list(cards.values())[jobs.index(None)])}” is not a script any more"
            return ()
        if len({job.key for job in jobs}) < len(jobs):
            self.message = "The same file takes part twice. Remove one of its cards from the pipes."
            return ()
        # A group that is fed sends what the user changed in it, not what arrives.
        sent: dict[str, dict] = {name: {} for name in fed if cards[name].kind == "group" and flow.readers.get(name)}
        jobs = [replace(job, own_words=lines_out(self.scene, cards[name], sent[name])) if name in sent else job for name, job in zip(cards, jobs)]
        keys = {name: job.key for name, job in zip(cards, jobs)}
        readers = {keys[name]: tuple(keys[one] for one in others) for name, others in flow.readers.items()}
        reason = self.runner.start(jobs, readers, again, repeats=bool(repeats))
        if reason is not None:
            self.message = reason
            return ()
        for name in fed:
            if cards[name].kind in ("group", "portal"):
                self._plugs[name] = self._open_plug(cards[name])
                self._plugs[name].sent = sent.get(name)
        if repeats:
            self._repeat_later(repeats[0])
        return flow.names

    # Say why a card cannot take part in a flow, or None when it can.
    def _problem_in_flow(self, card: SceneCard, fed: bool) -> str | None:
        name = f"“{short_name(card)}”"
        if card.kind in ("note", "group") or self.is_script(card):
            return None
        if card.kind == "portal":
            target = portal_target_path_value(self.shown(card).portal)
            folder = resolve_portal_target_folder(self.folder, target) if target else None
            if folder is None:
                return f"{name} leads nowhere. Choose its target first."
            if folder == self.folder:
                return f"{name} leads to this canvas. Use a group instead."
            return None if folder.is_dir() else f"The folder of {name} is not found: {target}"
        if card.kind == "folder":
            return f"{name} is a folder. Choose “Open as portal” and connect the portal."
        path = self._file_behind(card)
        if card.kind != "file" or path is None:
            return f"{name} cannot be part of a pipe. Scripts, commands, notes, files, groups and portals can."
        if not path.is_file():
            return f"{name} is not there or cannot be read"
        if command_of(path) is not None:
            return f"{name} is a script of another folder. Go to its source to run it."
        return f"{name} cannot read from a pipe. To write a file, use a command such as: tee {card.source_path}" if fed else None

    # Say how a card runs, with the values that hold at its place, or None when it is no script any more.
    def _job(self, card: SceneCard, takes_input: bool, fed: bool = False) -> Job | None:
        key, name = self._run_key(card), short_name(card)
        # A filter stands behind its sender, so it has the same values.
        values = values_around(self.scene, card.ends[0] if card.ends is not None else card.placement_id)
        if card.ends is not None:
            return Job(key, name, command_line(filter_of(card)), self.folder, values)
        if card.kind == "command":
            # A script works in its own folder, a command in the folder of the canvas.
            return Job(key, name, command_line(card.note_text), self.folder, values, takes_input)
        if card.kind == "note":
            # A note passes on what arrives. When nothing can arrive it sends its own words, whose last line has an end too.
            words = self.shown(card).note_text or ""
            words += "\n" if words and not words.endswith("\n") else ""
            return Job(key, name, ["cat"], self.folder, values, source=words.encode("utf-8", errors="replace"))
        if card.kind in ("group", "portal"):
            return Job(key, name, ["cat"], self.folder, values, source=None if fed else self._lines_in(card), collects=fed)
        path = self._file_behind(card)
        if not self.is_script(card):
            return Job(key, name, ["cat"], self.folder, values, source=path)
        command = command_of(path)
        return Job(key, name, command, path.parent, values, takes_input) if command is not None else None

    # Say what a group or the canvas behind a portal holds, as lines for other programs.
    def _lines_in(self, card: SceneCard) -> bytes:
        if card.kind == "group":
            return lines_of(self.folder, self.scene, card.placement_id)
        folder = resolve_portal_target_folder(self.folder, portal_target_path_value(self.shown(card).portal))
        return lines_of(folder, self.canvas_of(folder))

    # Get ready for the lines that arrive at a group, or at a portal, whose canvas is opened for that.
    def _open_plug(self, card: SceneCard) -> _Plug:
        canvas = self
        if card.kind == "portal":
            folder = resolve_portal_target_folder(self.folder, portal_target_path_value(self.shown(card).portal))
            canvas = CanvasSession(folder, self.clock)
        return _Plug(self.output_of(card), Arrivals(card.placement_id), canvas)

    # Turn what arrived since the last look into cards. Say whether anything changed.
    def _take_arrivals(self) -> bool:
        news = False
        for name, plug in list(self._plugs.items()):
            mates, ended = plug.run.mates, not plug.run.flowing
            plug.arrivals.feed(plug.run.take_arrived(), last=ended)
            group = self.scene.find_card(name)
            if plug.sent is not None and group is not None and not ended:
                plug.run.say(lines_out(self.scene, group, plug.sent))
            if not ended and (not plug.arrivals.waiting or self.clock() < plug.next_look):
                continue
            if ended:
                del self._plugs[name]
            card = self.scene.find_card(name)
            if card is None:
                continue
            began = time.perf_counter()
            # Only a program that ended well has said everything.
            complete = ended and not any(run.failed or run.stopping is not None for run in mates)
            told = plug.arrivals.pour_into(plug.canvas.scene, complete, plug.sent)
            if card.members is not None and not card.extra.get(PLUG):
                card.extra = {**card.extra, PLUG: True}
            if told.changed:
                plug.canvas._changed_by_arrivals()
                if plug.canvas is not self:
                    plug.canvas.flush()
                    # The portal shows the new state at once.
                    self._looks.clear()
                    self.message = plug.canvas.message or self.message
                news = True
            if ended and (told.changed or not plug.run.repeats):
                self.message = self._told_of(card, plug, told)
                news = True
            if told.overtaken:
                self.message = f"“{short_name(card)}”: somebody else changed the same ({told.overtaken}). Their words count now."
                news = True
            # A big canvas takes longer, and the window must stay quick.
            took = time.perf_counter() - began
            plug.next_look = self.clock() + max(ARRIVE_EVERY, WATCH_REST * took)
        return news

    # Say in the status line what arrived.
    def _told_of(self, card: SceneCard, plug: _Plug, told: Told) -> str:
        damaged, more = plug.arrivals.damaged, len(plug.arrivals.too_many)
        parts = [f"“{short_name(card)}”: {_count(told.things, 'thing')} and {_count(told.relations, 'relation')}"]
        if told.gone:
            parts.append(f"{told.gone} {'is' if told.gone == 1 else 'are'} gone")
        if told.left_out:
            parts.append(f"{_count(told.left_out, 'relation')} left out (fewer than two things, or in a circle)")
        if damaged:
            parts.append(f"{_count(damaged, 'line')} not understood")
        if more:
            parts.append(f"{more} more did not fit")
        # When the canvas behind a portal could not be saved, that matters most.
        if plug.canvas is not self and plug.canvas.message:
            parts.insert(0, plug.canvas.message)
        return " · ".join(parts)

    # Do what has to follow when lines of a program changed the canvas. It is no step of the user.
    def _changed_by_arrivals(self) -> None:
        # What keeps arriving must not put off saving again and again.
        if self._changed_at is None:
            self._changed_at = self.clock()
        if self._above or has_classes(self.scene) or has_joined(self.scene):
            self._show_inherited()
        else:
            dress(self.scene, self.kinds)
        self._follow_group()
        self._read_facts()
        if self.perspective != "canvas" or self.scene.focus is not None:
            self._choose_only_visible()
        self._looks.clear()
        self._joined = self._has_joins()

    # List what programs do not speak of any more: all of it, or what is in a group.
    def gone_things(self, group: SceneCard | None = None) -> list[str]:
        gone = [card for card in self.scene.cards if gone_in(card)]
        if group is not None:
            inside = set(self.scene.with_members([group.placement_id]))
            gone = [card for card in gone if card.placement_id in inside or (card.ends and card.extra[ARRIVED].get("from") == group.placement_id)]
        return [card.placement_id for card in gone]

    # Describe what runs together with a card: which programs, and who sends to whom.
    def _flow_mark(self, card: SceneCard) -> Hashable:
        names, pipes = connected(pipes_of(self.scene), card.placement_id)
        known = self.scene.index()
        keys = frozenset(self._run_key(known[name]) if name in known else name for name in names)
        return (keys, frozenset((pipe_words(pipe), pipe.ends) for pipe in pipes))

    # Note when a card's script runs again. Of connected cards only one keeps the time.
    def _repeat_later(self, card: SceneCard) -> None:
        self._forget_repeating(card)
        self._repeating[card.placement_id] = (self.clock() + card.every, self._flow_mark(card))

    # Do not run a card, or anything connected to it, again.
    def _forget_repeating(self, card: SceneCard) -> None:
        for name in connected(pipes_of(self.scene), card.placement_id)[0]:
            self._repeating.pop(name, None)

    # Ask a script and everything connected to it to end, and do not run it again.
    def stop_script(self, card: SceneCard) -> None:
        card = self._in_flow(card)
        self._forget_repeating(card)
        self.runner.stop(self._run_key(card))

    # Give the card that keeps the time for a flow, or None when none can. It is the one that has a time already.
    def timekeeper(self, card: SceneCard) -> SceneCard | None:
        card = self._in_flow(card)
        names, _pipes = connected(pipes_of(self.scene), card.placement_id)
        others = [one for one in map(self.scene.find_card, sorted(names)) if one is not None]
        # A link is shown here but belongs elsewhere, so it cannot remember anything.
        able = [one for one in (card, *others) if one.kind in ("file", "command", "note") and one.proxy is None]
        return next((one for one in able if one.every is not None), able[0] if able else None)

    # Run a script or a flow every so many seconds, starting now. Nothing or 0 ends that.
    def repeat_script(self, card: SceneCard, seconds: str) -> bool:
        try:
            every = float(str(seconds).strip().replace(",", ".") or 0)
        except ValueError:
            every = math.nan
        if not (every == 0 or 1 <= every < math.inf):
            self.message = "Type a number of seconds, 1 or more; 0 ends it"
            return False
        flow, card = self._in_flow(card), self.timekeeper(card)
        if card is None:
            self.message = "Nothing in this flow can keep the time. Add a note or a command to it."
            return False
        self._forget_repeating(card)
        # Flows that were joined later may have more than one time; from now on there is one.
        for name in connected(pipes_of(self.scene), flow.placement_id)[0]:
            other = self.scene.find_card(name)
            if other is not None and other is not card and other.every is not None:
                self.run(repeat_command(name, None))
        if not self.run(repeat_command(card.placement_id, every or None)).ok or not every:
            return not every
        if self.script_state(card) == "running":
            # The run that is going on counts as the first one.
            self._repeat_later(card)
            return True
        return self.run_script(card)

    # Listen to the scripts and run those again whose time has come. Say whether to draw again.
    def tick(self) -> bool:
        news = self.runner.tick()
        news = self._take_findings() or news
        news = self._take_code() or news
        news = self._take_arrivals() or news
        news = self._go_on_playing() or news
        news = self.answers.take_news() or news
        # Previews that had to wait come with the next picture.
        news = self.shelf.take_news() or news
        # A command whose card is gone or says something else could not be stopped by hand any more.
        for key, run in self.runner.runs.items():
            if run.running and isinstance(key, tuple):
                card = self.scene.find_card(key[1])
                if card is None or self._run_key(card) != key:
                    self.runner.stop(key)
        for name, (due, mark) in list(self._repeating.items()):
            card = self.scene.find_card(name)
            # Somebody pressed Run for these words only, not for others that came later.
            if card is None or card.every is None or self._flow_mark(card) != mark:
                del self._repeating[name]
            elif self.clock() >= due and self.script_state(card) != "running":
                news = True
                # A script that cannot be started once will not be tried forever.
                if not self._start(card, again=True):
                    self._forget_repeating(card)
        return news

    # Save, and end what was started here, because the window closes.
    def close(self) -> None:
        self.flush()
        self._end_pages()
        if self._analysing is not None:
            self._analysing.stop()
        if self._linking is not None:
            self._linking.stop()
        self.stop_places()
        self.runner.close()
        self.stop_playing()
        self.answers.stop()
        self.shelf.close()

    # ---- editing text ----

    # Say why the words of a file may not be changed through this card, or None when they may.
    def _no_editing(self, card: SceneCard) -> str | None:
        if card.kind != "file" or self._file_behind(card) is None:
            return "There is no file behind this card"
        return "This file lives in another folder. Go to the source to edit it there." if card.proxy is not None else None

    # Say whether a card is a text file that can be edited here.
    def can_edit(self, card: SceneCard) -> bool:
        return self._no_editing(card) is None and looks_like_text(self._file_behind(card))

    # Say whether the file of a card can be seen as a nested list.
    def can_list(self, card: SceneCard) -> bool:
        return self.can_edit(card) and may_list(self._file_behind(card))

    # Read the file of a card for editing, together with what was not saved last time. Say why when it does not work.
    def open_text(self, card: SceneCard) -> TextFile | None:
        self.message = self._no_editing(card) or ""
        if self.message:
            return None
        try:
            file = open_text(self._file_behind(card))
        except NotText as reason:
            self.message = str(reason)
            return None
        file.card = card.placement_id
        file.draft = read_draft(self.folder, file.draft_path)
        return file

    # Save an edited text. Give "saved" or "failed", or what has to be asked first: "changed", "gone" or "letters".
    def save_text(self, editor: TextEditor, sure: bool = False, as_utf8: bool = False) -> str:
        file, text = editor.file, editor.buffer.text()
        if isinstance(file, PieceFile):
            return self._save_piece(editor, sure, as_utf8)
        new = replace(file, encoding="utf-8", mark=b"") if as_utf8 else file
        try:
            data = new.encode(text)
        except UnicodeEncodeError:
            return "letters"
        try:
            before = file.path.read_bytes()
        except FileNotFoundError:
            before = None
        except OSError as error:
            self.message = f"Not saved: {error.strerror or error}"
            return "failed"
        if before is None:
            if not sure:
                return "gone"
            try:
                # Someone may make a file with this name at this very moment.
                with open(file.path, "xb") as handle:
                    handle.write(data)
            except OSError as error:
                self.message = f"Not saved: {error.strerror or error}"
                return "failed"
        elif digest(before) != file.known and before != data and not sure:
            return "changed"
        elif before != data:
            result = self.run(write_text_command(file.card, file.path.name, text_step(file.card, file.path, before, data)))
            if not result.ok:
                return "failed"
        file.encoding, file.mark, file.known, file.seen = new.encoding, new.mark, digest(data), stamp(file.path)
        editor.buffer.mark_saved()
        self.drop_draft(editor)
        # A canvas that could not be saved is more important than good news.
        if not self.message.startswith("Not saved"):
            self.message = f"Saved “{file.path.name}”"
        return "saved"

    # List the cards that show pieces of files.
    def piece_cards(self) -> list[SceneCard]:
        return [card for card in self.scene.cards if card.kind == PIECES]

    # List the places that a card shows.
    def places_on(self, card: SceneCard) -> list[SomePlace]:
        return places_of(card)

    # Show pieces of files on a new card, beside another one when there is one.
    def show_pieces(self, places: list[SomePlace], beside: str | None = None) -> CommandResult:
        near = self.scene.find_card(beside)
        with self.scene.seen_as("canvas"):
            x, y, w, _h = self.scene.bounds(near.placement_id) if near is not None else (*self.room_below(), -40.0, 0.0)
        x, y = self.scene.free_spot(x + w + 40.0, y, PIECES_W, PIECES_H)
        return self.run(add_pieces_command(x, y, name_of(places[0]), records_of(places)))

    # Show more pieces on a card. What it shows already is not shown twice.
    def add_pieces(self, placement_id: str, places: list[SomePlace]) -> CommandResult:
        old = places_of(self.scene.card_by_id(placement_id))
        new = [place for place in places if place not in old]
        return self.run(set_pieces_command(placement_id, records_of([*old, *new]))) if new else self._refuse("It is there already")

    # Say which piece of a card stands at a height of the canvas. Rows show no heights.
    def piece_at(self, card: SceneCard, y: float) -> int:
        areas = self.piece_areas.get(card.placement_id, []) if self.perspective == "canvas" else []
        inside = y - self.scene.bounds(card.placement_id)[1]
        return next((number for number, (_top, bottom) in enumerate(areas) if inside < bottom), max(0, len(areas) - 1))

    # Say what the menu needs to know about a piece of a card.
    def about_piece(self, card: SceneCard, y: float) -> tuple[int, str, int, list[tuple[int, str, dict]]] | None:
        places = places_of(card) if card.kind == PIECES and card.proxy is None else []
        if not places:
            return None
        number = min(self.piece_at(card, y), len(places) - 1)
        seen = self.gathered.look(self.folder, places[number])
        return number, name_of(seen.place), len(places), [(line, words, place.as_record()) for line, words, place in seen.choices]

    # Add the pieces of other files that share a name with a piece: rules and scripts of an element, or the elements of a rule.
    def add_what_belongs(self, card: SceneCard, number: int) -> CommandResult:
        seen = self.gathered.look(self.folder, places_of(card)[number])
        if seen.piece is None:
            return self._refuse(seen.problem)
        own = self.folder / seen.place.file
        names = names_in(seen.found.text, seen.found.language, seen.piece.start, seen.piece.end)
        found: list[SomePlace] = []
        for name in names:
            for use in self.names.find(self.names.known_as(own, name)) if name.kind != "file" else ():
                pieces = self.names.pieces(use.path) if use.sure and use.path != own else None
                piece = belonging_piece(pieces, use.start) if pieces is not None else None
                if piece is not None:
                    found.append(SomePlace(os.path.relpath(use.path, self.folder), mark_of(pieces, piece)))
        new = list(dict.fromkeys(found))[:MOST_BELONGING]
        if not new:
            return self._refuse("No other file shares a class, an id or a variable with it")
        return self.add_pieces(card.placement_id, new)

    # Give a name another word in the chosen places of all files, in one step. Say whether it worked.
    def rename_everywhere(self, name: Name, new: str, uses: list[Use]) -> bool:
        try:
            edit = self.names.rename(name, new, uses)
        except NotPossible as reason:
            return self._refuse(str(reason)).ok
        places, files = len(uses), len(edit.changes)
        if not self.run(write_text_command("", "", FilesStep(edit, f"renamed {name.shown} to {new!r}"))).ok:
            return False
        if not self.message.startswith("Not saved"):
            self.message = f"Renamed {places} place{'s' if places != 1 else ''} in {files} file{'s' if files != 1 else ''}. Ctrl+Z on the canvas takes it back."
        return True

    # Read one piece of a card for editing. Say why when it does not work.
    def open_piece(self, card: SceneCard, number: int) -> PieceFile | None:
        places = places_of(card)
        self.message = "" if number < len(places) else "There is no piece here"
        if self.message:
            return None
        try:
            file = read_piece(self.folder, card.placement_id, number, self.gathered.look(self.folder, places[number]).place)
        except NotText as reason:
            self.message = str(reason)
            return None
        file.draft = read_draft(self.folder, file.draft_path)
        return file

    # Read the whole file of a piece. Give it with the place in its text where the piece begins.
    def open_file_of(self, card: SceneCard, number: int) -> tuple[TextFile, int | None] | None:
        self.message = ""
        seen = self.gathered.look(self.folder, places_of(card)[number])
        try:
            file = open_text(self.folder / seen.place.file)
        except NotText as reason:
            self.message = str(reason)
            return None
        own = self.scene.find_card(f"{FILE_ID_PREFIX}{seen.place.file}")
        file.card, file.draft = (own or card).placement_id, read_draft(self.folder, file.draft_path)
        return file, seen.piece.start if seen.piece is not None else None

    # Read a file for editing that may have no card here. Say why when it does not work.
    def open_path(self, path: Path) -> TextFile | None:
        self.message = ""
        try:
            file = open_text(path)
        except NotText as reason:
            self.message = str(reason)
            return None
        own = self.scene.find_card(f"{FILE_ID_PREFIX}{os.path.relpath(path, self.folder)}")
        file.card, file.draft = own.placement_id if own is not None else "", read_draft(self.folder, file.draft_path)
        return file

    # Put the edited words of a piece into its file. Everything else in the file stays, also what changed meanwhile.
    def _save_piece(self, editor: TextEditor, sure: bool, as_utf8: bool) -> str:
        file = editor.file
        try:
            planned = piece_step(self.folder, file, editor.buffer.text(), sure, as_utf8)
        except UnicodeEncodeError:
            return "letters"
        except NotText as reason:
            self.message = f"Not saved: {reason}"
            return "failed"
        if planned is None:
            return "changed"
        step, place = planned
        if step is not None:
            card = self.scene.find_card(file.card)
            places = places_of(card) if card is not None else []
            if file.number < len(places):
                places[file.number] = place
            if not self.run(write_text_command(file.card, file.path.name, step, **({PIECES: records_of(places)} if places else {}))).ok:
                return "failed"
        self.drop_draft(editor)
        fresh = read_piece(self.folder, file.card, file.number, place)
        editor.file = fresh
        editor.buffer.mark_saved()
        if not self.message.startswith("Not saved"):
            self.message = f"Saved “{name_of(place)}” in “{place.file}”"
        return "saved"

    # ---- copying cards ----

    # Write cards for the clipboard, with all that is in the groups and the arrows between them. Files stay where they are.
    def copy_cards(self, placement_ids: list[str]) -> str | None:
        wanted = [card for name in self.scene.with_members(placement_ids) if (card := self.scene.find_card(name)) is not None]
        cards = [card for card in wanted if card.kind in COPIED and card.proxy is None and not has_arrived(card)]
        names = {card.placement_id for card in cards}
        if not names or all(card.kind == "group" for card in cards):
            self.message = "Real files are not copied this way: right-click, Copy file…" if wanted else "Choose something to copy first"
            return None
        joins = [card for card in self.scene.cards if card.ends and set(card.ends) <= names and card.written_in is None and card.across is None]
        records = [card_to_dict(card) | ({"members": list(card.members)} if card.members is not None else {}) for card in cards]
        records += [card_to_dict(card) | {"ends": list(card.ends)} for card in joins]
        left_out = sum(card.kind in ("file", "folder") for card in wanted)
        self.message = f"Copied {len(cards)}" + (f"; {left_out} real file{'s' if left_out > 1 else ''} left out" if left_out else "")
        return packed(records)

    # Put what is on the clipboard on the canvas, with its middle at a place. Words become a note.
    def paste(self, text: str, place: tuple[float, float]) -> bool:
        records = unpacked(text)
        if records is None:
            if not text.strip():
                self.message = "There is nothing to paste"
                return False
            return self.run(add_note_command(*place, note_text=text[:MOST_PASTED])).ok
        # Each copy gets a new name, and what is said about it follows.
        names = {str(one.get("placement_id")): f"{one.get('kind')}:{uuid.uuid4().hex}" for one in records}
        new = []
        for one in records:
            fresh = {**one, "placement_id": names[str(one.get("placement_id"))]}
            for key in ("members", "ends"):
                if isinstance(one.get(key), list):
                    fresh[key] = [names[str(name)] for name in one[key] if str(name) in names]
            new.append(fresh)
        boxes = []
        for one in new:
            try:
                if one.get("kind") not in ("relation", "group"):
                    boxes.append((float(one["x"]), float(one["y"]), float(one["x"]) + float(one["w"]), float(one["y"]) + float(one["h"])))
            except (KeyError, TypeError, ValueError):
                continue
        if not boxes:
            self.message = "There is nothing to paste"
            return False
        middle = ((min(box[0] for box in boxes) + max(box[2] for box in boxes)) / 2, (min(box[1] for box in boxes) + max(box[3] for box in boxes)) / 2)
        if not self.run(paste_command(new, place[0] - middle[0], place[1] - middle[1])).ok:
            return False
        inside = {name for one in new for name in one.get("members") or ()}
        select_many(self.scene, [one["placement_id"] for one in new if one.get("kind") != "relation" and one["placement_id"] not in inside and self.scene.find_card(one["placement_id"]) is not None])
        return True

    # Copy cards beside themselves.
    def duplicate(self, placement_ids: list[str]) -> bool:
        text = self.copy_cards(placement_ids)
        if text is None:
            return False
        boxes = [self.scene.bounds(card["placement_id"]) for card in unpacked(text) if card.get("kind") not in ("relation", "group")]
        middle = [(min(box[at] for box in boxes) + max(box[at] + box[at + 2] for box in boxes)) / 2 for at in (0, 1)]
        return self.paste(text, (middle[0] + 30.0, middle[1] + 30.0))

    # ---- looks of the user ----

    # List the looks that can be given to a card, or None when it can have none.
    def looks_for(self, card: SceneCard) -> list[Look] | None:
        if card.kind not in ("file", "folder") or not card.source_path or card.proxy is not None or card.missing:
            return None
        return [look for look in read_looks() if look.is_for(Path(card.source_path).name)]

    # Run the look of a card. From now on it runs again when the file changes, until this canvas is left.
    def run_look(self, card: SceneCard) -> None:
        look = look_of(card)
        if look is None or not card.source_path:
            return
        self._live_looks.add((card.placement_id, look.command))
        key = self.answers.key(look, self.folder / card.source_path)
        if key is not None:
            self.answers.forget(key)
            self.answers.ask(key, look, self.folder / card.source_path, card.placement_id)

    # Say which file a card shows, in which look, and what stands there when it shows none.
    def file_shown(self, card: SceneCard, folder: Path) -> tuple[Path | None, str, str]:
        path = folder / (card.source_path or "")
        if card.representation_id != OWN:
            return path, card.representation_id, ""
        look = look_of(card)
        if look is None or not card.source_path:
            return None, OWN, "What this look was is not known any more"
        key = self.answers.key(look, path)
        if key is None:
            return None, OWN, "This cannot be reached right now"
        answer, name = self.answers.find(key), (str(folder), card.placement_id)
        if answer is None:
            if key in self.answers.failed:
                return None, OWN, self.answers.failed[key]
            if folder != self.folder or (card.placement_id, look.command) not in self._live_looks:
                return None, OWN, f"To see this, right-click and choose “Run this look”. It runs:\n{look.command}"
            self.answers.ask(key, look, path, card.placement_id)
            # What was there before stays in sight until then.
            answer = self._last_answers.get(name)
            if answer is None or not answer.exists():
                return None, OWN, "…"
        self._last_answers[name] = answer
        return answer, RENDERED if answer.suffix in WEB_PAGES else "preview", ""

    # ---- films and sounds ----

    # Say what plays in the file of a card, or None when nothing does or it is not known yet.
    def reel_of(self, card: SceneCard) -> Reel | None:
        if card.kind != "file" or card.representation_id != "preview" or not card.source_path or card.proxy is not None or card.missing:
            return None
        page = self.shelf.shown(self.folder / card.source_path, "preview")
        return page.reel if page is not None else None

    # Give the player of a card when it is the one that plays or was paused.
    def player_of(self, card: SceneCard) -> Player | None:
        return self.player if self._plays == (card.placement_id, card.source_path) else None

    # Name what the menu offers for a film or a sound.
    def play_label(self, card: SceneCard) -> str | None:
        if self.reel_of(card) is None:
            return None
        player = self.player_of(card)
        return "Pause" if player is not None and player.playing else "Play"

    # Play the file of a card, from some place on or from where it was. Another one that plays ends.
    def play(self, card: SceneCard, at: float | None = None) -> None:
        reel = self.reel_of(card)
        if reel is None:
            return
        if self.player_of(card) is None:
            self.stop_playing()
            wide = self.scene.bounds(card.placement_id)[2] * self.camera.zoom
            self.player = Player(self.folder / card.source_path, reel, self.volume, BIG if wide > 700 else SMALL)
            self._plays = (card.placement_id, card.source_path)
        self.player.play(at)
        self.message = self.player.trouble

    # Play, or pause when it plays already.
    def play_or_pause(self, card: SceneCard) -> None:
        player = self.player_of(card)
        if player is not None and player.playing:
            player.pause()
        else:
            self.play(card)

    # End what plays and forget where it was.
    def stop_playing(self) -> None:
        if self.player is not None:
            self.player.pause()
        self.player, self._plays = None, None

    # Say which control of a card lies at a point of the screen, and how far along it that is.
    def control_under(self, card: SceneCard, x: float, y: float) -> tuple[str, float] | None:
        if self.in_rows or self.reel_of(card) is None:
            return None
        left, top, wide, high = self.scene.bounds(card.placement_id)
        px, py = self.camera.screen_to_world(x, y)
        size = card.letters
        return control_at(lay_controls(0.0, 0.0, wide / size, high / size), (px - left) / size, (py - top) / size)

    # Use a control of a card, at some part of its length from 0 to 1.
    def use_control(self, card: SceneCard, name: str, share: float) -> None:
        reel = self.reel_of(card)
        if reel is None:
            return
        if name == "play":
            self.play_or_pause(card)
        elif name == "place" and reel.length:
            self.play(card, share * reel.length)
        elif name == "volume":
            self.volume = round(share * 100)
            self.message = f"Loudness {self.volume}%"
            if self.player is not None:
                self.player.set_volume(self.volume)

    # Say how far along a control a point of the screen is, also when it lies beside it.
    def share_at(self, card: SceneCard, name: str, x: float) -> float:
        left, _top, wide, high = self.scene.bounds(card.placement_id)
        rect = lay_controls(0.0, 0.0, wide / card.letters, high / card.letters).get(name)
        return share_of(rect, (self.camera.screen_to_world(x, 0.0)[0] - left) / card.letters) if rect is not None else 0.0

    # Bring a film up to now. Say whether the canvas has to be drawn again; for a new picture alone it has not.
    def _go_on_playing(self) -> bool:
        player = self.player
        if player is None or not player.playing:
            return False
        card = self.scene.find_card(self._plays[0])
        # Nobody could stop what plays on a card that is gone or shows something else now.
        if card is None or self.player_of(card) is None or card.representation_id != "preview":
            self.stop_playing()
            return True
        had, before = player.picture is not None, int(player.at * 4)
        self.new_picture = player.step() or self.new_picture
        if not player.playing:
            self.message = player.trouble or self.message
            return True
        return int(player.at * 4) != before or had != (player.picture is not None)

    # ---- programs of the system ----

    # Give the real place of a file or folder that a card stands for, or None.
    def _real_place(self, card: SceneCard) -> Path | None:
        path = self.folder / card.source_path if card.kind in ("file", "folder") and card.source_path and card.proxy is None else None
        return path if path is not None and path.exists() else None

    # List the programs that can open the file or folder of a card, the usual one first.
    def programs_for(self, card: SceneCard) -> list[Program]:
        path = self._real_place(card)
        return desktop.desktop().programs_for(path) if path is not None else []

    # Open the file or folder of a card with one of those programs. Say whether it started.
    def open_with(self, card: SceneCard, program: str) -> bool:
        path, chosen = self._real_place(card), next((one for one in self.programs_for(card) if one.id == program), None)
        if path is None or chosen is None:
            self.message = f"“{card.label}” cannot be opened with that program any more"
            return False
        try:
            desktop.desktop().start(chosen, path)
        except OSError as error:
            self.message = f"{chosen.name} did not start: {error.strerror or error}"
            return False
        self.message = f"Opened “{card.label}” in {chosen.name}"
        return True

    # ---- the web browser ----

    # Say whether the browser can show the file of a card.
    def can_browse(self, card: SceneCard) -> bool:
        return card.kind == "file" and card.proxy is None and (card.source_path or "").lower().endswith(BROWSABLE)

    # Open a page in the web browser of the user. Only this computer can reach it, and only while this canvas is open.
    def open_in_browser(self, card: SceneCard) -> bool:
        try:
            self.pages = self.pages or PageServer(self.folder)
        except OSError as error:
            self.message = f"The page cannot be shown: {error.strerror or error}"
            return False
        address = self.pages.address(card.source_path)
        opened = webbrowser.open(address)
        self.message = f"{'In the browser' if opened else 'No browser was found. Open this address yourself'}: {address}"
        return opened

    # Stop showing pages.
    def _end_pages(self) -> None:
        if self.pages is not None:
            self.pages.close()
            self.pages = None

    # Follow what others do to the file that is edited, and keep a draft. Say whether to draw again.
    def follow_text(self, editor: TextEditor) -> bool:
        self._draft_now_and_then(editor)
        file, now = editor.file, stamp(editor.file.path)
        if now == file.seen or now == editor.told:
            return False
        if now is None:
            editor.told, editor.message = now, "The file is not there any more. Ctrl+S makes it again."
            return True
        try:
            theirs = read_piece(self.folder, file.card, file.number, file.place) if isinstance(file, PieceFile) else open_text(file.path)
        except NotText as reason:
            editor.told, editor.message = now, f"Changed by another program: {reason}"
            return True
        if theirs.known == file.known:
            file.seen = theirs.seen
            return False
        if editor.buffer.changed:
            editor.told, editor.message = now, "Changed by another program meanwhile. Ctrl+S asks before it writes over that."
            return True
        theirs.card = file.card
        editor.file = theirs
        editor.buffer.become(theirs.text)
        editor.buffer.mark_saved()
        editor.view.show_cursor()
        editor.message = "Changed by another program. This is the new text."
        return True

    # Keep the unsaved text every few seconds, for when the window ends unexpectedly.
    def _draft_now_and_then(self, editor: TextEditor) -> None:
        if editor.buffer.version == editor.drafted:
            return
        if editor.next_draft is None:
            editor.next_draft = self.clock() + DRAFT_EVERY
        elif self.clock() >= editor.next_draft:
            self.keep_draft(editor)

    # Keep the unsaved text now. A text without changes needs no draft.
    def keep_draft(self, editor: TextEditor) -> None:
        if not editor.buffer.changed:
            self.drop_draft(editor)
            return
        write_draft(self.folder, editor.file.draft_path, editor.buffer.text())
        editor.drafted, editor.next_draft = editor.buffer.version, None

    # Give the unsaved text up.
    def drop_draft(self, editor: TextEditor) -> None:
        remove_draft(self.folder, editor.file.draft_path)
        editor.drafted, editor.next_draft = editor.buffer.version, None

    # ---- pages of files ----

    # Say which part of its file a card shows, how many there are and what they are called, or None when that is not known.
    def part_of(self, card: SceneCard) -> tuple[int, int, str] | None:
        if card.representation_id != "preview" or card.kind != "file":
            return None
        page = self.shelf.shown(self.folder / (card.source_path or ""), card.representation_id)
        return (page.part, page.parts, page.part_name) if page is not None else None

    # Turn the pages of a file forwards or backwards. Say why when it does not work.
    def turn_page(self, card: SceneCard, by: int) -> bool:
        about = self.part_of(card)
        if about is None or about[1] < 2:
            self.message = "This card has no pages to turn"
            return False
        now, count, word = about
        # Several steps may be asked for before the first page is there. A saved number may be too high by now.
        now = min(max(1, part_wanted(card)), count)
        if not 1 <= now + by <= count:
            self.message = f"This is the {'last' if by > 0 else 'first'} {word}"
            return False
        return self.run(set_part_command(card.placement_id, now + by)).ok

    # ---- links ----

    # Put a link to a card from another canvas at a place on this one.
    def use_here(self, card: SceneCard, folder: Path, place: tuple[float, float]) -> CommandResult:
        if card.kind not in ("note", "file", "folder"):
            return self._refuse("Only notes, files and folders can be linked so far")
        source, element = Path(folder).resolve(), card.placement_id
        # A link to a link would break twice as easily, so point at the original.
        if card.proxy is not None:
            source, element = source_folder(folder, card.proxy), str(card.proxy["element"])
        if source == self.folder:
            return self._refuse("The original is already on this canvas")
        return self.run(add_link_command(card, os.path.relpath(source, self.folder), element, *place))

    # Turn what a link shows into a note that lives here and no longer follows the original.
    def make_real_copy(self, card: SceneCard) -> CommandResult:
        if card.proxy is None:
            return self._refuse("Only linked cards can be copied")
        text, reason = text_to_copy(self.folder, card)
        if text is None:
            return self._refuse(reason)
        place = self.scene.free_spot(card.x + card.w + 40.0, card.y, card.w, card.h)
        command = add_note_command(*place, w=card.w, h=card.h, label=card.label, note_text=text)
        # Remember where the words came from.
        command.payload["origin"] = {"canvas": card.proxy["canvas"], "element": card.proxy["element"]}
        return self.run(command)

    # Open the canvas a link comes from and put the original in the middle of the screen.
    def go_to_source(self, card: SceneCard, width: float, height: float) -> bool:
        if card.proxy is None or not self.enter(source_folder(self.folder, card.proxy)):
            return False
        original = self.scene.find_card(str(card.proxy["element"]))
        if original is None:
            self.message = "The original is not on this canvas any more"
            return True
        self.look_at_card(original.placement_id, width, height)
        return True

    # Go to the canvas where the thing lies that a Unix link leads to, and choose it.
    def follow_link(self, card: SceneCard, width: float, height: float) -> bool:
        if card.leads_to is None:
            return False
        if card.missing:
            self.message = f"Cannot be reached: {card.leads_to}"
            return False
        place = self.folder / card.leads_to
        # A path that ends in “..” names no thing, so find out which one is meant.
        if place.name in ("", ".."):
            place = place.resolve()
        folder = place.parent.resolve()
        # The top of the disk lies in no other folder.
        if not place.name:
            return self.enter(folder)
        if folder != self.folder and not self.enter(folder):
            return False
        original = self.scene.find_card(f"{FILE_ID_PREFIX}{place.name}")
        if original is None:
            self.message = f"“{place.name}” is here, but it is hidden or not shown"
            return True
        self.look_at_card(original.placement_id, width, height)
        return True

    # Choose a card and put it in the middle of the screen.
    def look_at_card(self, placement_id: str, width: float, height: float) -> None:
        if self.scene.focus is not None and placement_id not in self.scene.in_focus():
            self.message = f"It is not in this group. Click “{self.trail[0].label}” at the top for the whole canvas."
            return
        if placement_id not in {placed.card.placement_id for placed in self.scene.layout()}:
            fits = self.scene.in_view()
            if fits is not None and placement_id not in fits:
                self.message = "This view does not show it. Press V and choose Everything."
                return
            if self.perspective == "graph":
                self.message = "It is not in the graph: it has no relation here, or something it joins is hidden. C shows the canvas."
                return
            self.message = "It is not visible: it, or something it joins, is hidden, folded away or gone"
            return
        select_only(self.scene, placement_id)
        self.wants_fit = False
        if self.in_rows:
            self.view = (width, height)
            self._scroll_to(placement_id)
            return
        x, y, w, h = self.scene.bounds(placement_id)
        self.camera.pan_x = width / 2 - (x + w / 2) * self.camera.zoom
        self.camera.pan_y = height / 2 - (y + h / 2) * self.camera.zoom

    # List every card for searching, as (what is shown, all words to search in, where to go).
    def card_list(self) -> list[tuple[str, str, str]]:
        around, found, inside = self.scene.groups_around(), [], self.scene.in_focus()
        for card in self.scene.cards:
            if card.ends is not None or (inside is not None and card.placement_id not in inside):
                continue
            # A card in a folded group is found at the outermost folded one.
            place, group, steps = card, around.get(card.placement_id), 0
            while group is not None and group.placement_id != self.scene.focus and steps < 100:
                # In the graph everything is shown by itself.
                place = group if group.collapsed and self.perspective == "canvas" else place
                group, steps = around.get(group.placement_id), steps + 1
            card = filled(self.scene, card, around)
            shown = f"{short_name(card)}   ({card.kind})"
            if card.hidden:
                shown += "   — hidden"
            elif place.placement_id != card.placement_id:
                shown += f"   — folded away in “{self.shown(place).label}”"
            words = " ".join([shown, card.label, card.source_path or "", card.note_text or ""])
            found.append((shown, words, place.placement_id))
        return sorted(found, key=lambda entry: entry[0].lower())

    # Go to a card that was searched for, close enough to read it.
    def jump_to(self, placement_id: str, width: float, height: float) -> None:
        card = self.scene.find_card(placement_id)
        if card is not None and card.hidden:
            self.message = "This card is hidden. Right-click an empty place and choose Show hidden."
            return
        if self.camera.zoom < 0.5:
            self.camera.zoom = 1.0
        self.look_at_card(placement_id, width, height)

    # ---- relations ----

    # List the relations of this canvas and those from above that touch it, or only those of one card.
    def relation_list(self, card: SceneCard | None = None) -> list[Statement]:
        if card is not None:
            wanted = {address_of(self.folder, card)}
        else:
            wanted = {address_of(self.folder, other) for other in self.scene.cards if other.ends is None}
        own = statements_in(self.folder, self.scene)
        # Without a card, everything written here counts, also when its ends are gone.
        own = own if card is None else [entry for entry in own if wanted & set(entry.ends)]
        above = [entry for entry in self._above if wanted & set(entry.ends)]
        inside = self.scene.in_focus()
        if inside is not None:
            own = [entry for entry in own if entry.relation_id in inside]
            above = [entry for entry in above if inherited_id(entry) in inside]
        return own + above

    # List the things that take part in most relations, as (what is shown, where to go).
    def most_connected(self) -> list[tuple[str, str]]:
        known = self.scene.index()
        inside = self.scene.in_focus()
        joins = [card for card in self.scene.everything() if card.ends is not None and not card.hidden]
        joins = [card for card in joins if inside is None or card.placement_id in inside]
        counts = Counter(name for card in joins for name in card.ends if name in known)
        named = [(-count, name_of_end(name, known), name) for name, count in counts.items()]
        return [(f"{shown} — {-less} relation{'s' if less != -1 else ''}", name) for less, shown, name in sorted(named)]

    # List what other programs wrote into this folder and what has no card yet.
    @property
    def without_card(self) -> list[Thing]:
        stamps = tuple(stamp_of(path) for path in self._file.libraries)
        # The file is only read again when somebody wrote it.
        if self._written is None or self._written[0] != stamps:
            try:
                things = [one for one in Library(self.folder).things() if one.canvas is None and not one.id.startswith(("fs:", FAR))]
            except Damaged:
                things = []
            self._written = (stamps, sorted(things, key=lambda one: (one.name.casefold(), one.id)))
        if not self._written[1]:
            return []
        here = {card.placement_id for card in self.scene.cards}
        return [one for one in self._written[1] if one.id not in here]

    # Put what other programs wrote on the canvas: a note for each thing, arranged along the relations.
    def show_things(self) -> CommandResult:
        waiting = self.without_card
        things = waiting[:MOST_AT_ONCE]
        if not things:
            return self._refuse("Everything that programs wrote here is on the canvas already")
        sizes = {one.id: (200.0, 60.0) for one in things}
        joins = {card.placement_id: card for card in self.scene.cards if card.ends is not None}
        ends = {name: [end for end in card.ends if end in sizes or end in joins] for name, card in joins.items()}
        # What joins none of them says nothing about their places.
        ends = {name: some for name, some in ends.items() if any(end in sizes for end in some)}
        ends = {name: tuple(end for end in some if end in sizes or end in ends) for name, some in ends.items()}
        sizes |= {name: relation_size(joins[name].label) for name in ends}
        places, (left, top) = arrange(ends, sizes), self.room_below()
        # The word of a relation stands in the middle of all its ends, so with many ends on one side the columns need more room.
        wide = min(3.0, max([1.0, *(0.35 * (len(some) + 1) for some in ends.values())]))
        cards = [
            SceneCard(one.id, left + places[one.id][0] * wide, top + places[one.id][1], *sizes[one.id], label=one.name, kind="note", representation_id="virtual_note", note_text=one.name, extra={WRITTEN: True})
            for one in things
        ]
        result = self.run(add_things_command(cards))
        if result.ok:
            select_many(self.scene, [card.placement_id for card in cards])
            more = f". {len(waiting) - len(things)} more are waiting" if len(waiting) > len(things) else ""
            self.message = f"{_count(len(cards), 'note')} for what programs wrote here{more}"
        return result

    # Count the relations and groups of this canvas.
    def count_joined(self) -> int:
        return sum(card.ends is not None or card.members is not None for card in self.scene.cards)

    # Say whether the relations of this folder are kept in a database.
    @property
    def in_database(self) -> bool:
        return Library(self.folder).path.name == DATABASE_NAME

    # Keep the relations in a “database” or as “text” from now on. The old file stays under another name.
    def keep_library_in(self, kind: str) -> None:
        # What is not saved yet belongs into it as well.
        self.flush()
        try:
            kept = Library(self.folder).keep_in(kind)
        except (Damaged, OSError, ValueError) as error:
            self.message = f"The relations stay where they are: {error}"
            return
        where = "in a database" if kind == "database" else "as readable text"
        self.message = f"The relations are kept {where} now" + (f". The old file is {kept.name} in {SIDECAR_DIR}" if kept else "")

    # Begin to find out what stands out among the relations of this canvas and the folders below. Say whether it began.
    def analyse(self) -> bool:
        if self._analysing is not None:
            return self._refuse("The analysis is working already").ok
        self._analysing, self.findings = Asking("analysis", self.folder, whole_from(self.folder, self.scene)), None
        self.message = "Looking at all relations…"
        return True

    # Say whether the code of this canvas is being read right now.
    @property
    def reading_code(self) -> bool:
        return self._linking is not None

    # Begin to find out which files here use which others. The arrows come when that is done.
    def show_code(self) -> bool:
        if self._linking is not None:
            return self._refuse("The code is being read already").ok
        self._linking = Asking("code_links", self.folder, Whole({}, {}))
        self.message = "Reading the code…"
        return True

    # Make the arrows between the cards when the code was read. What lies in a folder counts for its card.
    def _take_code(self) -> bool:
        found = self._linking.answer() if self._linking is not None else None
        if found is None:
            return False
        self._linking = None
        if "problem" in found:
            self.message = found["problem"]
            return True
        if not found["files"]:
            self.message = f"There is no code here in a language that is known: {', '.join(dict.fromkeys(LANGUAGES.values()))}"
            return True
        here = {card.placement_id for card in self.scene.cards if card.ends is None}
        counted = Counter()
        for pair in found["pairs"]:
            ends = tuple(f"{FILE_ID_PREFIX}{name.split('/')[0]}" for name in pair)
            if ends[0] != ends[1] and here.issuperset(ends):
                counted[ends] += 1
        wanted = [ends for ends, _count in counted.most_common(MOST_ARROWS)]
        arrows = {card.placement_id: card.ends for card in self.scene.cards if card.ends is not None and card.label == USES}
        old = [name for name, ends in arrows.items() if name.startswith(FROM_CODE) and ends not in counted]
        drawn = set(arrows.values())
        new = [
            SceneCard(f"{FROM_CODE}{one}|{other}", 0.0, 0.0, *relation_size(USES), label=USES, kind="relation", representation_id="relation", ends=(one, other))
            for one, other in wanted if (one, other) not in drawn
        ]  # fmt: skip
        if old:
            self.run(remove_command(old))
        if new:
            self.run(add_things_command(new))
        unread = f" {_count(found['broken'], 'file')} could not be read." if found["broken"] else ""
        if new or old:
            gone = f", {len(old)} old gone" if old else ""
            left = f" {len(counted) - len(wanted)} more were left out." if len(counted) > len(wanted) else ""
            self.message = f"{_count(len(new), 'arrow')} from the code{gone}. Press G to have them arranged.{left}{unread}"
        elif counted:
            self.message = f"All {_count(len(counted), 'connection')} of the code {'is' if len(counted) == 1 else 'are'} here already.{unread}"
        else:
            self.message = f"{_count(found['files'], 'file')} with code, but no card here uses another one.{unread}"
        return True

    # Take the answer of the analysis when it is there. Say whether it came.
    def _take_findings(self) -> bool:
        found = self._analysing.answer() if self._analysing is not None else None
        if found is None:
            return False
        folder, damaged, self._analysing = self._analysing.folder, found.get("damaged", []), None
        if "problem" in found:
            self.message = found["problem"]
            return True
        self.findings, self.findings_of = found["findings"], folder
        self.message = f"{_count(len(self.findings), 'finding')}" + (f" · {_count(len(damaged), 'library').replace('librarys', 'libraries')} could not be read" if damaged else "")
        return True

    # Begin to work out where everything lies in space. Known places are where it begins.
    def ask_places(self, before: Mapping[str, tuple[float, ...]]) -> None:
        self.stop_places()
        self._placing, self.places_of = Asking("space", self.folder, whole_from(self.folder, self.scene), before=dict(before)), self.folder

    # Nobody wants the places any more.
    def stop_places(self) -> None:
        if self._placing is not None:
            self._placing.stop()
            self._placing = None

    # Give the hypergraph with its places, and how much was left out, once it is there.
    def take_places(self) -> tuple[Whole, dict[str, tuple[float, ...]], int] | None:
        found = self._placing.answer() if self._placing is not None else None
        if found is None:
            return None
        self._placing = None
        if "problem" in found:
            self.message = found["problem"]
            return None
        return Whole.from_record(found["whole"]), found["places"], found["left_out"]

    # Choose the things that a finding speaks of, and bring them into sight. When all are elsewhere, go there. Ids are seen from one folder.
    def show_finding(self, finding: dict[str, Any], width: float, height: float, of: Path | None = None) -> None:
        ids = [*finding["things"], *(finding["relations"] if not finding["things"] else [])]
        if not ids:
            self.message = finding["words"]
            return
        places = [((of or self.findings_of or self.folder) / way, element) for way, element in map(folder_and_id, ids)]
        folders = [folder.resolve() for folder, _element in places]
        # Most of them decide where to look, but this canvas comes first when any of them is here.
        there = self.folder if self.folder in folders else Counter(folders).most_common(1)[0][0]
        if there != self.folder and not self.enter(there):
            return
        names = [element for folder, (_way, element) in zip(folders, places) if folder == there]
        self.look_at_cards(names, width, height)
        if len(names) < len(ids):
            self.message = f"{len(ids) - len(names)} more {'is' if len(ids) - len(names) == 1 else 'are'} in other folders"

    # Choose several cards and bring them all into sight.
    def look_at_cards(self, names: list[str], width: float, height: float) -> None:
        shown = {placed.card.placement_id for placed in self.scene.layout()}
        names = [name for name in names if name in shown]
        if not names:
            self.message = "None of them is visible here: they are hidden, folded away or gone"
            return
        # One of them decides the place in rows, and there they can only be chosen.
        self.look_at_card(names[0], width, height)
        select_many(self.scene, names)
        if self.in_rows or len(names) == 1:
            return
        boxes = [self.scene.bounds(name) for name in names]
        left, top = min(box[0] for box in boxes), min(box[1] for box in boxes)
        wide, high = max(box[0] + box[2] for box in boxes) - left, max(box[1] + box[3] for box in boxes) - top
        zoom = min(1.0, (width - 80.0) / max(wide, 1.0), (height - 80.0) / max(high, 1.0))
        self.camera.zoom = max(MIN_ZOOM / 10, zoom)
        self.camera.pan_x = (width - wide * self.camera.zoom) / 2 - left * self.camera.zoom
        self.camera.pan_y = (height - high * self.camera.zoom) / 2 - top * self.camera.zoom

    # Collect words for a new relation: the ones used here first, then the common ones.
    def words_to_offer(self, chosen: list[str] | None = None, most: int = 6) -> list[str]:
        used = [card.label for card in reversed(self.scene.everything()) if card.ends is not None]
        # A pipe is offered where one is possible and something in it runs. Two notes are more often related by words.
        cards = [card for card in map(self.scene.find_card, chosen or ()) if card is not None]
        possible = all(self._problem_in_flow(card, fed=place > 0) is None for place, card in enumerate(cards))
        pipes = possible and any(self.is_script(card) for card in cards)
        # The kinds that hold here come before the common words, and always have some room.
        kinds = [kind.word for kind in self.kinds.values()]
        words = [PIPE] * pipes + list(dict.fromkeys(used))[: most - 2 if kinds else most] + [*kinds, *COMMON_WORDS]
        return list(dict.fromkeys(word for word in words if pipes or not self.makes_pipe(word)))[:most]

    # Say whether a word would make a relation a pipe, by itself or through its kind.
    def makes_pipe(self, word: str) -> bool:
        kind = self.kinds.get(word_key(word))
        return is_pipe_word(word) or (kind is not None and bool(kind.filter))

    # ---- kinds of arrows ----

    # Say how all arrows with one word look, here and below or everywhere. A kind that is there stays where it is kept.
    def save_kind(self, kind: Kind, old: Kind | None = None, everywhere: bool = False) -> bool:
        home = old.folder if old is not None else Path.home().resolve() if everywhere else self.folder
        if self.run(set_kind_command(kind, home, new=old is None)).ok:
            where = "everywhere" if home == Path.home().resolve() else f"in “{place_name(home)}” and below"
            self.message = f"Arrows with “{kind.word}” look like this {where}. Ctrl+Z takes it back."
            return True
        return False

    # Take a kind away. Its arrows stay and get their usual look.
    def remove_kind(self, kind: Kind) -> bool:
        if self.run(set_kind_command(None, kind.folder, word=kind.word)).ok:
            self.message = f"Arrows with “{kind.word}” have their usual look again. Ctrl+Z takes it back."
            return True
        return False

    # ---- relations between canvases ----

    # Describe cards of this canvas, or one seen through a portal, so that they are understood everywhere.
    # Give None and say why when one cannot be related across canvases.
    def ends_of(self, names: list[str], inside: tuple[SceneCard, Path] | None = None) -> list[End] | None:
        cards = [(self.shown(card), self.folder) for card in map(self.scene.find_card, names) if card is not None]
        cards += [inside] if inside is not None else []
        if any(card.ends is not None for card, _folder in cards):
            self.message = "Only things can be related across canvases, not a relation"
            return None
        return [End(*address_of(folder, card), card.kind, short_name(card)) for card, folder in cards]

    # Let things wait for the other end, which may be on another canvas or in another window.
    def wait_for_other(self, ends: list[End]) -> None:
        # Another window can only find what is on the disk.
        self.flush()
        try:
            begin_waiting(ends)
        except OSError as error:
            self.message = f"Other windows cannot be told: {error.strerror or error}"
        self.waiting, self.message = list(ends), self.message

    # Forget what waits, in all windows.
    def stop_waiting(self) -> None:
        self.waiting = []
        try:
            end_waiting()
        except OSError:
            # It ends by itself after a while.
            pass

    # Notice what began or ended waiting in another window.
    def _watch_waiting(self) -> bool:
        now = read_waiting()
        changed, self.waiting = now != self.waiting, now
        if changed and now:
            # The line at the bottom belongs to the news.
            self.message = ""
        return changed

    # Name what waits, for menus and the line at the bottom.
    def waiting_name(self) -> str | None:
        return ", ".join(end.name for end in self.waiting) or None

    # Relate what waits with other things. When all of them are on this canvas it is an ordinary relation.
    def relate_with_waiting(self, ends: list[End], label: str) -> CommandResult:
        joined = list({end.address: end for end in (*self.waiting, *ends)}.values())
        if len(joined) < 2:
            return self._refuse("This is the same thing. Choose another one, here or on another canvas.")
        here = all(end.folder == self.folder and self.scene.find_card(end.element) is not None for end in joined)
        if not here:
            # What other canvases are told about must be on the disk.
            self.flush()
        result = self.run(relate_command([end.element for end in joined], label) if here else relate_across_command(joined, label))
        if result.ok:
            self.stop_waiting()
            if not here:
                home = self.history.next_undo().change.edits[0].home
                self.message = f"Related. It is kept in “{home.name or home}”. Ctrl+Z takes it back."
        return result

    # Follow a tag to a thing on another canvas and choose it there. Say whether we went.
    def follow_tag(self, card: SceneCard, width: float, height: float, number: int = 0) -> bool:
        folder, element, _shown = card.away[number]
        return self._go_to_thing(Path(folder), element, width, height)

    # Go to a thing on another canvas and choose it. Say whether we went.
    def _go_to_thing(self, folder: Path, element: str, width: float, height: float) -> bool:
        if not self.enter(folder):
            return False
        if self.scene.find_card(element) is None:
            self.message = "The other thing is not on this canvas any more. Remove the relation at its other end if you do not need it."
        else:
            self.look_at_card(element, width, height)
        return True

    # Go to the folder in which a relation from above was written.
    def go_home_of(self, card: SceneCard, width: float, height: float) -> None:
        for entry in self._above:
            if inherited_id(entry) == card.placement_id:
                if self.enter(entry.folder):
                    self.look_at_card(entry.relation_id, width, height)
                return

    # Show a relation here, or go to the folder where it was written when it does not show here.
    def show_relation(self, entry: Statement, width: float, height: float) -> None:
        name = entry.relation_id
        if entry.across:
            shown = inherited_id(entry)
            if self.scene.find_card(shown) is not None:
                self.look_at_card(shown, width, height)
            else:
                # None of its things is here, so go to the first one.
                self._go_to_thing(*entry.ends[0], width, height)
            return
        if entry.folder != self.folder:
            above = inherited_id(entry)
            if self.scene.find_card(above) is not None:
                name = above
            elif not self.enter(entry.folder):
                return
        self.look_at_card(name, width, height)

    # ---- exchange with other programs ----

    # Write what is related here as a new file that other hypergraph programs can read.
    def export_hif(self, name: str) -> bool:
        wanted = str(name).strip()
        if not wanted:
            self.message = "Type a name for the new file"
            return False
        # A view leaves nothing out of the file.
        with self.scene.seen_as(self.perspective, self.scene.focus):
            document = export_document(self.folder, self.scene)
        reason = write_new_file(self.folder / Path(wanted).expanduser(), document)
        if reason is not None:
            self.message = reason
            return False
        joins = len(document["edges"])
        # Relations that are ends of others are in both lists, but they are not things.
        things = len({one["node"] for one in document["nodes"]} - {one["edge"] for one in document["edges"]})
        left_out = len(self.scene.everything()) - things - joins
        more = f" · {left_out} left out (hidden, {'outside this group, ' if self.scene.focus else ''}or written in a folder above)" if left_out else ""
        self.message = f"Wrote {_count(things, 'thing')} and {_count(joins, 'relation')} to “{Path(wanted).name}”{more}"
        return True

    # Read a file of another hypergraph program. What is not here yet becomes notes and relations.
    def import_hif(self, name: str) -> bool:
        wanted = str(name).strip()
        path = self.folder / Path(wanted).expanduser()
        if not wanted:
            self.message = "Type the name of a file"
            return False
        try:
            found = read_document(read_text(path), path.name.split(".")[0], self.scene)
        except NotUsable as reason:
            self.message = str(reason)
            return False
        left_out = f" · {found.left_out} left out (fewer than two things, or in a circle)" if found.left_out else ""
        if not found.notes and not found.relations:
            self.message = f"Nothing new: what can be shown is already here{left_out}" if found.mentioned else "This file is empty"
            return False
        result = self.run(add_things_command([*found.notes, *found.relations]))
        if result.ok:
            # The new notes lie below everything else, so show where.
            self.wants_fit = True
            added = f"Added {_count(len(found.notes), 'note')} and {_count(len(found.relations), 'relation')}"
            self.message = f"{added}{left_out} · Ctrl+Z takes it back"
        return result.ok

    # ---- saving ----

    # Save when the canvas has rested long enough after the last change.
    # Say whether it did, because saving may bring in changes of other windows.
    def save_if_due(self) -> bool:
        due = self._changed_at is not None and self.clock() - self._changed_at >= SAVE_DELAY
        if due:
            self.flush()
        return due

    # Save now if anything changed.
    def flush(self) -> None:
        if self._changed_at is None:
            return
        self._changed_at = None
        try:
            # Nobody else can save between looking at their version and writing ours.
            with self._file.locked():
                self._join_others()
                kept = self._file.save(self._data)
        except OSError as error:
            # Keep the change waiting, but do not try again on every frame.
            self._changed_at = float("inf")
            self.message = f"Not saved: {error.strerror or error}"
            return
        self._agreed = document_of(self.folder, self._data)
        # A note that got new words has another name now.
        self._tell_others({})
        if kept is not None:
            self.message = f"Another version of this canvas was on disk. It is kept as {kept.name}"

    # ---- moving between canvases ----

    # Go into a folder. Say why and stay when it is not there.
    def enter(self, folder: str | Path, label: str | None = None) -> bool:
        folder = Path(folder).resolve()
        if not folder.is_dir():
            self.message = f"Folder not found: {folder}"
            return False
        # A folder already on the trail is a way back, so circles do not grow the trail.
        for index, place in enumerate(self.trail):
            if place.folder == folder:
                if index == len(self.trail) - 1:
                    self.message = f"This leads to where you are already: {place.label}"
                self.go_to(index)
                return True
        self._leave_for(folder)
        self.trail.append(Place(folder, label or breadcrumb_label(folder)))
        return True

    # Start over in another folder, with a new trail. The path may be short, such as ~ or a name in this folder.
    def open_folder(self, path: str) -> bool:
        wanted = str(path).strip()
        folder = (self.folder / Path(wanted).expanduser()).resolve()
        if not wanted or not folder.is_dir():
            self.message = f"Folder not found: {wanted or '(nothing was typed)'}"
            return False
        self._leave_for(folder)
        self.trail = [Place(folder, breadcrumb_label(folder))]
        return True

    # Go back to an earlier step of the trail.
    def go_to(self, index: int) -> None:
        if not 0 <= index < len(self.trail) - 1:
            return
        place = self.trail[index]
        # Within one folder nothing has to be read again, and undo goes on.
        if place.folder != self.folder:
            self._leave_for(place.folder)
        del self.trail[index + 1 :]
        self._show_group(place.group)
        self._follow_group()

    # Go into a group: show only what is inside it.
    def enter_group(self, group_id: str) -> bool:
        card = self.scene.find_card(group_id)
        if card is None or card.members is None:
            self.message = "This group is gone. Here is the whole canvas."
            return False
        self.trail.append(Place(self.folder, self.shown(card).label, group_id))
        self.message = ""
        self._show_group(group_id)
        return True

    # Show the inside of a group, or the whole canvas.
    def _show_group(self, group_id: str | None) -> None:
        if group_id == self.scene.focus:
            return
        self.scene.focus = group_id
        self.generation += 1
        self._use_perspective()
        self._choose_only_visible()

    # Keep up with the group that is shown: it can get another name, or go away.
    def _follow_group(self) -> None:
        while (group_id := self.trail[-1].group) is not None:
            card = self.scene.find_card(group_id)
            if card is not None and card.members is not None:
                self.trail[-1].label = self.shown(card).label
                break
            # Fall back to what was around it.
            self.trail.pop()
            self.message = "This group is gone. Here is what was around it."
        self._show_group(self.trail[-1].group)

    # Save this canvas and open another one.
    def _leave_for(self, folder: Path) -> None:
        self.message = ""
        self.flush()
        # A failed save must stay visible after the other canvas is open.
        warning = self.message
        self._open(folder)
        self.message = self.message or warning

    # Read the folder again, keeping the arrangement.
    def reload(self) -> None:
        self.shelf.forget_drawn()
        self._leave_for(self.folder)
        self._show_group(self.trail[-1].group)
        self._follow_group()

    # Go where a card leads: into a folder or a group, or through a portal.
    def enter_card(self, card: SceneCard) -> bool:
        if card.kind == "group":
            return self.enter_group(card.placement_id)
        folder = self._folder_behind(card)
        return folder is not None and self.enter(folder)

    # Find the folder a card leads to, or None when it leads nowhere.
    def _folder_behind(self, card: SceneCard) -> Path | None:
        # A group lives on this very canvas.
        if card.kind == "group":
            return self.folder
        if card.kind == "portal":
            target = portal_target_path_value(self.shown(card).portal)
            if not target:
                self.message = "This portal has no target yet. Right-click it and choose Set target…"
                return None
            return resolve_portal_target_folder(self.folder, target)
        return self.folder / card.source_path if card.kind == "folder" and card.source_path else None

    # Find the folder that a new window should show for a card, or say why there is none.
    def folder_for_window(self, card: SceneCard) -> Path | None:
        self.message = ""
        folder = self._folder_behind(card)
        if folder is None:
            return None
        folder = folder.resolve()
        if not folder.is_dir():
            self.message = f"Folder not found: {folder}"
            return None
        # The new window reads the disk, so it must find the latest state there.
        self.flush()
        return folder

    # ---- looking into portals ----

    # Find out what a portal shows. The chain names the canvases it is seen through.
    def look_inside(self, card: SceneCard, chain: tuple[Path, ...] | None = None) -> Look:
        chain = chain or (self.folder,)
        # The values around a portal are those of the canvas it lies on.
        scene = self.scene if chain[-1] == self.folder else self.canvas_of(chain[-1])
        target = portal_target_path_value(filled(scene, card).portal)
        if not target:
            return Look(None, None, "No target", chain)
        folder = resolve_portal_target_folder(chain[-1], target)
        if folder in chain:
            return Look(None, folder, f"A loop: {folder.name or folder} is already open around this", chain)
        if len(chain) > MAX_LOOK_DEPTH:
            return Look(None, folder, "Enter to look deeper", chain)
        if not folder.is_dir():
            return Look(None, folder, f"Folder not found: {target}", chain)
        return Look(self.canvas_of(folder), folder, "", (*chain, folder))

    # Read another folder's canvas without changing it, once until something there changes.
    def canvas_of(self, folder: Path) -> Scene:
        if folder not in self._looks:
            self._others[folder] = look_at_folder(folder)
            scene = build_folder_scene(folder, CanvasFile(folder).load().scene)
            refresh_links(folder, scene)
            # This canvas may hold relations about that folder which are not saved yet.
            scene.inherited = inherited_relations(folder, scene, statements_above(folder, {self.folder: self.scene})) + self._code_relations(folder, scene)
            dress(scene, kinds_around(folder))
            self._looks[folder] = scene
        return self._looks[folder]

    # ---- view ----

    # Move and zoom the camera so that everything is on a screen of this size.
    def fit(self, width: float, height: float, margin: float = 40.0) -> None:
        self.wants_fit = False
        placed = self.scene.layout()
        self.camera.pan_x, self.camera.pan_y, self.camera.zoom = 0.0, 0.0, 1.0
        # Rows always fill the width, so all there is to do is to go to the first one.
        if not placed or self.in_rows:
            return
        left, top = min(p.x for p in placed), min(p.y for p in placed)
        wide = max(1.0, max(p.x + p.w for p in placed) - left)
        tall = max(1.0, max(p.y + p.h for p in placed) - top)
        # Never zoom in beyond life size; a few cards should not fill the wall.
        zoom = min(1.0, (width - 2 * margin) / wide, (height - 2 * margin) / tall)
        self.camera.zoom = max(MIN_ZOOM / 10, zoom)
        self.camera.pan_x = (width - wide * self.camera.zoom) / 2 - left * self.camera.zoom
        self.camera.pan_y = (height - tall * self.camera.zoom) / 2 - top * self.camera.zoom
