# Pure save/load of the shell canvas sidecar that holds durable scene cards and view state.

from __future__ import annotations

import fcntl
import json
import math
import os
import shutil
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from workspace_shell_dpg.canvas_state import ShellCanvasData
from workspace_shell_dpg.scene import CANVAS_LINK, LEAST_LETTERS, MOST_LETTERS, Scene, SceneCard

# The namespaced folder that holds this shell's canvas sidecar.
SIDECAR_DIR = ".canvas"
# The versioned document name for the shell canvas sidecar.
DOC_NAME = "shell_canvas.json"
# The document version this persistence layer writes for new shell canvas saves.
VERSION = 4
# Older sidecar versions this layer still reads, so saved virtual notes keep loading after an upgrade.
SUPPORTED_VERSIONS = (1, 2, 3, 4)


# Fields of a card record this version understands; everything else is carried along untouched.
_CARD_FIELDS = {
    "placement_id", "x", "y", "w", "h", "label", "kind", "representation_id", "note_text", "source_path",
    "ephemeral", "hidden", "missing", "file_id", "origin", "members", "collapsed", "target", "mutability", "portal", "z", "ends", "graph",
    "values", "every", "letters",
}


# Collect the fields of a record that this version does not know.
def _unknown_fields(record: dict) -> dict:
    return {key: value for key, value in record.items() if key not in _CARD_FIELDS}


# Read a finite number from a record, refusing text, NaN and infinity.
def _finite(record: dict, key: str) -> float:
    value = float(record.get(key, 0.0))
    if not math.isfinite(value):
        raise ValueError(f"{key} is not a usable number")
    return value


# Read the level of a card; a damaged one counts as zero.
def _level(record: dict) -> int:
    value = record.get("z", 0)
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


# Read where a card was dragged to in the graph; a damaged place counts as none.
def _graph_place(record: dict) -> tuple[float, float] | None:
    place = record.get("graph")
    if not isinstance(place, list) or len(place) != 2:
        return None
    usable = all(isinstance(one, (int, float)) and not isinstance(one, bool) and math.isfinite(one) for one in place)
    return (float(place[0]), float(place[1])) if usable else None


# Read the values of a group. Whether a name may be used is decided where it is used.
def _values(record: dict) -> dict[str, str] | None:
    values = record.get("values")
    if not isinstance(values, dict):
        return None
    return {str(name): str(value) for name, value in values.items() if isinstance(value, (str, int, float))} or None


# Read after how many seconds a script runs again; a damaged number counts as never.
def _every(record: dict) -> float | None:
    every = record.get("every")
    usable = isinstance(every, (int, float)) and not isinstance(every, bool) and math.isfinite(every) and every >= 1
    return every if usable else None


# Read how big the letters are; a damaged number counts as normal.
def _letters(record: dict) -> float:
    letters = record.get("letters")
    usable = isinstance(letters, (int, float)) and not isinstance(letters, bool) and LEAST_LETTERS <= letters <= MOST_LETTERS
    return float(letters) if usable else 1.0


# Turn one durable scene card into a plain dictionary for the versioned canvas document.
def _card_to_dict(card: SceneCard) -> dict:
    # Only durable cards arrive here, so ephemeral helpers never get a saved record.
    card_dict = {
        **card.extra,
        "placement_id": card.placement_id,
        "x": card.x,
        "y": card.y,
        "w": card.w,
        "h": card.h,
        "label": card.label,
        "kind": card.kind,
        "representation_id": card.representation_id,
        "note_text": card.note_text,
    }
    # Remember the file-backed source path whenever it is present, even when empty, so loading stays non-lossy.
    if card.source_path is not None:
        card_dict["source_path"] = card.source_path
    # Write the rarer fields only when they say something, so the file stays easy to read.
    if card.hidden:
        card_dict["hidden"] = True
    if card.z:
        card_dict["z"] = card.z
    if card.graph is not None:
        card_dict["graph"] = list(card.graph)
    if card.values:
        card_dict["values"] = card.values
    if card.every is not None:
        card_dict["every"] = card.every
    if card.letters != 1.0:
        card_dict["letters"] = card.letters
    if card.file_id:
        card_dict["file_id"] = card.file_id
    if card.origin:
        card_dict["origin"] = card.origin
    if card.members is not None:
        card_dict["members"] = list(card.members)
        card_dict["collapsed"] = card.collapsed
    return card_dict


# Read the source path from a saved record without losing an explicit empty string or null.
def _source_path_from_record(record: dict) -> str | None:
    # A missing key means the older record had no source path at all.
    if "source_path" not in record:
        return None
    raw = record.get("source_path")
    # Preserve None explicitly; otherwise stringify the saved value.
    if raw is None:
        return None
    return str(raw)


# Rebuild one scene card from a saved canvas record, or None for ephemeral helpers.
def _card_from_dict(record: dict) -> SceneCard | None:
    # Throwaway helpers are marked ephemeral, and loading must never resurrect them.
    if bool(record.get("ephemeral", False)):
        return None
    members = record.get("members")
    # Rebuild the card with its saved placement, view data, source path, and durable note text.
    return SceneCard(
        placement_id=str(record.get("placement_id", "")),
        x=_finite(record, "x"),
        y=_finite(record, "y"),
        w=_finite(record, "w"),
        h=_finite(record, "h"),
        label=str(record.get("label", "")),
        kind=str(record.get("kind", "")),
        representation_id=str(record.get("representation_id") or "fallback"),
        note_text=str(record.get("note_text") or ""),
        # Restore the source path without collapsing an explicit empty string into None.
        source_path=_source_path_from_record(record),
        hidden=bool(record.get("hidden", False)),
        z=_level(record),
        file_id=record.get("file_id"),
        origin=record.get("origin"),
        members=tuple(str(name) for name in members) if isinstance(members, list) else None,
        collapsed=bool(record.get("collapsed", False)),
        graph=_graph_place(record),
        values=_values(record),
        every=_every(record),
        letters=_letters(record),
        extra=_unknown_fields(record),
    )


# Build a minimal canvas document for a folder-backed canvas when none is saved.
def _minimal_canvas(folder: Path) -> dict[str, Any]:
    # Use the folder as the stable source context for this canvas.
    folder_path = str(Path(folder))
    return {
        "canvas_id": folder_path,
        "source": folder_path,
        "title": Path(folder).name,
    }


# Copy a persisted list section so callers get plain JSON-safe records.
def _copy_records(value: Any) -> list[dict[str, Any]]:
    # Missing or non-list sections normalize to an empty list.
    if not isinstance(value, list):
        return []
    # Copy each record mapping so the loaded data stays independent of the raw document.
    records: list[dict[str, Any]] = []
    for item in value:
        if isinstance(item, dict):
            records.append(dict(item))
    return records


# Report whether a scene card is a durable runtime portal placeholder.
def _is_portal_card(card: SceneCard) -> bool:
    # Portal cards are identified by their kind marker.
    return card.kind == "portal"


# Report whether a scene card is a durable runtime portal placeholder.
def is_portal_card(card: SceneCard) -> bool:
    # Share the same portal check so adapter and persistence stay in sync.
    return _is_portal_card(card)


# Build a JSON-safe portal metadata dictionary with safe defaults and preserved extra keys.
def _normalized_portal_metadata(portal: Any) -> dict[str, Any]:
    # Treat non-mapping metadata as empty so missing keys get safe placeholders.
    raw = dict(portal) if isinstance(portal, dict) else {}
    # Fill required metadata keys with safe placeholders when they are absent.
    metadata = dict(raw)
    metadata.setdefault("target", {"canvas_id": "stub", "kind": "placeholder"})
    metadata.setdefault("mode", "open_in_place")
    metadata.setdefault("mutability", "read_only_linked")
    metadata.setdefault("view_state", {})
    metadata.setdefault("extensions", {})
    return metadata


# Serialize a durable portal scene card into a portals[] record.
def _portal_card_to_record(card: SceneCard) -> dict[str, Any]:
    # Store geometry, identity, label, and normalized portal metadata for the placeholder.
    return {
        **card.extra,
        **({"hidden": True} if card.hidden else {}),
        **({"graph": list(card.graph)} if card.graph is not None else {}),
        **({"z": card.z} if card.z else {}),
        **({"letters": card.letters} if card.letters != 1.0 else {}),
        # An ordinary portal needs no word about its look.
        **({"representation_id": card.representation_id} if card.representation_id == CANVAS_LINK else {}),
        "placement_id": card.placement_id,
        "x": card.x,
        "y": card.y,
        "w": card.w,
        "h": card.h,
        "label": card.label,
        "kind": "portal",
        "portal": _normalized_portal_metadata(card.portal),
    }


# Serialize a durable portal scene card into a portals[] record.
def portal_card_to_record(card: SceneCard) -> dict[str, Any]:
    # Share the same serialization so adapter persistence writes scene-derived portal records.
    return _portal_card_to_record(card)


# Rebuild a portal scene card from a portals[] record, or None when the record is unusable.
def _portal_card_from_record(record: Any) -> SceneCard | None:
    # Skip malformed records without crashing so loading stays tolerant.
    if not isinstance(record, dict):
        return None
    placement_id = record.get("placement_id")
    if placement_id is None or str(placement_id) == "":
        return None
    # Read geometry tolerantly and fall back to safe defaults on bad values.
    try:
        x = float(record.get("x", 0.0))
        y = float(record.get("y", 0.0))
        w = float(record.get("w", 0.0))
        h = float(record.get("h", 0.0))
    except (TypeError, ValueError):
        return None
    # Rebuild a durable, non-file-backed portal card from the saved record.
    return SceneCard(
        placement_id=str(placement_id),
        x=x,
        y=y,
        w=w,
        h=h,
        label=str(record.get("label", "Portal")),
        kind="portal",
        representation_id=str(record.get("representation_id") or "portal_frame"),
        ephemeral=False,
        source_path=None,
        portal=_normalized_portal_metadata(record.get("portal")),
        hidden=bool(record.get("hidden", False)),
        z=_level(record),
        letters=_letters(record),
        graph=_graph_place(record),
        extra=_unknown_fields(record),
    )


# Turn a link into a proxies[] record. Its words are the last known ones, for when the original is gone.
def _link_to_record(card: SceneCard) -> dict[str, Any]:
    record = _card_to_dict(card)
    # Where the file is follows from the target, so it is not written twice.
    record.pop("source_path", None)
    record["target"] = {key: value for key, value in card.proxy.items() if key != "mutability"}
    record["mutability"] = card.proxy.get("mutability", "read_only_linked")
    return record


# Rebuild a link from a proxies[] record, or None when this version cannot use the record.
def _link_from_record(record: dict[str, Any]) -> SceneCard | None:
    target = record.get("target")
    if not record.get("placement_id") or not isinstance(target, dict):
        return None
    if not isinstance(target.get("canvas"), str) or not isinstance(target.get("element"), str):
        return None
    try:
        card = _card_from_dict(record)
    except (TypeError, ValueError):
        return None
    if card is not None:
        card.proxy = {**target, "mutability": str(record.get("mutability") or "read_only_linked")}
    return card


# Turn a relation into a relations[] record. Its x and y say how far its word was dragged from the middle.
def _relation_to_record(card: SceneCard) -> dict[str, Any]:
    return {
        **card.extra,
        **({"hidden": True} if card.hidden else {}),
        **({"graph": list(card.graph)} if card.graph is not None else {}),
        "placement_id": card.placement_id,
        "label": card.label,
        "ends": list(card.ends or ()),
        "x": card.x,
        "y": card.y,
        "w": card.w,
        "h": card.h,
    }


# Rebuild a relation from a relations[] record, or None when this version cannot use the record.
def _relation_from_record(record: Any) -> SceneCard | None:
    if not isinstance(record, dict) or not record.get("placement_id") or not isinstance(record.get("ends"), list):
        return None
    ends = tuple(dict.fromkeys(str(name) for name in record["ends"]))
    if len(ends) < 2:
        return None
    try:
        x, y, w, h = (_finite(record, key) for key in ("x", "y", "w", "h"))
    except (TypeError, ValueError):
        return None
    return SceneCard(
        placement_id=str(record["placement_id"]),
        x=x,
        y=y,
        w=w,
        h=h,
        label=str(record.get("label") or ""),
        kind="relation",
        representation_id="relation",
        ends=ends,
        hidden=bool(record.get("hidden", False)),
        graph=_graph_place(record),
        extra=_unknown_fields(record),
    )


# Write a document into a sidecar folder in one step, so nobody ever sees half of it.
def write_document(sidecar: Path, document: dict) -> None:
    target = sidecar / DOC_NAME
    # Write the finished document to a temp file first, then swap it in one step.
    handle_fd, temp_path = tempfile.mkstemp(dir=sidecar, prefix="shell_canvas-", suffix=".json")
    try:
        with os.fdopen(handle_fd, "w", encoding="utf-8") as handle:
            json.dump(document, handle, indent=2, sort_keys=True, ensure_ascii=False)
            handle.write("\n")
        os.replace(temp_path, target)
    except BaseException:
        # Remove the half-written temp file so a crash cannot leave debris behind.
        Path(temp_path).unlink(missing_ok=True)
        raise


# Turn canvas data into the versioned document that is saved, keeping durable cards only.
def document_of(folder: Path, data: Scene | ShellCanvasData) -> dict[str, Any]:
    # Accept a bare scene for compatibility and wrap it in default canvas data.
    if isinstance(data, Scene):
        data = ShellCanvasData(canvas=_minimal_canvas(folder), scene=data)
    # Split durable portal cards from normal durable cards so portals never enter cards[].
    links = [_link_to_record(card) for card in data.scene.durable_cards() if card.proxy is not None]
    relations = [_relation_to_record(card) for card in data.scene.durable_cards() if card.ends is not None]
    durable = [card for card in data.scene.durable_cards() if card.proxy is None and card.ends is None]
    groups = [_card_to_dict(card) for card in durable if card.members is not None]
    card_records = [_card_to_dict(card) for card in durable if not _is_portal_card(card) and card.members is None]
    # Cards whose file is gone are written too, marked, so nothing is forgotten.
    card_records += [{**_card_to_dict(card), "missing": True} for card in data.scene.parked]
    derived_portals = [_portal_card_to_record(card) for card in durable if _is_portal_card(card)]
    # Always derive portals from the current scene so stale supplied portal records cannot be resurrected.
    portal_records = derived_portals
    return {
        **data.extra,
        "version": VERSION,
        "canvas": data.canvas if data.canvas is not None else _minimal_canvas(folder),
        "cards": card_records,
        "portals": portal_records,
        "groups": groups,
        # Records this version could not use go back exactly as they came.
        "proxies": [*links, *data.proxies],
        "relations": [*relations, *data.relations],
    }


# Write the shell canvas data into the versioned sidecar in one step.
def save_shell_canvas(folder: Path, data: Scene | ShellCanvasData) -> None:
    # Save into the canvas sidecar folder, creating it when the folder is fresh.
    sidecar = Path(folder) / SIDECAR_DIR
    sidecar.mkdir(parents=True, exist_ok=True)
    write_document(sidecar, document_of(folder, data))


# How long to wait for another program that is just saving the same canvas, in seconds.
LOCK_WAIT = 2.0


# Keep other windows from saving the same canvas until this is done. The sidecar folder must exist.
@contextmanager
def locked(sidecar: Path) -> Iterator[None]:
    handle = os.open(sidecar, os.O_RDONLY | os.O_DIRECTORY)
    try:
        deadline = time.monotonic() + LOCK_WAIT
        while True:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() > deadline:
                    raise OSError("another program does not let go of this canvas") from None
                time.sleep(0.005)
            except OSError:
                # Some network disks know no locks. Saving in one step still keeps the file whole.
                break
        yield
    finally:
        # Closing the folder gives the lock back.
        os.close(handle)


# Sections of the document this version understands.
_SECTIONS = {"version", "canvas", "cards", "portals", "groups", "proxies", "relations"}


# Refuse NaN and infinity, which are not valid places on a canvas.
def _refuse_constant(name: str) -> float:
    raise ValueError(f"{name} is not a usable number")


# Make sure the document has the outline of a canvas before reading its parts.
def _check_shape(document: Any) -> None:
    if not isinstance(document, dict):
        raise ValueError("this is not a canvas document")
    for section in ("cards", "groups"):
        records = document.get(section) or []
        if not isinstance(records, list) or not all(isinstance(record, dict) for record in records):
            raise ValueError(f"the {section} section is damaged")


# Take relations that point at each other in a circle off the scene, and give back their records to be kept.
def _take_out_circles(scene: Scene, records: list[Any]) -> list[Any]:
    waiting = {card.placement_id: card for card in scene.cards if card.ends is not None}
    # Whatever joins only cards or settled relations is settled itself; a circle never gets there.
    while settled := [name for name, card in waiting.items() if not waiting.keys() & set(card.ends)]:
        for name in settled:
            del waiting[name]
    scene.cards[:] = [card for card in scene.cards if card.placement_id not in waiting]
    return [record for record in records if isinstance(record, dict) and record.get("placement_id") in waiting]


# Read the versioned shell canvas sidecar back into canvas data, or empty data when absent.
def load_shell_canvas(folder: Path) -> ShellCanvasData:
    path = Path(folder) / SIDECAR_DIR / DOC_NAME
    # A folder without a sidecar has no saved shell canvas yet, so start with minimal canvas data.
    if not path.is_file():
        return ShellCanvasData(canvas=_minimal_canvas(folder), scene=Scene(), portals=[], proxies=[])
    return read_canvas(folder, path.read_bytes())


# Read the bytes of a saved canvas into canvas data. Damaged ones raise an error.
def read_canvas(folder: Path, content: bytes) -> ShellCanvasData:
    return canvas_from(folder, json.loads(content.decode("utf-8"), parse_constant=_refuse_constant))


# Turn a document into canvas data with live cards.
def canvas_from(folder: Path, document: Any) -> ShellCanvasData:
    _check_shape(document)
    # Read sidecars from older or current versions so saved virtual notes keep loading.
    raw_version = document.get("version")
    # Missing, null, zero, or other falsy versions keep the historical version-1 default.
    if not raw_version:
        version = 1
    else:
        try:
            version = int(raw_version)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"invalid shell canvas version: {raw_version!r}") from exc
    if version not in SUPPORTED_VERSIONS:
        raise ValueError(f"unsupported shell canvas version: {version}")
    scene = Scene()
    # Restore every saved durable card, skipping any helper the save step left out.
    for record in [*(document.get("cards") or []), *(document.get("groups") or [])]:
        card = _card_from_dict(record)
        if card is not None:
            scene.cards.append(card)
    # Materialize saved portal records into durable portal scene cards.
    portals: list[dict[str, Any]] = []
    for record in _copy_records(document.get("portals")):
        card = _portal_card_from_record(record)
        if card is None:
            continue
        # Skip duplicate portal ids defensively to avoid collisions.
        if scene.find_card(card.placement_id) is not None:
            continue
        scene.cards.append(card)
        portals.append(_portal_card_to_record(card))
    # Synthesize a minimal canvas for older sidecars or documents missing a canvas section.
    canvas = document.get("canvas")
    if canvas is None:
        canvas = _minimal_canvas(folder)
    # Turn known links into cards and keep every other record as it is.
    proxies: list[dict[str, Any]] = []
    for record in _copy_records(document.get("proxies")):
        card = _link_from_record(record)
        if card is None or scene.find_card(card.placement_id) is not None:
            proxies.append(record)
        else:
            scene.cards.append(card)
    # Relations come last, because they join everything else. Unusable ones are kept aside.
    unused: list[Any] = []
    saved_relations = document.get("relations")
    for record in saved_relations if isinstance(saved_relations, list) else []:
        card = _relation_from_record(record)
        if card is None or scene.find_card(card.placement_id) is not None:
            unused.append(record)
        else:
            scene.cards.append(card)
    unused += _take_out_circles(scene, saved_relations if isinstance(saved_relations, list) else [])
    extra = {key: value for key, value in document.items() if key not in _SECTIONS}
    return ShellCanvasData(canvas=canvas, scene=scene, portals=portals, proxies=proxies, relations=unused, extra=extra)


class CanvasFile:
    # The saved canvas of one folder, opened gently and never overwritten blindly.
    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self.path = self.folder / SIDECAR_DIR / DOC_NAME
        # Says in plain words why the saved canvas could not be used, or None when all is well.
        self.problem: str | None = None
        self._seen = self._stamp()
        # The bytes this program last read or wrote. They tell our own version from others when the stamp cannot.
        self._content: bytes | None = None

    # Describe the file on disk closely enough to notice when someone else writes it.
    def _stamp(self) -> tuple[int, int, int] | None:
        try:
            info = self.path.stat()
        except OSError:
            return None
        return (info.st_ino, info.st_mtime_ns, info.st_size)

    # Describe the file when somebody else wrote it since we last did, or None.
    def changed_by_others(self) -> tuple[int, int, int] | None:
        now = self._stamp()
        return now if now != self._seen else None

    # Load the saved canvas. A damaged one gives an empty canvas and a problem, never a crash.
    def load(self) -> ShellCanvasData:
        self.problem = None
        self._seen, self._content = self._stamp(), self._read()
        try:
            if self._content is not None:
                return read_canvas(self.folder, self._content)
            # Nothing is saved yet, or the file cannot be opened; the normal way tells which.
            return load_shell_canvas(self.folder)
        except (ValueError, TypeError, AttributeError, OSError) as error:
            self.problem = f"The saved canvas could not be read ({error}). It will be kept when you change something."
            return ShellCanvasData(canvas=_minimal_canvas(self.folder))

    # Read the bytes of the saved canvas, or None when there are none to read.
    def _read(self) -> bytes | None:
        try:
            return self.path.read_bytes()
        except OSError:
            return None

    # Give the bytes that somebody else wrote since we last read or wrote, or None.
    def others_version(self) -> bytes | None:
        now, content = self._stamp(), self._read()
        if content is None or content == self._content:
            # A file that was only touched is not news.
            self._seen = now if content is not None else self._seen
            return None
        return content

    # Note that a version of somebody else was taken over, so it is not in the way any more.
    def took_over(self, content: bytes) -> None:
        self._content, self._seen, self.problem = content, self._stamp(), None

    # Keep other windows from saving this canvas for a moment.
    @contextmanager
    def locked(self) -> Iterator[None]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with locked(self.path.parent):
            yield

    # Save the canvas. Give back the path of a kept copy when a file we did not write was in the way.
    def save(self, data: ShellCanvasData) -> Path | None:
        in_the_way = self.path.exists() and (self.problem is not None or self._read() != self._content)
        kept = self.keep_aside() if in_the_way else None
        save_shell_canvas(self.folder, data)
        self.problem = None
        self._seen, self._content = self._stamp(), self._read()
        return kept

    # Give the current file a second name, so writing over it loses nothing.
    def keep_aside(self) -> Path:
        base = f"shell_canvas.kept-{time.strftime('%Y%m%d-%H%M%S')}"
        target, number = self.path.with_name(f"{base}.json"), 1
        while target.exists():
            number += 1
            target = self.path.with_name(f"{base}-{number}.json")
        try:
            os.link(self.path, target)
        except OSError:
            # Some disks know no second names; a copy does the same job.
            shutil.copy2(self.path, target)
        return target
