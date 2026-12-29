# Views of your own: what a window shows and how, under a name. They are kept beside the canvas and never change it.
# No window code here.

from __future__ import annotations

import errno
import json
import re
from dataclasses import dataclass, field
from fnmatch import translate
from functools import lru_cache
from pathlib import Path
from typing import Any

from hypergraph_library.library import folders_above
from hypergraph_library.model import word_key
from hypergraph_library.store import SIDECAR_DIR, Stamp, locked, stamp_of, write_text
from workspace_shell_dpg.names import short_name
from workspace_shell_dpg.scene import Scene, SceneCard, is_canvas_link

VIEWS_NAME = "views.json"
VERSION = 1

# The kinds of things a view can leave out, relations last.
THINGS = ("file", "folder", "note", "drawing", "command", "pieces", "class", "group", "portal", "link")
RELATION = "relation"
KINDS = (*THINGS, RELATION)
FORMS = ("canvas", "graph", "list", "table")
# How big the letters of rows can be.
LETTERS = (1.0, 1.25, 1.5, 2.0)


@dataclass(frozen=True)
class SavedView:
    name: str
    form: str = "canvas"
    # The column that sorts the table, and whether it is turned round.
    sorting: tuple[str, bool] = ("name", False)
    # What is shown. Nothing chosen means all of it.
    kinds: tuple[str, ...] = ()
    names: str = ""
    relations: str = ""
    # The columns of the list and the table; nothing means the usual ones.
    columns: tuple[str, ...] = ()
    letters: float = 1.0
    # Kinds of things with a colour of their own, as (kind, #rrggbb).
    colors: tuple[tuple[str, str], ...] = ()
    # The folder that keeps it.
    folder: Path | None = field(default=None, compare=False)

    # Say by what it is found. Capitals and extra spaces do not count.
    @property
    def key(self) -> str:
        return word_key(self.name)

    # Say whether it leaves anything out.
    @property
    def chooses(self) -> bool:
        return bool(self.kinds or self.names.strip() or self.relations.strip())


# ---- what fits a view ----


# Turn typed patterns into one search. Nothing typed gives None, which fits everything.
@lru_cache(maxsize=64)
def _search_for(patterns: str) -> re.Pattern | None:
    parts = [part.strip().casefold() for part in patterns.split(",") if part.strip()]
    # With * or ? a pattern describes the whole name, without them a part of it.
    ways = [translate(part) if "*" in part or "?" in part else f"(?s:.*{re.escape(part)})" for part in parts]
    return re.compile("|".join(f"(?:{way})" for way in ways)) if ways else None


# Say whether one of these texts fits the typed patterns.
def _fits(patterns: str, *texts: str | None) -> bool:
    search = _search_for(patterns)
    return search is None or any(search.match(text.casefold()) for text in texts if text)


# Say as what kind of thing a card counts.
def kind_of(card: SceneCard) -> str:
    if card.ends is not None:
        return RELATION
    if is_canvas_link(card):
        return "link"
    return card.kind if card.kind in THINGS else "file"


# List the cards that fit a view, by their ids. What is hidden or folded away does not matter here.
def fitting(scene: Scene, view: SavedView) -> set[str]:
    kinds, found, index = view.kinds or KINDS, set(), scene.index()
    for name, card in index.items():
        kind = kind_of(card)
        if kind not in kinds or card.members is not None:
            continue
        fits = _fits(view.relations, card.label) if kind == RELATION else _fits(view.names, short_name(card), card.label, card.source_path, card.note_text)
        if fits:
            found.add(name)
    if "group" in kinds:
        # A group is there for what is in it, or because of its own name.
        for name, card in index.items():
            if card.members is not None and (_fits(view.names, card.label) or not found.isdisjoint(scene.with_members([name]))):
                found.add(name)
    return found


# ---- keeping them ----


# Read the document with the views of a folder. One that cannot be read raises an error with the reason.
def _read(folder: Path) -> dict[str, Any]:
    try:
        document = json.loads((folder / SIDECAR_DIR / VIEWS_NAME).read_text(encoding="utf-8"))
    except (FileNotFoundError, NotADirectoryError):
        return {"version": VERSION, "views": []}
    except (OSError, ValueError, RecursionError) as error:
        raise ValueError(f"{VIEWS_NAME} cannot be read: {error}") from error
    if not isinstance(document, dict) or document.get("version") != VERSION or not isinstance(document.get("views"), list):
        raise ValueError(f"{VIEWS_NAME} is damaged or from a newer version")
    return document


# Read a list of words, or nothing when it is something else.
def _words(value: Any) -> tuple[str, ...]:
    return tuple(value) if isinstance(value, list) and all(isinstance(one, str) for one in value) else ()


# Read one saved view, or None when it has no name. A part that makes no sense counts as not said.
def _view_from(record: Any, folder: Path) -> SavedView | None:
    if not isinstance(record, dict) or not isinstance(record.get("name"), str) or not word_key(record["name"]):
        return None
    said = {key: record[key] for key in ("names", "relations") if isinstance(record.get(key), str)}
    form, sorting, letters, colors = (record.get(key) for key in ("form", "sorting", "letters", "colors"))
    if form in FORMS:
        said["form"] = form
    if isinstance(sorting, list) and len(sorting) == 2 and isinstance(sorting[0], str):
        said["sorting"] = (sorting[0], sorting[1] is True)
    if letters in LETTERS:
        said["letters"] = float(letters)
    if isinstance(colors, dict):
        said["colors"] = tuple((kind, code) for kind, code in colors.items() if isinstance(code, str))
    # Kinds that only a newer version knows must not leave everything out.
    kinds = tuple(kind for kind in _words(record.get("kinds")) if kind in KINDS)
    return SavedView(record["name"], **said, kinds=kinds, columns=_words(record.get("columns")), folder=folder)


# Turn a view into its saved form.
def _record_of(view: SavedView) -> dict[str, Any]:
    return {
        "name": " ".join(view.name.split()), "form": view.form, "sorting": list(view.sorting), "kinds": list(view.kinds), "names": view.names,
        "relations": view.relations, "columns": list(view.columns), "letters": view.letters, "colors": dict(view.colors),
    }  # fmt: skip


# List the views kept in one folder by what they are found by.
def views_in(folder: Path) -> dict[str, SavedView]:
    found: dict[str, SavedView] = {}
    for view in (_view_from(record, folder) for record in _read(folder)["views"]):
        if view is not None:
            found.setdefault(view.key, view)
    return found


# List the views that can be used in a folder: its own, then those of the folders above. The nearest one with a name counts.
def views_around(folder: Path) -> dict[str, SavedView]:
    found: dict[str, SavedView] = {}
    for place in (Path(folder), *folders_above(Path(folder))):
        try:
            for key, view in views_in(place).items():
                found.setdefault(key, view)
        except ValueError:
            # What cannot be read has nothing to offer.
            continue
    return found


# Describe the files with the views of a folder and those above, to notice when one is written.
def views_stamps(folder: Path) -> list[Stamp | None]:
    return [stamp_of(place / SIDECAR_DIR / VIEWS_NAME) for place in (Path(folder), *folders_above(Path(folder)))]


# Say what is wrong with a view, or None when it can be used.
def view_problem(view: SavedView) -> str | None:
    if not view.key:
        return "Give the view a name"
    if view.kinds and not set(view.kinds) & set(THINGS):
        return "Choose at least one kind of thing. Relations show only between things."
    if any(not re.fullmatch(r"#[0-9a-fA-F]{6}", code) for _kind, code in view.colors):
        return "A colour is # and six signs from 0 to f, such as #68a0f0"
    return None


# Say in one line what a view shows.
def describe(view: SavedView, folder: Path) -> str:
    parts = [view.form, ", ".join(view.kinds), view.names.strip(), f"relations: {view.relations.strip()}" if view.relations.strip() else ""]
    where = "" if view.folder in (None, folder, Path.home().resolve()) else f"  (from {view.folder.name or view.folder})"
    return f"{view.name}: {' · '.join(part for part in parts if part)}{where}"


@dataclass
class ViewStep:
    # One change of the views of a folder, which can be taken back. The name can be part of the change.
    home: Path
    before: SavedView | None
    after: SavedView | None

    # Names of files say nothing about views.
    def renamed(self, names: dict[str, str]) -> ViewStep:
        return self

    # Put one side in place of the other, but only when nobody changed it since.
    def _swap(self, expected: SavedView | None, wanted: SavedView | None) -> None:
        sidecar = self.home / SIDECAR_DIR
        sidecar.mkdir(exist_ok=True)
        with locked(sidecar):
            try:
                document, now = _read(self.home), views_in(self.home)
            except ValueError as error:
                raise OSError(errno.EINVAL, str(error)) from error
            if expected is not None and now.get(expected.key) != expected:
                raise OSError(errno.ESTALE, "this view was changed somewhere else in the meantime")
            if wanted is not None and wanted.key in now and (expected is None or wanted.key != expected.key):
                raise OSError(errno.ESTALE, f"there is already a view “{wanted.name}” there")
            records, place = list(document["views"]), len(document["views"])
            if expected is not None:
                place = next(number for number, one in enumerate(records) if (_view_from(one, self.home) or SavedView("")).key == expected.key)
                old = records.pop(place)
            if wanted is not None:
                # What a newer version wrote about it stays.
                records.insert(place, {**(old if expected is not None else {}), **_record_of(wanted)})
            write_text(sidecar / VIEWS_NAME, json.dumps({**document, "views": records}, indent=2, ensure_ascii=False) + "\n")

    # Make the change.
    def do(self) -> None:
        self._swap(self.before, self.after)

    # Take it back.
    def undo(self) -> None:
        self._swap(self.after, self.before)
