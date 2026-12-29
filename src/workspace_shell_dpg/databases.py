# Reads SQLite databases into pages. They are opened so that nothing is ever written, not even a lock beside the file.

from __future__ import annotations

import sqlite3
import time
from pathlib import Path
from typing import Any, Callable
from urllib.parse import quote

from workspace_shell_dpg.page import Grid, Page, Row, Table, say
from workspace_shell_dpg.text_layout import text_width

# The first bytes of every such file.
MARK = b"SQLite format 3\0"

# So many rows are shown, so many letters of a cell, and reading may take so long, in seconds.
MOST_ROWS, MOST_LETTERS = 300, 300
READ_TIME = 5.0

# So many rows of a long table are read at once, and a column gets no wider than this.
PORTION, WIDEST = 200, 360.0
# The size of the letters in a table.
LETTERS = 12.0


# Write what is in a cell on one line.
def _cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return f"{len(value)} byte{'' if len(value) == 1 else 's'}"
    return " ".join(str(value)[:MOST_LETTERS].split())


# Write a name so that it cannot be taken for anything else.
def _quoted(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


# Say how many there are of something.
def _many(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 else 's'}"


# Read a database: its first page lists the tables, and each of the others shows one.
def read_database(path: Path, part: int, most: int = MOST_ROWS, whole: bool = False) -> Page:
    return _with_base(path, lambda base: _read(base, path, part, most, whole))


# Read one portion of the rows of a long table.
def read_portion(path: Path, part: int, number: int) -> Page:
    return _with_base(path, lambda base: _portion(base, part, number))


# Open a database for a moment and read something from it.
def _with_base(path: Path, read: Callable[[sqlite3.Connection], Page]) -> Page:
    base = sqlite3.connect(f"file:{quote(str(path))}?mode=ro&immutable=1", uri=True)
    try:
        # A strange database must not run functions, fill the memory or go on forever.
        base.execute("pragma trusted_schema = off")
        base.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 20_000_000)
        base.text_factory = lambda data: data.decode("utf-8", errors="replace")
        until = time.monotonic() + READ_TIME
        base.set_progress_handler(lambda: time.monotonic() > until, 5000)
        return read(base)
    except sqlite3.Error as error:
        return Page((say("Cannot read this database", "wrong"), say(str(error))))
    finally:
        base.close()


# List the tables and views, as they are numbered.
def _tables(base: sqlite3.Connection) -> list[tuple[str, str]]:
    return base.execute(
        "select name, type from sqlite_master where type in ('table', 'view') and name not like 'sqlite@_%' escape '@' order by type, rowid"
    ).fetchall()


# Read one portion of rows.
def _portion(base: sqlite3.Connection, part: int, number: int) -> Page:
    found = _tables(base)
    if not 2 <= part <= len(found) + 1:
        return Page()
    rows = base.execute(f"select * from {_quoted(found[part - 2][0])} limit {PORTION} offset {number * PORTION}")
    return Page((Grid(tuple(tuple(_cell(value) for value in row) for row in rows), header=False),))


# Measure a table for scrolling: its columns by its first and last rows, and its length. None when it is empty or cannot be counted in time.
def _measure(base: sqlite3.Connection, name: str) -> Table | None:
    try:
        count = base.execute(f"select count(*) from {_quoted(name)}").fetchone()[0]
        cursor = base.execute(f"select * from {_quoted(name)} limit {PORTION}")
        columns = tuple(_cell(one[0]) for one in cursor.description)
        # Numbers grow, so the last rows are looked at too.
        ends = base.execute(f"select * from {_quoted(name)} limit {PORTION} offset {max(PORTION, count - PORTION)}")
        rows = [tuple(_cell(value) for value in row) for some in (cursor, ends) for row in some]
    except sqlite3.OperationalError:
        return None
    if not rows:
        return None
    # The longest words are the widest, or nearly so.
    widths = tuple(min(WIDEST, max(text_width(one, LETTERS) for one in (columns[at], max((row[at] for row in rows), key=len))) + 16.0) for at in range(len(columns)))
    return Table(columns, widths, count)


# Read the list of tables, or one of them.
def _read(base: sqlite3.Connection, path: Path, part: int, most: int, whole: bool) -> Page:
    found = _tables(base)
    part, parts = max(1, min(part, len(found) + 1)), len(found) + 1
    # Another program may keep its newest changes in a file of their own, and that one is not read.
    newer = Path(f"{path}-wal")
    notes = [say("Newest changes of a running program may be missing")] if newer.exists() and newer.stat().st_size else []
    if part == 1:
        views = sum(kind == "view" for _name, kind in found)
        title = f"SQLite database · {_many(len(found) - views, 'table')}" + (f", {_many(views, 'view')}" if views else "")
        rows = [("table", "rows"), *((_cell(name), _rows_in(base, name) if kind == "table" else "view") for name, kind in found)]
        return Page((say(title), *notes, *([Grid(tuple(rows), above=4.0)] if found else [])), part=part, parts=parts, part_name="table")
    name = found[part - 2][0]
    blocks: list[Row | Grid] = [say(f"Table {part - 1} of {parts - 1} · {_cell(name)}"), *notes]
    table = _measure(base, name) if whole else None
    if table is not None:
        return Page(tuple(blocks), part=part, parts=parts, part_name="table", table=table)
    try:
        cursor = base.execute(f"select * from {_quoted(name)} limit {most + 1}")
        rows = [tuple(_cell(value) for value in row) for row in cursor]
        blocks.append(Grid((tuple(_cell(one[0]) for one in cursor.description), *rows[:most]), above=4.0))
        if not rows:
            blocks.append(say("This table is empty"))
        if len(rows) > most:
            blocks.append(say("… goes on"))
    except sqlite3.OperationalError as error:
        blocks.append(say("Reading it takes too long" if "interrupted" in str(error) else str(error), "wrong"))
    return Page(tuple(blocks), part=part, parts=parts, part_name="table")


# Count the rows of a table, or say that it could not be done.
def _rows_in(base: sqlite3.Connection, name: str) -> str:
    try:
        return str(base.execute(f"select count(*) from {_quoted(name)}").fetchone()[0])
    except sqlite3.Error:
        return "?"
