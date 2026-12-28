# Pure save/load of the shell canvas sidecar that holds durable scene cards and view state.

from __future__ import annotations

import json
import math
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, NamedTuple

from hypergraph_library import Damaged, Library, NotPossible, Thing
from hypergraph_library.library import edges_in, things_in
from hypergraph_library.rules import in_circles
from hypergraph_library.store import DATABASE_NAME, LIBRARY_NAME, SIDECAR_DIR, keep_copy, library_path, locked, read_library, stamp_of, text_of, write_text
from workspace_shell_dpg.canvas_state import ShellCanvasData
from workspace_shell_dpg.names import relation_size, short_name, shown_words
from workspace_shell_dpg.scene import CANVAS_LINK, LEAST_LETTERS, MOST_LETTERS, Scene, SceneCard
from workspace_shell_dpg.sharing import make_groups_sound
from workspace_shell_dpg.two_files import APART, WHOLE, far_record, put_together, take_apart
from workspace_shell_dpg.values import filled

# The versioned document name for the shell canvas sidecar.
DOC_NAME = "shell_canvas.json"
# The version of a document that holds the whole canvas. A file with a library beside it has the next one.
VERSION = WHOLE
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
    # On the screen a kind may need more room; that is no part of the relation.
    w, h = relation_size(shown_words(card.label))
    return {
        **card.extra,
        **({"hidden": True} if card.hidden else {}),
        **({"graph": list(card.graph)} if card.graph is not None else {}),
        "placement_id": card.placement_id,
        "label": card.label,
        "ends": list(card.ends or ()),
        "x": card.x,
        "y": card.y,
        "w": w,
        "h": h,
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


# Turn the document of one file into its text.
def _text(document: dict) -> str:
    return json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


# Write the canvas file alone. What is joined is not touched.
def write_document(sidecar: Path, document: dict) -> None:
    write_text(sidecar / DOC_NAME, _text(document))


# Give the function that tells whether a relation of this document can be shown, and so belongs in the library.
def _usable_in(document: dict[str, Any]) -> Callable[[Any], bool]:
    taken = {record["placement_id"] for section in ("cards", "portals", "groups", "proxies") for record in document[section] if "placement_id" in record}
    ends = {}
    for record in document["relations"]:
        card = _relation_from_record(record)
        if card is not None and card.placement_id not in taken:
            ends.setdefault(card.placement_id, (card.ends, id(record)))
    circles = in_circles({name: joined for name, (joined, _which) in ends.items()})
    good = {which for name, (_joined, which) in ends.items() if name not in circles}
    return lambda record: id(record) in good


# Say what the joined things of a document are called and where linked ones live.
def _things_of(document: dict[str, Any], joined: set[str]) -> list[Thing]:
    makers = (("cards", _card_from_dict), ("groups", _card_from_dict), ("portals", _portal_card_from_record), ("proxies", _link_from_record))
    # Groups are needed too, because they carry values for the words inside them.
    cards = [make(record) for section, make in makers for record in document[section] if section == "groups" or record.get("placement_id") in joined]
    scene = Scene(cards=[card for card in cards if card is not None])
    around, found = scene.groups_around(), []
    for card in scene.cards:
        if card.members is None:
            where = (str(card.proxy["canvas"]), str(card.proxy["element"])) if card.proxy is not None else ()
            found.append(Thing(card.placement_id, card.kind, short_name(filled(scene, card, around)), *where))
    # What lies on other canvases was written down when it was related.
    return found + [Thing(one["placement_id"], one["kind"], one["name"], one["canvas"], one["element"]) for one in document.get("far", ())]


# Keep the canvas file from before relations moved to the library. It is the last one that says everything itself.
def _keep_old_version(path: Path) -> None:
    try:
        content = path.read_bytes()
        # Files of the new kind have this key, and in the words of a note it would be written differently.
        old = None if b'"edges"' in content else json.loads(content.decode("utf-8"))
    except (OSError, ValueError, RecursionError):
        return
    if isinstance(old, dict) and (old.get("groups") or old.get("relations")):
        keep_copy(path, f"{path.stem}.v{WHOLE}")


# Save a whole document: what is joined goes to the library, the rest to the canvas file.
def save_document(folder: Path, document: dict[str, Any]) -> None:
    sidecar = Path(folder) / SIDECAR_DIR
    sidecar.mkdir(parents=True, exist_ok=True)
    canvas, edges = take_apart(document, _usable_in(document))
    # What cannot be written must show before anything is written.
    text = _text(canvas)
    with locked(sidecar):
        library = Library(folder)
        kept = {edge.id for edge in edges}
        gone = {edge.id for edge in library.edges()} - kept
        # The library comes first. Should the program end now, a relation only has no place yet.
        try:
            library.change(edges, gone, _things_of(document, {name for edge in edges for name in edge.joins}))
        except NotPossible as error:
            raise OSError(str(error)) from error
        if edges:
            _keep_old_version(sidecar / DOC_NAME)
        write_text(sidecar / DOC_NAME, text)


# Turn canvas data into the versioned document that is saved, keeping durable cards only.
def document_of(folder: Path, data: Scene | ShellCanvasData) -> dict[str, Any]:
    # Accept a bare scene for compatibility and wrap it in default canvas data.
    if isinstance(data, Scene):
        data = ShellCanvasData(canvas=_minimal_canvas(folder), scene=data)
    # Split durable portal cards from normal durable cards so portals never enter cards[].
    links = [_link_to_record(card) for card in data.scene.durable_cards() if card.proxy is not None]
    relations = [_relation_to_record(card) for card in data.scene.durable_cards() if card.ends is not None]
    joined = {end for relation in relations for end in relation["ends"]}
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
        "far": [far_record(thing) for name, thing in sorted(data.scene.far.items()) if name in joined],
    }


# Write the shell canvas data into its two files.
def save_shell_canvas(folder: Path, data: Scene | ShellCanvasData) -> None:
    save_document(folder, document_of(folder, data))


class Saved(NamedTuple):
    # The bytes of the two files of a canvas; None for one that is not there.
    canvas: bytes | None
    library: bytes | None


# Read the bytes of a file, or None when there are none to read.
def _bytes_of(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except OSError:
        return None


# Read the bytes of a library. One in a database is given as the text that says the same.
def _library_bytes(folder: Path) -> bytes | None:
    path = library_path(Path(folder))
    if path.name != DATABASE_NAME:
        content = _bytes_of(path)
        # It may just have moved into a database.
        return content if content is not None or library_path(Path(folder)) == path else _library_bytes(folder)
    try:
        return text_of(Library(folder).read()).encode("utf-8")
    except (Damaged, ValueError):
        # Its own bytes are no text, so whoever reads them finds out that it is damaged.
        return _bytes_of(path)


# Read the two files of a folder as they belong together.
def read_saved(folder: Path) -> Saved:
    sidecar = Path(folder) / SIDECAR_DIR
    try:
        # Another window may have written only one of them so far.
        with locked(sidecar):
            return Saved(_bytes_of(sidecar / DOC_NAME), _library_bytes(folder))
    except OSError:
        return Saved(_bytes_of(sidecar / DOC_NAME), _library_bytes(folder))


# Put the bytes of the two files together into one document. A damaged library can be left out on purpose.
def whole_document(folder: Path, saved: Saved, with_library: bool = True) -> Any:
    if saved.canvas is None:
        document = {"version": WHOLE, "canvas": _minimal_canvas(folder)}
    else:
        document = json.loads(saved.canvas.decode("utf-8"), parse_constant=_refuse_constant)
    # A canvas file that is damaged or too new is refused where documents are read.
    if not isinstance(document, dict) or (saved.library is None and document.get("version") != APART):
        return document
    if document.get("version") not in (None, *SUPPORTED_VERSIONS, APART):
        return document
    if not with_library:
        return put_together(document, [])
    if saved.library is None:
        if document.get("edges"):
            raise Damaged(f"{LIBRARY_NAME} is missing")
        return put_together(document, [])
    library = read_library(saved.library)
    return put_together(document, edges_in(library), things_in(library))


# Read the whole saved canvas of a folder as one document, or None when nothing is saved.
def read_document(folder: Path) -> dict[str, Any] | None:
    saved = read_saved(folder)
    return whole_document(folder, saved) if any(part is not None for part in saved) else None


# Sections of the document this version understands.
_SECTIONS = {"version", "canvas", "cards", "portals", "groups", "proxies", "relations", "far"}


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
    waiting = in_circles({card.placement_id: card.ends for card in scene.cards if card.ends is not None})
    if not waiting:
        return []
    scene.cards[:] = [card for card in scene.cards if card.placement_id not in waiting]
    return [record for record in records if isinstance(record, dict) and record.get("placement_id") in waiting]


# Read the saved canvas of a folder into canvas data, or empty data when there is none.
def load_shell_canvas(folder: Path) -> ShellCanvasData:
    return read_canvas(folder, read_saved(folder))


# Turn the bytes of a saved canvas into canvas data. Damaged ones raise an error.
def read_canvas(folder: Path, saved: Saved, with_library: bool = True) -> ShellCanvasData:
    # A folder without files has no saved canvas yet, so start with minimal canvas data.
    if saved == (None, None):
        return ShellCanvasData(canvas=_minimal_canvas(folder), scene=Scene(), portals=[], proxies=[])
    data = canvas_from(folder, whole_document(folder, saved, with_library))
    if saved.library is not None and with_library:
        # Another program may have put a thing into two groups by hand.
        make_groups_sound(data.scene)
    return data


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
    # Asking the scene for each card would take far too long when there are many.
    taken: set[str] = set()
    # Restore every saved durable card, skipping any helper the save step left out.
    for record in [*(document.get("cards") or []), *(document.get("groups") or [])]:
        card = _card_from_dict(record)
        if card is not None:
            scene.cards.append(card)
            taken.add(card.placement_id)
    # Materialize saved portal records into durable portal scene cards.
    portals: list[dict[str, Any]] = []
    for record in _copy_records(document.get("portals")):
        card = _portal_card_from_record(record)
        if card is None:
            continue
        # Skip duplicate portal ids defensively to avoid collisions.
        if card.placement_id in taken:
            continue
        scene.cards.append(card)
        taken.add(card.placement_id)
        portals.append(_portal_card_to_record(card))
    # Synthesize a minimal canvas for older sidecars or documents missing a canvas section.
    canvas = document.get("canvas")
    if canvas is None:
        canvas = _minimal_canvas(folder)
    # Turn known links into cards and keep every other record as it is.
    proxies: list[dict[str, Any]] = []
    for record in _copy_records(document.get("proxies")):
        card = _link_from_record(record)
        if card is None or card.placement_id in taken:
            proxies.append(record)
        else:
            scene.cards.append(card)
            taken.add(card.placement_id)
    # Relations come last, because they join everything else. Unusable ones are kept aside.
    unused: list[Any] = []
    saved_relations = document.get("relations")
    for record in saved_relations if isinstance(saved_relations, list) else []:
        card = _relation_from_record(record)
        if card is None or card.placement_id in taken:
            unused.append(record)
        else:
            scene.cards.append(card)
            taken.add(card.placement_id)
    unused += _take_out_circles(scene, saved_relations if isinstance(saved_relations, list) else [])
    # These came from the library a moment ago, so they are whole.
    scene.far = {one["placement_id"]: Thing(one["placement_id"], one["kind"], one["name"], one["canvas"], one["element"]) for one in document.get("far") or []}
    extra = {key: value for key, value in document.items() if key not in _SECTIONS}
    return ShellCanvasData(canvas=canvas, scene=scene, portals=portals, proxies=proxies, relations=unused, extra=extra)


class CanvasFile:
    # The saved canvas of one folder, opened gently and never overwritten blindly.
    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self.path = self.folder / SIDECAR_DIR / DOC_NAME
        # One of these is the library.
        self.libraries = [self.folder / SIDECAR_DIR / name for name in (LIBRARY_NAME, DATABASE_NAME)]
        # Says in plain words why the saved canvas could not be used, or None when all is well.
        self.problem: str | None = None
        self._seen = self._stamp()
        # The bytes this program last read or wrote. They tell our own version from others when the stamp cannot.
        self._content = Saved(None, None)

    # Describe the files on disk closely enough to notice when someone else writes one.
    def _stamp(self) -> tuple[Any, ...]:
        return tuple(map(stamp_of, (self.path, *self.libraries)))

    # Describe the files when somebody else wrote one since we last did, or None.
    def changed_by_others(self) -> tuple[Any, ...] | None:
        now = self._stamp()
        return now if now != self._seen else None

    # Load the saved canvas. A damaged one gives an empty canvas and a problem, never a crash.
    def load(self) -> ShellCanvasData:
        self.problem = None
        self._seen, self._content = self._stamp(), read_saved(self.folder)
        try:
            if self._content.canvas is None and self.path.is_file():
                # The file is there but cannot be opened; trying once more tells why.
                self.path.read_bytes()
            return read_canvas(self.folder, self._content)
        except Damaged as error:
            return self._load_without_library(error)
        except (ValueError, TypeError, AttributeError, OSError, RecursionError) as error:
            return self._nothing_usable(error)

    # Show the cards alone when only what joins them cannot be read.
    def _load_without_library(self, reason: Damaged) -> ShellCanvasData:
        try:
            data = read_canvas(self.folder, self._content, with_library=False)
        except (ValueError, TypeError, AttributeError, RecursionError) as error:
            return self._nothing_usable(error)
        self.problem = f"The relations and groups could not be read ({reason}). The saved files will be kept when you change something."
        return data

    # Begin with an empty canvas and say why.
    def _nothing_usable(self, error: Exception) -> ShellCanvasData:
        self.problem = f"The saved canvas could not be read ({error}). It will be kept when you change something."
        return ShellCanvasData(canvas=_minimal_canvas(self.folder))

    # Give the bytes that somebody else wrote since we last read or wrote, or None.
    def others_version(self) -> Saved | None:
        now, content = self._stamp(), read_saved(self.folder)
        # A canvas file that was deleted is no version to take over.
        deleted = content.canvas is None and (self._content.canvas is not None or content.library is None)
        if deleted or content == self._content:
            # Files that were only touched are not news.
            self._seen = self._seen if deleted else now
            return None
        return content

    # Note that a version of somebody else was taken over, so it is not in the way any more.
    def took_over(self, content: Saved) -> None:
        self._content, self._seen, self.problem = content, self._stamp(), None

    # Keep other windows from saving this canvas for a moment.
    @contextmanager
    def locked(self) -> Iterator[None]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with locked(self.path.parent):
            yield

    # Save the canvas. Give back the path of a kept copy when a file we did not write was in the way.
    def save(self, data: ShellCanvasData) -> Path | None:
        # Make the document first, so that a canvas that cannot be saved moves nothing.
        document = document_of(self.folder, data)
        there = any(path.exists() for path in (self.path, *self.libraries))
        kept = self.keep_aside() if there and (self.problem is not None or read_saved(self.folder) != self._content) else []
        self._clear_damaged_library()
        save_document(self.folder, document)
        self.problem = None
        self._seen, self._content = self._stamp(), read_saved(self.folder)
        return kept[0] if kept else None

    # Take a library away that cannot be read. It was given a second name before.
    def _clear_damaged_library(self) -> None:
        content = _library_bytes(self.folder)
        try:
            if content is not None:
                read_library(content)
        except Damaged:
            # A text file beside a damaged database is old, and must not come back now.
            for path in self.libraries:
                path.unlink(missing_ok=True)

    # Give the current files second names, so writing over them loses nothing.
    def keep_aside(self) -> list[Path]:
        when = time.strftime("%Y%m%d-%H%M%S")
        return [keep_copy(path, f"{path.stem}.kept-{when}") for path in (self.path, *self.libraries) if path.exists()]
