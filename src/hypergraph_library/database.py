# Keeps a big library in an SQLite file. One question or change reads only what is near, not everything.

from __future__ import annotations

import json
import os
import sqlite3
import tempfile
from collections.abc import Iterable, Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Any
from urllib.parse import quote

from hypergraph_library.model import Damaged, NotPossible
from hypergraph_library.store import DATABASE_NAME, LOCK_WAIT, VERSION

# This number at the beginning of the file says that it is a library: the letters HyGr.
_MARK = 0x48794772
# So many names fit into one question.
_AT_ONCE = 500

# The records are the same as in the text file. The other columns repeat a part of them, to find them fast.
_TABLES = """
CREATE TABLE about (record TEXT NOT NULL);
CREATE TABLE edges (place INTEGER PRIMARY KEY, id TEXT, kind TEXT, label TEXT, record TEXT NOT NULL);
CREATE TABLE ends (edge INTEGER NOT NULL, place INTEGER NOT NULL, thing TEXT NOT NULL, PRIMARY KEY (edge, place)) WITHOUT ROWID;
CREATE TABLE things (place INTEGER PRIMARY KEY, id TEXT, name TEXT, element TEXT, record TEXT NOT NULL);
CREATE TABLE kinds (place INTEGER PRIMARY KEY, record TEXT NOT NULL);
CREATE INDEX edges_by_id ON edges (id);
CREATE INDEX edges_by_label ON edges (label);
CREATE INDEX ends_by_thing ON ends (thing, edge);
CREATE INDEX things_by_id ON things (id);
CREATE INDEX things_by_name ON things (name);
CREATE INDEX things_by_element ON things (element);
"""


# Write a record as text.
def _text(record: Any) -> str:
    return json.dumps(record, ensure_ascii=False, allow_nan=False)


# Give a field of a record when it is text.
def _field(record: Any, key: str) -> str | None:
    value = record.get(key) if isinstance(record, dict) else None
    return value if isinstance(value, str) else None


# List what a record joins.
def ends_of(record: Any) -> list[str]:
    joins = record.get("joins") if isinstance(record, dict) else None
    return [one for one in joins if isinstance(one, str)] if isinstance(joins, list) else []


# Say whether a name can be written as text at all.
def _writable(name: str) -> bool:
    try:
        name.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


class Database:
    # The library's file as a database.
    def __init__(self, path: Path):
        self.path = path

    # Open the file for a moment. All that is done meanwhile counts together or not at all.
    @contextmanager
    def _open(self, change: bool = False) -> Iterator[sqlite3.Connection]:
        place = f"file:{quote(str(self.path))}?mode="
        try:
            try:
                base = sqlite3.connect(place + "rw", uri=True, timeout=LOCK_WAIT, isolation_level=None)
            except sqlite3.OperationalError:
                # In a folder that may only be read this is enough.
                base = sqlite3.connect(place + "ro", uri=True, timeout=LOCK_WAIT, isolation_level=None)
            with closing(base):
                # Nothing that came with the file may do anything by itself.
                base.execute("PRAGMA trusted_schema = OFF")
                base.execute("BEGIN IMMEDIATE" if change else "BEGIN")
                mark, version = base.execute("PRAGMA application_id").fetchone()[0], base.execute("PRAGMA user_version").fetchone()[0]
                if mark != _MARK:
                    raise Damaged(f"{DATABASE_NAME} is not a library")
                if version != VERSION:
                    raise Damaged(f"{DATABASE_NAME} has version {version}, and only {VERSION} is known here")
                try:
                    yield base
                except BaseException:
                    base.execute("ROLLBACK")
                    raise
                base.execute("COMMIT")
        except (Damaged, NotPossible):
            # These already say what is wrong.
            raise
        except sqlite3.OperationalError as error:
            if change and "locked" in str(error):
                raise OSError("another program does not let go of this library") from error
            raise Damaged(f"{DATABASE_NAME} cannot be used: {error}") from error
        except (sqlite3.DatabaseError, ValueError, RecursionError) as error:
            # Words that cannot be written are no damage of the file.
            if isinstance(error, UnicodeEncodeError):
                raise
            raise Damaged(f"{DATABASE_NAME} cannot be read: {error}") from error

    # Make the file from a whole document, in one step.
    def create(self, document: dict[str, Any]) -> None:
        handle, name = tempfile.mkstemp(dir=self.path.parent, prefix="hypergraph-", suffix=".new")
        os.close(handle)
        try:
            with closing(sqlite3.connect(name, isolation_level=None)) as base:
                base.executescript(_TABLES)
                base.execute("BEGIN")
                base.execute("INSERT INTO about VALUES (?)", [_text({key: value for key, value in document.items() if key not in ("edges", "things", "kinds")})])
                for record in document.get("edges", []):
                    self._put_edge(base, None, record)
                for record in document.get("things", []):
                    self._put_thing(base, None, record)
                base.executemany("INSERT INTO kinds (record) VALUES (?)", [(_text(record),) for record in document.get("kinds", [])])
                base.execute(f"PRAGMA application_id = {_MARK}")
                base.execute(f"PRAGMA user_version = {VERSION}")
                base.execute("COMMIT")
            os.replace(name, self.path)
        except BaseException:
            Path(name).unlink(missing_ok=True)
            raise

    # ---- reading ----

    # Read everything as one document.
    def read(self) -> dict[str, Any]:
        with self._open() as base:
            return self._document(base, *(base.execute(f"SELECT record FROM {table} ORDER BY place") for table in ("edges", "things")))

    # Put records together into a document.
    def _document(self, base: sqlite3.Connection, edges: Iterable[tuple], things: Iterable[tuple]) -> dict[str, Any]:
        about = base.execute("SELECT record FROM about").fetchone()
        kinds = [json.loads(record) for (record,) in base.execute("SELECT record FROM kinds ORDER BY place")]
        parts = {"edges": [json.loads(record) for (record,) in edges], "things": [json.loads(record) for (record,) in things]}
        return {**(json.loads(about[0]) if about else {}), **parts, **({"kinds": kinds} if kinds else {})}

    # Count the relations and groups.
    def count(self) -> int:
        with self._open() as base:
            return base.execute("SELECT count(*) FROM edges").fetchone()[0]

    # Read only what has to do with some names: relations with these ids or this word, those that join them (so many steps
    # upwards, or groups only), and everything that is needed to understand these.
    def near(self, names: Iterable[str], up: int | None = 0, groups_only: bool = False, label: str | None = None) -> dict[str, Any]:
        with self._open() as base:
            return self._near(base, names, up, groups_only, label)

    # The same, inside of a change.
    def _near(self, base: sqlite3.Connection, names: Iterable[str], up: int | None, groups_only: bool, label: str | None = None) -> dict[str, Any]:
        names = {name for name in names if _writable(name)}
        # Things are also meant by their name, and links by what they lead to.
        names |= {name for column in ("name", "element") for (name,) in self._ask(base, f"SELECT id FROM things WHERE {column} IN", names) if name is not None}
        found: dict[int, str] = {}

        # Take in rows, and give those that are new.
        def new(rows: Iterable[tuple]) -> list[tuple]:
            fresh = [(place, name, record) for place, name, record in rows if place not in found and not found.update({place: record})]
            return fresh

        columns = "SELECT edges.place, edges.id, edges.record FROM edges"
        waiting = new(self._ask(base, f"{columns} WHERE id IN", names))
        if label is not None and _writable(label):
            waiting += new(base.execute(f"{columns} WHERE label = ?", [label]))
        # Upwards: what joins them, and what joins that.
        level, steps = names, 0
        while level and (up is None or steps < up):
            only = "edges.kind = 'group' AND" if groups_only else ""
            fresh = new(self._ask(base, f"SELECT DISTINCT edges.place, edges.id, edges.record FROM ends JOIN edges ON edges.place = ends.edge WHERE {only} ends.thing IN", level))
            waiting += fresh
            level, steps = {name for _place, name, _record in fresh if name is not None}, steps + 1
        # Downwards: relations that are joined by those found.
        things = set(names)
        while waiting:
            ends = {end for _place, _name, record in waiting for end in ends_of(json.loads(record))} - things
            things |= ends
            waiting = new(self._ask(base, f"{columns} WHERE id IN", ends))
        rows = dict(self._ask(base, "SELECT place, record FROM things WHERE id IN", things))
        return self._document(base, *([(one[place],) for place in sorted(one)] for one in (found, rows)))

    # Ask about many names, some at a time.
    def _ask(self, base: sqlite3.Connection, question: str, names: Iterable[str]) -> Iterator[tuple]:
        names = list(names)
        for start in range(0, len(names), _AT_ONCE):
            some = names[start : start + _AT_ONCE]
            yield from base.execute(f"{question} ({','.join('?' * len(some))})", some).fetchall()

    # ---- changing ----

    # Write one relation or group, at a place or after all others.
    def _put_edge(self, base: sqlite3.Connection, place: int | None, record: Any) -> None:
        label = record.get("label") if isinstance(record, dict) else None
        values = (place, _field(record, "id"), _field(record, "kind"), str(label or ""), _text(record))
        place = base.execute("INSERT OR REPLACE INTO edges VALUES (?, ?, ?, ?, ?)", values).lastrowid
        base.execute("DELETE FROM ends WHERE edge = ?", [place])
        base.executemany("INSERT INTO ends VALUES (?, ?, ?)", [(place, number, end) for number, end in enumerate(ends_of(record))])

    # Write one thing in the same way.
    def _put_thing(self, base: sqlite3.Connection, place: int | None, record: Any) -> None:
        values = (place, _field(record, "id"), _field(record, "name"), _field(record, "element"), _text(record))
        base.execute("INSERT OR REPLACE INTO things VALUES (?, ?, ?, ?, ?)", values)

    # Begin a change. It counts when the block ends without an error.
    @contextmanager
    def change(self) -> Iterator[Change]:
        with self._open(change=True) as base:
            yield Change(self, base)


class Change:
    # A change that is being made.
    def __init__(self, database: Database, base: sqlite3.Connection):
        self._database, self._base = database, base
        # What was joined by something that is different now.
        self._left: set[str] = set()

    # Read what may stand in the way of new relations and groups.
    def near(self, names: Iterable[str]) -> dict[str, Any]:
        return self._database._near(self._base, names, None, True)

    # List the rows with an id, the first one first.
    def _rows(self, table: str, name: str) -> list[tuple[int, Any]]:
        return [(place, json.loads(record)) for place, record in self._base.execute(f"SELECT place, record FROM {table} WHERE id = ? ORDER BY place", [name])]

    # Put in relations and groups made from older records, and take others out.
    def edges(self, new: dict[str, Any], remove: set[str]) -> None:
        for name in filter(_writable, remove - new.keys()):
            self._take_out(self._rows("edges", name))
        for name, make in new.items():
            rows = self._rows("edges", name)
            old = rows[0][1] if rows else {}
            record = make(old)
            if not rows or record != old:
                self._left.update(ends_of(old))
                self._database._put_edge(self._base, rows[0][0] if rows else None, record)
            if name in remove:
                self._take_out(rows[1:])

    # Take rows out.
    def _take_out(self, rows: list[tuple[int, Any]]) -> None:
        for place, record in rows:
            self._left.update(ends_of(record))
            self._base.execute("DELETE FROM edges WHERE place = ?", [place])
            self._base.execute("DELETE FROM ends WHERE edge = ?", [place])

    # Say whether something is joined by anything.
    def _joined(self, name: str) -> bool:
        return self._base.execute("SELECT 1 FROM ends WHERE thing = ? LIMIT 1", [name]).fetchone() is not None

    # Put in things that something joins, and forget those that nothing joins any more.
    def things(self, new: dict[str, Any]) -> None:
        for name, make in new.items():
            if not _writable(name) or not self._joined(name):
                continue
            rows = self._rows("things", name)
            old = rows[0][1] if rows else {}
            record = make(old)
            if not rows or record != old:
                self._database._put_thing(self._base, rows[0][0] if rows else None, record)
        for name in self._left:
            if not self._joined(name):
                self._base.execute("DELETE FROM things WHERE id = ?", [name])

    # Change the list of kinds as a whole. There are never many.
    def kinds(self, change: Any) -> None:
        old = [json.loads(record) for (record,) in self._base.execute("SELECT record FROM kinds ORDER BY place")]
        new = change(old)
        if new != old:
            self._base.execute("DELETE FROM kinds")
            self._base.executemany("INSERT INTO kinds (record) VALUES (?)", [(_text(record),) for record in new])
